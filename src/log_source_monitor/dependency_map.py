"""Log source dependency mapping -- identifies which SIEM rules depend on which sources."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RuleDependency:
    rule_name: str
    rule_id: str
    severity: str
    depends_on: list[str]
    tactic: str = ""
    technique: str = ""


@dataclass
class SourceDependencyMap:
    source_name: str
    rules_depending: list[RuleDependency] = field(default_factory=list)
    critical_rules: int = 0
    total_rules: int = 0

    @property
    def impact_score(self) -> float:
        if self.total_rules == 0:
            return 0.0
        weights = {"critical": 10, "high": 7, "medium": 4, "low": 2, "info": 1}
        score = sum(
            weights.get(r.severity.lower(), 1)
            for r in self.rules_depending
        )
        return score


MOCK_RULES: list[RuleDependency] = [
    RuleDependency(
        "Brute force authentication", "RULE-001", "high",
        ["windows-security-prod", "linux-auth-prod"],
        "Credential Access", "T1110",
    ),
    RuleDependency(
        "Lateral movement via RDP", "RULE-002", "critical",
        ["windows-security-prod", "firewall-prod-01"],
        "Lateral Movement", "T1021.001",
    ),
    RuleDependency(
        "Suspicious DNS queries", "RULE-003", "medium",
        ["dns-resolver-03"],
        "Command and Control", "T1071.004",
    ),
    RuleDependency(
        "Malware execution detected", "RULE-004", "critical",
        ["edr-crowdstrike-01"],
        "Execution", "T1204",
    ),
    RuleDependency(
        "Outbound C2 traffic", "RULE-005", "critical",
        ["firewall-prod-01", "proxy-squid-01"],
        "Command and Control", "T1071",
    ),
    RuleDependency(
        "Privilege escalation attempt", "RULE-006", "high",
        ["windows-security-prod", "edr-crowdstrike-01"],
        "Privilege Escalation", "T1068",
    ),
    RuleDependency(
        "Data exfiltration via HTTPS", "RULE-007", "high",
        ["proxy-squid-01", "firewall-prod-01"],
        "Exfiltration", "T1048",
    ),
    RuleDependency(
        "New local admin account created", "RULE-008", "high",
        ["windows-security-prod"],
        "Persistence", "T1136.001",
    ),
    RuleDependency(
        "Process injection detected", "RULE-009", "critical",
        ["edr-crowdstrike-01"],
        "Defense Evasion", "T1055",
    ),
    RuleDependency(
        "VPN anomalous login", "RULE-010", "medium",
        ["vpn-gateway-01"],
        "Initial Access", "T1078",
    ),
    RuleDependency(
        "Office 365 impossible travel", "RULE-011", "high",
        ["azure-ad-signin"],
        "Initial Access", "T1078",
    ),
    RuleDependency(
        "DNS tunneling detected", "RULE-012", "high",
        ["dns-resolver-03"],
        "Exfiltration", "T1048.003",
    ),
    RuleDependency(
        "Encoded PowerShell execution", "RULE-013", "high",
        ["windows-security-prod", "edr-crowdstrike-01"],
        "Execution", "T1059.001",
    ),
    RuleDependency(
        "Mass file encryption", "RULE-014", "critical",
        ["edr-crowdstrike-01", "windows-security-prod"],
        "Impact", "T1486",
    ),
    RuleDependency(
        "Suspicious web shell access", "RULE-015", "critical",
        ["iis-webserver-01", "proxy-squid-01"],
        "Persistence", "T1505.003",
    ),
]


def build_dependency_map(
    source_names: list[str],
    rules: Optional[list[RuleDependency]] = None,
) -> dict[str, SourceDependencyMap]:
    if rules is None:
        rules = MOCK_RULES

    dep_map: dict[str, SourceDependencyMap] = {}
    for name in source_names:
        dep_map[name] = SourceDependencyMap(source_name=name)

    for rule in rules:
        for source_name in rule.depends_on:
            if source_name in dep_map:
                dep = dep_map[source_name]
                dep.rules_depending.append(rule)
                dep.total_rules += 1
                if rule.severity.lower() in ("critical", "high"):
                    dep.critical_rules += 1

    return dep_map


def print_dependency_map(dep_map: dict[str, SourceDependencyMap]) -> None:
    sorted_sources = sorted(
        dep_map.values(),
        key=lambda d: d.impact_score,
        reverse=True,
    )

    print("=" * 70)
    print("  LOG SOURCE DEPENDENCY MAP")
    print("=" * 70)
    print(f"  {'Source':<30} {'Rules':>6} {'Critical':>9} {'Impact':>8}")
    print("  " + "-" * 60)

    for dep in sorted_sources:
        print(
            f"  {dep.source_name:<30} {dep.total_rules:>6} "
            f"{dep.critical_rules:>9} {dep.impact_score:>8.0f}"
        )

    print()
    print("  Rule details by source:")
    for dep in sorted_sources:
        if not dep.rules_depending:
            continue
        print(f"\n  {dep.source_name}:")
        for rule in dep.rules_depending:
            print(
                f"    [{rule.severity.upper():>8}] {rule.rule_name} "
                f"({rule.tactic} / {rule.technique})"
            )

    print("=" * 70)
