from prometheus_client import Counter, Histogram, Gauge

# Request metrics
requests_total = Counter(
    'ca_gateway_requests_total',
    'Total requests',
    ['model', 'provider', 'pool', 'success']
)

latency_seconds = Histogram(
    'ca_gateway_latency_seconds',
    'Request latency in seconds',
    ['model', 'pool'],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

cost_usd_total = Counter(
    'ca_gateway_cost_usd_total',
    'Total cost in USD',
    ['pool']
)

# Circuit breaker state (0=closed, 1=half-open, 2=open)
circuit_breaker_state = Gauge(
    'ca_gateway_circuit_breaker_state',
    'Circuit breaker state per provider',
    ['provider']
)

# Cache metrics
cache_hits = Counter(
    'ca_gateway_cache_hits_total',
    'Cache hits',
    ['pool']
)
cache_misses = Counter(
    'ca_gateway_cache_misses_total',
    'Cache misses',
    ['pool']
)

# Routing metrics
routing_latency_seconds = Histogram(
    'ca_gateway_routing_latency_seconds',
    'Router decision latency in seconds',
    ['pool'],
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1]
)
