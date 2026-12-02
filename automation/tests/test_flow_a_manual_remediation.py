"""Flow A - Alert life cycle with manual remediation.

Open -> In Progress -> (Remediate) -> Remediation In Progress -> Awaiting User Verification -> Resolved
"""
import pytest

from pages.app import App
from utils.alert_status import AlertStatus as S
from utils.test_data import SECURITY_ANALYST as ASSIGNEE
from utils.test_data import REMEDIATION_ENGINE_ACTOR, USER_ACTOR

REMEDIATION_NOTE = "Manual remediation triggered by UI automation (Flow A)"
RESOLUTION_COMMENT = "Remediation verified successfully and issue is resolved"


@pytest.mark.flow_a
@pytest.mark.slow
def test_flow_a_manual_remediation(app: App):
    # 1. Start a new scan
    app.scans.go_to().start_scan_and_wait()

    # 2. Find an alert in status Open with Auto Remediate OFF
    drawer = app.alerts.go_to().open_first_alert(status=S.OPEN, auto_remediate=False)
    drawer.verify_allowed_actions(S.OPEN)

    # 3. Move to In Progress and assign to Security Analyst
    drawer.change_status(S.IN_PROGRESS)
    drawer.expect_status_audited(S.OPEN, S.IN_PROGRESS, actor=USER_ACTOR)
    drawer.assign_to(ASSIGNEE)
    drawer.verify_allowed_actions(S.IN_PROGRESS)

    # 4. Add remediation notes and press Remediate
    drawer.remediate(REMEDIATION_NOTE)
    drawer.expect_status_audited(S.IN_PROGRESS, S.REMEDIATION_IN_PROGRESS)
    drawer.verify_allowed_actions(S.REMEDIATION_IN_PROGRESS)

    # 5. Wait for the system to complete remediation
    drawer.wait_for_remediation_to_complete()
    drawer.expect_remediation_note(REMEDIATION_NOTE)
    drawer.expect_was_remediated(True)
    drawer.verify_allowed_actions(S.AWAITING_USER_VERIFICATION)

    # 6. Resolve (the audit panel refreshes on user actions, so the system entry shows now too)
    drawer.change_status(S.RESOLVED)
    drawer.expect_status_audited(S.REMEDIATION_IN_PROGRESS, S.AWAITING_USER_VERIFICATION, actor=REMEDIATION_ENGINE_ACTOR)
    drawer.expect_status_audited(S.AWAITING_USER_VERIFICATION, S.RESOLVED, actor=USER_ACTOR)
    drawer.verify_allowed_actions(S.RESOLVED)

    # 7. Add the verification comment
    drawer.add_comment(RESOLUTION_COMMENT)

    # Reset Data runs in the `app` fixture teardown (also on failure).
