package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
	"github.com/shiranzby/kube-forge-lab/app-go/internal/redisclient"
)

type item struct {
	ID     int    `json:"id"`
	Name   string `json:"name"`
	Status string `json:"status"`
}

type server struct {
	appVersion    string
	gitSHA        string
	debugFault    bool
	redisRequired bool
	redisAddr     string
	redis         *redisclient.Client
	rabbitmqAPI   string
	rabbitmqUser  string
	rabbitmqPass  string
	kafkaAddr     string
	ollamaURL     string
	ollamaModel   string
	httpClient    *http.Client

	readyFlag     atomic.Bool
	injectDelayMs atomic.Int64
	injectErrPct  atomic.Int64
	memMu         sync.Mutex
	memHog        [][]byte
	itemsMu       sync.RWMutex
	items         []item
	localVisits   atomic.Int64
	eventsMu      sync.Mutex
	events        []map[string]any
}

var (
	reqTotal = prometheus.NewCounterVec(
		prometheus.CounterOpts{
			Name: "kubeforge_http_requests_total",
			Help: "Total HTTP requests processed by KubeForge Go service.",
		},
		[]string{"method", "route", "status"},
	)
	reqDuration = prometheus.NewHistogramVec(
		prometheus.HistogramOpts{
			Name:    "kubeforge_http_request_duration_seconds",
			Help:    "HTTP request latency histogram.",
			Buckets: prometheus.DefBuckets,
		},
		[]string{"method", "route"},
	)
	inFlight = prometheus.NewGauge(
		prometheus.GaugeOpts{
			Name: "kubeforge_http_in_flight_requests",
			Help: "Current number of in-flight HTTP requests.",
		},
	)
	depCalls = prometheus.NewCounterVec(
		prometheus.CounterOpts{
			Name: "kubeforge_dependency_calls_total",
			Help: "Dependency call outcomes.",
		},
		[]string{"target", "outcome"},
	)
	llmRequests = prometheus.NewCounterVec(
		prometheus.CounterOpts{
			Name: "kubeforge_llm_requests_total",
			Help: "SRE AI diagnose LLM requests by outcome.",
		},
		[]string{"outcome"},
	)
	appInfo = prometheus.NewGaugeVec(
		prometheus.GaugeOpts{
			Name: "kubeforge_app_info",
			Help: "Build metadata for KubeForge service.",
		},
		[]string{"version", "git_sha"},
	)
)

func init() {
	prometheus.MustRegister(reqTotal, reqDuration, inFlight, depCalls, llmRequests, appInfo)
}

func newServer() *server {
	version := envOr("APP_VERSION", "v2.2.0")
	sha := envOr("GIT_SHA", "dev")
	redisAddr := os.Getenv("REDIS_ADDR")
	redisPass := os.Getenv("REDIS_PASSWORD")
	redisReq := envOr("REDIS_REQUIRED", "false") == "true"

	s := &server{
		appVersion:    version,
		gitSHA:        sha,
		debugFault:    envOr("ENABLE_DEBUG_FAULT", "false") == "true",
		redisRequired: redisReq,
		redisAddr:     redisAddr,
		rabbitmqAPI:   strings.TrimRight(os.Getenv("RABBITMQ_API_URL"), "/"),
		rabbitmqUser:  envOr("RABBITMQ_USER", "guest"),
		rabbitmqPass:  envOr("RABBITMQ_PASS", "guest"),
		kafkaAddr:     os.Getenv("KAFKA_BROKER_ADDR"),
		ollamaURL:     strings.TrimRight(os.Getenv("OLLAMA_URL"), "/"),
		ollamaModel:   envOr("OLLAMA_MODEL", "qwen2.5:0.5b"),
		httpClient:    &http.Client{Timeout: 45 * time.Second},
		items: []item{
			{ID: 1, Name: "gke-cluster", Status: "running"},
			{ID: 2, Name: "argocd-gitops", Status: "synced"},
			{ID: 3, Name: "prometheus-stack", Status: "healthy"},
			{ID: 4, Name: "kubeforge-v3-enterprise", Status: "ready"},
		},
	}
	if redisAddr != "" {
		s.redis = redisclient.New(redisAddr, redisPass, 1500*time.Millisecond)
	}
	s.readyFlag.Store(true)
	appInfo.WithLabelValues(version, sha).Set(1)
	return s
}

func envOr(k, fallback string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return fallback
}

func randomHex(nBytes int) string {
	b := make([]byte, nBytes)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

func newReqID() string {
	return randomHex(8)
}

// extractTraceID supports W3C traceparent (00-<32hex>-<16hex>-<2hex>),
// Apache SkyWalking sw8 (base64 traceId in field 2), and X-Trace-ID.
func extractTraceID(h http.Header) string {
	if tp := strings.TrimSpace(h.Get("traceparent")); tp != "" {
		parts := strings.Split(tp, "-")
		if len(parts) == 4 && len(parts[1]) == 32 {
			return strings.ToLower(parts[1])
		}
	}
	if sw8 := strings.TrimSpace(h.Get("sw8")); sw8 != "" {
		parts := strings.Split(sw8, "-")
		if len(parts) >= 2 {
			if raw, err := base64.StdEncoding.DecodeString(parts[1]); err == nil && len(raw) > 0 {
				return string(raw)
			}
		}
	}
	if x := strings.TrimSpace(h.Get("X-Trace-ID")); x != "" {
		return x
	}
	return randomHex(16)
}

type statusRecorder struct {
	http.ResponseWriter
	status int
}

func (r *statusRecorder) WriteHeader(code int) {
	r.status = code
	r.ResponseWriter.WriteHeader(code)
}

func levelFor(code int) string {
	if code >= 500 {
		return "error"
	}
	if code >= 400 {
		return "warn"
	}
	return "info"
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func (s *server) withObservability(route string, next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		inFlight.Inc()
		defer inFlight.Dec()

		rec := &statusRecorder{ResponseWriter: w, status: http.StatusOK}
		reqID := r.Header.Get("X-Request-ID")
		if reqID == "" {
			reqID = newReqID()
		}
		traceID := extractTraceID(r.Header)
		rec.Header().Set("X-Request-ID", reqID)
		rec.Header().Set("X-Trace-ID", traceID)
		if tp := strings.TrimSpace(r.Header.Get("traceparent")); tp != "" {
			rec.Header().Set("traceparent", tp)
		}

		if d := s.injectDelayMs.Load(); d > 0 && route != "/healthz" && route != "/metrics" {
			time.Sleep(time.Duration(d) * time.Millisecond)
		}

		next(rec, r)

		dur := time.Since(start)
		codeStr := strconv.Itoa(rec.status)
		reqTotal.WithLabelValues(r.Method, route, codeStr).Inc()
		reqDuration.WithLabelValues(r.Method, route).Observe(dur.Seconds())

		entry := map[string]any{
			"timestamp":  time.Now().UTC().Format(time.RFC3339Nano),
			"level":      levelFor(rec.status),
			"request_id": reqID,
			"trace_id":   traceID,
			"method":     r.Method,
			"path":       r.URL.Path,
			"status":     rec.status,
			"latency_ms": dur.Milliseconds(),
			"version":    s.appVersion,
			"git_sha":    s.gitSHA,
		}
		b, _ := json.Marshal(entry)
		log.Println(string(b))
	}
}

func (s *server) checkTCP(addr string) (bool, string) {
	if addr == "" {
		return false, "not_configured"
	}
	conn, err := net.DialTimeout("tcp", addr, 1500*time.Millisecond)
	if err != nil {
		return false, err.Error()
	}
	_ = conn.Close()
	return true, "reachable"
}

func (s *server) checkRabbitMQ() map[string]any {
	if s.rabbitmqAPI == "" {
		return map[string]any{"configured": false, "status": "not_configured"}
	}
	client := &http.Client{Timeout: 2 * time.Second}
	req, err := http.NewRequest(http.MethodGet, s.rabbitmqAPI+"/api/overview", nil)
	if err != nil {
		return map[string]any{"configured": true, "status": "error", "error": err.Error()}
	}
	req.SetBasicAuth(s.rabbitmqUser, s.rabbitmqPass)
	resp, err := client.Do(req)
	if err != nil {
		depCalls.WithLabelValues("rabbitmq", "error").Inc()
		return map[string]any{"configured": true, "status": "unreachable", "error": err.Error()}
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		depCalls.WithLabelValues("rabbitmq", "error").Inc()
		return map[string]any{"configured": true, "status": "http_error", "http_status": resp.StatusCode}
	}
	var ov map[string]any
	_ = json.NewDecoder(resp.Body).Decode(&ov)
	depCalls.WithLabelValues("rabbitmq", "ok").Inc()
	return map[string]any{
		"configured":       true,
		"status":           "healthy",
		"rabbitmq_version": ov["rabbitmq_version"],
		"cluster_name":     ov["cluster_name"],
	}
}

func (s *server) checkArchitecture(traceID string) map[string]any {
	redisInfo := map[string]any{"configured": s.redis != nil, "required": s.redisRequired, "status": "memory_fallback"}
	if s.redis != nil {
		if err := s.redis.Ping(); err != nil {
			redisInfo["status"] = "unreachable"
			redisInfo["error"] = err.Error()
		} else {
			redisInfo["status"] = "healthy"
		}
	}
	kafkaOK, kafkaMsg := s.checkTCP(s.kafkaAddr)
	kafkaInfo := map[string]any{"configured": s.kafkaAddr != "", "reachable": kafkaOK, "status": kafkaMsg}
	ollamaInfo := map[string]any{"configured": s.ollamaURL != "", "model": s.ollamaModel, "endpoint": s.ollamaURL}
	if s.ollamaURL == "" {
		ollamaInfo["mode"] = "offline-rules-fallback"
	} else {
		ollamaInfo["mode"] = "live-llm"
	}

	return map[string]any{
		"service":  "kubeforge-go",
		"version":  s.appVersion,
		"git_sha":  s.gitSHA,
		"trace_id": traceID,
		"ready":    s.readyFlag.Load(),
		"dependencies": map[string]any{
			"redis":    redisInfo,
			"rabbitmq": s.checkRabbitMQ(),
			"kafka":    kafkaInfo,
			"ollama":   ollamaInfo,
		},
	}
}

func offlineDiagnose(pod, reason, events string) string {
	r := strings.ToLower(reason + " " + events)
	switch {
	case strings.Contains(r, "oomkilled") || strings.Contains(r, "137"):
		return fmt.Sprintf("【离线规则诊断】Pod=%s 发生 OOMKilled（Exit Code 137）：容器内存触及 cgroup limits.memory 被内核 OOM Killer 强杀。建议排查：1) 执行 kubectl describe pod %s 与 kubectl logs --previous 确认峰值；2) 检查 Prometheus container_memory_working_set_bytes 趋势；3) 排除内存泄漏后再按 P99×1.3 调高 resources.limits.memory。", pod, pod)
	case strings.Contains(r, "imagepullbackoff") || strings.Contains(r, "errimagepull"):
		return fmt.Sprintf("【离线规则诊断】Pod=%s 拉取镜像失败：请区分 404 NotFound（镜像名/Tag 写错）与 403 Forbidden（GKE 节点 SA 缺少 roles/artifactregistry.reader 或 imagePullSecrets 失效）。", pod)
	case strings.Contains(r, "crashloopbackoff"):
		return fmt.Sprintf("【离线规则诊断】Pod=%s 反复崩溃重启：优先看 kubectl logs %s --previous，常见根因为配置/Secret 缺失、端口冲突、启动命令异常或 livenessProbe 误耦外部依赖。", pod, pod)
	default:
		return fmt.Sprintf("【离线规则诊断】Pod=%s 异常原因=%s：请按 SRE 五步法依次核查 Events、Describe、Logs(--previous)、EndpointSlice 与指标曲线。", pod, reason)
	}
}

func (s *server) callOllama(ctx context.Context, traceparent, pod, reason, events string) (string, error) {
	endpoint := s.ollamaURL + "/v1/chat/completions"
	prompt := fmt.Sprintf("你是一位资深 Kubernetes SRE。请用简洁中文（3条要点以内，不超过180字）诊断以下故障并给出排查命令和修复建议：\nPod: %s\n异常原因: %s\nEvents/Logs: %s", pod, reason, events)
	payload := map[string]any{
		"model": s.ollamaModel,
		"messages": []map[string]string{
			{"role": "system", "content": "你是 Kubernetes SRE 故障诊断助手，只给出准确、可执行的中文排查建议。"},
			{"role": "user", "content": prompt},
		},
		"temperature": 0.2,
		"stream":      false,
	}
	raw, _ := json.Marshal(payload)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, endpoint, bytes.NewReader(raw))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	if traceparent != "" {
		req.Header.Set("traceparent", traceparent)
	}
	resp, err := s.httpClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("ollama returned HTTP %d", resp.StatusCode)
	}
	var out struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
		return "", err
	}
	if len(out.Choices) == 0 || strings.TrimSpace(out.Choices[0].Message.Content) == "" {
		return "", errors.New("empty response from ollama")
	}
	return strings.TrimSpace(out.Choices[0].Message.Content), nil
}

func (s *server) routes() *http.ServeMux {
	mux := http.NewServeMux()

	mux.HandleFunc("/", s.withObservability("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		store := "memory"
		if s.redis != nil {
			store = "redis"
		}
		writeJSON(w, http.StatusOK, map[string]any{
			"service":        "kubeforge-go",
			"version":        s.appVersion,
			"git_sha":        s.gitSHA,
			"store":          store,
			"redis_required": s.redisRequired,
			"ready":          s.readyFlag.Load(),
			"trace_id":       w.Header().Get("X-Trace-ID"),
		})
	}))

	// Liveness ONLY verifies the Go process can handle HTTP requests.
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok\n"))
	})

	// Readiness verifies local flag AND required downstream dependencies (Redis).
	mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
		if !s.readyFlag.Load() {
			http.Error(w, "not ready: manual flag disabled", http.StatusServiceUnavailable)
			return
		}
		if s.redis != nil && s.redisRequired {
			if err := s.redis.Ping(); err != nil {
				depCalls.WithLabelValues("redis", "error").Inc()
				http.Error(w, "not ready: redis unreachable: "+err.Error(), http.StatusServiceUnavailable)
				return
			}
			depCalls.WithLabelValues("redis", "ok").Inc()
		}
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ready\n"))
	})

	mux.Handle("/metrics", promhttp.Handler())

	mux.HandleFunc("/api/architecture", s.withObservability("/api/architecture", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, s.checkArchitecture(w.Header().Get("X-Trace-ID")))
	}))

	mux.HandleFunc("/api/mq/status", s.withObservability("/api/mq/status", func(w http.ResponseWriter, r *http.Request) {
		kafkaOK, kafkaMsg := s.checkTCP(s.kafkaAddr)
		writeJSON(w, http.StatusOK, map[string]any{
			"rabbitmq": s.checkRabbitMQ(),
			"kafka": map[string]any{
				"configured": s.kafkaAddr != "",
				"addr":       s.kafkaAddr,
				"reachable":  kafkaOK,
				"status":     kafkaMsg,
			},
			"trace_id": w.Header().Get("X-Trace-ID"),
		})
	}))

	mux.HandleFunc("/api/events", s.withObservability("/api/events", func(w http.ResponseWriter, r *http.Request) {
		switch r.Method {
		case http.MethodGet:
			s.eventsMu.Lock()
			copied := append([]map[string]any(nil), s.events...)
			s.eventsMu.Unlock()
			writeJSON(w, http.StatusOK, map[string]any{"count": len(copied), "events": copied})
		case http.MethodPost:
			var req struct {
				Source  string `json:"source"`
				Topic   string `json:"topic"`
				Payload string `json:"payload"`
			}
			r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
				writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
				return
			}
			if req.Topic == "" {
				req.Topic = "kubeforge-events"
			}
			ev := map[string]any{
				"id":        newReqID(),
				"source":    req.Source,
				"topic":     req.Topic,
				"payload":   req.Payload,
				"trace_id":  w.Header().Get("X-Trace-ID"),
				"timestamp": time.Now().UTC().Format(time.RFC3339),
			}
			s.eventsMu.Lock()
			s.events = append(s.events, ev)
			if len(s.events) > 50 {
				s.events = s.events[len(s.events)-50:]
			}
			s.eventsMu.Unlock()
			writeJSON(w, http.StatusAccepted, map[string]any{"accepted": true, "event": ev})
		default:
			writeJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "use GET or POST"})
		}
	}))

	mux.HandleFunc("/api/ai/diagnose", s.withObservability("/api/ai/diagnose", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			writeJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "use POST"})
			return
		}
		var req struct {
			Pod    string `json:"pod"`
			Reason string `json:"reason"`
			Events string `json:"events"`
		}
		r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
			return
		}
		if req.Pod == "" {
			req.Pod = "unknown-pod"
		}
		if req.Reason == "" {
			req.Reason = "Unknown"
		}
		if s.ollamaURL == "" {
			llmRequests.WithLabelValues("offline_fallback").Inc()
			writeJSON(w, http.StatusOK, map[string]any{
				"backend":   "offline-rules",
				"model":     "rule-engine",
				"pod":       req.Pod,
				"reason":    req.Reason,
				"diagnosis": offlineDiagnose(req.Pod, req.Reason, req.Events),
				"trace_id":  w.Header().Get("X-Trace-ID"),
			})
			return
		}
		ans, err := s.callOllama(r.Context(), r.Header.Get("traceparent"), req.Pod, req.Reason, req.Events)
		if err != nil {
			llmRequests.WithLabelValues("fallback_error").Inc()
			writeJSON(w, http.StatusOK, map[string]any{
				"backend":        "offline-rules-fallback",
				"ollama_error":   err.Error(),
				"model":          s.ollamaModel,
				"pod":            req.Pod,
				"reason":         req.Reason,
				"diagnosis":      offlineDiagnose(req.Pod, req.Reason, req.Events),
				"trace_id":       w.Header().Get("X-Trace-ID"),
			})
			return
		}
		llmRequests.WithLabelValues("ollama_ok").Inc()
		writeJSON(w, http.StatusOK, map[string]any{
			"backend":   "ollama",
			"model":     s.ollamaModel,
			"pod":       req.Pod,
			"reason":    req.Reason,
			"diagnosis": ans,
			"trace_id":  w.Header().Get("X-Trace-ID"),
		})
	}))

	mux.HandleFunc("/api/items", s.withObservability("/api/items", func(w http.ResponseWriter, r *http.Request) {
		if ep := s.injectErrPct.Load(); ep > 0 && (time.Now().UnixNano()%100) < ep {
			depCalls.WithLabelValues("store", "error").Inc()
			writeJSON(w, http.StatusInternalServerError, map[string]string{"error": "simulated upstream failure"})
			return
		}

		switch r.Method {
		case http.MethodGet:
			visits, backend, err := s.readVisits()
			if err != nil {
				depCalls.WithLabelValues("redis", "error").Inc()
				if s.redisRequired {
					writeJSON(w, http.StatusServiceUnavailable, map[string]string{"error": "redis unavailable: " + err.Error()})
					return
				}
				backend = "memory-fallback"
				visits = s.localVisits.Add(1)
			} else {
				depCalls.WithLabelValues(backend, "ok").Inc()
			}
			items := s.loadItems()
			writeJSON(w, http.StatusOK, map[string]any{
				"version":  s.appVersion,
				"git_sha":  s.gitSHA,
				"backend":  backend,
				"visits":   visits,
				"items":    items,
				"trace_id": w.Header().Get("X-Trace-ID"),
			})
		case http.MethodPost:
			var req struct {
				Name   string `json:"name"`
				Status string `json:"status"`
			}
			r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
				writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
				return
			}
			if req.Name == "" {
				writeJSON(w, http.StatusBadRequest, map[string]string{"error": "name is required"})
				return
			}
			if req.Status == "" {
				req.Status = "active"
			}
			created, backend, err := s.appendItem(req.Name, req.Status)
			if err != nil {
				depCalls.WithLabelValues("redis", "error").Inc()
				writeJSON(w, http.StatusServiceUnavailable, map[string]string{"error": err.Error()})
				return
			}
			depCalls.WithLabelValues(backend, "ok").Inc()
			writeJSON(w, http.StatusCreated, map[string]any{
				"backend": backend,
				"item":    created,
			})
		default:
			writeJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "use GET or POST"})
		}
	}))

	mux.HandleFunc("/debug/fault", s.withObservability("/debug/fault", func(w http.ResponseWriter, r *http.Request) {
		if !s.debugFault {
			writeJSON(w, http.StatusForbidden, map[string]string{"error": "debug fault injection is disabled"})
			return
		}
		if r.Method != http.MethodPost {
			writeJSON(w, http.StatusMethodNotAllowed, map[string]string{"error": "use POST"})
			return
		}
		var req struct {
			Ready      *bool  `json:"ready"`
			DelayMs    *int64 `json:"delay_ms"`
			ErrorPct   *int64 `json:"error_pct"`
			AllocMB    int    `json:"alloc_mb"`
			ResetAlloc bool   `json:"reset_alloc"`
		}
		r.Body = http.MaxBytesReader(w, r.Body, 1<<20)
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
			return
		}
		if req.AllocMB < 0 || req.AllocMB > 256 {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "alloc_mb must be between 0 and 256"})
			return
		}
		if req.Ready != nil {
			s.readyFlag.Store(*req.Ready)
		}
		if req.DelayMs != nil {
			s.injectDelayMs.Store(*req.DelayMs)
		}
		if req.ErrorPct != nil {
			s.injectErrPct.Store(*req.ErrorPct)
		}
		s.memMu.Lock()
		if req.ResetAlloc {
			s.memHog = nil
		}
		if req.AllocMB > 0 {
			buf := make([]byte, req.AllocMB*1024*1024)
			for i := 0; i < len(buf); i += 4096 {
				buf[i] = 1
			}
			s.memHog = append(s.memHog, buf)
		}
		chunks := len(s.memHog)
		s.memMu.Unlock()

		writeJSON(w, http.StatusOK, map[string]any{
			"ready":        s.readyFlag.Load(),
			"delay_ms":     s.injectDelayMs.Load(),
			"error_pct":    s.injectErrPct.Load(),
			"alloc_chunks": chunks,
		})
	}))

	return mux
}

func (s *server) readVisits() (int64, string, error) {
	if s.redis != nil {
		n, err := s.redis.Incr("kubeforge:visits")
		if err != nil {
			return 0, "redis", err
		}
		return n, "redis", nil
	}
	return s.localVisits.Add(1), "memory", nil
}

func (s *server) loadItems() []item {
	if s.redis != nil {
		if raw, err := s.redis.Get("kubeforge:items"); err == nil && raw != "" {
			var parsed []item
			if json.Unmarshal([]byte(raw), &parsed) == nil {
				return parsed
			}
		}
	}
	s.itemsMu.RLock()
	defer s.itemsMu.RUnlock()
	out := make([]item, len(s.items))
	copy(out, s.items)
	return out
}

func (s *server) appendItem(name, status string) (item, string, error) {
	s.itemsMu.Lock()
	cur := s.items
	if s.redis != nil {
		if raw, err := s.redis.Get("kubeforge:items"); err == nil && raw != "" {
			var parsed []item
			if json.Unmarshal([]byte(raw), &parsed) == nil {
				cur = parsed
			}
		}
	}
	created := item{ID: len(cur) + 1, Name: name, Status: status}
	updated := append(append([]item(nil), cur...), created)
	if s.redis != nil {
		b, _ := json.Marshal(updated)
		if err := s.redis.Set("kubeforge:items", string(b)); err != nil {
			s.itemsMu.Unlock()
			return item{}, "redis", err
		}
		s.items = updated
		s.itemsMu.Unlock()
		return created, "redis", nil
	}
	s.items = updated
	s.itemsMu.Unlock()
	return created, "memory", nil
}

func main() {
	log.SetFlags(0)
	s := newServer()

	srv := &http.Server{
		Addr:              ":" + envOr("PORT", "8080"),
		Handler:           s.routes(),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       15 * time.Second,
		WriteTimeout:      60 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	go func() {
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatalf(`{"level":"fatal","error":%q}`, err.Error())
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop

	// Graceful drain: fail readiness immediately so Service/EndpointSlice removes this Pod
	// before closing active HTTP connections.
	s.readyFlag.Store(false)
	log.Println(`{"level":"info","msg":"shutdown signal received, draining connections"}`)
	time.Sleep(5 * time.Second)

	// preStop (5s) + drain sleep (5s) + Shutdown (40s) = 50s < terminationGracePeriodSeconds (60s)
	// leaving a 10s safety buffer before kubelet sends SIGKILL.
	ctx, cancel := context.WithTimeout(context.Background(), 40*time.Second)
	defer cancel()
	if err := srv.Shutdown(ctx); err != nil {
		log.Printf("shutdown error: %v", err)
	}
}
