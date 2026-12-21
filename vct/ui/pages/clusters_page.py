from playwright.sync_api import Locator, Page, expect

# The UI shows the API's "Ready" phase as "Running".
UI_STATUS_READY = "Running"


class ClustersPage:
    """Virtual clusters of a project; the landing page after login."""

    def __init__(self, page: Page, project: str = "default") -> None:
        self.page = page
        self.path = f"/projects/{project}/vclusters"
        self.heading = page.get_by_role("heading", name="Clusters", level=1)
        self.table = page.get_by_role("main").get_by_role("table")
        # .first: an empty table shows a second "Create Cluster" button inside it.
        self.create_button = (
            page.get_by_role("main").get_by_role("button", name="Create Cluster").first
        )

    def open(self) -> "ClustersPage":
        self.page.goto(self.path)
        return self.expect_loaded()

    def expect_loaded(self) -> "ClustersPage":
        expect(self.heading).to_be_visible()
        return self

    def row(self, display_name: str) -> Locator:
        return self.table.get_by_role("row").filter(
            has=self.page.get_by_role("link", name=display_name, exact=True)
        )

    def status(self, display_name: str) -> Locator:
        return self.row(display_name).get_by_role("status")
