"""Single source of truth for the alert status life cycle (from the assignment's table)."""
from enum import Enum


class AlertStatus(Enum):
    """Alert statuses: value = label shown in the UI, audit = text shown in the audit log."""

    OPEN = ("Open", "OPEN")
    IN_PROGRESS = ("In Progress", "IN PROGRESS")
    REMEDIATION_IN_PROGRESS = ("Remediation In Progress", "REMEDIATION IN PROGRESS")
    AWAITING_USER_VERIFICATION = ("Awaiting User Verification", "REMEDIATED WAITING FOR CUSTOMER")
    RESOLVED = ("Resolved", "RESOLVED")
    REOPENED = ("Reopened", "REOPEN")

    def __init__(self, label: str, audit_value: str):
        self.label = label
        self.audit_value = audit_value

    def __str__(self) -> str:
        return self.label


S = AlertStatus

# Transitions a user may pick from the status dropdown, per current status.
USER_TRANSITIONS: dict[AlertStatus, set[AlertStatus]] = {
    S.OPEN: {S.IN_PROGRESS},
    S.IN_PROGRESS: {S.RESOLVED},
    S.REMEDIATION_IN_PROGRESS: set(),
    S.AWAITING_USER_VERIFICATION: {S.RESOLVED, S.REOPENED},
    S.RESOLVED: {S.REOPENED},
    S.REOPENED: {S.IN_PROGRESS},
}

# The "Remediate" button is only enabled in these statuses.
REMEDIABLE_STATUSES: set[AlertStatus] = {S.IN_PROGRESS}


def status_from_label(label: str) -> AlertStatus:
    for status in AlertStatus:
        if status.label == label.strip():
            return status
    raise ValueError(f"Unknown alert status label: {label!r}")
