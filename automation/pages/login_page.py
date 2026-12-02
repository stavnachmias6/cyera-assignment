from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect

from pages.base_page import BasePage
from utils.exceptions import LoginError


class LoginPage(BasePage):
    path = "/login"

    @property
    def username_input(self):
        # The field is labelled "Email Address" but accepts the username ("admin").
        return self.page.get_by_label("Email Address")

    @property
    def password_input(self):
        return self.page.get_by_label("Password")

    @property
    def sign_in_button(self):
        return self.page.get_by_role("button", name="Sign in")

    def login(self, username: str, password: str) -> None:
        self.log.info("Logging in as '%s'", username)
        self.open()
        self.username_input.fill(username)
        self.password_input.fill(password)
        self.sign_in_button.click()
        try:
            # The authenticated shell always shows the Sign out button.
            expect(self.page.get_by_role("button", name="Sign out")).to_be_visible()
        except (AssertionError, PlaywrightError) as exc:
            self.log.error("Login failed for '%s': %s", username, exc)
            raise LoginError(f"Login as '{username}' did not reach the app") from exc
        self.log.info("Logged in successfully")
