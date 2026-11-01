"""A task bead as `bd export` writes it."""
import copy

CLEAN = {
    "_type": "issue",
    "id": "rb-b1",
    "title": "Export one order",
    "description": "Write one order as JSON.",
    "status": "open",
    "priority": 2,
    "issue_type": "task",
    "owner": "owner@example.com",
    "created_at": "2026-11-01T09:00:00Z",
    "created_by": "Author",
    "updated_at": "2026-11-01T09:00:00Z",
    "labels": ["area:api"],
    "dependency_count": 0,
    "dependent_count": 0,
    "comment_count": 0,
}


class BeadBuilder:
    def __init__(self):
        self._record = copy.deepcopy(CLEAN)

    def _set(self, field, value):
        self._record[field] = value
        return self

    def with_id(self, id):
        return self._set("id", id)

    def with_title(self, title):
        return self._set("title", title)

    def with_description(self, description):
        return self._set("description", description)

    def with_design(self, design):
        return self._set("design", design)

    def with_acceptance_criteria(self, acceptance_criteria):
        return self._set("acceptance_criteria", acceptance_criteria)

    def with_notes(self, notes):
        return self._set("notes", notes)

    def with_status(self, status):
        return self._set("status", status)

    def with_labels(self, *labels):
        return self._set("labels", list(labels))

    def build(self):
        return copy.deepcopy(self._record)


def bead():
    return BeadBuilder()
