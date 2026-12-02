"""Top header component: present on every authenticated page."""
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, expect

from utils.exceptions import ResetDataError
from utils.logger import get_logger


class Header:
    RESET_DIALOG_TITLE = "Reset environment to defaults"

    def __init__(self, page: Page):
        self.page = page
        self.log = get_logger("Header")
        self.root = page.locator("header").first

    @property
    def reset_button(self):
        return self.root.get_by_role("button", name="Reset environment")

    @property
    def reset_dialog(self):
        return self.page.get_by_role("dialog", name=self.RESET_DIALOG_TITLE)

    def reset_data(self) -> None:
        """Reset the environment through the UI (Reset data -> type RESET -> confirm)."""
        self.log.info("Resetting data via the 'Reset data' dialog")
        try:
            # Start from a clean page: an open drawer/modal overlays the header and blocks the click.
            self.page.goto("/scans")
            self.reset_button.click()
            dialog = self.reset_dialog
            expect(dialog).to_be_visible()
            confirm = dialog.get_by_role("button", name="Reset environment")
            expect(confirm).to_be_disabled()  # guarded until RESET is typed
            dialog.get_by_label("Type RESET to confirm").fill("RESET")
            # The app reloads the page once the reset succeeds.
            with self.page.expect_navigation():
                confirm.click()
            expect(dialog).to_be_hidden()
        except (AssertionError, PlaywrightError) as exc:
            self.log.error("Reset Data failed: %s", exc)
            raise ResetDataError("Reset Data did not complete") from exc
        self.log.info("Reset Data completed")
