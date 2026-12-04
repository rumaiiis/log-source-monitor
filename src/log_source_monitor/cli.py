"""Command-line interface for log source monitor."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone

from log_source_monitor.analyzer import run_health_check
from log_source_monitor.alerts import filter_alerts, sort_alerts, summarize_alerts
from log_source_monitor.collector import MockCollector
from log_source_monitor.dependency_map import build_dependency_map, print_dependency_map
from log_source_monitor.forecast import forecast_storage, print_forecasts
from log_source_monitor.health_score import compute_health_score, print_health_score
from log_source_monitor.models import (
    AlertSeverity,
    HealthReport,
    SourceStatus,
)
from log_source_monitor.notifier import NotificationConfig, send_notification
from log_source_monitor.reporter import write_html_report
from log_source_monitor.sla_tracker import SLATarget, check_sla, format_sla_report
from log_source_monitor.storage import MetricStore


def _get_store(args: argparse.Namespace) -> MetricStore:
    return MetricStore(db_path=args.db)


def cmd_collect(args: argparse.Namespace) -> None:
    """Collect log source metrics and store them."""
    store = _get_store(args)

    if args.mock:
        collector = MockCollector(seed=args.seed)
        sources, records = collector.collect(
            hours=args.hours,
            anomaly_source=args.inject_anomaly,
            gap_source=args.inject_gap,
            drift_source=args.inject_drift,
        )
        for source in sources:
            store.upsert_source(source)
        for record in records:
            store.add_volume_record(record)
        print(f"Mock collection: {len(sources)} sources, {len(records)} volume records")
    else:
        print("No real SIEM connector configured. Use --mock for demo data.")
        print("Subclass SIEMConnector to add your SIEM integration.")
        sys.exit(1)

    store.close()


def cmd_analyze(args: argparse.Namespace) -> None:
    """Run health checks on all monitored sources."""
    store = _get_store(args)
    sources = store.get_sources()
    now = datetime.now(timezone.utc)

    if not sources:
        print("No sources in database. Run 'collect --mock' first.")
        store.close()
        return

    all_alerts = []
    status_counts = {s: 0 for s in SourceStatus}

    for source in sources:
        records = store.get_volume_history(source.name)
        check = run_health_check(source, records, now)
        status_counts[check.status] += 1
        all_alerts.extend(check.alerts)

        status_color = {
            SourceStatus.HEALTHY: "\033[92m",
            SourceStatus.WARNING: "\033[93m",
            SourceStatus.CRITICAL: "\033[91m",
            SourceStatus.STALE: "\033[90m",
        }.get(check.status, "")
        reset = "\033[0m"
        print(f"  {status_color}{check.status.value.upper():>8}{reset}  {source.name}  (vol: {check.current_volume:,}, z: {check.z_score:+.2f})")

        for alert in check.alerts:
            print(f"           [{alert.severity.value.upper()}] {alert.message}")

    print(f"\nSummary: {len(sources)} sources")
    for status, count in status_counts.items():
        if count > 0:
            print(f"  {status.value}: {count}")

    if all_alerts:
        print(f"\nAlerts: {len(all_alerts)} total")
        for alert_type, count in summarize_alerts(all_alerts).items():
            print(f"  {alert_type}: {count}")

    _maybe_notify(args, all_alerts)
    store.close()


def cmd_report(args: argparse.Namespace) -> None:
    """Generate HTML health report."""
    store = _get_store(args)
    sources = store.get_sources()
    now = datetime.now(timezone.utc)

    if not sources:
        print("No sources in database. Run 'collect --mock' first.")
        store.close()
        return

    checks = []
    all_alerts = []
    status_counts = {s: 0 for s in SourceStatus}

    for source in sources:
        records = store.get_volume_history(source.name)
        check = run_health_check(source, records, now)
        checks.append(check)
        all_alerts.extend(check.alerts)
        status_counts[check.status] += 1

    report = HealthReport(
        generated_at=now,
        sources_total=len(sources),
        sources_healthy=status_counts[SourceStatus.HEALTHY],
        sources_warning=status_counts[SourceStatus.WARNING],
        sources_critical=status_counts[SourceStatus.CRITICAL],
        sources_stale=status_counts[SourceStatus.STALE],
        checks=checks,
        alerts=sort_alerts(all_alerts),
    )

    path = write_html_report(report, args.output)
    print(f"Health report: {path}")
    print(f"  {report.sources_total} sources, {len(report.alerts)} alerts")

    store.close()


def cmd_status(args: argparse.Namespace) -> None:
    """Show quick status of all sources."""
    store = _get_store(args)
    sources = store.get_sources()

    if not sources:
        print("No sources configured. Run 'collect --mock' first.")
        store.close()
        return

    print(f"{'Source':<25} {'Type':<15} {'Records':>8} {'Last Volume':>12}")
    print("-" * 65)
    for source in sources:
        count = store.count_records(source.name)
        latest = store.get_latest_record(source.name)
        last_vol = f"{latest.event_count:,}" if latest else "N/A"
        print(f"{source.name:<25} {source.source_type:<15} {count:>8} {last_vol:>12}")

    print(f"\nTotal: {len(sources)} sources, {store.count_records()} records")
    store.close()


def cmd_clear(args: argparse.Namespace) -> None:
    """Clear stored data."""
    store = _get_store(args)
    if args.source:
        count = store.clear_source(args.source)
        print(f"Cleared {count} records for source: {args.source}")
    else:
        count = store.clear_all()
        print(f"Cleared all data ({count} records)")
    store.close()


def cmd_deps(args: argparse.Namespace) -> None:
    """Show log source dependency map against SIEM detection rules."""
    store = _get_store(args)
    sources = store.get_sources()

    if not sources:
        print("No sources in database. Run 'collect --mock' first.")
        store.close()
        return

    source_names = [s.name for s in sources]
    dep_map = build_dependency_map(source_names)
    print_dependency_map(dep_map)
    store.close()


def cmd_forecast(args: argparse.Namespace) -> None:
    """Forecast storage usage for each log source."""
    store = _get_store(args)
    sources = store.get_sources()

    if not sources:
        print("No sources in database. Run 'collect --mock' first.")
        store.close()
        return

    forecasts = []
    for source in sources:
        records = store.get_volume_history(source.name)
        fc = forecast_storage(
            source.name,
            records,
            limit_gb=args.limit_gb,
        )
        forecasts.append(fc)

    print_forecasts(forecasts)
    store.close()


def cmd_score(args: argparse.Namespace) -> None:
    """Compute aggregate health score across all sources."""
    store = _get_store(args)
    sources = store.get_sources()
    now = datetime.now(timezone.utc)

    if not sources:
        print("No sources in database. Run 'collect --mock' first.")
        store.close()
        return

    checks = []
    for source in sources:
        records = store.get_volume_history(source.name)
        check = run_health_check(source, records, now)
        checks.append(check)

    result = compute_health_score(checks)
    print_health_score(result)
    store.close()


def cmd_sla(args: argparse.Namespace) -> None:
    """Check SLA compliance for all sources."""
    store = _get_store(args)
    sources = store.get_sources()

    if not sources:
        print("No sources in database. Run 'collect --mock' first.")
        store.close()
        return

    target = SLATarget(
        uptime_pct=args.uptime,
        min_events_per_hour=args.min_volume,
        max_gap_minutes=args.max_gap,
    )

    results = []
    for source in sources:
        records = store.get_volume_history(source.name)
        result = check_sla(source.name, records, target=target, window_hours=args.window)
        results.append(result)

    print(format_sla_report(results))
    store.close()


def _maybe_notify(args: argparse.Namespace, alerts: list) -> None:
    webhook = getattr(args, "webhook", None)
    if not webhook:
        return

    config = NotificationConfig(
        webhook_url=webhook,
        min_severity=AlertSeverity.WARNING,
        dry_run=getattr(args, "dry_run", False),
    )
    send_notification(alerts, config)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="log-monitor",
        description="SIEM log source health monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples:
  # Collect mock telemetry data for testing
  log-monitor collect --mock

  # Collect 48 hours of mock data with a reproducible seed
  log-monitor collect --mock --hours 48 --seed 12345

  # Inject a volume anomaly into a specific source for testing
  log-monitor collect --mock --inject-anomaly firewall-prod-01

  # Inject an ingestion gap to simulate a silent source
  log-monitor collect --mock --inject-gap dns-resolver-03

  # Run health analysis on all monitored sources
  log-monitor analyze

  # Generate an HTML health report for the SOC team
  log-monitor report -o ./reports

  # Show a quick status table of all sources
  log-monitor status

  # Clear all stored metrics and start fresh
  log-monitor clear

  # Clear data for a single source
  log-monitor clear --source firewall-prod-01

  # Show which SIEM detection rules depend on each source
  log-monitor deps

  # Forecast storage usage with a 1TB limit
  log-monitor forecast --limit-gb 1000

  # Compute aggregate health score for all sources
  log-monitor score

  # Analyze with Slack webhook notifications
  log-monitor analyze --webhook https://hooks.slack.com/services/T00/B00/xxx

  # Dry-run notification to test webhook payload
  log-monitor analyze --webhook https://example.test/hook --dry-run

  # Use a custom database path
  log-monitor --db ./data/metrics.db analyze
""",
    )
    parser.add_argument("--db", default=None, help="Database path")
    parser.add_argument("-o", "--output", default="./output", help="Output directory")
    parser.add_argument("-v", "--verbose", action="store_true")

    sub = parser.add_subparsers(dest="command", help="Command to run")

    collect_p = sub.add_parser("collect", help="Collect log source metrics")
    collect_p.add_argument("--mock", action="store_true", help="Use mock data")
    collect_p.add_argument("--hours", type=int, default=24, help="Hours of history to generate (default: 24)")
    collect_p.add_argument("--seed", type=int, default=None, help="Random seed for reproducible mock data")
    collect_p.add_argument("--inject-anomaly", default=None, help="Source name to inject volume anomaly")
    collect_p.add_argument("--inject-gap", default=None, help="Source name to inject ingestion gap")
    collect_p.add_argument("--inject-drift", default=None, help="Source name to inject format drift")

    analyze_p = sub.add_parser("analyze", help="Run health checks on all sources")
    analyze_p.add_argument("--webhook", default=None, help="Webhook URL for alert notifications (Slack or generic)")
    analyze_p.add_argument("--dry-run", action="store_true", help="Log notification payload without sending")

    sub.add_parser("report", help="Generate HTML health report")
    sub.add_parser("status", help="Show source status summary")

    sub.add_parser("deps", help="Show SIEM rule dependency map per source")

    forecast_p = sub.add_parser("forecast", help="Forecast storage usage per source")
    forecast_p.add_argument("--limit-gb", type=float, default=500.0, help="Storage limit in GB (default: 500)")

    sub.add_parser("score", help="Compute aggregate health score")

    sla_p = sub.add_parser("sla", help="Check SLA compliance for all sources")
    sla_p.add_argument("--uptime", type=float, default=99.5, help="Target uptime %% (default: 99.5)")
    sla_p.add_argument("--min-volume", type=int, default=100, help="Min events per hour (default: 100)")
    sla_p.add_argument("--max-gap", type=float, default=30.0, help="Max gap in minutes (default: 30)")
    sla_p.add_argument("--window", type=int, default=24, help="Lookback window in hours (default: 24)")

    clear_p = sub.add_parser("clear", help="Clear stored data")
    clear_p.add_argument("--source", help="Clear a specific source")

    args = parser.parse_args()

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.INFO)

    commands = {
        "collect": cmd_collect,
        "analyze": cmd_analyze,
        "report": cmd_report,
        "status": cmd_status,
        "deps": cmd_deps,
        "forecast": cmd_forecast,
        "score": cmd_score,
        "sla": cmd_sla,
        "clear": cmd_clear,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
