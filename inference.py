"""
Inference Script for SRE Incident Triage Environment
=====================================================
MANDATORY HACKATHON SUBMISSION SCRIPT

Uses the OpenAI client via HuggingFace Router to interact with the
SRE Triage environment. 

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

# Use EXACT variable names and fallbacks per OpenEnv contract
API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")
API_KEY = os.getenv("HF_TOKEN") or os.getenv("API_KEY")
IMAGE_NAME = os.getenv("IMAGE_NAME") or os.getenv("LOCAL_IMAGE_NAME") # Important fallback from final checks
TASK_NAME = os.getenv("SRE_TASK_NAME", "alert_classification")

BENCHMARK = "sre_triage_env"

TASK_SETTINGS = {
    "alert_classification": 5,
    "root_cause_analysis": 10,
    "full_incident_response": 15,
}
MAX_STEPS = TASK_SETTINGS.get(TASK_NAME, 10)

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
    # Replace newlines so we strictly stay on one line
    action_clean = action.replace('\n', ' ').replace('\r', '')
    print(
        f"[STEP] step={step} action={action_clean} reward={reward:.2f} done={done_val} error={error_val}",
        flush=True,
    )

def log_end(success: bool, steps: int, score: float, rewards: List[float]) -> None:
    rewards_str = ",".join(f"{r:.2f}" for r in rewards)
    print(
        f"[END] success={str(success).lower()} steps={steps} score={score:.3f} rewards={rewards_str}",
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
    text = response_text.strip()
    if "```" in text:
        for block in text.split("```"):
            block = block.strip()
            if block.startswith("json"):
                block = block[4:].strip()
            try:
                return json.loads(block)
            except (json.JSONDecodeError, ValueError):
                continue
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass
    import re
    match = re.search(r'\{[^{}]*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except (json.JSONDecodeError, ValueError):
            pass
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

async def main() -> None:
    """Run ONE EXPLICIT episode of the requested task."""
    client_llm = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

    # 1. Initialize environment following exactly the sample structure fallback
    env_base_url = os.getenv("ENV_BASE_URL")
    if env_base_url:
        print(f"[DEBUG] Connecting directly to API {env_base_url}", flush=True)
        env = SreTriageEnv(base_url=env_base_url)
        await env.connect()
    else:
        try:
            image_target = IMAGE_NAME if IMAGE_NAME else "sre-triage-env:latest"
            print(f"[DEBUG] Connecting via from_docker_image({image_target})", flush=True)
            env = await SreTriageEnv.from_docker_image(image_target)
        except Exception as e:
            print(f"[DEBUG] from_docker_image failed ({e}), assuming Validator orchestrated container.", flush=True)
            env = SreTriageEnv(base_url="http://localhost:8000")
            await env.connect()

    history: List[str] = []
    rewards: List[float] = []
    steps_taken = 0
    score = 0.0
    success = False

    log_start(task=TASK_NAME, env=BENCHMARK, model=MODEL_NAME)

    try:
        # Ask server for a random procedural scenario matching the task difficulty
        # Instead of explicitly passing kwargs here, we just use default behavior because 
        # SreTriageEnvironment handles tasks globally by its internal _task_name config.
        result = await env.reset()
        obs = result.observation
        last_result = obs.action_result
        system_status = obs.system_status
        active_alerts = obs.active_alerts
        available_actions = obs.available_actions
        task_description = obs.task_description

        for step in range(1, MAX_STEPS + 1):
            if result.done:
                break

            action_dict = get_model_action(
                client_llm, step, TASK_NAME, task_description,
                system_status, active_alerts, last_result,
                available_actions, history,
            )

            action = SreTriageAction(
                action_type=action_dict.get("action_type", "check_alerts"),
                target_service=action_dict.get("target_service"),
                parameters=action_dict.get("parameters", {}),
            )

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

            history.append(f"Step {step}: {action_str} -> reward {reward:+.2f}")

            if done:
                break

        score = sum(rewards)
        score = min(max(score, 0.0), 1.0)
        success = score > 0.1

    except Exception as exc:
        print(f"[DEBUG] Episode crashed: {exc}", flush=True)

    finally:
        try:
            await env.close()
        except Exception as e:
            print(f"[DEBUG] env.close() cleanup error: {e}", flush=True)
        log_end(success=success, steps=steps_taken, score=score, rewards=rewards)

if __name__ == "__main__":
    asyncio.run(main())
