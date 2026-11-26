"""All-or-nothing CSV updates for manually observed publication results."""

import csv
import io

from .creator_projects import ProjectDocument

METRICS = {"views", "likes", "comments", "average_watch_seconds"}


def import_results(document: ProjectDocument, csv_text: str) -> ProjectDocument:
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")), strict=True)
    headers = set(reader.fieldnames or [])
    if not headers.intersection({"publication_id", "title"}) or not headers.intersection(METRICS):
        raise ValueError("CSV needs publication_id or title, plus at least one result column")
    if headers - METRICS - {"publication_id", "title", "platform"}:
        raise ValueError("CSV contains an unknown column. Use the exported template.")
    updated = document.model_dump()
    seen = set()
    for index, row in enumerate(reader, 2):
        if index > 1001:
            raise ValueError("Import at most 1000 rows at once")
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Row {index} has the wrong number of columns")
        identifier, title = row.get("publication_id", "").strip(), row.get("title", "").strip()
        matches = [post for post in updated["publications"] if post["id"] == identifier] if identifier else [post for post in updated["publications"] if post["title"] == title]
        if len(matches) != 1:
            raise ValueError(f"Row {index} does not identify one publication in this project")
        post = matches[0]
        if post["id"] in seen:
            raise ValueError(f"Row {index} repeats a publication")
        seen.add(post["id"])
        for metric in METRICS:
            value = row.get(metric, "").strip()
            if not value:
                continue
            try:
                post[metric] = float(value) if metric == "average_watch_seconds" else int(value)
            except ValueError:
                raise ValueError(f"Row {index}: {metric} must be a nonnegative number") from None
    if not seen:
        raise ValueError("CSV contains no result rows")
    return ProjectDocument.model_validate(updated)
