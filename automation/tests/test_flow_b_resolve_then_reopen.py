"""Flow B - Resolve without remediation, then reopen.

Open -> In Progress -> Resolved -> Reopened -> In Progress
"""
import pytest

from pages.app import App
from utils.alert_status import AlertStatus as S
from utils.test_data import USER_ACTOR


@pytest.mark.flow_b
def test_flow_b_resolve_without_remediation_then_reopen(app: App):
    # 1. Start a new scan
    app.scans.go_to().start_scan_and_wait()

    # 2. Find an alert in status Open with Auto Remediate OFF
    drawer = app.alerts.go_to().open_first_alert(status=S.OPEN, auto_remediate=False)
    drawer.verify_allowed_actions(S.OPEN)

    # 3. Open -> In Progress
    drawer.change_status(S.IN_PROGRESS)
    drawer.expect_status_audited(S.OPEN, S.IN_PROGRESS, actor=USER_ACTOR)
    drawer.verify_allowed_actions(S.IN_PROGRESS)

    # 4. In Progress -> Resolved directly (Remediate is available but deliberately not used)
    drawer.change_status(S.RESOLVED)
    drawer.expect_status_audited(S.IN_PROGRESS, S.RESOLVED, actor=USER_ACTOR)
    drawer.expect_was_remediated(False)
    drawer.verify_allowed_actions(S.RESOLVED)

    # 5. Resolved -> Reopened
    drawer.change_status(S.REOPENED)
    drawer.expect_status_audited(S.RESOLVED, S.REOPENED, actor=USER_ACTOR)
    drawer.verify_allowed_actions(S.REOPENED)

    # 6. Reopened -> In Progress
    drawer.change_status(S.IN_PROGRESS)
    drawer.expect_status_audited(S.REOPENED, S.IN_PROGRESS, actor=USER_ACTOR)
    drawer.verify_allowed_actions(S.IN_PROGRESS)
    drawer.expect_was_remediated(False)

    # Reset Data runs in the `app` fixture teardown (also on failure).
