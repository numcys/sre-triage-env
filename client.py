# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""SRE Incident Triage Environment Client."""

from typing import Dict

from openenv.core import EnvClient
from openenv.core.client_types import StepResult
from openenv.core.env_server.types import State

from .models import SreTriageAction, SreTriageObservation


class SreTriageEnv(
    EnvClient[SreTriageAction, SreTriageObservation, State]
):
    """Client for the SRE Incident Triage Environment.

    Example:
        >>> async with SreTriageEnv(base_url="http://localhost:8000") as client:
        ...     result = await client.reset()
        ...     print(result.observation.action_result)
        ...
        ...     action = SreTriageAction(
        ...         action_type="check_alerts",
        ...         parameters={}
        ...     )
        ...     result = await client.step(action)
        ...     print(result.observation.active_alerts)
    """

    def _step_payload(self, action: SreTriageAction) -> Dict:
        """Convert SreTriageAction to JSON payload."""
        payload = {
            "action_type": action.action_type,
            "parameters": action.parameters,
        }
        if action.target_service:
            payload["target_service"] = action.target_service
        return payload

    def _parse_result(self, payload: Dict) -> StepResult[SreTriageObservation]:
        """Parse server response into StepResult."""
        obs_data = payload.get("observation", payload)

        observation = SreTriageObservation(
            log_entries=obs_data.get("log_entries", []),
            metrics_snapshot=obs_data.get("metrics_snapshot", {}),
            topology_info=obs_data.get("topology_info", {}),
            active_alerts=obs_data.get("active_alerts", []),
            system_status=obs_data.get("system_status", {}),
            dataset_metadata=obs_data.get("dataset_metadata", {}),
            action_result=obs_data.get("action_result", ""),
            available_actions=obs_data.get("available_actions", []),
            task_description=obs_data.get("task_description", ""),
            task_name=obs_data.get("task_name", ""),
            step_count=obs_data.get("step_count", 0),
            max_steps=obs_data.get("max_steps", 10),
            done=payload.get("done", obs_data.get("done", False)),
            reward=payload.get("reward", obs_data.get("reward")),
        )

        return StepResult(
            observation=observation,
            reward=payload.get("reward", obs_data.get("reward")),
            done=payload.get("done", obs_data.get("done", False)),
        )

    def _parse_state(self, payload: Dict) -> State:
        """Parse server response into State."""
        return State(
            episode_id=payload.get("episode_id"),
            step_count=payload.get("step_count", 0),
        )
