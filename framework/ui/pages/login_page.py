from playwright.sync_api import Page


class LoginPage:
    PATH = "/login"

    def __init__(self, page: Page) -> None:
        self.page = page
        # The visible <label>s are not associated with the inputs (no for/id), so
        # get_by_label() finds nothing; the inputs' accessible names are their placeholders.
        self.username = page.get_by_role("textbox", name="name@company.tld")
        self.password = page.get_by_role("textbox", name="*************")
        self.sign_in = page.get_by_role("button", name="Sign in")
        self.error = page.get_by_role("alert")

    def open(self) -> "LoginPage":
        self.page.goto(self.PATH)
        return self

    def login(self, username: str, password: str) -> None:
        self.username.fill(username)
        self.password.fill(password)
        self.sign_in.click()
