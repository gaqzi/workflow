"""The pages directory: the one place that touches the disk."""

import os
import tempfile
from pathlib import Path


class PageStore:
    def __init__(self, directory):
        self._directory = Path(directory)

    def page_names(self):
        if not self._directory.is_dir():
            return []
        return [entry.name for entry in self._directory.iterdir()]

    def write_page(self, name, text):
        """Write to a temp file in the directory, then rename it over `name`."""
        self._directory.mkdir(parents=True, exist_ok=True)
        handle, temp = tempfile.mkstemp(dir=self._directory, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as temp_file:
                temp_file.write(text)
            os.replace(temp, self._directory / name)
        except BaseException:
            Path(temp).unlink(missing_ok=True)
            raise
