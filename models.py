# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""
Data models for the SRE Incident Triage Environment.

Defines the Action, Observation, and State types for an environment
that simulates production incident triage, diagnosis, and remediation.
"""

from typing import Any, Dict, List, Literal, Optional

from openenv.core.env_server.types import Action, Observation
from pydantic import Field


# ---------------------------------------------------------------------------
# Action
# ---------------------------------------------------------------------------

ActionType = Literal[
    "query_logs",
    "check_metrics",
    "inspect_topology",
    "check_alerts",
    "classify_incident",
    "diagnose",
    "remediate",
    "verify_fix",
]


class SreTriageAction(Action):
    """Action the SRE agent can take during incident triage.

    Depending on ``action_type``, different ``parameters`` keys are expected:

    * **query_logs** – ``target_service`` (str), ``filter`` (optional str)
    * **check_metrics** – ``target_service`` (str), ``metric_name`` (optional str)
    * **inspect_topology** – ``target_service`` (str)
    * **check_alerts** – ``severity_filter`` (optional str, e.g. "P1")
    * **classify_incident** – ``severity`` (str), ``category`` (str),
      ``affected_services`` (list[str])
    * **diagnose** – ``root_cause_service`` (str),
      ``root_cause_description`` (str), ``evidence`` (list[str])
    * **remediate** – ``action`` (str, e.g. "restart", "rollback",
      "scale_up", "config_fix"), ``target_service`` (str),
      ``details`` (optional str)
    * **verify_fix** – (no extra parameters required)
    """

    action_type: ActionType = Field(
        ..., description="Type of action to perform"
    )
    target_service: Optional[str] = Field(
        None, description="Service to target (for query/inspect actions)"
    )
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Action-specific parameters",
    )


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------


class SreTriageObservation(Observation):
    """Observation returned to the agent after each step.

    Fields are populated selectively depending on the action taken.
    """

    # Data returned by investigative actions
    log_entries: List[str] = Field(
        default_factory=list,
        description="Log lines returned by query_logs",
    )
    metrics_snapshot: Dict[str, Any] = Field(
        default_factory=dict,
        description="Metric values returned by check_metrics",
    )
    topology_info: Dict[str, Any] = Field(
        default_factory=dict,
        description="Upstream/downstream services from inspect_topology",
    )
    active_alerts: List[Dict[str, str]] = Field(
        default_factory=list,
        description="Currently firing alerts from check_alerts",
    )

    # Contextual information always present
    system_status: Dict[str, str] = Field(
        default_factory=dict,
        description="Service-name → health status (healthy/degraded/down)",
    )
    dataset_metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Metadata from the generator (e.g. seed, difficulty, incident type)",
    )
    action_result: str = Field(
        default="",
        description="Human-readable result of the last action",
    )
    available_actions: List[str] = Field(
        default_factory=list,
        description="Valid action_type values for the current state",
    )
    task_description: str = Field(
        default="",
        description="Current task objective for the agent",
    )
    task_name: str = Field(
        default="",
        description="Machine name of the current task",
    )
    step_count: int = Field(default=0, description="Current step number")
    max_steps: int = Field(default=10, description="Maximum steps for this task")
