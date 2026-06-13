from __future__ import annotations

import json
import typing as t

import pytest

from meltano.core.plugin.singer.catalog import SelectedNode, SelectionType
from meltano.core.plugin.singer.tap import SingerTap
from meltano.core.select_service import SelectService

if t.TYPE_CHECKING:
    from sqlalchemy.orm.session import Session

    from meltano.core.project import Project


@pytest.mark.asyncio
@pytest.mark.usefixtures("tap")
async def test_select_service_list_all(
    project: Project,
    session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalog = {
        "streams": [
            {
                "stream": "users",
                "tap_stream_id": "users",
                "metadata": [
                    {"breadcrumb": [], "metadata": {"selected": True}},
                ],
                "schema": {
                    "properties": {
                        "id": {"type": "integer"},
                    },
                },
            },
        ],
    }
    extractor = "tap-mock"
    service = SelectService(project, extractor)

    async def mock_run_discovery(tap, plugin_invoker, catalog_path) -> None:  # noqa: ARG001
        with catalog_path.open("w") as catalog_file:
            json.dump(catalog, catalog_file)

    # Mock tap's run_discovery method
    monkeypatch.setattr(
        SingerTap,
        "run_discovery",
        mock_run_discovery,
    )

    list_all = await service.list_all(session, refresh=False)
    assert list_all.streams == {
        SelectedNode(
            key="users",
            selection=SelectionType.SELECTED,
        ),
    }
    assert list_all.properties == {
        "users": {
            SelectedNode(
                key="id",
                selection=SelectionType.AUTOMATIC,
            ),
        },
    }

    # Update the catalog to include a new property
    catalog["streams"][0]["schema"]["properties"]["name"] = {"type": "string"}

    # Without refreshing the catalog, the new property should not be included
    list_all = await service.list_all(session, refresh=False)
    assert list_all.properties == {
        "users": {
            SelectedNode(
                key="id",
                selection=SelectionType.AUTOMATIC,
            ),
        },
    }

    # Refreshing the catalog should include the new property
    list_all = await service.list_all(session, refresh=True)
    assert list_all.properties == {
        "users": {
            SelectedNode(
                key="id",
                selection=SelectionType.AUTOMATIC,
            ),
            SelectedNode(
                key="name",
                selection=SelectionType.AUTOMATIC,
            ),
        },
    }


@pytest.mark.usefixtures("tap")
def test_select_service_clear(project: Project) -> None:
    extractor = "tap-mock"
    service = SelectService(project, extractor)

    # Check if there are any initial select patterns (should be default "*.*")
    initial_patterns = service.current_select[:]
    assert initial_patterns == ["*.*"]

    # Add some select patterns
    service.update("users", "*", exclude=False)
    service.update("posts", "id", exclude=False)
    service.update("posts", "secret", exclude=True)

    # Verify patterns were added (should replace default)
    expected_patterns = ["users.*", "posts.id", "!posts.secret"]
    assert service.current_select == expected_patterns

    # Clear all patterns
    service.clear()

    # Verify all custom patterns were removed and we're back to default
    assert service.current_select == ["*.*"]


@pytest.mark.usefixtures("tap")
def test_select_service_add_idempotent(project: Project) -> None:
    """Adding the same select pattern twice should only store it once."""
    extractor = "tap-mock"
    service = SelectService(project, extractor)

    # Clear to start fresh
    service.clear()

    # Add the same pattern twice
    service.update("users", "id", exclude=False)
    service.update("users", "id", exclude=False)

    # Should only appear once
    assert service.current_select == ["users.id"]

    # Add the same exclude pattern twice
    service.update("users", "secret", exclude=True)
    service.update("users", "secret", exclude=True)

    assert service.current_select == ["users.id", "!users.secret"]


@pytest.mark.usefixtures("tap")
def test_select_service_add_preserves_order(project: Project) -> None:
    """Adding different patterns should preserve existing order."""
    extractor = "tap-mock"
    service = SelectService(project, extractor)

    # Clear to start fresh
    service.clear()

    service.update("users", "id", exclude=False)
    service.update("posts", "*", exclude=False)
    service.update("tags", "name", exclude=True)

    assert service.current_select == ["users.id", "posts.*", "!tags.name"]

    # Re-adding an existing pattern should not change order
    service.update("users", "id", exclude=False)
    assert service.current_select == ["users.id", "posts.*", "!tags.name"]


@pytest.mark.usefixtures("tap")
def test_select_service_remove_exact_match(project: Project) -> None:
    """Removing a pattern should only remove the exact match."""
    extractor = "tap-mock"
    service = SelectService(project, extractor)

    # Clear to start fresh
    service.clear()

    # Add both include and exclude patterns for the same stream.property
    service.update("users", "id", exclude=False)
    service.update("users", "id", exclude=True)
    service.update("posts", "*", exclude=False)

    assert service.current_select == ["users.id", "!users.id", "posts.*"]

    # Remove only the include pattern (users.id), exclude (!users.id) stays
    service.update("users", "id", exclude=False, remove=True)

    assert service.current_select == ["!users.id", "posts.*"]


@pytest.mark.usefixtures("tap")
def test_select_service_remove_nonexistent(project: Project) -> None:
    """Removing a pattern that doesn't exist should not raise an error."""
    extractor = "tap-mock"
    service = SelectService(project, extractor)

    # Clear to start fresh
    service.clear()

    service.update("users", "id", exclude=False)

    # Remove a pattern that was never added — should not raise
    service.update("posts", "id", exclude=False, remove=True)

    assert service.current_select == ["users.id"]
