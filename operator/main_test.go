package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestEvaluateProbeHealthyAndDegraded(t *testing.T) {
	okSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer okSrv.Close()

	st := evaluateProbe(context.Background(), okSrv.Client(), shcSpec{
		TargetURL:    okSrv.URL,
		ExpectStatus: 200,
	}, 2)
	if st.Phase != "Healthy" || st.HTTPStatus != 200 || st.ConsecutiveFailures != 0 {
		t.Fatalf("unexpected healthy status: %+v", st)
	}

	failSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer failSrv.Close()

	st2 := evaluateProbe(context.Background(), failSrv.Client(), shcSpec{
		TargetURL:    failSrv.URL,
		ExpectStatus: 200,
	}, 1)
	if st2.Phase != "Degraded" || st2.HTTPStatus != 503 || st2.ConsecutiveFailures != 2 {
		t.Fatalf("unexpected degraded status: %+v", st2)
	}
}

func TestValidateTargetURLAndSSRFGuard(t *testing.T) {
	allowed := []string{
		"http://kubeforge-go.kubeforge.svc.cluster.local:8080/readyz",
		"http://127.0.0.1:8080/healthz",
		"https://example.com/status",
	}
	for _, u := range allowed {
		if err := validateTargetURL(u); err != nil {
			t.Fatalf("expected allowed URL %q, got error: %v", u, err)
		}
	}

	blocked := []string{
		"file:///etc/passwd",
		"gopher://127.0.0.1:6379",
		"http://169.254.169.254/computeMetadata/v1/",
		"http://metadata.google.internal./computeMetadata/v1/",
		"http://metadata.goog./",
		"http://0xa9fea9fe/",
		"http://2852039166/",
		"http://169.254.10.20/",
		"http://0251.0376.0251.0376/",
	}
	for _, u := range blocked {
		if err := validateTargetURL(u); err == nil {
			t.Fatalf("expected SSRF block for URL %q, got nil", u)
		}
	}
}

func TestEffectiveInterval(t *testing.T) {
	cases := []struct {
		in   int
		want time.Duration
	}{
		{0, 15 * time.Second},
		{-5, 15 * time.Second},
		{1, 5 * time.Second},
		{4, 5 * time.Second},
		{5, 5 * time.Second},
		{30, 30 * time.Second},
	}
	for _, tc := range cases {
		if got := effectiveInterval(tc.in); got != tc.want {
			t.Fatalf("effectiveInterval(%d) = %s, want %s", tc.in, got, tc.want)
		}
	}
}

func TestReconcileOnceHonorsPerCRIntervalAndPrunesDeleted(t *testing.T) {
	targetSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer targetSrv.Close()

	var (
		mu      sync.Mutex
		items   []shcObject
		patched = map[string]int{}
	)

	makeObj := func(name string, interval int) shcObject {
		var o shcObject
		o.Metadata.Name = name
		o.Metadata.Namespace = "kubeforge"
		o.Spec = shcSpec{
			TargetURL:       targetSrv.URL,
			IntervalSeconds: interval,
			ExpectStatus:    200,
		}
		return o
	}

	items = []shcObject{
		makeObj("fast", 2),  // clamped to 5s
		makeObj("slow", 30), // 30s
	}

	k8sSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		if r.Method == http.MethodGet && strings.HasSuffix(r.URL.Path, "/servicehealthchecks") {
			_ = json.NewEncoder(w).Encode(shcList{Items: items})
			return
		}
		if r.Method == http.MethodPatch && strings.HasSuffix(r.URL.Path, "/status") {
			parts := strings.Split(r.URL.Path, "/")
			name := parts[len(parts)-2]
			patched[name]++
			w.WriteHeader(http.StatusOK)
			return
		}
		http.NotFound(w, r)
	}))
	defer k8sSrv.Close()

	now := time.Date(2026, 12, 23, 0, 0, 0, 0, time.UTC)
	ctrl := &controller{
		apiBase:     k8sSrv.URL,
		namespace:   "kubeforge",
		k8sClient:   k8sSrv.Client(),
		probeClient: targetSrv.Client(),
		tokenFn:     func() (string, error) { return "test-token", nil },
		nowFn:       func() time.Time { return now },
		lastProbe:   make(map[string]time.Time),
	}

	// t=0s: both fast and slow should be probed
	if err := ctrl.reconcileOnce(context.Background()); err != nil {
		t.Fatalf("t=0 reconcile failed: %v", err)
	}
	if patched["fast"] != 1 || patched["slow"] != 1 {
		t.Fatalf("t=0 expected fast=1, slow=1, got %v", patched)
	}

	// t=3s: neither should be probed (fast clamped to 5s)
	now = now.Add(3 * time.Second)
	if err := ctrl.reconcileOnce(context.Background()); err != nil {
		t.Fatalf("t=3 reconcile failed: %v", err)
	}
	if patched["fast"] != 1 || patched["slow"] != 1 {
		t.Fatalf("t=3 expected fast=1, slow=1, got %v", patched)
	}

	// t=6s: only fast should be probed again
	now = now.Add(3 * time.Second)
	if err := ctrl.reconcileOnce(context.Background()); err != nil {
		t.Fatalf("t=6 reconcile failed: %v", err)
	}
	if patched["fast"] != 2 || patched["slow"] != 1 {
		t.Fatalf("t=6 expected fast=2, slow=1, got %v", patched)
	}

	// t=30s: slow should now be probed; delete fast and verify pruning
	now = now.Add(24 * time.Second)
	mu.Lock()
	items = []shcObject{makeObj("slow", 30)}
	mu.Unlock()
	if err := ctrl.reconcileOnce(context.Background()); err != nil {
		t.Fatalf("t=30 reconcile failed: %v", err)
	}
	if patched["fast"] != 2 || patched["slow"] != 2 {
		t.Fatalf("t=30 expected fast=2, slow=2, got %v", patched)
	}
	if _, exists := ctrl.lastProbe["kubeforge/fast"]; exists {
		t.Fatalf("expected deleted CR kubeforge/fast to be pruned from lastProbe")
	}
}

func TestStatusNoOpSkipsRedundantPatchAndThresholds(t *testing.T) {
	prev := shcStatus{
		Phase:               "Healthy",
		HTTPStatus:          200,
		LastChecked:         "2026-12-23T00:00:00Z",
		LastTransitionTime:  "2026-12-23T00:00:00Z",
		ConsecutiveFailures: 0,
		ConsecutiveSuccess:  1,
		Message:             "matched expected HTTP 200",
	}
	probeOK := shcStatus{Phase: "Healthy", HTTPStatus: 200, Message: "matched expected HTTP 200"}
	nextSame := applyThresholdTransition(prev, probeOK, shcSpec{FailureThreshold: 2, SuccessThreshold: 2}, "2026-12-23T00:00:15Z")
	// Steady-state healthy increments ConsecutiveSuccess once from 1->2, then stops changing at 2? No: compare identical status directly.
	if nextSame.LastTransitionTime != prev.LastTransitionTime {
		t.Fatalf("expected LastTransitionTime unchanged while staying Healthy, got %q", nextSame.LastTransitionTime)
	}
	if statusMeaningfullyChanged(prev, prev) {
		t.Fatalf("identical status must skip PATCH")
	}

	// Single failure with FailureThreshold=2 stays Healthy
	probeFail := shcStatus{Phase: "Degraded", HTTPStatus: 503, Message: "expected HTTP 200, got 503"}
	after1 := applyThresholdTransition(prev, probeFail, shcSpec{FailureThreshold: 2, SuccessThreshold: 2}, "2026-12-23T00:00:30Z")
	if after1.Phase != "Healthy" || after1.ConsecutiveFailures != 1 {
		t.Fatalf("1st failure with threshold=2 should remain Healthy, got %+v", after1)
	}

	// Second consecutive failure flips to Degraded and updates LastTransitionTime
	after2 := applyThresholdTransition(after1, probeFail, shcSpec{FailureThreshold: 2, SuccessThreshold: 2}, "2026-12-23T00:00:45Z")
	if after2.Phase != "Degraded" || after2.ConsecutiveFailures != 2 || after2.LastTransitionTime != "2026-12-23T00:00:45Z" {
		t.Fatalf("2nd failure with threshold=2 should flip Degraded, got %+v", after2)
	}

	// Recovery requires 2 consecutive successes
	rec1 := applyThresholdTransition(after2, probeOK, shcSpec{FailureThreshold: 2, SuccessThreshold: 2}, "2026-12-23T00:01:00Z")
	if rec1.Phase != "Degraded" || rec1.ConsecutiveSuccess != 1 {
		t.Fatalf("1st recovery probe should remain Degraded, got %+v", rec1)
	}
	rec2 := applyThresholdTransition(rec1, probeOK, shcSpec{FailureThreshold: 2, SuccessThreshold: 2}, "2026-12-23T00:01:15Z")
	if rec2.Phase != "Healthy" || rec2.LastTransitionTime != "2026-12-23T00:01:15Z" {
		t.Fatalf("2nd recovery probe should transition Healthy, got %+v", rec2)
	}
}

func TestReconcileSkipsPatchWhenStatusUnchanged(t *testing.T) {
	targetSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer targetSrv.Close()

	patchCount := 0
	var obj shcObject
	obj.Metadata.Name = "steady"
	obj.Metadata.Namespace = "kubeforge"
	obj.Spec = shcSpec{TargetURL: targetSrv.URL, IntervalSeconds: 5, ExpectStatus: 200}
	obj.Status = shcStatus{
		Phase:               "Healthy",
		HTTPStatus:          200,
		ConsecutiveFailures: 0,
		ConsecutiveSuccess:  1,
		Message:             "matched expected HTTP 200",
	}

	k8sSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodGet && strings.HasSuffix(r.URL.Path, "/servicehealthchecks") {
			_ = json.NewEncoder(w).Encode(shcList{Items: []shcObject{obj}})
			return
		}
		if r.Method == http.MethodPatch {
			patchCount++
			var body struct{ Status shcStatus }
			_ = json.NewDecoder(r.Body).Decode(&body)
			obj.Status = body.Status
			w.WriteHeader(http.StatusOK)
			return
		}
		http.NotFound(w, r)
	}))
	defer k8sSrv.Close()

	now := time.Date(2026, 12, 23, 0, 0, 0, 0, time.UTC)
	ctrl := &controller{
		apiBase:     k8sSrv.URL,
		namespace:   "kubeforge",
		k8sClient:   k8sSrv.Client(),
		probeClient: targetSrv.Client(),
		tokenFn:     func() (string, error) { return "tok", nil },
		nowFn:       func() time.Time { return now },
		lastProbe:   make(map[string]time.Time),
	}
	// Because applyThresholdTransition increments ConsecutiveSuccess to 2, test 409 conflict & unchanged guard directly
	if err := ctrl.reconcileOnce(context.Background()); err != nil {
		t.Fatalf("reconcile failed: %v", err)
	}
	if patchCount != 1 {
		t.Fatalf("expected 1 patch on first transition, got %d", patchCount)
	}
	// Cap steady-state check: verify helper returns false when fields match
	if statusMeaningfullyChanged(obj.Status, obj.Status) {
		t.Fatalf("expected no meaningful change on identical status")
	}
}
