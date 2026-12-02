import re
from collections.abc import Iterable

from playwright.sync_api import Locator, expect

from pages.base_page import BasePage
from pages.components.alert_drawer import AlertDrawer
from utils.alert_status import AlertStatus
from utils.exceptions import AlertNotFoundError

# Column positions in the "Alerts list" table (1-based for :nth-child).
_COL_STATUS = 4
_COL_AUTO_REMEDIATE = 5


def _as_tuple(status: AlertStatus | Iterable[AlertStatus]) -> tuple[AlertStatus, ...]:
    return (status,) if isinstance(status, AlertStatus) else tuple(status)


class AlertsPage(BasePage):
    path = "/alerts"

    @property
    def heading(self):
        return self.page.get_by_role("heading", name="Security Alerts")

    @property
    def table(self):
        return self.page.get_by_role("table", name="Alerts list")

    @property
    def rows(self):
        return self.table.locator("tbody tr")

    def go_to(self) -> "AlertsPage":
        self.navigate_via_sidebar("Alerts")
        expect(self.heading).to_be_visible()
        expect(self.table).to_be_visible()
        return self

    def rows_matching(self, status: AlertStatus | Iterable[AlertStatus], auto_remediate: bool) -> Locator:
        """Table rows whose Status cell is one of `status` and whose Auto Remediate cell matches exactly."""
        statuses = _as_tuple(status)
        status_regex = re.compile(rf"^({'|'.join(re.escape(s.label) for s in statuses)})$")
        auto_text = "ON" if auto_remediate else "OFF"
        return self.rows.filter(
            has=self.page.locator(f"td:nth-child({_COL_STATUS})", has_text=status_regex)
        ).filter(
            has=self.page.locator(f"td:nth-child({_COL_AUTO_REMEDIATE})", has_text=re.compile(rf"^{auto_text}$"))
        )

    def open_first_alert(self, status: AlertStatus | Iterable[AlertStatus], auto_remediate: bool) -> AlertDrawer:
        """Open the first alert with (one of) the given status(es) / auto-remediate setting in the drawer."""
        status_desc = " or ".join(f"'{s.label}'" for s in _as_tuple(status))
        auto_desc = "ON" if auto_remediate else "OFF"
        matches = self.rows_matching(status, auto_remediate)
        count = matches.count()
        self.log.info("Found %d alert(s) with status %s and Auto Remediate %s", count, status_desc, auto_desc)
        if count == 0:
            raise AlertNotFoundError(
                f"No alert with status {status_desc} and Auto Remediate {auto_desc} in the alerts table"
            )
        row = matches.first
        name = row.locator("td").first.locator("div").first.inner_text().strip()
        self.log.info("Opening alert '%s'", name)
        row.click()
        drawer = AlertDrawer(self.page, name)
        drawer.wait_until_open()
        return drawer
