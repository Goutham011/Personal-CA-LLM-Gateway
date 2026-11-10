"""Prometheus metrics for LLM Gateway.

Provides metrics collection for:
- Request counts by model/provider/pool/success status
- Latency measurements
- Cost tracking
- Circuit breaker states
- Cache performance
- Routing decisions
"""
from typing import Dict, Optional

# Simple in-memory metrics storage (replaces Prometheus for simplicity)
_metrics: Dict[str, Dict] = {
    "requests_total": {},
    "latency_seconds": {},
    "cost_usd_total": {},
    "circuit_breaker_state": {},
    "cache_hits": {},
    "cache_misses": {},
    "routing_latency_seconds": {},
}


def inc(metric: str, labels: Dict[str, str]):
    """Increment a counter metric."""
    key = "_".join([f"{k}_{v}" for k, v in sorted(labels.items())])
    if metric not in _metrics:
        _metrics[metric] = {}
    _metrics[metric][key] = _metrics[metric].get(key, 0) + 1


def observe(metric: str, value: float, labels: Dict[str, str]):
    """Observe a histogram/summary metric."""
    key = "_".join([f"{k}_{v}" for k, v in sorted(labels.items())])
    if metric not in _metrics:
        _metrics[metric] = {}
    if key not in _metrics[metric]:
        _metrics[metric][key] = []
    _metrics[metric][key].append(value)


def get_metrics() -> Dict:
    """Get all metrics in a format suitable for export."""
    return {
        metric: {
            k: sum(v) if isinstance(v, list) else v
            for k, v in metrics.items()
        }
        for metric, metrics in _metrics.items()
    }


def reset_metrics():
    """Reset all metrics."""
    for metric in _metrics:
        _metrics[metric] = {}


# Backward compatibility wrappers
class Counter:
    def __init__(self, name, doc, labelnames=None):
        self.name = name
    
    def labels(self, **kwargs):
        return self
    
    def inc(self, amount=1):
        inc(self.name, kwargs)


class Histogram:
    def __init__(self, name, doc, buckets=None):
        self.name = name
    
    def labels(self, **kwargs):
        return self
    
    def observe(self, value):
        observe(self.name, value, {})


class Gauge:
    def __init__(self, name, doc):
        self.name = name
    
    def labels(self, **kwargs):
        return self
    
    def set(self, value):
        inc(self.name, {"value": str(value)})


# Exported instances (for backward compatibility)
requests_total = Counter("requests_total", "Total requests", ["model", "provider", "pool", "success"])
latency_seconds = Histogram("latency_seconds", "Request latency", ["model", "pool"])
cost_usd_total = Counter("cost_usd_total", "Total cost in USD", ["pool"])
circuit_breaker_state = Gauge("circuit_breaker_state", "Circuit breaker state")
cache_hits = Counter("cache_hits_total", "Cache hits", ["pool"])
cache_misses = Counter("cache_misses_total", "Cache misses", ["pool"])
routing_latency_seconds = Histogram("routing_latency_seconds", "Routing latency", ["pool"])
