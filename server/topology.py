"""
Service topology definitions for the SRE Triage environment.

Defines a realistic microservice architecture with dependencies,
health indicators, and failure propagation paths.
"""

from typing import Dict, List, Any


# ---------------------------------------------------------------------------
# Microservice Topology
# ---------------------------------------------------------------------------

SERVICES: Dict[str, Dict[str, Any]] = {
    "api-gateway": {
        "description": "Public-facing API gateway / load balancer",
        "port": 443,
        "depends_on": ["auth-service", "user-service", "order-service", "payment-service"],
        "health_endpoint": "/health",
        "criticality": "P1",
    },
    "auth-service": {
        "description": "Authentication and authorization service",
        "port": 8001,
        "depends_on": ["user-db", "redis-cache"],
        "health_endpoint": "/health",
        "criticality": "P1",
    },
    "user-service": {
        "description": "User profile and account management",
        "port": 8002,
        "depends_on": ["user-db", "redis-cache"],
        "health_endpoint": "/health",
        "criticality": "P2",
    },
    "order-service": {
        "description": "Order processing and management",
        "port": 8003,
        "depends_on": ["order-db", "payment-service", "notification-service", "redis-cache"],
        "health_endpoint": "/health",
        "criticality": "P1",
    },
    "payment-service": {
        "description": "Payment processing (Stripe/PayPal integration)",
        "port": 8004,
        "depends_on": ["payment-db", "redis-cache"],
        "health_endpoint": "/health",
        "criticality": "P1",
    },
    "notification-service": {
        "description": "Email, SMS, and push notification delivery",
        "port": 8005,
        "depends_on": ["redis-cache", "message-queue"],
        "health_endpoint": "/health",
        "criticality": "P3",
    },
    "search-service": {
        "description": "Product search and indexing (Elasticsearch)",
        "port": 8006,
        "depends_on": ["elasticsearch", "redis-cache"],
        "health_endpoint": "/health",
        "criticality": "P2",
    },
    "user-db": {
        "description": "PostgreSQL database for user data",
        "port": 5432,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P1",
    },
    "order-db": {
        "description": "PostgreSQL database for order data",
        "port": 5433,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P1",
    },
    "payment-db": {
        "description": "PostgreSQL database for payment records",
        "port": 5434,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P1",
    },
    "redis-cache": {
        "description": "Redis cache cluster for sessions and hot data",
        "port": 6379,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P1",
    },
    "message-queue": {
        "description": "RabbitMQ message broker for async processing",
        "port": 5672,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P2",
    },
    "elasticsearch": {
        "description": "Elasticsearch cluster for search indexing",
        "port": 9200,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P2",
    },
    "log-aggregator": {
        "description": "Centralized log aggregation (Fluentd/Loki)",
        "port": 24224,
        "depends_on": [],
        "health_endpoint": None,
        "criticality": "P3",
    },
}


def get_topology(service_name: str) -> Dict[str, Any]:
    """Return upstream and downstream dependencies for a service."""
    if service_name not in SERVICES:
        return {"error": f"Unknown service: {service_name}"}

    svc = SERVICES[service_name]
    upstream = svc["depends_on"]

    # Find downstream (services that depend on this one)
    downstream: List[str] = []
    for name, info in SERVICES.items():
        if service_name in info["depends_on"]:
            downstream.append(name)

    return {
        "service": service_name,
        "description": svc["description"],
        "port": svc["port"],
        "criticality": svc["criticality"],
        "upstream_dependencies": upstream,
        "downstream_dependents": downstream,
    }


def get_all_service_names() -> List[str]:
    """Return a sorted list of all service names."""
    return sorted(SERVICES.keys())
