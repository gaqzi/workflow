"""A bead as `bd export` writes it; the default is an open feedback bead."""

import copy

CLEAN = {
    "_type": "issue",
    "id": "wf-a1",
    "title": "Ask fewer",
    "status": "open",
    "priority": 2,
    "issue_type": "task",
    "created_at": "2026-11-02T09:00:00Z",
    "updated_at": "2026-11-02T09:00:00Z",
    "labels": ["feedback", "triage", "area:majordomo"],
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

    def with_status(self, status):
        return self._set("status", status)

    def with_created_at(self, created_at):
        return self._set("created_at", created_at)

    def with_updated_at(self, updated_at):
        return self._set("updated_at", updated_at)

    def with_closed_at(self, closed_at):
        return self._set("closed_at", closed_at)

    def with_issue_type(self, issue_type):
        return self._set("issue_type", issue_type)

    def with_labels(self, *labels):
        if not labels:
            # bd export omits the field for a bead with no labels
            self._record.pop("labels", None)
            return self
        return self._set("labels", list(labels))

    def without(self, field):
        self._record.pop(field, None)
        return self

    def closed(self):
        return self.with_status("closed")

    def awaiting_use(self):
        """wf-b1 "Commit freely", updated 2026-11-03: 20 days before NOW."""
        return (
            self.with_id("wf-b1")
            .with_title("Commit freely")
            .with_labels("awaiting-use")
            .with_created_at("2026-10-20T09:00:00Z")
            .with_updated_at("2026-11-03T00:00:00Z")
        )

    def build(self):
        return copy.deepcopy(self._record)


def bead():
    return BeadBuilder()
