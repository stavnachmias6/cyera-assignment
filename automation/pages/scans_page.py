from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect

from config.settings import settings
from pages.base_page import BasePage
from utils.exceptions import ScanError


class ScansPage(BasePage):
    path = "/scans"

    @property
    def heading(self):
        return self.page.get_by_role("heading", name="Scan Activity")

    @property
    def start_scan_button(self):
        return self.page.get_by_role("button", name="Start new scan")

    @property
    def scan_rows(self):
        return self.page.locator("table tbody tr")

    @property
    def running_scans(self):
        return self.scan_rows.filter(has_text="Scanning In Progress")

    @property
    def empty_state(self):
        return self.page.get_by_text("No scans have been run yet")

    def go_to(self) -> "ScansPage":
        self.navigate_via_sidebar("Scan Activity")
        expect(self.heading).to_be_visible()
        return self

    def expect_no_scans(self) -> None:
        """After Reset Data the scan history is empty."""
        self.open()
        expect(self.empty_state).to_be_visible()
        expect(self.scan_rows).to_have_count(0)
        self.log.info("Verified: no scans exist (clean state)")

    def start_scan_and_wait(self) -> None:
        """Start a new scan and wait until it is listed as Completed."""
        expect(self.start_scan_button).to_be_enabled()
        scans_before = self.scan_rows.count()
        self.log.info("Starting a new scan (%d scans listed before)", scans_before)
        try:
            self.start_scan_button.click()
            expect(self.scan_rows).to_have_count(scans_before + 1, timeout=settings.scan_timeout_ms)
            expect(self.running_scans).to_have_count(0, timeout=settings.scan_timeout_ms)
        except (AssertionError, PlaywrightError) as exc:
            self.log.error("Scan did not complete: %s", exc)
            raise ScanError("New scan did not complete in time") from exc
        self.log.info("Scan completed")
