import pytest

from src.creator_projects import ProjectDocument
from src.project_metrics import import_results


def project():
    return ProjectDocument(title="Demo", publications=[{"id": "demo-post", "title": "A crash, and a laugh", "views": 12}])


def test_import_quoted_titles_and_zero_without_erasing_blank_metrics():
    original = project()
    updated = import_results(original, 'title,views,likes,average_watch_seconds\n"A crash, and a laugh",,0,12.5\n')
    assert updated.publications[0].views == 12
    assert updated.publications[0].likes == 0
    assert updated.publications[0].average_watch_seconds == 12.5
    assert original.publications[0].likes is None


@pytest.mark.parametrize("rows", [
    "publication_id,views\nmissing,20\n",
    "publication_id,views\ndemo-post,-1\n",
    "publication_id,views\ndemo-post,20\ndemo-post,30\n",
    "publication_id,views\ndemo-post,1.2\n",
    "publication_id,average_watch_seconds\ndemo-post,NaN\n",
    "publication_id,views,unknown\ndemo-post,1,1\n",
    "publication_id,views\n",
    "publication_id,views\ndemo-post,20,extra\n",
])
def test_bad_import_is_atomic(rows):
    original = project()
    with pytest.raises(ValueError):
        import_results(original, rows)
    assert original.publications[0].views == 12
