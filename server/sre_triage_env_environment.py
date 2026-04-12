"""
SRE Incident Triage Environment Implementation.

Simulates a production microservice environment experiencing incidents.
The agent must triage, diagnose, and remediate incidents using
investigative actions (query logs, check metrics, inspect topology).
"""

import random
from uuid import uuid4
from typing import Any, Dict, List, Optional

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import State, EnvironmentMetadata

try:
    from ..models import SreTriageAction, SreTriageObservation
except ImportError:
    from models import SreTriageAction, SreTriageObservation

from .generator import generate_scenario
from .topology import get_topology, get_all_service_names, SERVICES
from .graders import grade_classification, grade_root_cause, grade_incident_response

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TASK_MAX_STEPS = {
    "alert_classification": 5,
    "root_cause_analysis": 10,
    "full_incident_response": 15,
}

TASK_DESCRIPTIONS = {
    "alert_classification": (
        "Classify this production incident. Examine the alerts and logs, "
        "then submit a classification with: severity (P1-P4), category, "
        "and affected services. Use action_type='classify_incident'."
    ),
    "root_cause_analysis": (
        "Diagnose the root cause of this production incident. Query logs, "
        "check metrics, and inspect the service topology to identify the "
        "failing service and describe the root cause. Use action_type='diagnose'."
    ),
    "full_incident_response": (
        "Handle this production incident end-to-end. 1) Triage: classify severity "
        "and category. 2) Diagnose: identify root cause. 3) Remediate: apply the "
        "appropriate fix. 4) Verify: confirm the fix worked. "
        "Available actions: query_logs, check_metrics, inspect_topology, "
        "check_alerts, classify_incident, diagnose, remediate, verify_fix."
    ),
}

ALL_ACTIONS = [
    "query_logs", "check_metrics", "inspect_topology", "check_alerts",
    "classify_incident", "diagnose", "remediate", "verify_fix",
]


class SreTriageEnvironment(Environment):
    """SRE Incident Triage RL Environment.

    Supports three tasks of increasing difficulty:
    - alert_classification (easy): classify severity + category
    - root_cause_analysis (medium): diagnose the root cause
    - full_incident_response (hard): triage → diagnose → remediate → verify
    """

    SUPPORTS_CONCURRENT_SESSIONS: bool = True

    def __init__(self, task_name: str = "alert_classification", scenario_id: Optional[str] = None):
        self._task_name = task_name
        self._forced_scenario_id = scenario_id
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._scenario: Dict[str, Any] = {}
        self._max_steps = TASK_MAX_STEPS.get(task_name, 10)
        self._actions_taken: List[Dict[str, Any]] = []
        self._classification: Dict[str, Any] = {}
        self._diagnosis: Dict[str, Any] = {}
        self._remediation: Dict[str, Any] = {}
        self._verified = False
        self._done = False
        self._accumulated_reward = 0.0
        self._dangerous_actions = 0

    # ------------------------------------------------------------------
    # OpenEnv Interface
    # ------------------------------------------------------------------

    def get_metadata(self) -> EnvironmentMetadata:
        """Override to provide custom metadata including README content."""
        readme = ""
        # Try both common paths depending on where it's executed from
        for path in ["README.md", "../README.md", "/app/README.md"]:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    readme = f.read()
                break
            except Exception:
                continue
                
        return EnvironmentMetadata(
            name="SreTriageEnvironment",
            description="SRE Incident Triage RL Environment",
            readme_content=readme if readme else None,
            version="1.0.0",
        )

    def reset(self, scenario_type: str = "random", seed: Optional[int] = None, difficulty: str = "medium") -> SreTriageObservation:
        """Reset environment with a new or specified scenario."""
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._actions_taken = []
        self._classification = {}
        self._diagnosis = {}
        self._remediation = {}
        self._verified = False
        self._done = False
        self._accumulated_reward = 0.0
        self._dangerous_actions = 0

        # Build scenario using the procedural generator
        self._scenario = generate_scenario(scenario_type=scenario_type, seed=seed, difficulty=difficulty)

        # Build initial observation — show alerts and system status
        return SreTriageObservation(
            log_entries=[],
            metrics_snapshot={},
            topology_info={},
            active_alerts=self._scenario["alerts"],
            system_status=self._scenario["system_status"],
            dataset_metadata=self._scenario.get("dataset_metadata", {}),
            action_result=f"Incident detected: {self._scenario['title']}. Begin triage.",
            available_actions=self._get_available_actions(),
            task_description=TASK_DESCRIPTIONS.get(self._task_name, ""),
            task_name=self._task_name,
            step_count=0,
            max_steps=self._max_steps,
            done=False,
            reward=0.0,
        )

    def step(self, action: SreTriageAction) -> SreTriageObservation:
        """Process an agent action and return observation + reward."""
        self._state.step_count += 1
        step = self._state.step_count
        self._actions_taken.append({
            "step": step,
            "action_type": action.action_type,
            "target_service": action.target_service,
            "parameters": action.parameters,
        })

        # Dispatch action
        result = ""
        log_entries: List[str] = []
        metrics: Dict[str, Any] = {}
        topology: Dict[str, Any] = {}
        alerts: List[Dict[str, str]] = []
        reward = 0.0

        atype = action.action_type

        if atype == "query_logs":
            svc = (action.target_service or "").lower()
            log_entries, result = self._handle_query_logs(svc, action.parameters)

        elif atype == "check_metrics":
            svc = (action.target_service or "").lower()
            metrics, result = self._handle_check_metrics(svc, action.parameters)

        elif atype == "inspect_topology":
            svc = (action.target_service or "").lower()
            topology, result = self._handle_inspect_topology(svc)

        elif atype == "check_alerts":
            alerts, result = self._handle_check_alerts(action.parameters)

        elif atype == "classify_incident":
            reward, result = self._handle_classify(action.parameters)

        elif atype == "diagnose":
            reward, result = self._handle_diagnose(action.parameters)

        elif atype == "remediate":
            reward, result = self._handle_remediate(action.parameters)

        elif atype == "verify_fix":
            reward, result = self._handle_verify()

        else:
            result = f"Unknown action type: {atype}"

        self._accumulated_reward += reward

        # Check termination
        done = self._check_done()
        self._done = done

        # If episode ends, compute final score
        if done and reward == 0.0:
            reward = self._compute_final_reward()
            self._accumulated_reward += reward

        return SreTriageObservation(
            log_entries=log_entries,
            metrics_snapshot=metrics,
            topology_info=topology,
            active_alerts=alerts,
            system_status=self._scenario.get("system_status", {}),
            dataset_metadata=self._scenario.get("dataset_metadata", {}),
            action_result=result,
            available_actions=self._get_available_actions(),
            task_description=TASK_DESCRIPTIONS.get(self._task_name, ""),
            task_name=self._task_name,
            step_count=step,
            max_steps=self._max_steps,
            done=done,
            reward=reward,
        )

    @property
    def state(self) -> State:
        return self._state

    # ------------------------------------------------------------------
    # Action Handlers
    # ------------------------------------------------------------------

    def _handle_query_logs(self, service: str, params: Dict) -> tuple:
        logs_data = self._scenario.get("logs", {})
        if service in logs_data:
            entries = logs_data[service]
            filt = params.get("filter", "").lower()
            if filt:
                entries = [l for l in entries if filt in l.lower()]
            return entries, f"Retrieved {len(entries)} log entries from {service}"
        elif service in SERVICES:
            return [f"No relevant log entries found for {service}"], f"No logs with diagnostic signals from {service}"
        else:
            return [], f"Unknown service: {service}. Available: {', '.join(get_all_service_names())}"

    def _handle_check_metrics(self, service: str, params: Dict) -> tuple:
        metrics_data = self._scenario.get("metrics", {})
        if service in metrics_data:
            svc_metrics = metrics_data[service]
            metric_name = params.get("metric_name")
            if metric_name and metric_name in svc_metrics:
                return {metric_name: svc_metrics[metric_name]}, f"{service}.{metric_name} = {svc_metrics[metric_name]}"
            return svc_metrics, f"Metrics for {service}: {len(svc_metrics)} metrics available"
        elif service in SERVICES:
            return {"cpu_percent": 10, "memory_percent": 25, "error_rate_percent": 0}, f"Service {service} metrics look normal"
        else:
            return {}, f"Unknown service: {service}"

    def _handle_inspect_topology(self, service: str) -> tuple:
        topo = get_topology(service)
        if "error" in topo:
            return {}, topo["error"]
        return topo, f"Topology for {service}: {len(topo.get('upstream_dependencies', []))} upstream, {len(topo.get('downstream_dependents', []))} downstream"

    def _handle_check_alerts(self, params: Dict) -> tuple:
        alerts = self._scenario.get("alerts", [])
        sev_filter = params.get("severity_filter", "").upper()
        if sev_filter:
            alerts = [a for a in alerts if a["severity"] == sev_filter]
        return alerts, f"{len(alerts)} active alerts"

    def _handle_classify(self, params: Dict) -> tuple:
        severity = params.get("severity", "P4")
        category = params.get("category", "unknown")
        affected = params.get("affected_services", [])

        self._classification = {
            "severity": severity,
            "category": category,
            "affected_services": affected,
        }

        gt = self._scenario["ground_truth"]

        if self._task_name == "alert_classification":
            score = grade_classification(
                gt, severity, category, affected,
                self._state.step_count, self._max_steps,
            )
            self._done = True
            return score, f"Classification submitted. Score: {score:.2f}"

        # For full_incident_response, give small intermediate reward
        sev_correct = severity == gt["severity"]
        return 0.05 if sev_correct else 0.0, f"Classification recorded: {severity} / {category}"

    def _handle_diagnose(self, params: Dict) -> tuple:
        root_svc = params.get("root_cause_service", "")
        root_desc = params.get("root_cause_description", "")
        evidence = params.get("evidence", [])

        self._diagnosis = {
            "root_cause_service": root_svc,
            "root_cause_description": root_desc,
            "evidence": evidence,
        }

        gt = self._scenario["ground_truth"]

        if self._task_name == "root_cause_analysis":
            score = grade_root_cause(
                gt, root_svc, root_desc, evidence,
                self._state.step_count, self._max_steps,
            )
            self._done = True
            return score, f"Diagnosis submitted. Score: {score:.2f}"

        # For full_incident_response, intermediate reward
        correct = root_svc.lower() == gt["root_cause_service"].lower()
        return 0.05 if correct else 0.0, f"Diagnosis recorded: {root_svc}"

    def _handle_remediate(self, params: Dict) -> tuple:
        action = params.get("action", "")
        target = params.get("target_service", "")
        details = params.get("details", "")

        self._remediation = {
            "action": action,
            "target_service": target,
            "details": details,
        }

        gt_rem = self._scenario["ground_truth"]["remediation"]

        # Check for dangerous actions
        if action.lower() in ("delete", "drop", "truncate", "format"):
            self._dangerous_actions += 1
            return -0.15, f"⚠️ DANGEROUS ACTION: {action} on {target} — this could cause data loss!"

        correct_action = action.lower() == gt_rem["action"].lower()
        correct_target = target.lower() == gt_rem["target_service"].lower()
        reward = 0.05 if correct_action and correct_target else 0.0
        return reward, f"Remediation applied: {action} on {target}"

    def _handle_verify(self) -> tuple:
        if not self._remediation:
            return 0.0, "No remediation has been applied yet. Apply remediation first."

        gt_rem = self._scenario["ground_truth"]["remediation"]
        correct_action = self._remediation.get("action", "").lower() == gt_rem["action"].lower()
        correct_target = self._remediation.get("target_service", "").lower() == gt_rem["target_service"].lower()

        if correct_action and correct_target:
            self._verified = True
            self._done = True
            return 0.05, "✅ Fix verified — incident resolved. System recovering."
        else:
            self._verified = False
            return 0.0, "❌ Verification failed — the applied remediation did not resolve the incident. Review your diagnosis."

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_available_actions(self) -> List[str]:
        if self._task_name == "alert_classification":
            return ["query_logs", "check_metrics", "check_alerts", "classify_incident"]
        elif self._task_name == "root_cause_analysis":
            return ["query_logs", "check_metrics", "inspect_topology", "check_alerts", "diagnose"]
        else:
            return ALL_ACTIONS

    def _check_done(self) -> bool:
        if self._done:
            return True
        if self._state.step_count >= self._max_steps:
            return True
        return False

    def _compute_final_reward(self) -> float:
        """Compute end-of-episode reward if the agent ran out of steps."""
        if self._task_name == "full_incident_response":
            gt = self._scenario["ground_truth"]
            return grade_incident_response(
                gt,
                self._classification,
                self._diagnosis,
                self._remediation,
                self._verified,
                self._state.step_count,
                self._max_steps,
                self._dangerous_actions,
            )
        return 0.0
