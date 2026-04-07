"""
Grading functions for the SRE Triage environment.

Each grader is deterministic: same inputs → same score.
All scores are in [0.0, 1.0].
"""

from typing import Any, Dict, List


# ---------------------------------------------------------------------------
# Severity distance helper
# ---------------------------------------------------------------------------

_SEV_ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}


def _severity_distance(predicted: str, actual: str) -> int:
    """Return the ordinal distance between two severity levels (0–3)."""
    return abs(_SEV_ORDER.get(predicted, 3) - _SEV_ORDER.get(actual, 3))


def _normalize(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


# ---------------------------------------------------------------------------
# Task 1 — Alert Classification
# ---------------------------------------------------------------------------

def grade_classification(
    ground_truth: Dict[str, Any],
    predicted_severity: str,
    predicted_category: str,
    predicted_affected_services: List[str],
    steps_taken: int,
    max_steps: int = 5,
) -> float:
    """Grade an alert classification submission.

    Breakdown (sums to 1.0):
        Severity match   :  0.35
        Category match   :  0.30
        Affected services:  0.25
        Efficiency bonus :  0.10
    """
    score = 0.0

    # Severity (0.35) — partial credit for close calls
    sev_dist = _severity_distance(predicted_severity, ground_truth["severity"])
    if sev_dist == 0:
        score += 0.35
    elif sev_dist == 1:
        score += 0.15
    # 2+ levels off → 0

    # Category (0.30)
    gt_cat = ground_truth["category"].lower().strip()
    pred_cat = predicted_category.lower().strip()
    if pred_cat == gt_cat:
        score += 0.30
    elif gt_cat in pred_cat or pred_cat in gt_cat:
        score += 0.15  # partial match

    # Affected services (0.25) — Jaccard similarity
    gt_set = set(s.lower() for s in ground_truth["affected_services"])
    pred_set = set(s.lower() for s in predicted_affected_services)
    if gt_set and pred_set:
        jaccard = len(gt_set & pred_set) / len(gt_set | pred_set)
        score += 0.25 * jaccard
    elif not gt_set and not pred_set:
        score += 0.25

    # Efficiency bonus (0.10)
    if steps_taken <= 3:
        score += 0.10
    elif steps_taken <= max_steps:
        score += 0.10 * max(0, (max_steps - steps_taken)) / max_steps

    return _normalize(score)


# ---------------------------------------------------------------------------
# Task 2 — Root Cause Analysis
# ---------------------------------------------------------------------------

def grade_root_cause(
    ground_truth: Dict[str, Any],
    predicted_service: str,
    predicted_description: str,
    evidence_cited: List[str],
    steps_taken: int,
    max_steps: int = 10,
) -> float:
    """Grade a root cause analysis submission.

    Breakdown (sums to 1.0):
        Correct service      :  0.25
        Description quality  :  0.30
        Evidence quality     :  0.20
        Diagnostic efficiency:  0.15
        Reasonable path      :  0.10
    """
    score = 0.0

    gt_service = ground_truth["root_cause_service"].lower()
    gt_desc = ground_truth["root_cause_description"].lower()

    # Correct service (0.25)
    pred_svc = predicted_service.lower().strip()
    if pred_svc == gt_service:
        score += 0.25
    elif gt_service in pred_svc or pred_svc in gt_service:
        score += 0.12  # partial

    # Description quality (0.30) — keyword overlap
    gt_keywords = set(gt_desc.split())
    # Remove common stop words
    stop = {"the", "a", "an", "in", "to", "for", "of", "is", "and", "on", "by", "due", "from", "with", "has", "was", "are", "not", "—", "-"}
    gt_keywords -= stop
    pred_keywords = set(predicted_description.lower().split()) - stop
    if gt_keywords:
        overlap = len(gt_keywords & pred_keywords) / len(gt_keywords)
        score += 0.30 * min(1.0, overlap * 1.5)  # slight boost for partial matches

    # Evidence quality (0.20) — did they cite relevant data?
    evidence_score = min(1.0, len(evidence_cited) / 3.0)  # expect ~3 pieces of evidence
    score += 0.20 * evidence_score

    # Diagnostic efficiency (0.15) — fewer steps = better
    if steps_taken <= 5:
        score += 0.15
    elif steps_taken <= max_steps:
        eff = max(0, (max_steps - steps_taken)) / max_steps
        score += 0.15 * eff

    # Reasonable path bonus (0.10) — awarded if they queried the right service
    if gt_service in " ".join(evidence_cited).lower():
        score += 0.10

    return _normalize(score)


# ---------------------------------------------------------------------------
# Task 3 — Full Incident Response
# ---------------------------------------------------------------------------

def grade_incident_response(
    ground_truth: Dict[str, Any],
    classification: Dict[str, Any],
    diagnosis: Dict[str, Any],
    remediation: Dict[str, Any],
    verified: bool,
    steps_taken: int,
    max_steps: int = 15,
    dangerous_actions: int = 0,
) -> float:
    """Grade a full incident response submission.

    Breakdown (sums to 1.0):
        Triage accuracy          :  0.15
        Root cause identification:  0.25
        Remediation quality      :  0.25
        Recovery verification    :  0.15
        Time efficiency          :  0.10
        Communication quality    :  0.10
    Penalty:
        Dangerous actions        : -0.15 each
    """
    score = 0.0
    gt = ground_truth

    # --- Triage accuracy (0.15) ---
    if classification:
        sev_dist = _severity_distance(
            classification.get("severity", "P4"), gt["severity"]
        )
        if sev_dist == 0:
            score += 0.10
        elif sev_dist == 1:
            score += 0.05
        if classification.get("category", "").lower() == gt["category"].lower():
            score += 0.05

    # --- Root cause (0.25) ---
    if diagnosis:
        pred_svc = diagnosis.get("root_cause_service", "").lower()
        gt_svc = gt["root_cause_service"].lower()
        if pred_svc == gt_svc:
            score += 0.15
        elif gt_svc in pred_svc or pred_svc in gt_svc:
            score += 0.07

        # Description keyword match
        pred_desc = diagnosis.get("root_cause_description", "").lower()
        gt_desc = gt["root_cause_description"].lower()
        stop = {"the", "a", "an", "in", "to", "for", "of", "is", "and", "on", "by", "due", "from", "with"}
        gt_kw = set(gt_desc.split()) - stop
        pred_kw = set(pred_desc.split()) - stop
        if gt_kw:
            overlap = len(gt_kw & pred_kw) / len(gt_kw)
            score += 0.10 * min(1.0, overlap * 1.5)

    # --- Remediation quality (0.25) ---
    if remediation:
        gt_rem = gt["remediation"]
        if remediation.get("action", "").lower() == gt_rem["action"].lower():
            score += 0.10
        if remediation.get("target_service", "").lower() == gt_rem["target_service"].lower():
            score += 0.10
        # Details keyword overlap
        gt_det = gt_rem.get("details", "").lower()
        pred_det = remediation.get("details", "").lower()
        if gt_det and pred_det:
            gt_det_kw = set(gt_det.split()) - {"the", "a", "to", "and"}
            pred_det_kw = set(pred_det.split()) - {"the", "a", "to", "and"}
            if gt_det_kw:
                score += 0.05 * min(1.0, len(gt_det_kw & pred_det_kw) / len(gt_det_kw))

    # --- Recovery verification (0.15) ---
    if verified:
        score += 0.15

    # --- Time efficiency (0.10) ---
    if steps_taken <= 8:
        score += 0.10
    elif steps_taken <= max_steps:
        score += 0.10 * max(0, (max_steps - steps_taken)) / max_steps

    # --- Communication quality (0.10) — awarded if classification AND diagnosis present ---
    if classification and diagnosis:
        score += 0.05
    if remediation:
        score += 0.05

    # --- Dangerous action penalty ---
    score -= 0.15 * dangerous_actions

    return _normalize(score)
