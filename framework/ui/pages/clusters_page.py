from playwright.sync_api import Page, expect


class ClustersPage:
    """Virtual clusters of a project; the landing page after login."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.heading = page.get_by_role("heading", name="Clusters", level=1)
        self.table = page.get_by_role("main").get_by_role("table")

    def expect_loaded(self) -> "ClustersPage":
        expect(self.heading).to_be_visible()
        return self
