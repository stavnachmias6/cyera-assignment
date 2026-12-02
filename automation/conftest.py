"""Shared fixtures and reporting hooks."""
import base64
import logging

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, expect

from config.settings import settings
from pages.app import App

log = logging.getLogger("dspm.conftest")


# ---------------------------------------------------------------- fixtures


@pytest.fixture(scope="session")
def base_url() -> str:
    """Overrides pytest-base-url so BASE_URL from the environment / .env drives page.goto()."""
    return settings.base_url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1440, "height": 900}}


@pytest.fixture(autouse=True)
def _default_timeouts(page: Page):
    page.set_default_timeout(settings.default_timeout_ms)
    expect.set_options(timeout=settings.default_timeout_ms)


@pytest.fixture
def app(page: Page) -> App:
    """A logged-in app. Teardown always resets the system with Reset Data, even if the test failed."""
    application = App(page)
    application.login_page.login(settings.username, settings.password)
    yield application

    log.info("Teardown: restoring the original state with Reset Data")
    try:
        if page.is_closed():
            raise RuntimeError("page was closed before teardown")
        application.header.reset_data()
        application.scans.expect_no_scans()  # proves the system is back to its original state
    except Exception as exc:  # noqa: BLE001 - log, then surface as a teardown error
        log.exception("Teardown Reset Data failed: %s", exc)
        raise


# ---------------------------------------------------------------- reporting hooks


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()

    if report.when == "call":
        if report.passed:
            log.info("PASSED: %s (%.1fs)", item.nodeid, report.duration)
        elif report.failed:
            log.error("FAILED: %s\n%s", item.nodeid, report.longreprtext)
            _attach_screenshot(item, report)
    elif report.failed:
        log.error("ERROR in %s of %s\n%s", report.when, item.nodeid, report.longreprtext)


def _attach_screenshot(item, report) -> None:
    """Embed a screenshot of the failing page into the pytest-html report."""
    page = item.funcargs.get("page")
    html_plugin = item.config.pluginmanager.getplugin("html")
    if page is None or html_plugin is None or page.is_closed():
        return
    try:
        png = page.screenshot(full_page=True)
    except PlaywrightError as exc:
        log.warning("Could not take failure screenshot: %s", exc)
        return
    extras = getattr(report, "extras", [])
    extras.append(html_plugin.extras.png(base64.b64encode(png).decode(), name="Failure screenshot"))
    report.extras = extras


def pytest_html_report_title(report):
    report.title = "DSPM Portal - UI Automation Report"
