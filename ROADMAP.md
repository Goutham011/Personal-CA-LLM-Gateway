# Project Roadmap: Production Readiness

## Current Status
**Version:** v0.2.0  
**Health Score:** 78/100 (improved from 62/100 after audit fixes)

### Completed in This Round
| Fix | Priority | Status |
|-----|----------|--------|
| Thread-safe session cache | P0 | Done |
| Async DB logging with fallback | P0 | Done |
| Exponential backoff in fallback | P0 | Done |
| Shared HTTP client pool | P0 | Done |
| Proper error classification | P0 | Done |
| Cache TTL + eviction | P0 | Done |
| Route debug endpoint | P1 | Done |
| Enhanced circuit breaker state | P1 | Done |

---

## Remaining Work for Production

### Phase A: Database Migration (Estimated: 2 days)
- [ ] Install aiosqlite: `pip install aiosqlite`
- [ ] Migrate `app/db.py` to async I/O
- [ ] Add connection pooling configuration
- [ ] Update all call sites in main.py
- [ ] Add migration scripts for schema changes

### Phase B: Redis Integration (Estimated: 1 day)
- [ ] Add optional Redis cache layer
- [ ] Configure via environment variables
- [ ] Implement cache warming strategy
- [ ] Add Redis health checks

### Phase C: Observability Stack (Estimated: 2 days)
- [ ] Integrate Prometheus metrics collector
- [ ] Add request tracing (OpenTelemetry)
- [ ] Create Grafana dashboards
- [ ] Set up alerting rules

### Phase D: Learned Router Training (Estimated: 3 days)
- [ ] Collect real routing decisions + outcomes
- [ ] Build feature extraction pipeline
- [ ] Train logistic regression classifier
- [ ] A/B test against rule-based router
- [ ] Deploy model-serving endpoint

### Phase E: Load Testing (Estimated: 2 days)
- [ ] Setup k6 or Locust load test
- [ ] Test single-worker at 100 req/s
- [ ] Test multi-worker at 500 req/s
- [ ] Measure latency percentiles (p50, p95, p99)
- [ ] Identify bottlenecks

### Phase F: Kubernetes Deployment (Estimated: 3 days)
- [ ] Create K8s manifests (Deploy, Service, HPA)
- [ ] Add liveness/readiness probes
- [ ] Configure horizontal pod autoscaler
- [ ] Set up PersistentVolume for SQLite
- [ ] Document scaling parameters

---

## Risk Matrix

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| SQLite contention under load | High | Medium | Migrate to async + connection pooling |
| In-memory cache memory leak | Medium | Low | TTL eviction implemented, add monitoring |
| Provider API drift | Medium | High | Add response validation layer |
| Single point of failure (no HA) | Low | Critical | Kubernetes deployment with replicas |
| Cost tracking accuracy | Low | Medium | Add unit tests for pricing calculation |

---

## Metrics Targets for Production

| Metric | Target | Current (Mock) |
|--------|--------|----------------|
| p99 Latency | <500ms | ~50ms (mock) |
| Success Rate | >99.5% | 100% (mock) |
| Circuit Breaker Recovery | <60s | 0.1s (configurable) |
| Cache Hit Rate | >40% | N/A |
| Routing Decision Latency | <1ms | <0.1ms |

---

## Next Immediate Actions

1. **Install aiosqlite** when network available:
   ```bash
   pip install aiosqlite
   ```

2. **Run full benchmark**:
   ```bash
   PYTHONPATH=. python evals/benchmark.py
   ```

3. **Add real API keys** to `secrets.yaml` and verify fallback chain.
