from playwright.sync_api import Page


class ClusterDetailsPage:
    def __init__(self, page: Page, cluster_id: str, project: str = "default") -> None:
        self.page = page
        self.path = f"/projects/{project}/vclusters/{cluster_id}"
        self.cluster_id = cluster_id
        main = page.get_by_role("main")
        self.heading = main.get_by_role("heading", level=1)
        self.status = main.get_by_role("status").first
        self.more_actions = main.get_by_role("button", name="More actions").first

    def open(self) -> "ClusterDetailsPage":
        self.page.goto(self.path)
        return self

    def delete(self) -> None:
        self.more_actions.click()
        self.page.get_by_role("menuitem", name="Delete").click()
        dialog = self.page.get_by_role("dialog", name=f"Delete cluster: {self.cluster_id}")
        dialog.get_by_role("button", name="Delete").click()
