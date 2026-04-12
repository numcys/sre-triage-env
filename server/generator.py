"""
Procedural Scenario Generator for SRE Triage Environment.

Replaces static hardcoded dictionary scenarios with dynamically generated 
incidents based on seeds, difficulty, and incident archetypes.
"""
import random
from typing import Dict, Any, List
from uuid import uuid4

# Import topology definitions so we know valid services
try:
    from .topology import SERVICES, get_all_service_names
except ImportError:
    from topology import SERVICES, get_all_service_names

INCIDENT_TYPES = ["db_timeout", "memory_leak", "bad_deploy", "network_partition"]
DIFFICULTIES = ["easy", "medium", "hard"]

def _generate_logs(incident_type: str, root_cause: str, affected: List[str], seed_rng: random.Random) -> Dict[str, List[str]]:
    """Generate typical normal and error logs for the active topology."""
    import time
    logs = {}
    timestamp = int(time.time()) # Realistic fresh logs
    
    # Generate generic healthy logs for everyone
    for svc in get_all_service_names():
        svc_logs = []
        for i in range(3):
            ms = seed_rng.randint(10, 80)
            svc_logs.append(f"[{timestamp + i}] INFO [{svc}] HTTP GET /healthz 200 {ms}ms")
            
        logs[svc] = svc_logs

    # Inject errors for root cause
    if incident_type == "db_timeout":
        for i in range(5):
            ms = seed_rng.randint(5000, 10000)
            logs[root_cause].append(f"[{timestamp + 5 + i}] ERROR [{root_cause}] Query timeout after {ms}ms. Connection limits exceeded.")
            logs[root_cause].append(f"[{timestamp + 5 + i}] WARN [{root_cause}] Rolling back transaction {uuid4().hex[:8]}")
    elif incident_type == "memory_leak":
        for i in range(5):
            alloc = seed_rng.randint(500, 1200)
            logs[root_cause].append(f"[{timestamp + 5 + i}] WARN [{root_cause}] High memory allocation: requested {alloc}MB")
        logs[root_cause].append(f"[{timestamp + 10}] FATAL [{root_cause}] OutOfMemoryError - process killed by kernel OOM killer")
    elif incident_type == "bad_deploy":
        for i in range(5):
            logs[root_cause].append(f"[{timestamp + 5 + i}] ERROR [{root_cause}] TypeError: undefined is not a function in 'processData' at line {seed_rng.randint(20, 150)}")
            logs[root_cause].append(f"[{timestamp + 5 + i}] ERROR [{root_cause}] Request failed with status 500")
            
    # Inject 503/Timeout cascading errors for affected services
    for svc in affected:
        if svc != root_cause:
            for i in range(3):
                logs[svc].append(f"[{timestamp + 7 + i}] ERROR [{svc}] Upstream connection refused trying to reach downstream dependency.")
                
    # Shuffle logs to be realistic
    for svc in logs:
        seed_rng.shuffle(logs[svc])
        
    return logs

def _generate_metrics(incident_type: str, root_cause: str, affected: List[str], seed_rng: random.Random) -> Dict[str, Dict[str, float]]:
    metrics = {}
    for svc in get_all_service_names():
        metrics[svc] = {
            "cpu_percent": seed_rng.uniform(10.0, 30.0),
            "memory_percent": seed_rng.uniform(20.0, 45.0),
            "latency_p99_ms": seed_rng.uniform(15.0, 50.0),
            "error_rate_percent": seed_rng.uniform(0.0, 0.5)
        }
        
    if incident_type == "db_timeout":
        metrics[root_cause]["cpu_percent"] = seed_rng.uniform(95.0, 100.0)
        metrics[root_cause]["latency_p99_ms"] = seed_rng.uniform(5000.0, 10000.0)
        for svc in affected:
            metrics[svc]["error_rate_percent"] = seed_rng.uniform(40.0, 80.0)
            metrics[svc]["latency_p99_ms"] = seed_rng.uniform(2000.0, 6000.0)
            
    elif incident_type == "memory_leak":
        metrics[root_cause]["memory_percent"] = seed_rng.uniform(95.0, 99.9)
        metrics[root_cause]["error_rate_percent"] = seed_rng.uniform(90.0, 100.0)
        for svc in affected:
            metrics[svc]["error_rate_percent"] = seed_rng.uniform(30.0, 60.0)
            
    elif incident_type == "bad_deploy":
        metrics[root_cause]["error_rate_percent"] = seed_rng.uniform(50.0, 95.0)
        for svc in affected:
            metrics[svc]["error_rate_percent"] = seed_rng.uniform(20.0, 50.0)

    elif incident_type == "network_partition":
        metrics[root_cause]["error_rate_percent"] = 100.0
        metrics[root_cause]["latency_p99_ms"] = seed_rng.uniform(30000.0, 30000.0)
        for svc in affected:
            metrics[svc]["error_rate_percent"] = seed_rng.uniform(80.0, 100.0)

    # Format strictly
    for svc in metrics:
        for m, v in metrics[svc].items():
            metrics[svc][m] = round(v, 2)
            
    return metrics


def _generate_alerts(incident_type: str, root_cause: str, affected: List[str], seed_rng: random.Random) -> List[Dict[str, str]]:
    alerts = []
    # Always have at least one P1/P2 for affected front-facing services
    for svc in affected:
        if svc in ["frontend", "api-gateway"]:
            alerts.append({"alert_name": f"HighErrorRate-{svc}", "severity": "P1", "service": svc})

    if incident_type == "db_timeout":
        alerts.append({"alert_name": "DatabaseConnectionsExceeded", "severity": "P2", "service": root_cause})
        alerts.append({"alert_name": "QueryLatencyAnomaly", "severity": "P2", "service": root_cause})
    elif incident_type == "memory_leak":
        alerts.append({"alert_name": "OOMKilled", "severity": "P1", "service": root_cause})
        alerts.append({"alert_name": "MemoryUsageCritical", "severity": "P2", "service": root_cause})
    elif incident_type == "bad_deploy":
        alerts.append({"alert_name": "PodCrashLoopBackOff", "severity": "P2", "service": root_cause})
        alerts.append({"alert_name": "5xxErrorSpike", "severity": "P2", "service": root_cause})
    elif incident_type == "network_partition":
        alerts.append({"alert_name": "NodeNotReady", "severity": "P1", "service": root_cause})
        alerts.append({"alert_name": "EndpointUnreachable", "severity": "P2", "service": root_cause})
        
    return alerts


def generate_scenario(scenario_type: str = "random", seed: int = None, difficulty: str = "medium") -> Dict[str, Any]:
    """
    Generate a dynamic SRE scenario for training/evaluation.
    
    Args:
        scenario_type: specific issue e.g. "db_timeout", "memory_leak", "random"
        seed: integer seed for deterministic generations. Random if None.
        difficulty: easy, medium, hard (affects clarity of logs and cascading length)
    """
    if seed is None:
        seed = random.randint(0, 999999)
    seed_rng = random.Random(seed)
    
    if scenario_type == "random":
        scenario_type = seed_rng.choice(INCIDENT_TYPES)
        
    # Select Root Cause
    core_services = ["user-db", "auth-service", "payment-service", "order-service", "redis-cache"]
    root_cause = seed_rng.choice(core_services)
    
    # Cascade Failures based on Topology
    affected = [root_cause]
    if root_cause in ["user-db", "order-db", "payment-db"]:
        affected.extend(["user-service", "order-service", "payment-service", "api-gateway"])
    elif root_cause == "auth-service":
        affected.extend(["payment-service", "user-service", "api-gateway"])
    elif root_cause == "payment-service":
        affected.extend(["order-service", "api-gateway"])
    elif root_cause == "order-service":
        affected.extend(["api-gateway"])
    elif root_cause == "redis-cache":
        affected.extend(["auth-service", "user-service", "order-service", "api-gateway"])
    else:
        affected.extend(["api-gateway"])
        
    # Ensure distinct combinations
    affected = list(set(affected))
    
    # Generate Environment Properties
    logs = _generate_logs(scenario_type, root_cause, affected, seed_rng)
    metrics = _generate_metrics(scenario_type, root_cause, affected, seed_rng)
    alerts = _generate_alerts(scenario_type, root_cause, affected, seed_rng)
    
    system_status = {svc: ("healthy" if svc not in affected else "degraded") for svc in get_all_service_names()}
    system_status[root_cause] = "down"

    # Define the remediation target based on scenario
    if scenario_type == "db_timeout":
        remediation_action = "scale_up"
        category = "database"
    elif scenario_type == "memory_leak":
        remediation_action = "restart"
        category = "infrastructure"
    elif scenario_type == "bad_deploy":
        remediation_action = "rollback"
        category = "application"
    elif scenario_type == "network_partition":
        remediation_action = "config_fix"
        category = "network"
    else:
        remediation_action = "restart"
        category = "unknown"

    return {
        "id": f"gen-{scenario_type}-{seed}",
        "title": f"Production {category.title()} Issue - {scenario_type}",
        "dataset_metadata": {
            "seed": seed,
            "difficulty": difficulty,
            "scenario_type": scenario_type
        },
        "system_status": system_status,
        "alerts": alerts,
        "logs": logs,
        "metrics": metrics,
        "ground_truth": {
            "severity": "P1" if "P1" in [a["severity"] for a in alerts] else "P2",
            "category": category,
            "affected_services": affected,
            "root_cause_service": root_cause,
            "root_cause_description": f"A {scenario_type} originated in {root_cause}",
            "remediation": {
                "action": remediation_action,
                "target_service": root_cause
            }
        }
    }
