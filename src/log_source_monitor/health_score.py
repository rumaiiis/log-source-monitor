"""Aggregate health score with weighted scoring across all sources."""

from __future__ import annotations

from dataclasses import dataclass, field

from log_source_monitor.models import HealthCheck, SourceStatus


@dataclass
class HealthScoreResult:
    overall_score: float
    grade: str
    source_scores: dict[str, float] = field(default_factory=dict)
    weight_breakdown: dict[str, float] = field(default_factory=dict)

STATUS_SCORES = {
    SourceStatus.HEALTHY: 100,
    SourceStatus.WARNING: 60,
    SourceStatus.CRITICAL: 20,
    SourceStatus.STALE: 10,
    SourceStatus.UNKNOWN: 0,
}

ALERT_PENALTY = {
    "critical": 15,
    "warning": 5,
    "info": 1,
}


def _score_check(check: HealthCheck) -> float:
    base = STATUS_SCORES.get(check.status, 50)

    penalty = sum(
        ALERT_PENALTY.get(a.severity.value.lower(), 0)
        for a in check.alerts
    )
    score = max(0, base - penalty)

    if abs(check.z_score) > 3:
        score = max(0, score - 10)
    elif abs(check.z_score) > 2:
        score = max(0, score - 5)

    return score


def _grade(score: float) -> str:
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    elif score >= 60:
        return "D"
    else:
        return "F"


def compute_health_score(
    checks: list[HealthCheck],
    weights: dict[str, float] | None = None,
) -> HealthScoreResult:
    if not checks:
        return HealthScoreResult(overall_score=0, grade="F")

    source_scores: dict[str, float] = {}
    for check in checks:
        source_scores[check.source_name] = _score_check(check)

    if weights:
        total_weight = sum(weights.get(name, 1.0) for name in source_scores)
        weighted_sum = sum(
            score * weights.get(name, 1.0)
            for name, score in source_scores.items()
        )
        overall = weighted_sum / total_weight if total_weight > 0 else 0
    else:
        overall = sum(source_scores.values()) / len(source_scores)

    return HealthScoreResult(
        overall_score=overall,
        grade=_grade(overall),
        source_scores=source_scores,
        weight_breakdown=weights or {},
    )


def print_health_score(result: HealthScoreResult) -> None:
    print("=" * 60)
    print("  AGGREGATE HEALTH SCORE")
    print("=" * 60)
    print(f"  Overall: {result.overall_score:.1f}/100 (Grade: {result.grade})")
    print()

    sorted_sources = sorted(
        result.source_scores.items(),
        key=lambda x: x[1],
    )

    for name, score in sorted_sources:
        grade = _grade(score)
        bar_len = int(score / 5)
        bar = "=" * bar_len + "-" * (20 - bar_len)
        print(f"  {name:<30} [{bar}] {score:.0f} ({grade})")

    print("=" * 60)
