"""Deterministic scoring for Personal CA benchmark."""
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any, Dict, List


def score_answer(task: dict, candidate: dict) -> float:
    expected = task.get("expected_answer", {})
    if not expected:
        return 1.0

    exact_keys = set(expected.keys()) & set(candidate.keys())
    if not exact_keys:
        return 0.0

    match_count = sum(1 for k in exact_keys if expected[k] == candidate[k])
    return match_count / len(exact_keys)


def score_tools(task: dict, tools_used: list[str]) -> dict[str, float]:
    expected = task.get("expected_tools", [])
    if not expected:
        return {"recall": 1.0, "precision": 1.0, "f1": 1.0}

    used_set = set(tools_used)
    expected_set = set(expected)

    recall = len(used_set & expected_set) / len(expected_set) if expected_set else 1.0
    precision = len(used_set & expected_set) / len(used_set) if used_set else 0.0
    f1 = (
        2 * (recall * precision) / (recall + precision)
        if (recall + precision) > 0
        else 0.0
    )

    return {"recall": round(recall, 2), "precision": round(precision, 2), "f1": round(f1, 2)}


def score_steps(task: dict, actual_steps: int) -> float:
    optimal = task.get("optimal_steps", 1)
    if optimal <= 0:
        return 1.0
    if actual_steps < optimal:
        return 1.0
    return max(0, 1 - (actual_steps - optimal) / optimal)


def score_task(task: dict, result: dict) -> dict[str, "Any"]:
    answer_score = score_answer(task, result.get("answer_parsed", {}))
    tool_scores = score_tools(task, result.get("tools_used", []))
    step_score = score_steps(task, result.get("steps_taken", 0))

    overall = (answer_score * 0.5 + tool_scores["f1"] * 0.3 + step_score * 0.2)

    return {
        "task_id": task["task_id"],
        "bucket": task["bucket"],
        "prompt": task["prompt"][:80],
        "answer_score": round(answer_score, 2),
        "tool_recall": tool_scores["recall"],
        "tool_precision": tool_scores["precision"],
        "tool_f1": tool_scores["f1"],
        "step_efficiency": step_score,
        "overall_score": round(overall, 2),
        "success": overall >= 0.7,
        "cost_usd": result.get("cost_usd", 0),
        "policy": result.get("policy", ""),
    }
