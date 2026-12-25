package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"
)

type shcSpec struct {
	TargetURL        string `json:"targetUrl"`
	IntervalSeconds  int    `json:"intervalSeconds,omitempty"`
	ExpectStatus     int    `json:"expectStatus,omitempty"`
	FailureThreshold int    `json:"failureThreshold,omitempty"`
	SuccessThreshold int    `json:"successThreshold,omitempty"`
}

type shcStatus struct {
	Phase               string `json:"phase"`
	HTTPStatus          int    `json:"httpStatus"`
	LastChecked         string `json:"lastChecked"`
	LastTransitionTime  string `json:"lastTransitionTime,omitempty"`
	ConsecutiveFailures int    `json:"consecutiveFailures"`
	ConsecutiveSuccess  int    `json:"consecutiveSuccess,omitempty"`
	Message             string `json:"message"`
}

type shcObject struct {
	Metadata struct {
		Name      string `json:"name"`
		Namespace string `json:"namespace"`
	} `json:"metadata"`
	Spec   shcSpec   `json:"spec"`
	Status shcStatus `json:"status"`
}

type shcList struct {
	Items []shcObject `json:"items"`
}

const saTokenPath = "/var/run/secrets/kubernetes.io/serviceaccount/token"

type controller struct {
	apiBase     string
	namespace   string
	k8sClient   *http.Client
	probeClient *http.Client
	tokenFn     func() (string, error)
	nowFn       func() time.Time
	lastProbe   map[string]time.Time
}

const (
	defaultIntervalSeconds = 15
	minIntervalSeconds     = 5
)

func effectiveInterval(seconds int) time.Duration {
	if seconds <= 0 {
		return time.Duration(defaultIntervalSeconds) * time.Second
	}
	if seconds < minIntervalSeconds {
		return time.Duration(minIntervalSeconds) * time.Second
	}
	return time.Duration(seconds) * time.Second
}

func (c *controller) getToken() (string, error) {
	if c.tokenFn != nil {
		return c.tokenFn()
	}
	return readSAToken()
}

func (c *controller) now() time.Time {
	if c.nowFn != nil {
		return c.nowFn()
	}
	return time.Now()
}

func readSAToken() (string, error) {
	b, err := os.ReadFile(saTokenPath)
	if err != nil {
		return "", err
	}
	return strings.TrimSpace(string(b)), nil
}

func isBlockedIP(ip net.IP) bool {
	if ip == nil {
		return true
	}
	if ip4 := ip.To4(); ip4 != nil {
		// Explicitly block GCP metadata IP 169.254.169.254 and link-local / unspecified ranges
		if ip4.Equal(net.IPv4(169, 254, 169, 254)) {
			return true
		}
	}
	return ip.IsLinkLocalUnicast() || ip.IsLinkLocalMulticast() || ip.IsUnspecified()
}

// parseNonCanonicalIP catches decimal (2852039166) or hex (0xa9fea9fe) IPv4 literals.
func parseNonCanonicalIP(host string) net.IP {
	if ip := net.ParseIP(host); ip != nil {
		return ip
	}
	if v, err := strconv.ParseUint(host, 0, 32); err == nil {
		return net.IPv4(byte(v>>24), byte(v>>16), byte(v>>8), byte(v))
	}
	// Dotted octal/hex octets (e.g. 0251.0376.0251.0376 or 0xa9.0xfe.0xa9.0xfe)
	parts := strings.Split(host, ".")
	if len(parts) == 4 {
		var oct [4]byte
		for i, p := range parts {
			v, err := strconv.ParseUint(p, 0, 8)
			if err != nil {
				return nil
			}
			oct[i] = byte(v)
		}
		return net.IPv4(oct[0], oct[1], oct[2], oct[3])
	}
	return nil
}

// validateTargetURL prevents SSRF against cloud metadata services and non-HTTP schemes.
func validateTargetURL(raw string) error {
	u, err := url.Parse(raw)
	if err != nil {
		return fmt.Errorf("invalid URL: %w", err)
	}
	if u.Scheme != "http" && u.Scheme != "https" {
		return fmt.Errorf("blocked scheme %q (only http/https allowed)", u.Scheme)
	}
	host := strings.TrimSuffix(strings.ToLower(strings.TrimSpace(u.Hostname())), ".")
	if host == "" {
		return fmt.Errorf("missing host")
	}
	if host == "metadata.google.internal" || host == "metadata.goog" || host == "169.254.169.254" || strings.HasSuffix(host, ".metadata.google.internal") {
		return fmt.Errorf("blocked metadata endpoint %q", host)
	}
	if ip := parseNonCanonicalIP(host); ip != nil && isBlockedIP(ip) {
		return fmt.Errorf("blocked restricted address %q", host)
	}
	return nil
}

func evaluateProbe(ctx context.Context, client *http.Client, spec shcSpec, prevFailures int) shcStatus {
	expect := spec.ExpectStatus
	if expect == 0 {
		expect = http.StatusOK
	}
	now := time.Now().UTC().Format(time.RFC3339)
	if err := validateTargetURL(spec.TargetURL); err != nil {
		return shcStatus{
			Phase:               "Degraded",
			HTTPStatus:          0,
			LastChecked:         now,
			ConsecutiveFailures: prevFailures + 1,
			Message:             "blocked targetUrl: " + err.Error(),
		}
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, spec.TargetURL, nil)
	if err != nil {
		return shcStatus{
			Phase:               "Degraded",
			HTTPStatus:          0,
			LastChecked:         now,
			ConsecutiveFailures: prevFailures + 1,
			Message:             "invalid targetUrl: " + err.Error(),
		}
	}
	resp, err := client.Do(req)
	if err != nil {
		return shcStatus{
			Phase:               "Degraded",
			HTTPStatus:          0,
			LastChecked:         now,
			ConsecutiveFailures: prevFailures + 1,
			Message:             err.Error(),
		}
	}
	defer func() {
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
		_ = resp.Body.Close()
	}()
	if resp.StatusCode == expect {
		return shcStatus{
			Phase:               "Healthy",
			HTTPStatus:          resp.StatusCode,
			LastChecked:         now,
			ConsecutiveFailures: 0,
			Message:             fmt.Sprintf("matched expected HTTP %d", expect),
		}
	}
	return shcStatus{
		Phase:               "Degraded",
		HTTPStatus:          resp.StatusCode,
		LastChecked:         now,
		ConsecutiveFailures: prevFailures + 1,
		Message:             fmt.Sprintf("expected HTTP %d, got %d", expect, resp.StatusCode),
	}
}

func newInClusterController() (*controller, error) {
	host := os.Getenv("KUBERNETES_SERVICE_HOST")
	port := os.Getenv("KUBERNETES_SERVICE_PORT")
	if host == "" || port == "" {
		return nil, fmt.Errorf("not running in-cluster (missing KUBERNETES_SERVICE_HOST/PORT)")
	}
	if _, err := readSAToken(); err != nil {
		return nil, err
	}
	caBytes, err := os.ReadFile("/var/run/secrets/kubernetes.io/serviceaccount/ca.crt")
	if err != nil {
		return nil, err
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(caBytes) {
		return nil, fmt.Errorf("failed to parse cluster CA")
	}
	ns := os.Getenv("WATCH_NAMESPACE")
	if ns == "" {
		if b, err := os.ReadFile("/var/run/secrets/kubernetes.io/serviceaccount/namespace"); err == nil {
			ns = strings.TrimSpace(string(b))
		}
	}
	if ns == "" {
		ns = "kubeforge"
	}
	return &controller{
		apiBase:   fmt.Sprintf("https://%s", net.JoinHostPort(host, port)),
		namespace: ns,
		lastProbe: make(map[string]time.Time),
		k8sClient: &http.Client{
			Timeout: 10 * time.Second,
			Transport: &http.Transport{
				TLSClientConfig: &tls.Config{RootCAs: pool},
			},
		},
		probeClient: &http.Client{
			Timeout: 5 * time.Second,
			Transport: &http.Transport{
				DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
					host, port, err := net.SplitHostPort(addr)
					if err != nil {
						return nil, err
					}
					host = strings.TrimSuffix(strings.ToLower(host), ".")
					dialer := &net.Dialer{Timeout: 4 * time.Second}
					if ip := parseNonCanonicalIP(host); ip != nil {
						if isBlockedIP(ip) {
							return nil, fmt.Errorf("ssrf blocked IP %s", ip.String())
						}
						return dialer.DialContext(ctx, network, net.JoinHostPort(ip.String(), port))
					}
					ips, err := net.DefaultResolver.LookupIPAddr(ctx, host)
					if err != nil {
						return nil, err
					}
					for _, ipAddr := range ips {
						if isBlockedIP(ipAddr.IP) {
							return nil, fmt.Errorf("ssrf blocked resolved IP %s for %s", ipAddr.IP.String(), host)
						}
					}
					if len(ips) == 0 {
						return nil, fmt.Errorf("no IP resolved for %s", host)
					}
					return dialer.DialContext(ctx, network, net.JoinHostPort(ips[0].IP.String(), port))
				},
			},
			CheckRedirect: func(req *http.Request, via []*http.Request) error {
				if len(via) >= 5 {
					return fmt.Errorf("too many redirects")
				}
				return validateTargetURL(req.URL.String())
			},
		},
	}, nil
}

func (c *controller) listObjects(ctx context.Context) ([]shcObject, error) {
	token, err := c.getToken()
	if err != nil {
		return nil, fmt.Errorf("read projected SA token: %w", err)
	}
	url := fmt.Sprintf("%s/apis/ops.kubeforge.io/v1alpha1/namespaces/%s/servicehealthchecks", c.apiBase, c.namespace)
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("Authorization", "Bearer "+token)
	resp, err := c.k8sClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer func() {
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
		_ = resp.Body.Close()
	}()
	if resp.StatusCode != http.StatusOK {
		b, _ := io.ReadAll(io.LimitReader(resp.Body, 512))
		return nil, fmt.Errorf("list shc HTTP %d: %s", resp.StatusCode, string(b))
	}
	var list shcList
	if err := json.NewDecoder(resp.Body).Decode(&list); err != nil {
		return nil, err
	}
	return list.Items, nil
}

func (c *controller) patchStatus(ctx context.Context, name string, st shcStatus) error {
	token, err := c.getToken()
	if err != nil {
		return fmt.Errorf("read projected SA token: %w", err)
	}
	url := fmt.Sprintf("%s/apis/ops.kubeforge.io/v1alpha1/namespaces/%s/servicehealthchecks/%s/status", c.apiBase, c.namespace, name)
	body, _ := json.Marshal(map[string]any{"status": st})
	req, err := http.NewRequestWithContext(ctx, http.MethodPatch, url, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+token)
	req.Header.Set("Content-Type", "application/merge-patch+json")
	resp, err := c.k8sClient.Do(req)
	if err != nil {
		return err
	}
	defer func() {
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
		_ = resp.Body.Close()
	}()
	if resp.StatusCode >= 300 {
		b, _ := io.ReadAll(io.LimitReader(resp.Body, 512))
		return fmt.Errorf("patch status %s HTTP %d: %s", name, resp.StatusCode, string(b))
	}
	return nil
}

// statusMeaningfullyChanged prevents redundant /status PATCH writes on steady-state polls (T12).
func statusMeaningfullyChanged(prev, next shcStatus) bool {
	return prev.Phase != next.Phase ||
		prev.HTTPStatus != next.HTTPStatus ||
		prev.ConsecutiveFailures != next.ConsecutiveFailures ||
		prev.ConsecutiveSuccess != next.ConsecutiveSuccess ||
		prev.Message != next.Message
}

func applyThresholdTransition(prev, probe shcStatus, spec shcSpec, nowStr string) shcStatus {
	failThr := spec.FailureThreshold
	if failThr <= 0 {
		failThr = 1
	}
	okThr := spec.SuccessThreshold
	if okThr <= 0 {
		okThr = 1
	}
	out := probe
	out.LastChecked = nowStr
	out.LastTransitionTime = prev.LastTransitionTime

	if probe.Phase == "Healthy" {
		out.ConsecutiveFailures = 0
		out.ConsecutiveSuccess = prev.ConsecutiveSuccess + 1
		if prev.Phase != "" && prev.Phase != "Healthy" && out.ConsecutiveSuccess < okThr {
			out.Phase = prev.Phase
			out.Message = fmt.Sprintf("recovering (%d/%d): %s", out.ConsecutiveSuccess, okThr, probe.Message)
		}
	} else {
		out.ConsecutiveSuccess = 0
		out.ConsecutiveFailures = prev.ConsecutiveFailures + 1
		if prev.Phase == "Healthy" && out.ConsecutiveFailures < failThr {
			out.Phase = "Healthy"
			out.Message = fmt.Sprintf("pending degraded (%d/%d): %s", out.ConsecutiveFailures, failThr, probe.Message)
		}
	}
	if out.Phase != prev.Phase || out.LastTransitionTime == "" {
		out.LastTransitionTime = nowStr
	}
	return out
}

func (c *controller) reconcileOnce(ctx context.Context) error {
	items, err := c.listObjects(ctx)
	if err != nil {
		return err
	}
	if c.lastProbe == nil {
		c.lastProbe = make(map[string]time.Time)
	}
	now := c.now()
	nowStr := now.UTC().Format(time.RFC3339)
	seen := make(map[string]struct{}, len(items))
	for _, obj := range items {
		ns := obj.Metadata.Namespace
		if ns == "" {
			ns = c.namespace
		}
		key := ns + "/" + obj.Metadata.Name
		seen[key] = struct{}{}

		interval := effectiveInterval(obj.Spec.IntervalSeconds)
		if last, ok := c.lastProbe[key]; ok && now.Sub(last) < interval {
			continue
		}
		c.lastProbe[key] = now

		rawNext := evaluateProbe(ctx, c.probeClient, obj.Spec, obj.Status.ConsecutiveFailures)
		next := applyThresholdTransition(obj.Status, rawNext, obj.Spec, nowStr)
		if !statusMeaningfullyChanged(obj.Status, next) {
			continue
		}
		if err := c.patchStatus(ctx, obj.Metadata.Name, next); err != nil {
			log.Printf("reconcile error name=%s err=%v", obj.Metadata.Name, err)
			continue
		}
		log.Printf("reconciled shc=%s target=%s interval=%s phase=%s http=%d failures=%d successes=%d",
			key, obj.Spec.TargetURL, interval, next.Phase, next.HTTPStatus, next.ConsecutiveFailures, next.ConsecutiveSuccess)
	}
	for k := range c.lastProbe {
		if _, ok := seen[k]; !ok {
			delete(c.lastProbe, k)
		}
	}
	return nil
}

func main() {
	ctrl, err := newInClusterController()
	if err != nil {
		log.Fatalf("init operator failed: %v", err)
	}
	log.Printf("kubeforge ServiceHealthCheck operator started (namespace=%s)", ctrl.namespace)

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	if err := ctrl.reconcileOnce(ctx); err != nil {
		log.Printf("initial reconcile error: %v", err)
	}
	// Tick every 1s so per-CR spec.intervalSeconds (minimum 5s) is honored accurately.
	ticker := time.NewTicker(1 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			log.Println("operator shutting down cleanly")
			return
		case <-ticker.C:
			if err := ctrl.reconcileOnce(ctx); err != nil {
				log.Printf("reconcile loop error: %v", err)
			}
		}
	}
}
