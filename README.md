---
title: SRE Incident Triage Environment
emoji: 🚨
colorFrom: red
colorTo: indigo
sdk: docker
app_port: 8000
---

# 🚨 SRE Incident Triage Environment

An OpenEnv environment that trains AI agents to **triage, diagnose, and remediate production incidents** across a simulated microservice architecture.

## Overview

This environment simulates a realistic e-commerce platform with 14 interconnected microservices experiencing various production incidents. Powered by a **procedural scenario generation engine** (similar to Reasoning Gym), every episode synthesizes infinite variations of metric anomalies, unique cascading logs, and dependency failures from a deterministic seed. The AI agent acts as an SRE (Site Reliability Engineer) and must:

1. **Investigate** — Query logs, check metrics, inspect service topology
2. **Classify** — Determine incident severity and category
3. **Diagnose** — Identify the root cause service and failure mode
4. **Remediate** — Apply the correct fix (restart, rollback, scale, config change)
5. **Verify** — Confirm the remediation resolved the incident

## Real-World Value

This environment addresses a critical gap in the AI agent training ecosystem. "Copilot for SRE" is being actively developed at every major AI company, but there are **zero standardized training environments** for incident response. This environment provides:

- **Infinite procedural failure combinations** across 4 archetype families (db_timeouts, memory_leaks, bad_deploys, network_partitions)
- **Rich reward signals (Rubrics)** with partial credit for each diagnostic process step
- **Multi-step, long-horizon tasks** that require robust agent planning across distinct data modalities (metrics, logs, topology)
- **Deterministic, seed-based grading** perfectly suited for RL post-training pipelines like GRPO

## Tasks

### 1. Alert Classification (Easy) — `alert_classification`
- **Max Steps**: 5
- **Goal**: Classify incident severity (P1-P4), category, and affected services
- **Scenarios**: DB connection pool exhaustion, OOM crash, DNS failures

### 2. Root Cause Analysis (Medium) — `root_cause_analysis`
- **Max Steps**: 10
- **Goal**: Diagnose the root cause by querying logs/metrics/topology
- **Scenarios**: Certificate expiry, disk space exhaustion, rate limiter misconfiguration

### 3. Full Incident Response (Hard) — `full_incident_response`
- **Max Steps**: 15
- **Goal**: End-to-end triage → diagnose → remediate → verify
- **Scenarios**: Database deadlocks, cache stampedes, race conditions, bad deployments

## Action Space

| Action | Parameters | Description |
|--------|-----------|-------------|
| `query_logs` | `target_service`, `filter` | Retrieve log entries from a service |
| `check_metrics` | `target_service`, `metric_name` | Check service metrics |
| `inspect_topology` | `target_service` | View upstream/downstream dependencies |
| `check_alerts` | `severity_filter` | View active alerts |
| `classify_incident` | `severity`, `category`, `affected_services` | Submit classification |
| `diagnose` | `root_cause_service`, `root_cause_description`, `evidence` | Submit diagnosis |
| `remediate` | `action`, `target_service`, `details` | Apply remediation |
| `verify_fix` | — | Verify the fix resolved the incident |

## Observation Space

Each observation includes:
- **log_entries**: Log lines from queried services
- **metrics_snapshot**: Metric values (CPU, memory, latency, error rates)
- **topology_info**: Service dependency graph
- **active_alerts**: Currently firing alerts
- **system_status**: Health status of all services
- **action_result**: Human-readable result of last action
- **task_description**: Current objective

## Reward Signal

Rewards are **rich and provide partial credit**:

- **Alert Classification**: severity match (0.35), category match (0.30), affected services (0.25), efficiency (0.10)
- **Root Cause Analysis**: correct service (0.25), description quality (0.30), evidence (0.20), efficiency (0.15), path (0.10)
- **Full Incident Response**: triage (0.15), diagnosis (0.25), remediation (0.25), verification (0.15), efficiency (0.10), communication (0.10)

## Quick Start

```bash
# Install
pip install openenv-core[core]

# Run server
cd sre_triage_env
uvicorn server.app:app --host 0.0.0.0 --port 8000

# Or with Docker
docker build -t sre-triage-env:latest .
docker run -p 8000:8000 -e SRE_TASK_NAME=alert_classification sre-triage-env:latest
```

## Service Architecture

```
                    ┌──────────────┐
                    │  api-gateway │
                    └──────┬───────┘
           ┌───────┬───────┼───────┬───────┐
           ▼       ▼       ▼       ▼       ▼
      ┌────────┐ ┌──────┐ ┌──────┐ ┌───────┐ ┌────────┐
      │  auth  │ │ user │ │order │ │payment│ │ search │
      └───┬────┘ └──┬───┘ └──┬───┘ └──┬────┘ └───┬────┘
          │         │        │        │           │
     ┌────┴────┐    │   ┌────┴──┐ ┌───┴────┐ ┌───┴────────┐
     │user-db  │────┘   │ order │ │payment │ │elasticsearch│
     └─────────┘        │  -db  │ │  -db   │ └────────────┘
                        └───────┘ └────────┘
              ┌─────────────┐  ┌──────────────┐
              │ redis-cache  │  │ message-queue│
              └─────────────┘  └──────────────┘
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SRE_TASK_NAME` | `alert_classification` | Task to run |
| `SRE_SCENARIO_ID` | (random) | Force a specific scenario |
| `API_BASE_URL` | `https://router.huggingface.co/v1` | LLM API endpoint |
| `MODEL_NAME` | `Qwen/Qwen2.5-72B-Instruct` | Model for inference |
| `HF_TOKEN` | — | HuggingFace API token |
