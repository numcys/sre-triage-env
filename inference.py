"""
Inference Script for SRE Incident Triage Environment
=====================================================
MANDATORY HACKATHON SUBMISSION SCRIPT

Uses the OpenAI client via HuggingFace Router to interact with the
SRE Triage environment. Runs all three tasks sequentially.

STDOUT FORMAT:
    [START] task=<task_name> env=sre_triage_env model=<model_name>
    [STEP]  step=<n> action=<action_str> reward=<0.00> done=<true|false> error=<msg|null>
    [END]   success=<true|false> steps=<n> score=<score> rewards=<r1,r2,...>
"""

import asyncio
import json
import os
import textwrap
from typing import Any, Dict, List, Optional

from openai import OpenAI

from sre_triage_env import SreTriageAction, SreTriageEnv

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")
HF_TOKEN = os.getenv("HF_TOKEN")

# Optional - if you use from_docker_image():
LOCAL_IMAGE_NAME = os.getenv("LOCAL_IMAGE_NAME", "sre-triage-env:latest")

BENCHMARK = "sre_triage_env"

TASKS = [
    {"name": "alert_classification", "max_steps": 5, "env_var": "SRE_TASK_NAME"},
    {"name": "root_cause_analysis", "max_steps": 10, "env_var": "SRE_TASK_NAME"},
    {"name": "full_incident_response", "max_steps": 15, "env_var": "SRE_TASK_NAME"},
]

TEMPERATURE = 0.3
MAX_TOKENS = 500

# ---------------------------------------------------------------------------
# System Prompts
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = textwrap.dedent("""
You are an expert SRE (Site Reliability Engineer) agent responsible for
triaging, diagnosing, and remediating production incidents.

You are interacting with a simulated production environment. Each turn, you
must decide what action to take based on the observations you receive.

AVAILABLE ACTIONS (respond with VALID JSON only):
{
    "action_type": "<one of the available actions>",
    "target_service": "<service name or null>",
    "parameters": { <action-specific parameters> }
}

ACTION TYPES AND THEIR PARAMETERS:
- query_logs: target_service required, optional "filter" in parameters
- check_metrics: target_service required, optional "metric_name" in parameters
- inspect_topology: target_service required
- check_alerts: optional "severity_filter" in parameters (e.g., "P1")
- classify_incident: parameters must include "severity" (P1-P4), "category", "affected_services" (list)
- diagnose: parameters must include "root_cause_service", "root_cause_description", "evidence" (list)
- remediate: parameters must include "action" (restart/rollback/scale_up/config_fix), "target_service", "details"
- verify_fix: no parameters needed

STRATEGY:
1. First check alerts and system status to understand the scope
2. Query logs from degraded/down services for error patterns
3. Check metrics for anomalies (CPU, memory, latency, error rates)
4. Inspect topology to understand failure propagation
5. Submit your classification/diagnosis/remediation based on evidence

Respond with ONLY a JSON object. No explanation, no markdown, just JSON.
""").strip()


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def log_start(task: str, env: str, model: str) -> None:
    print(f"[START] task={task} env={env} model={model}", flush=True)


def log_step(step: int, action: str, reward: float, done: bool, error: Optional[str]) -> None:
    error_val = error if error else "null"
    done_val = str(done).lower()
    # Truncate action for readability
    action_short = action[:200] if len(action) > 200 else action
    print(
        f"[STEP] step={step} action={action_short} reward={reward:.2f} done={done_val} error={error_val}",
        flush=True,
    )


def log_end(success: bool, steps: int, score: float, rewards: List[float]) -> None:
    rewards_str = ",".join(f"{r:.2f}" for r in rewards)
    print(
        f"[END] success={str(success).lower()} steps={steps} score={score:.2f} rewards={rewards_str}",
        flush=True,
    )


# ---------------------------------------------------------------------------
# LLM Interaction
# ---------------------------------------------------------------------------

def build_user_prompt(
    step: int,
    task_name: str,
    task_description: str,
    system_status: Dict[str, str],
    active_alerts: list,
    last_result: str,
    available_actions: List[str],
    history: List[str],
) -> str:
    """Build user prompt with current state context."""
    # Show degraded/down services prominently
    degraded = {s: st for s, st in system_status.items() if st != "healthy"}

    history_block = "\n".join(history[-5:]) if history else "None"

    return textwrap.dedent(f"""
CURRENT TASK: {task_name}
TASK OBJECTIVE: {task_description}
STEP: {step}

SYSTEM STATUS (degraded/down services):
{json.dumps(degraded, indent=2) if degraded else "All services healthy"}

ACTIVE ALERTS: {json.dumps(active_alerts, indent=2) if active_alerts else "None"}

LAST ACTION RESULT: {last_result}

AVAILABLE ACTIONS: {', '.join(available_actions)}

RECENT HISTORY:
{history_block}

Respond with a JSON action object. Choose your action wisely.
    """).strip()


def parse_llm_response(response_text: str) -> Dict[str, Any]:
    """Parse LLM response into an action dict."""
    text = response_text.strip()

    # Try to extract JSON from markdown code blocks
    if "```" in text:
        for block in text.split("```"):
            block = block.strip()
            if block.startswith("json"):
                block = block[4:].strip()
            try:
                return json.loads(block)
            except (json.JSONDecodeError, ValueError):
                continue

    # Try direct JSON parse
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass

    # Fallback: try to find JSON-like structure
    import re
    match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except (json.JSONDecodeError, ValueError):
            pass

    # Ultimate fallback
    return {"action_type": "check_alerts", "parameters": {}}


def get_model_action(
    client: OpenAI,
    step: int,
    task_name: str,
    task_description: str,
    system_status: Dict,
    active_alerts: list,
    last_result: str,
    available_actions: List[str],
    history: List[str],
) -> Dict[str, Any]:
    """Get an action from the LLM."""
    user_prompt = build_user_prompt(
        step, task_name, task_description, system_status,
        active_alerts, last_result, available_actions, history,
    )
    try:
        completion = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            stream=False,
        )
        text = (completion.choices[0].message.content or "").strip()
        return parse_llm_response(text)
    except Exception as exc:
        print(f"[DEBUG] Model request failed: {exc}", flush=True)
        return {"action_type": "check_alerts", "parameters": {}}


async def connect_env(task_name: str) -> SreTriageEnv:
    """Connect to the environment, trying multiple strategies.

    Order of preference:
    1. If any known base URL env var is set, connect directly (validator scenario)
    2. Try from_docker_image() (local dev scenario)
    3. Try localhost on common ports (fallback)
    """
    import httpx

    # Strategy 1: Check all plausible env var names the validator might set
    url_env_vars = [
        "ENV_BASE_URL",
        "OPENENV_BASE_URL",
        "BASE_URL",
        "SERVER_URL",
        "CONTAINER_URL",
        "ENV_URL",
    ]
    for var_name in url_env_vars:
        base_url = os.getenv(var_name)
        if base_url:
            print(f"[DEBUG] Connecting via {var_name}={base_url}", flush=True)
            env = SreTriageEnv(base_url=base_url)
            await env.connect()
            return env

    # Strategy 2: Try starting a Docker container
    try:
        print(f"[DEBUG] Trying from_docker_image({LOCAL_IMAGE_NAME})", flush=True)
        env = await SreTriageEnv.from_docker_image(
            LOCAL_IMAGE_NAME,
            env_vars={"SRE_TASK_NAME": task_name},
        )
        return env
    except Exception as docker_err:
        print(f"[DEBUG] from_docker_image failed: {docker_err}", flush=True)

    # Strategy 3: Probe localhost on common ports
    candidate_ports = [8000, 8080, 80, 7860, 3000]
    for port in candidate_ports:
        probe_url = f"http://localhost:{port}"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{probe_url}/health")
                if resp.status_code == 200:
                    print(f"[DEBUG] Found server on {probe_url}", flush=True)
                    env = SreTriageEnv(base_url=probe_url)
                    await env.connect()
                    return env
        except Exception:
            continue

    # Last resort: just try localhost:8000 and let it fail into the caller's except
    fallback_url = "http://localhost:8000"
    print(f"[DEBUG] Last resort fallback to {fallback_url}", flush=True)
    env = SreTriageEnv(base_url=fallback_url)
    await env.connect()
    return env


async def run_task(client_llm: OpenAI, task_config: Dict) -> float:
    """Run a single task and return the final score."""
    task_name = task_config["name"]
    max_steps = task_config["max_steps"]

    history: List[str] = []
    rewards: List[float] = []
    steps_taken = 0
    score = 0.0
    success = False
    env = None

    log_start(task=task_name, env=BENCHMARK, model=MODEL_NAME)

    try:
        # Pass task env var to the Docker container
        os.environ["SRE_TASK_NAME"] = task_name

        env = await connect_env(task_name)

        result = await env.reset()
        obs = result.observation
        last_result = obs.action_result
        system_status = obs.system_status
        active_alerts = obs.active_alerts
        available_actions = obs.available_actions
        task_description = obs.task_description

        for step in range(1, max_steps + 1):
            if result.done:
                break

            # Get action from LLM
            action_dict = get_model_action(
                client_llm, step, task_name, task_description,
                system_status, active_alerts, last_result,
                available_actions, history,
            )

            # Build action object
            action = SreTriageAction(
                action_type=action_dict.get("action_type", "check_alerts"),
                target_service=action_dict.get("target_service"),
                parameters=action_dict.get("parameters", {}),
            )

            # Step environment
            result = await env.step(action)
            obs = result.observation

            reward = result.reward or 0.0
            done = result.done
            error = None

            rewards.append(reward)
            steps_taken = step
            last_result = obs.action_result
            system_status = obs.system_status
            active_alerts = obs.active_alerts if obs.active_alerts else active_alerts
            available_actions = obs.available_actions

            action_str = f"{action.action_type}({action.target_service or ''})"
            log_step(step=step, action=action_str, reward=reward, done=done, error=error)

            history.append(f"Step {step}: {action_str} → {last_result[:100]}")

            if done:
                break

        # Compute final score
        score = sum(rewards)
        score = min(max(score, 0.0), 1.0)
        success = score > 0.1

    except Exception as exc:
        print(f"[DEBUG] Task {task_name} failed: {exc}", flush=True)

    finally:
        if env is not None:
            try:
                await env.close()
            except Exception as e:
                print(f"[DEBUG] env.close() error: {e}", flush=True)
        log_end(success=success, steps=steps_taken, score=score, rewards=rewards)

    return score


async def main() -> None:
    """Run all three tasks sequentially."""
    client_llm = OpenAI(base_url=API_BASE_URL, api_key=HF_TOKEN)

    total_score = 0.0
    for task_config in TASKS:
        score = await run_task(client_llm, task_config)
        total_score += score

    avg_score = total_score / len(TASKS) if TASKS else 0.0
    print(f"[DEBUG] Average score across all tasks: {avg_score:.2f}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
