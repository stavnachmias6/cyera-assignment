"""Alert details drawer: where all alert life-cycle actions happen.

Implemented as a component (not a page) because it overlays the Alerts page and is
shared by every flow (A, B, C).
"""
import re

from playwright.sync_api import Page, expect

from config.settings import settings
from utils.alert_status import REMEDIABLE_STATUSES, USER_TRANSITIONS, AlertStatus, status_from_label
from utils.logger import get_logger


class AlertDrawer:
    STATUS_DROPDOWN = "Change alert status"
    ASSIGNEE_DROPDOWN = "Assign alert"

    def __init__(self, page: Page, alert_name: str):
        self.page = page
        self.alert_name = alert_name
        self.log = get_logger("AlertDrawer")
        self.root = page.get_by_role("dialog", name=alert_name, exact=True)

    # ---------- locators ----------

    @property
    def status_field(self):
        # Management section is first; its "Status" field = label div + value (dropdown or read-only box).
        return self.root.locator("xpath=.//div[div[normalize-space(.)='Status']]").first

    @property
    def status_value(self):
        return self.status_field.locator(":scope > div").nth(1)

    @property
    def status_dropdown(self):
        return self.root.get_by_role("button", name=self.STATUS_DROPDOWN)

    @property
    def assignee_dropdown(self):
        return self.root.get_by_role("button", name=self.ASSIGNEE_DROPDOWN)

    @property
    def remediate_button(self):
        return self.root.get_by_role("button", name="Remediate", exact=True)

    @property
    def remediation_note_input(self):
        return self.root.get_by_label("Remediation note")

    @property
    def comment_input(self):
        return self.root.get_by_label("Comment message")

    @property
    def post_comment_button(self):
        return self.root.get_by_role("button", name="Post comment")

    @property
    def audit_log(self):
        return self.root.get_by_role("log", name="Alert audit log")

    def _section_toggle(self, section_id: str):
        return self.root.locator(f"button[aria-controls='section-{section_id}']")

    # ---------- generic helpers ----------

    def wait_until_open(self) -> None:
        expect(self.root).to_be_visible()

    def expand_section(self, section_id: str) -> None:
        toggle = self._section_toggle(section_id)
        if toggle.get_attribute("aria-expanded") != "true":
            self.log.debug("Expanding section '%s'", section_id)
            toggle.click()
        expect(toggle).to_have_attribute("aria-expanded", "true")

    def _select_option(self, dropdown_name: str, option_label: str) -> None:
        self.root.get_by_role("button", name=dropdown_name).click()
        listbox = self.page.get_by_role("listbox", name=dropdown_name)
        listbox.get_by_role("option", name=option_label, exact=True).click()
        expect(listbox).to_be_hidden()

    # ---------- status ----------

    def expect_status(self, status: AlertStatus, timeout: int | None = None) -> None:
        expect(self.status_value).to_have_text(status.label, timeout=timeout or settings.default_timeout_ms)

    def current_status(self) -> AlertStatus:
        return status_from_label(self.status_value.inner_text())

    def offered_transitions(self) -> set[AlertStatus]:
        """Statuses the dropdown offers to move to (excluding the current one)."""
        current = self.current_status()
        if self.status_dropdown.count() == 0 or self.status_dropdown.is_disabled():
            return set()
        self.status_dropdown.click()
        listbox = self.page.get_by_role("listbox", name=self.STATUS_DROPDOWN)
        expect(listbox).to_be_visible()
        labels = listbox.get_by_role("option").all_inner_texts()
        # Close by toggling the trigger: Escape would also close the whole drawer.
        self.status_dropdown.click()
        expect(listbox).to_be_hidden()
        return {status_from_label(label) for label in labels} - {current}

    def change_status(self, target: AlertStatus) -> None:
        self.log.info("Changing status of '%s': %s -> %s", self.alert_name, self.current_status(), target)
        self._select_option(self.STATUS_DROPDOWN, target.label)
        self.expect_status(target)

    def verify_allowed_actions(self, status: AlertStatus) -> None:
        """At `status`: the UI offers exactly the allowed transitions, and Remediate only when allowed."""
        self.expect_status(status)
        offered = self.offered_transitions()
        expected = USER_TRANSITIONS[status]
        self.log.info(
            "At '%s' the UI offers %s (expected %s)",
            status, sorted(s.label for s in offered), sorted(s.label for s in expected),
        )
        assert offered == expected, (
            f"At status '{status}', expected transitions {sorted(s.label for s in expected)} "
            f"but the UI offered {sorted(s.label for s in offered)}"
        )
        self.expand_section("remediation")
        if status in REMEDIABLE_STATUSES:
            expect(self.remediate_button).to_be_enabled()
        else:
            expect(self.remediate_button).to_be_disabled()

    # ---------- assignment ----------

    def assign_to(self, assignee: str) -> None:
        self.log.info("Assigning '%s' to %s", self.alert_name, assignee)
        previous = self.assignee_dropdown.inner_text().strip()
        self._select_option(self.ASSIGNEE_DROPDOWN, assignee)
        expect(self.assignee_dropdown).to_have_text(assignee)
        self.expect_audit_entry("Assignee", previous, assignee)

    # ---------- remediation ----------

    def remediate(self, note: str) -> None:
        self.log.info("Remediating '%s' with note: %r", self.alert_name, note)
        self.expand_section("remediation")
        self.remediation_note_input.fill(note)
        self.remediate_button.click()
        self.expect_status(AlertStatus.REMEDIATION_IN_PROGRESS)

    def wait_for_remediation_to_complete(self) -> None:
        """The system finishes remediation in 10-120 s; the drawer polls the API every 2 s."""
        self.log.info(
            "Waiting up to %ds for remediation of '%s' to complete",
            settings.remediation_timeout_ms // 1000, self.alert_name,
        )
        self.expect_status(AlertStatus.AWAITING_USER_VERIFICATION, timeout=settings.remediation_timeout_ms)
        self.log.info("Remediation completed")

    @property
    def was_remediated_badge(self):
        return self.root.locator("xpath=.//div[div[normalize-space(.)='Was Remediated']]/span").first

    def expect_was_remediated(self, remediated: bool) -> None:
        expected = "Yes" if remediated else "No"
        self.log.info("Verifying 'Was Remediated' is %s", expected)
        expect(self.was_remediated_badge).to_have_text(expected)

    def expect_remediation_note(self, note: str) -> None:
        self.expand_section("remediation")
        expect(self.root.get_by_text(note, exact=True)).to_be_visible()

    # ---------- comments ----------

    def add_comment(self, message: str) -> None:
        self.log.info("Adding comment to '%s': %r", self.alert_name, message)
        self.comment_input.fill(message)
        self.post_comment_button.click()
        expect(self.comment_input).to_have_value("")
        expect(self.root.get_by_text(message, exact=True)).to_be_visible()

    # ---------- audit trail ----------

    def expect_audit_entry(self, field: str, from_value: str, to_value: str, actor: str | None = None) -> None:
        """Assert the audit log has an entry '<field>: <from> → <to>' (optionally by `actor`)."""
        pattern = rf"{re.escape(field)}:\s*{re.escape(from_value)}\s*→\s*{re.escape(to_value)}\s*$"
        entries = self.audit_log.locator(":scope > div").filter(has_text=re.compile(pattern))
        if actor:
            entries = entries.filter(has_text=actor)
        expect(entries.first).to_be_visible()

    def expect_status_audited(self, from_status: AlertStatus, to_status: AlertStatus, actor: str | None = None) -> None:
        self.log.info("Verifying audit trail records %s -> %s", from_status, to_status)
        self.expect_audit_entry("Status", from_status.audit_value, to_status.audit_value, actor)
