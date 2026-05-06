package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestHealthAndReady(t *testing.T) {
	s := newServer()
	mux := s.routes()

	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/healthz", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("/healthz expected 200, got %d", rec.Code)
	}

	rec2 := httptest.NewRecorder()
	mux.ServeHTTP(rec2, httptest.NewRequest(http.MethodGet, "/readyz", nil))
	if rec2.Code != http.StatusOK {
		t.Fatalf("/readyz expected 200, got %d", rec2.Code)
	}

	s.readyFlag.Store(false)
	rec3 := httptest.NewRecorder()
	mux.ServeHTTP(rec3, httptest.NewRequest(http.MethodGet, "/readyz", nil))
	if rec3.Code != http.StatusServiceUnavailable {
		t.Fatalf("/readyz when disabled expected 503, got %d", rec3.Code)
	}
}

func TestItemsMemoryFallbackAndPost(t *testing.T) {
	s := newServer()
	mux := s.routes()

	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/items", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("GET /api/items expected 200, got %d", rec.Code)
	}
	var payload map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &payload); err != nil {
		t.Fatalf("invalid json: %v", err)
	}
	if payload["backend"] != "memory" {
		t.Fatalf("expected memory backend, got %v", payload["backend"])
	}

	body := bytes.NewBufferString(`{"name":"redis-cache","status":"healthy"}`)
	req := httptest.NewRequest(http.MethodPost, "/api/items", body)
	req.Header.Set("Content-Type", "application/json")
	rec2 := httptest.NewRecorder()
	mux.ServeHTTP(rec2, req)
	if rec2.Code != http.StatusCreated {
		t.Fatalf("POST /api/items expected 201, got %d body=%s", rec2.Code, rec2.Body.String())
	}
}

func TestDebugFaultDisabledByDefault(t *testing.T) {
	s := newServer()
	s.debugFault = false
	mux := s.routes()

	req := httptest.NewRequest(http.MethodPost, "/debug/fault", bytes.NewBufferString(`{"error_pct":100}`))
	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, req)
	if rec.Code != http.StatusForbidden {
		t.Fatalf("expected 403 when debugFault disabled, got %d", rec.Code)
	}
}

func TestReadyzFailsWhenRequiredRedisUnreachable(t *testing.T) {
	t.Setenv("REDIS_ADDR", "127.0.0.1:1")
	t.Setenv("REDIS_REQUIRED", "true")
	s := newServer()
	mux := s.routes()

	liveness := httptest.NewRecorder()
	mux.ServeHTTP(liveness, httptest.NewRequest(http.MethodGet, "/healthz", nil))
	if liveness.Code != http.StatusOK {
		t.Fatalf("/healthz must stay 200 during Redis outage, got %d", liveness.Code)
	}

	readiness := httptest.NewRecorder()
	mux.ServeHTTP(readiness, httptest.NewRequest(http.MethodGet, "/readyz", nil))
	if readiness.Code != http.StatusServiceUnavailable {
		t.Fatalf("/readyz must return 503 during Redis outage, got %d", readiness.Code)
	}
}

func TestTraceparentPropagation(t *testing.T) {
	s := newServer()
	mux := s.routes()

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	req.Header.Set("traceparent", "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01")
	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}
	got := rec.Header().Get("X-Trace-ID")
	if got != "4bf92f3577b34da6a3ce929d0e0e4736" {
		t.Fatalf("expected trace_id from traceparent, got %q", got)
	}
}

func TestAIDiagnoseOfflineAndMockOllama(t *testing.T) {
	// 1. Offline rules fallback when OLLAMA_URL is unset
	t.Setenv("OLLAMA_URL", "")
	s := newServer()
	mux := s.routes()

	req := httptest.NewRequest(http.MethodPost, "/api/ai/diagnose", bytes.NewBufferString(`{"pod":"fault-oom","reason":"OOMKilled","events":"Exit Code 137"}`))
	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}
	var out map[string]any
	_ = json.Unmarshal(rec.Body.Bytes(), &out)
	if out["backend"] != "offline-rules" {
		t.Fatalf("expected offline-rules backend, got %v", out["backend"])
	}
	if !strings.Contains(out["diagnosis"].(string), "OOMKilled") {
		t.Fatalf("expected diagnosis to mention OOMKilled, got %v", out["diagnosis"])
	}

	// 2. Mock Ollama OpenAI-compatible endpoint
	mockOllama := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v1/chat/completions" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"1. 执行 kubectl describe pod 检查 OOMKilled 2. 调高 limits.memory"}}]}`))
	}))
	defer mockOllama.Close()

	t.Setenv("OLLAMA_URL", mockOllama.URL)
	s2 := newServer()
	mux2 := s2.routes()
	req2 := httptest.NewRequest(http.MethodPost, "/api/ai/diagnose", bytes.NewBufferString(`{"pod":"kubeforge-go-1","reason":"OOMKilled","events":"137"}`))
	rec2 := httptest.NewRecorder()
	mux2.ServeHTTP(rec2, req2)
	var out2 map[string]any
	_ = json.Unmarshal(rec2.Body.Bytes(), &out2)
	if out2["backend"] != "ollama" {
		t.Fatalf("expected ollama backend, got %v", out2)
	}
}

func TestArchitectureAndEventsEndpoints(t *testing.T) {
	s := newServer()
	mux := s.routes()

	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/architecture", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("/api/architecture expected 200, got %d", rec.Code)
	}

	evReq := httptest.NewRequest(http.MethodPost, "/api/events", bytes.NewBufferString(`{"source":"unit-test","topic":"kubeforge-events","payload":"hello"}`))
	evRec := httptest.NewRecorder()
	mux.ServeHTTP(evRec, evReq)
	if evRec.Code != http.StatusAccepted {
		t.Fatalf("POST /api/events expected 202, got %d", evRec.Code)
	}
}
