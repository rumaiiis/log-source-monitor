"""Notification support for critical health changes via webhook/Slack."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Optional
from urllib.request import Request, urlopen
from urllib.error import URLError

from log_source_monitor.models import Alert, AlertSeverity

logger = logging.getLogger(__name__)


@dataclass
class NotificationConfig:
    webhook_url: str
    min_severity: AlertSeverity = AlertSeverity.WARNING
    channel: str = ""
    username: str = "Log Source Monitor"
    dry_run: bool = False


SEVERITY_EMOJI = {
    AlertSeverity.CRITICAL: "🔴",
    AlertSeverity.WARNING: "🟡",
    AlertSeverity.INFO: "🔵",
}

SEVERITY_COLOR = {
    AlertSeverity.CRITICAL: "#e74c3c",
    AlertSeverity.WARNING: "#f39c12",
    AlertSeverity.INFO: "#3498db",
}


def _build_slack_payload(
    alerts: list[Alert],
    config: NotificationConfig,
) -> dict:
    blocks = []
    blocks.append({
        "type": "header",
        "text": {
            "type": "plain_text",
            "text": f"Log Source Health Alert ({len(alerts)} issue{'s' if len(alerts) != 1 else ''})",
        },
    })

    for alert in alerts[:10]:
        emoji = SEVERITY_EMOJI.get(alert.severity, "")
        color = SEVERITY_COLOR.get(alert.severity, "#666")
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"{emoji} *[{alert.severity.value.upper()}]* {alert.source_name}\n"
                    f"{alert.message}"
                ),
            },
        })

    if len(alerts) > 10:
        blocks.append({
            "type": "context",
            "elements": [{
                "type": "mrkdwn",
                "text": f"...and {len(alerts) - 10} more alerts",
            }],
        })

    payload: dict = {
        "username": config.username,
        "blocks": blocks,
    }
    if config.channel:
        payload["channel"] = config.channel

    return payload


def _build_generic_payload(
    alerts: list[Alert],
    config: NotificationConfig,
) -> dict:
    return {
        "source": "log-source-monitor",
        "alert_count": len(alerts),
        "alerts": [
            {
                "type": a.alert_type.value,
                "severity": a.severity.value,
                "source": a.source_name,
                "message": a.message,
                "timestamp": a.timestamp.isoformat(),
            }
            for a in alerts
        ],
    }


def filter_notifiable(
    alerts: list[Alert],
    min_severity: AlertSeverity,
) -> list[Alert]:
    severity_order = {
        AlertSeverity.INFO: 0,
        AlertSeverity.WARNING: 1,
        AlertSeverity.CRITICAL: 2,
    }
    min_level = severity_order.get(min_severity, 0)
    return [
        a for a in alerts
        if severity_order.get(a.severity, 0) >= min_level
    ]


def send_notification(
    alerts: list[Alert],
    config: NotificationConfig,
) -> bool:
    notifiable = filter_notifiable(alerts, config.min_severity)
    if not notifiable:
        logger.debug("No alerts above minimum severity threshold")
        return True

    is_slack = "hooks.slack.com" in config.webhook_url or "slack" in config.webhook_url.lower()
    if is_slack:
        payload = _build_slack_payload(notifiable, config)
    else:
        payload = _build_generic_payload(notifiable, config)

    if config.dry_run:
        logger.info(f"[DRY RUN] Would send {len(notifiable)} alerts to {config.webhook_url}")
        logger.debug(f"Payload: {json.dumps(payload, indent=2)}")
        return True

    try:
        body = json.dumps(payload).encode("utf-8")
        req = Request(
            config.webhook_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=10) as resp:
            if resp.status < 300:
                logger.info(f"Notification sent: {len(notifiable)} alerts")
                return True
            else:
                logger.warning(f"Webhook returned status {resp.status}")
                return False
    except URLError as e:
        logger.error(f"Failed to send notification: {e}")
        return False
