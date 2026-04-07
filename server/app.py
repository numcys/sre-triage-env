# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""
FastAPI application for the SRE Incident Triage Environment.

Endpoints:
    - POST /reset: Reset the environment
    - POST /step: Execute an action
    - GET /state: Get current environment state
    - GET /schema: Get action/observation schemas
    - WS /ws: WebSocket endpoint for persistent sessions
"""

import os

try:
    from openenv.core.env_server.http_server import create_app
except Exception as e:
    raise ImportError(
        "openenv is required. Install with: pip install openenv-core[core]"
    ) from e

try:
    from ..models import SreTriageAction, SreTriageObservation
    from .sre_triage_env_environment import SreTriageEnvironment
except (ImportError, SystemError):
    from models import SreTriageAction, SreTriageObservation
    from server.sre_triage_env_environment import SreTriageEnvironment

# Read task from environment variable (allows switching tasks at runtime)
TASK_NAME = os.getenv("SRE_TASK_NAME", "alert_classification")
SCENARIO_ID = os.getenv("SRE_SCENARIO_ID", "")


def _env_factory():
    """Factory function for creating environment instances per session."""
    return SreTriageEnvironment(
        task_name=TASK_NAME,
        scenario_id=SCENARIO_ID if SCENARIO_ID else None,
    )

import tempfile
import re

# Expose README for Gradio web interface (stripped of HF frontmatter)
if "ENV_README_PATH" not in os.environ:
    for path in ["README.md", "../README.md", "/app/README.md"]:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # Strip YAML frontmatter
            content = re.sub(r"^---\n.*?\n---\n", "", content, flags=re.DOTALL)
            
            tmp_path = os.path.join(tempfile.gettempdir(), "README_clean.md")
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(content)
                
            os.environ["ENV_README_PATH"] = tmp_path
            break




app = create_app(
    _env_factory,
    SreTriageAction,
    SreTriageObservation,
    env_name="sre_triage_env",
    max_concurrent_envs=4,
)


def main(host: str = "0.0.0.0", port: int = 8000):
    """Entry point for direct execution."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
