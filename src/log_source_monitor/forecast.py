"""Storage forecasting -- predicts when log sources will breach storage limits."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from log_source_monitor.models import VolumeRecord


@dataclass
class StorageForecast:
    source_name: str
    current_daily_bytes: float
    growth_rate_pct: float
    projected_30d_gb: float
    projected_90d_gb: float
    days_to_limit: Optional[int] = None
    limit_gb: float = 0
    warning: str = ""


def _avg_daily_bytes(records: list[VolumeRecord]) -> float:
    if not records:
        return 0.0
    total = sum(r.byte_count for r in records)
    if len(records) < 2:
        return float(total)
    first = min(r.timestamp for r in records)
    last = max(r.timestamp for r in records)
    days = max((last - first).total_seconds() / 86400, 1)
    return total / days


def _growth_rate(records: list[VolumeRecord]) -> float:
    if len(records) < 4:
        return 0.0

    sorted_recs = sorted(records, key=lambda r: r.timestamp)
    mid = len(sorted_recs) // 2
    first_half = sorted_recs[:mid]
    second_half = sorted_recs[mid:]

    avg_first = sum(r.byte_count for r in first_half) / len(first_half)
    avg_second = sum(r.byte_count for r in second_half) / len(second_half)

    if avg_first == 0:
        return 0.0
    return ((avg_second - avg_first) / avg_first) * 100


def forecast_storage(
    source_name: str,
    records: list[VolumeRecord],
    limit_gb: float = 500.0,
) -> StorageForecast:
    daily_bytes = _avg_daily_bytes(records)
    growth = _growth_rate(records)

    daily_gb = daily_bytes / (1024 ** 3)
    projected_30d = daily_gb * 30 * (1 + growth / 100)
    projected_90d = daily_gb * 90 * (1 + growth / 100 * 3)

    days_to_limit = None
    if daily_gb > 0:
        remaining_gb = limit_gb
        daily_growth_factor = 1 + (growth / 100 / 30)
        accumulated = 0.0
        for d in range(1, 3650):
            accumulated += daily_gb * (daily_growth_factor ** d)
            if accumulated >= remaining_gb:
                days_to_limit = d
                break

    warning = ""
    if days_to_limit is not None and days_to_limit < 30:
        warning = f"Storage limit ({limit_gb}GB) breach projected in {days_to_limit} days"
    elif days_to_limit is not None and days_to_limit < 90:
        warning = f"Storage limit ({limit_gb}GB) breach projected in {days_to_limit} days"
    elif growth > 50:
        warning = f"High growth rate ({growth:.1f}%) -- monitor storage usage"

    return StorageForecast(
        source_name=source_name,
        current_daily_bytes=daily_bytes,
        growth_rate_pct=growth,
        projected_30d_gb=projected_30d,
        projected_90d_gb=projected_90d,
        days_to_limit=days_to_limit,
        limit_gb=limit_gb,
        warning=warning,
    )


def print_forecasts(forecasts: list[StorageForecast]) -> None:
    print("=" * 80)
    print("  STORAGE FORECAST")
    print("=" * 80)
    print(
        f"  {'Source':<25} {'Daily (GB)':>10} {'Growth':>8} "
        f"{'30d (GB)':>10} {'90d (GB)':>10} {'Days to Limit':>14}"
    )
    print("  " + "-" * 72)

    for f in sorted(forecasts, key=lambda x: x.projected_90d_gb, reverse=True):
        daily_gb = f.current_daily_bytes / (1024 ** 3)
        dtl = str(f.days_to_limit) if f.days_to_limit is not None else "N/A"
        print(
            f"  {f.source_name:<25} {daily_gb:>10.2f} {f.growth_rate_pct:>7.1f}% "
            f"{f.projected_30d_gb:>10.2f} {f.projected_90d_gb:>10.2f} {dtl:>14}"
        )
        if f.warning:
            print(f"    [!] {f.warning}")

    print("=" * 80)
