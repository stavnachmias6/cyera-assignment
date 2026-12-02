"""Flow C - Auto-remediation, then reopen.

Open -(system)-> Remediation In Progress -(system)-> Awaiting User Verification -> Reopened -> In Progress

The scan engine moves auto-remediate alerts out of "Open" within milliseconds of creating them,
so the UI never shows them as Open. That system transition is verified through the audit trail.
"""
import pytest

from pages.app import App
from utils.alert_status import AlertStatus as S
from utils.test_data import REMEDIATION_ENGINE_ACTOR, SCAN_ENGINE_ACTOR, USER_ACTOR


@pytest.mark.flow_c
@pytest.mark.slow
def test_flow_c_auto_remediation_then_reopen(app: App):
    # 1. Start a new scan
    app.scans.go_to().start_scan_and_wait()

    # 2. Find an alert with Auto Remediate ON (still Open, or already picked up by the system)
    drawer = app.alerts.go_to().open_first_alert(
        status=(S.OPEN, S.REMEDIATION_IN_PROGRESS), auto_remediate=True
    )

    # The system moves it Open -> Remediation In Progress on its own
    drawer.expect_status(S.REMEDIATION_IN_PROGRESS)
    drawer.expect_status_audited(S.OPEN, S.REMEDIATION_IN_PROGRESS, actor=SCAN_ENGINE_ACTOR)
    drawer.verify_allowed_actions(S.REMEDIATION_IN_PROGRESS)

    # 3. Wait until the system completes the remediation
    drawer.wait_for_remediation_to_complete()
    drawer.expect_was_remediated(True)
    drawer.verify_allowed_actions(S.AWAITING_USER_VERIFICATION)

    # 4. Awaiting User Verification -> Reopened
    #    (the audit panel refreshes on user actions, so the system entry shows now too)
    drawer.change_status(S.REOPENED)
    drawer.expect_status_audited(
        S.REMEDIATION_IN_PROGRESS, S.AWAITING_USER_VERIFICATION, actor=REMEDIATION_ENGINE_ACTOR
    )
    drawer.expect_status_audited(S.AWAITING_USER_VERIFICATION, S.REOPENED, actor=USER_ACTOR)
    drawer.verify_allowed_actions(S.REOPENED)

    # 5. Reopened -> In Progress
    drawer.change_status(S.IN_PROGRESS)
    drawer.expect_status_audited(S.REOPENED, S.IN_PROGRESS, actor=USER_ACTOR)
    drawer.verify_allowed_actions(S.IN_PROGRESS)

    # Reset Data runs in the `app` fixture teardown (also on failure).
