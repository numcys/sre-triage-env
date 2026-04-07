"""
Incident scenario definitions for the SRE Triage environment.

Each scenario encodes:
- Ground-truth root cause, severity, affected services, and remediation
- Pre-generated log entries, metrics, and alerts that contain diagnostic signals
- Difficulty classification (easy / medium / hard)
"""

from typing import Any, Dict, List
import random
import hashlib


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ts(minute: int) -> str:
    """Return a fake ISO timestamp with the given minute offset."""
    return f"2026-04-07T14:{minute:02d}:00Z"


def _seed_rng(scenario_id: str, salt: str = "") -> random.Random:
    """Deterministic RNG tied to a scenario so outputs are reproducible."""
    h = hashlib.sha256(f"{scenario_id}:{salt}".encode()).hexdigest()
    return random.Random(int(h[:16], 16))


# ---------------------------------------------------------------------------
# Scenario dataclass-like dicts
# ---------------------------------------------------------------------------

SCENARIOS: Dict[str, Dict[str, Any]] = {}


def _register(s: Dict[str, Any]) -> None:
    SCENARIOS[s["id"]] = s


# ── Easy scenarios ────────────────────────────────────────────────────────

_register({
    "id": "db-pool-exhaustion",
    "title": "High API Latency — Database Connection Pool Exhaustion",
    "difficulty": "easy",
    "ground_truth": {
        "severity": "P2",
        "category": "database",
        "root_cause_service": "user-db",
        "root_cause_description": "PostgreSQL connection pool exhausted due to long-running queries from user-service. Max connections (100) reached, new requests queued.",
        "affected_services": ["user-db", "user-service", "api-gateway"],
        "remediation": {
            "action": "restart",
            "target_service": "user-service",
            "details": "Restart user-service to release stale connections, then increase pool_size in config",
        },
    },
    "system_status": {
        "api-gateway": "degraded",
        "auth-service": "healthy",
        "user-service": "degraded",
        "order-service": "healthy",
        "payment-service": "healthy",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "degraded",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "user-db": [
            f"{_ts(0)} [ERROR] user-db: FATAL: remaining connection slots are reserved for superuser connections",
            f"{_ts(1)} [WARN]  user-db: connection pool exhausted, 47 clients waiting",
            f"{_ts(2)} [ERROR] user-db: too many connections for role 'user_svc' (max 100)",
            f"{_ts(3)} [WARN]  user-db: slow query detected: SELECT * FROM users WHERE last_login > '2026-01-01' — 12.4s",
            f"{_ts(4)} [ERROR] user-db: FATAL: remaining connection slots are reserved for superuser connections",
        ],
        "user-service": [
            f"{_ts(0)} [ERROR] user-service: database connection timeout after 30s",
            f"{_ts(1)} [ERROR] user-service: failed to acquire connection from pool — pool exhausted",
            f"{_ts(2)} [WARN]  user-service: request latency p99 = 28.3s (threshold: 2s)",
            f"{_ts(3)} [ERROR] user-service: GET /api/users/profile returned 503 — upstream timeout",
            f"{_ts(4)} [ERROR] user-service: 143 requests queued waiting for DB connection",
        ],
        "api-gateway": [
            f"{_ts(1)} [WARN]  api-gateway: upstream user-service response time > 10s",
            f"{_ts(2)} [ERROR] api-gateway: 502 Bad Gateway for GET /api/users/* — upstream timeout",
            f"{_ts(3)} [WARN]  api-gateway: circuit breaker OPEN for user-service (failure rate 78%)",
        ],
    },
    "metrics": {
        "user-db": {"active_connections": 100, "max_connections": 100, "waiting_clients": 47, "cpu_percent": 82, "query_latency_p99_ms": 12400, "disk_usage_percent": 45},
        "user-service": {"request_latency_p99_ms": 28300, "error_rate_percent": 34, "active_threads": 200, "pool_active": 100, "pool_idle": 0, "cpu_percent": 45, "memory_percent": 62},
        "api-gateway": {"request_latency_p99_ms": 15200, "error_rate_5xx_percent": 22, "requests_per_second": 1200, "cpu_percent": 35},
    },
    "alerts": [
        {"severity": "P2", "service": "user-db", "message": "Connection pool utilization at 100%", "fired_at": _ts(0)},
        {"severity": "P2", "service": "user-service", "message": "Error rate exceeds 30% threshold", "fired_at": _ts(1)},
        {"severity": "P3", "service": "api-gateway", "message": "Circuit breaker opened for user-service", "fired_at": _ts(2)},
    ],
})

_register({
    "id": "upstream-oom",
    "title": "502 Errors on Checkout — Order Service OOM",
    "difficulty": "easy",
    "ground_truth": {
        "severity": "P1",
        "category": "resource-exhaustion",
        "root_cause_service": "order-service",
        "root_cause_description": "Order service running out of memory (OOMKilled) due to a memory leak in the order processing loop. Container killed by Kubernetes.",
        "affected_services": ["order-service", "api-gateway", "payment-service"],
        "remediation": {
            "action": "restart",
            "target_service": "order-service",
            "details": "Restart order-service pods and increase memory limits temporarily",
        },
    },
    "system_status": {
        "api-gateway": "degraded",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "down",
        "payment-service": "degraded",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "order-service": [
            f"{_ts(0)} [WARN]  order-service: memory usage at 89% of limit (3.6GB/4GB)",
            f"{_ts(1)} [WARN]  order-service: GC pause 4.2s — heap nearly full",
            f"{_ts(2)} [ERROR] order-service: OOMKilled — container exceeded memory limit",
            f"{_ts(3)} [INFO]  order-service: pod restarting (CrashLoopBackOff, restart count: 3)",
            f"{_ts(4)} [ERROR] order-service: OOMKilled — container exceeded memory limit",
        ],
        "api-gateway": [
            f"{_ts(2)} [ERROR] api-gateway: 502 Bad Gateway for POST /api/orders — connection refused",
            f"{_ts(3)} [ERROR] api-gateway: 502 Bad Gateway for POST /api/checkout — no healthy upstream",
            f"{_ts(4)} [WARN]  api-gateway: circuit breaker OPEN for order-service",
        ],
        "payment-service": [
            f"{_ts(2)} [WARN]  payment-service: failed to notify order-service of payment confirmation",
            f"{_ts(3)} [ERROR] payment-service: callback to order-service timed out — payment orphaned",
        ],
    },
    "metrics": {
        "order-service": {"memory_percent": 99, "memory_used_mb": 3980, "memory_limit_mb": 4000, "restart_count": 3, "cpu_percent": 95, "request_latency_p99_ms": 0, "error_rate_percent": 100},
        "api-gateway": {"error_rate_5xx_percent": 38, "requests_per_second": 850, "cpu_percent": 40},
        "payment-service": {"callback_failure_rate_percent": 100, "pending_confirmations": 47, "cpu_percent": 25},
    },
    "alerts": [
        {"severity": "P1", "service": "order-service", "message": "Container OOMKilled — CrashLoopBackOff", "fired_at": _ts(2)},
        {"severity": "P1", "service": "api-gateway", "message": "5xx error rate exceeds 35%", "fired_at": _ts(3)},
        {"severity": "P2", "service": "payment-service", "message": "Payment callback failures at 100%", "fired_at": _ts(3)},
    ],
})

_register({
    "id": "dns-resolution-failure",
    "title": "Intermittent Timeouts — DNS Resolution Failures",
    "difficulty": "easy",
    "ground_truth": {
        "severity": "P2",
        "category": "networking",
        "root_cause_service": "auth-service",
        "root_cause_description": "Internal DNS resolver (CoreDNS) intermittently failing to resolve service names. auth-service most affected due to high request volume to user-db.",
        "affected_services": ["auth-service", "api-gateway", "user-service"],
        "remediation": {
            "action": "restart",
            "target_service": "auth-service",
            "details": "Restart CoreDNS pods, then restart affected services to clear stale DNS caches",
        },
    },
    "system_status": {
        "api-gateway": "degraded",
        "auth-service": "degraded",
        "user-service": "degraded",
        "order-service": "healthy",
        "payment-service": "healthy",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "auth-service": [
            f"{_ts(0)} [ERROR] auth-service: DNS lookup failed for user-db.svc.cluster.local — NXDOMAIN",
            f"{_ts(1)} [ERROR] auth-service: failed to connect to user-db — name resolution timeout",
            f"{_ts(2)} [WARN]  auth-service: retrying DNS resolution for user-db (attempt 3/5)",
            f"{_ts(3)} [ERROR] auth-service: DNS lookup failed for redis-cache.svc.cluster.local — SERVFAIL",
            f"{_ts(4)} [ERROR] auth-service: 30% of requests failing due to DNS resolution errors",
        ],
        "user-service": [
            f"{_ts(1)} [WARN]  user-service: intermittent DNS failures for user-db.svc.cluster.local",
            f"{_ts(3)} [ERROR] user-service: DNS resolution timeout — falling back to cached IP",
        ],
        "api-gateway": [
            f"{_ts(2)} [WARN]  api-gateway: increased latency on /api/auth/* endpoints",
            f"{_ts(4)} [ERROR] api-gateway: 504 Gateway Timeout for POST /api/auth/login",
        ],
    },
    "metrics": {
        "auth-service": {"dns_failure_rate_percent": 30, "request_latency_p99_ms": 8500, "error_rate_percent": 28, "cpu_percent": 30, "memory_percent": 45},
        "user-service": {"dns_failure_rate_percent": 12, "request_latency_p99_ms": 4200, "error_rate_percent": 10},
        "api-gateway": {"error_rate_5xx_percent": 15, "request_latency_p99_ms": 9200},
    },
    "alerts": [
        {"severity": "P2", "service": "auth-service", "message": "DNS resolution failure rate > 25%", "fired_at": _ts(0)},
        {"severity": "P3", "service": "api-gateway", "message": "Latency p99 > 5s on auth endpoints", "fired_at": _ts(2)},
    ],
})

# ── Medium scenarios ──────────────────────────────────────────────────────

_register({
    "id": "cert-expiry",
    "title": "SSL Handshake Failures — Certificate Expiry",
    "difficulty": "medium",
    "ground_truth": {
        "severity": "P1",
        "category": "security",
        "root_cause_service": "api-gateway",
        "root_cause_description": "TLS certificate for api-gateway expired 2 hours ago. All HTTPS traffic failing SSL handshake. Certificate auto-renewal (cert-manager) failed due to DNS challenge misconfiguration.",
        "affected_services": ["api-gateway", "auth-service", "user-service", "order-service", "payment-service"],
        "remediation": {
            "action": "config_fix",
            "target_service": "api-gateway",
            "details": "Re-issue TLS certificate manually using cert-manager, fix DNS challenge config, and restart api-gateway to load new cert",
        },
    },
    "system_status": {
        "api-gateway": "down",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "healthy",
        "payment-service": "healthy",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "api-gateway": [
            f"{_ts(0)} [ERROR] api-gateway: TLS handshake error — certificate has expired (notAfter: 2026-04-07T12:00:00Z)",
            f"{_ts(1)} [ERROR] api-gateway: SSL_ERROR_EXPIRED_CERT_ALERT from client 10.0.1.42",
            f"{_ts(2)} [WARN]  api-gateway: cert-manager renewal failed — ACME DNS challenge timeout",
            f"{_ts(3)} [ERROR] api-gateway: 0 successful TLS handshakes in last 5 minutes",
            f"{_ts(4)} [WARN]  api-gateway: cert-manager log: DNS TXT record not propagated for _acme-challenge.example.com",
        ],
        "auth-service": [
            f"{_ts(1)} [INFO]  auth-service: internal health checks passing (HTTP, not HTTPS)",
        ],
    },
    "metrics": {
        "api-gateway": {"tls_handshake_success_rate": 0.0, "tls_handshake_failures_per_sec": 450, "requests_per_second": 0, "cert_days_remaining": -0.08, "cpu_percent": 15},
        "auth-service": {"request_latency_p99_ms": 120, "error_rate_percent": 0, "cpu_percent": 10},
    },
    "alerts": [
        {"severity": "P1", "service": "api-gateway", "message": "TLS certificate expired — all HTTPS traffic failing", "fired_at": _ts(0)},
        {"severity": "P1", "service": "api-gateway", "message": "Zero successful requests in 5 minutes", "fired_at": _ts(3)},
    ],
})

_register({
    "id": "disk-space-exhaustion",
    "title": "Disk Space Alerts — Log Rotation Misconfigured",
    "difficulty": "medium",
    "ground_truth": {
        "severity": "P2",
        "category": "resource-exhaustion",
        "root_cause_service": "log-aggregator",
        "root_cause_description": "Log rotation disabled after maintenance window. /var/log partition at 97% on log-aggregator nodes. Elasticsearch ingestion failing, causing backpressure on all services writing logs.",
        "affected_services": ["log-aggregator", "elasticsearch", "search-service"],
        "remediation": {
            "action": "config_fix",
            "target_service": "log-aggregator",
            "details": "Re-enable logrotate, clean up old log files, increase disk allocation for log partition",
        },
    },
    "system_status": {
        "api-gateway": "healthy",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "healthy",
        "payment-service": "healthy",
        "notification-service": "healthy",
        "search-service": "degraded",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "degraded",
        "log-aggregator": "degraded",
    },
    "logs": {
        "log-aggregator": [
            f"{_ts(0)} [WARN]  log-aggregator: disk usage at 92% on /var/log",
            f"{_ts(1)} [WARN]  log-aggregator: disk usage at 95% on /var/log",
            f"{_ts(2)} [ERROR] log-aggregator: disk usage at 97% — write failures beginning",
            f"{_ts(3)} [ERROR] log-aggregator: failed to write to /var/log/fluentd/buffer — No space left on device",
            f"{_ts(4)} [WARN]  log-aggregator: logrotate not executing — /etc/logrotate.d/fluentd missing",
        ],
        "elasticsearch": [
            f"{_ts(2)} [WARN]  elasticsearch: disk watermark [flood_stage] exceeded on node es-data-01",
            f"{_ts(3)} [ERROR] elasticsearch: index [logs-2026.04.07] set to read-only — disk full",
        ],
        "search-service": [
            f"{_ts(3)} [WARN]  search-service: elasticsearch indexing latency > 10s",
            f"{_ts(4)} [ERROR] search-service: search results stale — index refresh failing",
        ],
    },
    "metrics": {
        "log-aggregator": {"disk_usage_percent": 97, "disk_available_gb": 1.2, "disk_total_gb": 40, "log_write_errors_per_min": 230, "cpu_percent": 30},
        "elasticsearch": {"disk_usage_percent": 94, "index_write_errors_per_min": 180, "search_latency_p99_ms": 850, "cluster_status": "yellow"},
        "search-service": {"search_latency_p99_ms": 12000, "stale_results_percent": 40},
    },
    "alerts": [
        {"severity": "P2", "service": "log-aggregator", "message": "Disk usage > 95% on /var/log", "fired_at": _ts(1)},
        {"severity": "P2", "service": "elasticsearch", "message": "Flood stage disk watermark exceeded", "fired_at": _ts(2)},
        {"severity": "P3", "service": "search-service", "message": "Search latency > 10s", "fired_at": _ts(3)},
    ],
})

_register({
    "id": "rate-limiter-misconfig",
    "title": "Cascading 503s — Rate Limiter Misconfigured After Deploy",
    "difficulty": "medium",
    "ground_truth": {
        "severity": "P1",
        "category": "configuration",
        "root_cause_service": "api-gateway",
        "root_cause_description": "Recent deployment pushed rate limiter config with threshold set to 10 req/s instead of 10000 req/s (missing 3 zeros). All legitimate traffic being rate-limited.",
        "affected_services": ["api-gateway", "auth-service", "order-service", "user-service"],
        "remediation": {
            "action": "rollback",
            "target_service": "api-gateway",
            "details": "Rollback api-gateway to previous deployment (v2.14.3 → v2.14.2) to restore correct rate limit config",
        },
    },
    "system_status": {
        "api-gateway": "degraded",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "healthy",
        "payment-service": "healthy",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "api-gateway": [
            f"{_ts(0)} [INFO]  api-gateway: deployment v2.14.3 rolled out successfully",
            f"{_ts(1)} [WARN]  api-gateway: rate limit exceeded for client 10.0.1.0/24 — 503 returned",
            f"{_ts(1)} [WARN]  api-gateway: rate limit config: max_requests_per_second=10",
            f"{_ts(2)} [ERROR] api-gateway: 503 Service Unavailable — rate limit (1847 requests rejected in last minute)",
            f"{_ts(3)} [WARN]  api-gateway: 95% of incoming requests being rate-limited",
            f"{_ts(4)} [INFO]  api-gateway: previous config (v2.14.2): max_requests_per_second=10000",
        ],
        "auth-service": [
            f"{_ts(2)} [INFO]  auth-service: received only 3 requests in last minute (expected ~500)",
        ],
        "order-service": [
            f"{_ts(2)} [INFO]  order-service: traffic dropped to near zero",
        ],
    },
    "metrics": {
        "api-gateway": {"requests_per_second": 1200, "rate_limited_percent": 95, "error_rate_5xx_percent": 92, "config_version": "v2.14.3", "rate_limit_threshold": 10, "cpu_percent": 60},
        "auth-service": {"requests_per_second": 3, "error_rate_percent": 0},
        "order-service": {"requests_per_second": 1, "error_rate_percent": 0},
    },
    "alerts": [
        {"severity": "P1", "service": "api-gateway", "message": "503 error rate > 90%", "fired_at": _ts(2)},
        {"severity": "P2", "service": "api-gateway", "message": "Rate limiting rejecting > 90% of traffic", "fired_at": _ts(2)},
    ],
})

# ── Hard scenarios ────────────────────────────────────────────────────────

_register({
    "id": "database-deadlock",
    "title": "Payment Failures — Database Deadlock Under High Concurrency",
    "difficulty": "hard",
    "ground_truth": {
        "severity": "P1",
        "category": "database",
        "root_cause_service": "payment-db",
        "root_cause_description": "Concurrent payment transactions creating circular lock dependencies in payment-db. Deadlock detection killing victim transactions, but not resolving the underlying lock ordering issue introduced in recent payment-service v3.2.0 migration.",
        "affected_services": ["payment-db", "payment-service", "order-service", "api-gateway"],
        "remediation": {
            "action": "rollback",
            "target_service": "payment-service",
            "details": "Rollback payment-service to v3.1.9 (pre-migration), then fix lock ordering in payment transaction code before re-deploying",
        },
    },
    "system_status": {
        "api-gateway": "degraded",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "degraded",
        "payment-service": "degraded",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "degraded",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "payment-db": [
            f"{_ts(0)} [ERROR] payment-db: deadlock detected — Process 5432 waits for ShareLock on transaction 98234; Process 5433 waits for ShareLock on transaction 98235",
            f"{_ts(1)} [ERROR] payment-db: deadlock detected — aborting transaction 98237 (victim)",
            f"{_ts(2)} [WARN]  payment-db: lock_wait_timeout exceeded for 23 transactions",
            f"{_ts(3)} [ERROR] payment-db: deadlock rate: 47/min (normal: < 1/min)",
            f"{_ts(4)} [WARN]  payment-db: active locks: 234 (normal: ~20), lock queue depth: 89",
        ],
        "payment-service": [
            f"{_ts(0)} [INFO]  payment-service: version v3.2.0 deployed 45 minutes ago",
            f"{_ts(1)} [ERROR] payment-service: transaction failed — deadlock detected, retrying (attempt 1/3)",
            f"{_ts(2)} [ERROR] payment-service: payment processing timeout for order #78234",
            f"{_ts(3)} [ERROR] payment-service: 34% of payment attempts failing with deadlock errors",
            f"{_ts(4)} [WARN]  payment-service: retry storms detected — exponential backoff not sufficient",
        ],
        "order-service": [
            f"{_ts(2)} [ERROR] order-service: payment confirmation timeout for order #78234",
            f"{_ts(3)} [WARN]  order-service: 28 orders stuck in 'payment_pending' state",
        ],
        "api-gateway": [
            f"{_ts(3)} [WARN]  api-gateway: increased latency on POST /api/checkout",
            f"{_ts(4)} [ERROR] api-gateway: 500 Internal Server Error rate at 25%",
        ],
    },
    "metrics": {
        "payment-db": {"deadlocks_per_minute": 47, "active_locks": 234, "lock_queue_depth": 89, "lock_wait_timeout_count": 23, "cpu_percent": 78, "active_connections": 65},
        "payment-service": {"payment_failure_rate_percent": 34, "retry_rate_per_min": 210, "request_latency_p99_ms": 18000, "version": "v3.2.0", "cpu_percent": 60},
        "order-service": {"orders_in_pending_state": 28, "checkout_failure_rate_percent": 30},
        "api-gateway": {"error_rate_5xx_percent": 25, "request_latency_p99_ms": 12000},
    },
    "alerts": [
        {"severity": "P1", "service": "payment-db", "message": "Deadlock rate 47x above normal", "fired_at": _ts(1)},
        {"severity": "P1", "service": "payment-service", "message": "Payment failure rate > 30%", "fired_at": _ts(3)},
        {"severity": "P2", "service": "order-service", "message": "28 orders stuck in pending state", "fired_at": _ts(3)},
    ],
})

_register({
    "id": "cache-stampede",
    "title": "Cache Stampede — Redis Restart Thundering Herd",
    "difficulty": "hard",
    "ground_truth": {
        "severity": "P1",
        "category": "caching",
        "root_cause_service": "redis-cache",
        "root_cause_description": "Redis cache restarted for maintenance. All cached data lost simultaneously, causing a thundering herd — every service simultaneously hitting backends to rebuild cache. Backends overwhelmed by 50x normal load.",
        "affected_services": ["redis-cache", "auth-service", "user-service", "order-service", "payment-service", "api-gateway"],
        "remediation": {
            "action": "scale_up",
            "target_service": "user-service",
            "details": "Scale up backend services temporarily, implement cache warming script, enable circuit breakers to shed excess load during cache rebuild",
        },
    },
    "system_status": {
        "api-gateway": "degraded",
        "auth-service": "degraded",
        "user-service": "degraded",
        "order-service": "degraded",
        "payment-service": "degraded",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "degraded",
        "order-db": "degraded",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "redis-cache": [
            f"{_ts(0)} [INFO]  redis-cache: server restarted after scheduled maintenance",
            f"{_ts(0)} [INFO]  redis-cache: RDB file not found — starting with empty dataset",
            f"{_ts(1)} [WARN]  redis-cache: connection surge — 2400 new connections in 10s",
            f"{_ts(2)} [INFO]  redis-cache: memory usage growing rapidly — 0MB → 1.2GB in 30s",
        ],
        "auth-service": [
            f"{_ts(1)} [WARN]  auth-service: cache miss rate 100% — all requests hitting user-db",
            f"{_ts(2)} [ERROR] auth-service: user-db connection pool exhausted — cache miss storm",
            f"{_ts(3)} [ERROR] auth-service: request latency p99 > 15s — backend overloaded",
        ],
        "user-service": [
            f"{_ts(1)} [WARN]  user-service: cache miss rate 100% — thundering herd on user-db",
            f"{_ts(2)} [ERROR] user-service: user-db responding with connection refused",
            f"{_ts(3)} [WARN]  user-service: implementing request coalescing for duplicate queries",
        ],
        "user-db": [
            f"{_ts(1)} [ERROR] user-db: connection limit reached — 500 active connections (max 500)",
            f"{_ts(2)} [WARN]  user-db: query throughput 50x normal — 12000 queries/sec",
            f"{_ts(3)} [ERROR] user-db: CPU at 98% — query queue growing",
        ],
        "order-service": [
            f"{_ts(2)} [ERROR] order-service: failed to fetch cached order data — rebuilding from DB",
            f"{_ts(3)} [WARN]  order-service: order-db query latency > 8s due to load",
        ],
        "api-gateway": [
            f"{_ts(2)} [ERROR] api-gateway: multiple upstream services degraded simultaneously",
            f"{_ts(3)} [WARN]  api-gateway: error rate across all endpoints at 45%",
        ],
    },
    "metrics": {
        "redis-cache": {"connected_clients": 2400, "cache_hit_rate": 0.02, "used_memory_mb": 1200, "commands_per_sec": 45000, "uptime_seconds": 120},
        "auth-service": {"cache_miss_rate": 1.0, "request_latency_p99_ms": 15000, "error_rate_percent": 40, "db_queries_per_sec": 3000},
        "user-service": {"cache_miss_rate": 1.0, "request_latency_p99_ms": 12000, "error_rate_percent": 35},
        "user-db": {"active_connections": 500, "max_connections": 500, "queries_per_sec": 12000, "cpu_percent": 98},
        "order-db": {"query_latency_p99_ms": 8200, "active_connections": 180},
        "api-gateway": {"error_rate_5xx_percent": 45, "request_latency_p99_ms": 18000},
    },
    "alerts": [
        {"severity": "P1", "service": "redis-cache", "message": "Cache hit rate dropped to 2% — cold cache after restart", "fired_at": _ts(1)},
        {"severity": "P1", "service": "user-db", "message": "Connection limit reached (500/500)", "fired_at": _ts(1)},
        {"severity": "P1", "service": "api-gateway", "message": "System-wide error rate > 40%", "fired_at": _ts(3)},
        {"severity": "P2", "service": "auth-service", "message": "Cache miss storm — all requests hitting DB", "fired_at": _ts(1)},
    ],
})

_register({
    "id": "async-race-condition",
    "title": "Data Inconsistency — Race Condition in Event Processing",
    "difficulty": "hard",
    "ground_truth": {
        "severity": "P2",
        "category": "application-logic",
        "root_cause_service": "order-service",
        "root_cause_description": "Race condition in async event processing pipeline. When multiple events for the same order arrive simultaneously, order-service processes them out of order, causing data inconsistencies (order marked as 'shipped' before 'paid').",
        "affected_services": ["order-service", "notification-service", "message-queue"],
        "remediation": {
            "action": "config_fix",
            "target_service": "order-service",
            "details": "Enable message deduplication and ordered processing on message-queue consumer, add idempotency keys to event handlers",
        },
    },
    "system_status": {
        "api-gateway": "healthy",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "degraded",
        "payment-service": "healthy",
        "notification-service": "degraded",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "order-service": [
            f"{_ts(0)} [WARN]  order-service: event processed out of order — 'shipped' received before 'payment_confirmed' for order #45123",
            f"{_ts(1)} [ERROR] order-service: state transition invalid: pending → shipped (expected: pending → paid → shipped)",
            f"{_ts(2)} [WARN]  order-service: duplicate event detected — 'payment_confirmed' for order #45123 processed twice",
            f"{_ts(3)} [ERROR] order-service: data inconsistency — 17 orders in invalid state",
            f"{_ts(4)} [WARN]  order-service: async consumer lag growing — 450 messages behind",
        ],
        "message-queue": [
            f"{_ts(1)} [INFO]  message-queue: consumer group 'order-events' has 8 active consumers",
            f"{_ts(2)} [WARN]  message-queue: partition rebalance triggered — message ordering not guaranteed during rebalance",
            f"{_ts(3)} [INFO]  message-queue: messages published: 1200/min, consumed: 1180/min",
        ],
        "notification-service": [
            f"{_ts(2)} [ERROR] notification-service: sent 'order shipped' email before 'payment confirmed' email for order #45123",
            f"{_ts(3)} [WARN]  notification-service: 12 customers received incorrect order status notifications",
        ],
    },
    "metrics": {
        "order-service": {"invalid_state_transitions": 17, "event_processing_lag": 450, "duplicate_events_detected": 8, "consumer_count": 8, "events_per_minute": 1200, "cpu_percent": 55},
        "message-queue": {"consumer_lag": 450, "messages_published_per_min": 1200, "messages_consumed_per_min": 1180, "partition_count": 12},
        "notification-service": {"incorrect_notifications_sent": 12, "notification_queue_depth": 34},
    },
    "alerts": [
        {"severity": "P2", "service": "order-service", "message": "17 orders in invalid state — data inconsistency", "fired_at": _ts(3)},
        {"severity": "P3", "service": "notification-service", "message": "Incorrect status notifications sent to customers", "fired_at": _ts(3)},
    ],
})

_register({
    "id": "bad-config-deploy",
    "title": "Full Outage After Deploy — Bad Config Push via CI/CD",
    "difficulty": "hard",
    "ground_truth": {
        "severity": "P1",
        "category": "deployment",
        "root_cause_service": "api-gateway",
        "root_cause_description": "CI/CD pipeline pushed invalid nginx config to api-gateway (missing upstream block). Config validation was skipped because the 'validate' stage in CI was set to 'allow_failure: true'. All traffic returning 502.",
        "affected_services": ["api-gateway", "auth-service", "user-service", "order-service", "payment-service", "search-service"],
        "remediation": {
            "action": "rollback",
            "target_service": "api-gateway",
            "details": "Rollback api-gateway deployment to previous version (v2.14.2), fix CI/CD pipeline to enforce config validation, then redeploy",
        },
    },
    "system_status": {
        "api-gateway": "down",
        "auth-service": "healthy",
        "user-service": "healthy",
        "order-service": "healthy",
        "payment-service": "healthy",
        "notification-service": "healthy",
        "search-service": "healthy",
        "user-db": "healthy",
        "order-db": "healthy",
        "payment-db": "healthy",
        "redis-cache": "healthy",
        "message-queue": "healthy",
        "elasticsearch": "healthy",
        "log-aggregator": "healthy",
    },
    "logs": {
        "api-gateway": [
            f"{_ts(0)} [INFO]  api-gateway: deployment v2.15.0 initiated via CI/CD pipeline",
            f"{_ts(0)} [WARN]  api-gateway: CI stage 'config-validate' failed but marked allow_failure:true — continuing",
            f"{_ts(1)} [ERROR] api-gateway: nginx: [emerg] 'upstream' directive has no servers in /etc/nginx/conf.d/default.conf:42",
            f"{_ts(1)} [ERROR] api-gateway: nginx failed to reload — config test failed",
            f"{_ts(2)} [ERROR] api-gateway: all requests returning 502 Bad Gateway",
            f"{_ts(3)} [INFO]  api-gateway: last successful deployment: v2.14.2 (3 hours ago)",
            f"{_ts(4)} [ERROR] api-gateway: 0 successful requests in last 5 minutes",
        ],
        "auth-service": [
            f"{_ts(2)} [INFO]  auth-service: no incoming requests (api-gateway appears down)",
        ],
    },
    "metrics": {
        "api-gateway": {"requests_per_second": 0, "error_rate_5xx_percent": 100, "config_valid": False, "deployment_version": "v2.15.0", "last_successful_version": "v2.14.2", "cpu_percent": 5},
        "auth-service": {"requests_per_second": 0, "cpu_percent": 5},
        "user-service": {"requests_per_second": 0, "cpu_percent": 5},
    },
    "alerts": [
        {"severity": "P1", "service": "api-gateway", "message": "Complete outage — 100% error rate after deployment", "fired_at": _ts(1)},
        {"severity": "P1", "service": "api-gateway", "message": "Config validation failed — nginx reload error", "fired_at": _ts(1)},
    ],
})


# ---------------------------------------------------------------------------
# Task → scenario mapping
# ---------------------------------------------------------------------------

TASK_SCENARIOS = {
    "alert_classification": [
        "db-pool-exhaustion", "upstream-oom", "dns-resolution-failure",
    ],
    "root_cause_analysis": [
        "cert-expiry", "disk-space-exhaustion", "rate-limiter-misconfig",
    ],
    "full_incident_response": [
        "database-deadlock", "cache-stampede", "async-race-condition", "bad-config-deploy",
    ],
}


def get_scenario(scenario_id: str) -> Dict[str, Any]:
    """Return a scenario by ID, or raise KeyError."""
    return SCENARIOS[scenario_id]


def get_scenarios_for_task(task_name: str) -> list:
    """Return the list of scenario IDs available for a task."""
    return TASK_SCENARIOS.get(task_name, [])
