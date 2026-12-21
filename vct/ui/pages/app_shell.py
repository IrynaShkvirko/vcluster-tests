from playwright.sync_api import Page


class AppShell:
    """The parts of every logged-in page: sidebar, page heading, user menu."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.sidebar = page.get_by_role("navigation")
        self.heading = page.get_by_role("heading", level=1)

    def go_to(self, link: str) -> None:
        self.sidebar.get_by_role("link", name=link, exact=True).click()

    def logout(self, user_display_name: str) -> None:
        # The user menu button is named after the user ("<initials> <name> <email>").
        self.sidebar.get_by_role("button", name=user_display_name).click()
        self.page.get_by_role("button", name="Logout").click()
