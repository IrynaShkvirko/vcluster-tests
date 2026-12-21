from playwright.sync_api import Page

# Title of the built-in `vcluster-pro-template` in the template picker.
VCLUSTER_TEMPLATE_TITLE = "Virtual Cluster Template"


class CreateClusterPage:
    """Two steps: pick a template, then fill the Basics form."""

    def __init__(self, page: Page) -> None:
        self.page = page
        main = page.get_by_role("main")
        self.display_name = main.get_by_role("textbox", name="Display name")
        self.cluster_id = main.get_by_role("textbox", name="Cluster ID")
        self.submit = main.get_by_role("button", name="Create Cluster")

    def select_template(self, title: str) -> "CreateClusterPage":
        templates = self.page.get_by_role("list", name="Templates")
        templates.get_by_role("listitem", name=title, exact=True).get_by_role(
            "button", name="Select Template"
        ).click()
        return self

    def select_control_plane_cluster(self, name: str = "Local Cluster") -> "CreateClusterPage":
        # Not preselected even when it's the only option; Create stays disabled until chosen.
        self.page.get_by_role("listbox", name="Control Plane Clusters").get_by_role(
            "option", name=name
        ).click()
        return self

    def create(self, display_name: str, cluster_id: str) -> None:
        self.display_name.fill(display_name)
        self.cluster_id.fill(cluster_id)
        self.select_control_plane_cluster()
        self.submit.click()
