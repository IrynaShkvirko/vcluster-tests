import pytest

from framework.api import schema

pytestmark = pytest.mark.unit

V1 = "management.loft.sh/v1"


def project(**spec: object) -> dict[str, object]:
    return {"apiVersion": V1, "kind": "Project", "metadata": {"name": "p"}, "spec": spec}


def test_valid_project_passes() -> None:
    schema.validate(project(displayName="Team A", members=[]))


def test_wrong_type_fails_with_its_path() -> None:
    with pytest.raises(schema.SchemaError, match=r"\$\.spec\.displayName: 5 is not of type"):
        schema.validate(project(displayName=5))


def test_list_items_are_checked() -> None:
    body = {"apiVersion": V1, "kind": "ProjectList", "items": [project(), project(displayName=5)]}
    with pytest.raises(schema.SchemaError, match=r"\$\.items\[1\]\.spec\.displayName"):
        schema.validate(body)


@pytest.mark.parametrize(
    "body",
    [
        None,
        "text",
        {"kind": "Status", "apiVersion": "v1", "code": 404},
        {"kind": "Version", "apiVersion": "version.loft.sh"},
        {"kind": "NoSuchKind", "apiVersion": V1},
    ],
)
def test_other_bodies_are_ignored(body: object) -> None:
    schema.validate(body)


def test_known_deviation_tolerated_unless_strict() -> None:
    body = {"apiVersion": V1, "kind": "ProjectList", "items": [project(allowedMachines=None)]}
    schema.validate(body)
    with pytest.raises(schema.SchemaError, match="allowedMachines"):
        schema.validate(body, strict=True)


def test_known_deviation_does_not_hide_other_errors() -> None:
    with pytest.raises(schema.SchemaError, match="displayName") as err:
        schema.validate(project(allowedMachines=None, displayName=5))
    assert "allowedMachines" not in str(err.value)


def test_extract_keeps_management_kinds_and_their_refs() -> None:
    ref = {"$ref": "#/components/schemas/Spec"}
    spec = {
        "components": {
            "schemas": {
                "Thing": {
                    "description": "doc",
                    "properties": {"spec": ref},
                    "x-kubernetes-group-version-kind": [
                        {"group": "management.loft.sh", "version": "v1", "kind": "Thing"}
                    ],
                },
                "Spec": {"properties": {"description": {"type": "string", "description": "doc"}}},
                "Other": {
                    "x-kubernetes-group-version-kind": [
                        {"group": "storage.loft.sh", "version": "v1", "kind": "Other"}
                    ]
                },
            }
        }
    }
    snapshot = schema.extract(spec, "1.0")
    assert snapshot["kinds"] == {"Thing": "Thing"}
    assert set(snapshot["schemas"]) == {"Thing", "Spec"}
    assert "description" not in snapshot["schemas"]["Thing"]
    # a property *named* description survives; only its doc string goes
    assert snapshot["schemas"]["Spec"]["properties"]["description"] == {"type": "string"}
