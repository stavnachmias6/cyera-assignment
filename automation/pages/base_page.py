"""Shared behaviour for all page objects."""
from playwright.sync_api import Page

from utils.logger import get_logger


class BasePage:
    path: str = "/"

    def __init__(self, page: Page):
        self.page = page
        self.log = get_logger(type(self).__name__)

    def open(self) -> None:
        """Navigate directly to this page's route (relative to the configured base URL)."""
        self.log.info("Navigating to %s", self.path)
        self.page.goto(self.path)

    def navigate_via_sidebar(self, link_name: str) -> None:
        """Navigate like a user does: through the sidebar."""
        self.log.info("Opening '%s' from the sidebar", link_name)
        nav = self.page.get_by_role("navigation", name="Main navigation")
        nav.get_by_role("link", name=link_name, exact=True).click()
