"""Facade that gives tests one entry point to every page object."""
from playwright.sync_api import Page

from pages.alerts_page import AlertsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.scans_page import ScansPage


class App:
    def __init__(self, page: Page):
        self.page = page
        self.login_page = LoginPage(page)
        self.header = Header(page)
        self.scans = ScansPage(page)
        self.alerts = AlertsPage(page)
