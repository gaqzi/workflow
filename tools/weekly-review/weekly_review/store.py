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

    def read_text(self, name):
        return (self._directory / name).read_text(encoding="utf-8")

    def write_files(self, files):
        """Write each file to a temp file in the directory, then rename them all."""
        self._directory.mkdir(parents=True, exist_ok=True)
        temps = {}
        try:
            for name, text in files.items():
                handle, temp = tempfile.mkstemp(dir=self._directory, suffix=".tmp")
                temps[name] = temp
                with os.fdopen(handle, "w", encoding="utf-8") as temp_file:
                    temp_file.write(text)
            for name in list(temps):
                os.replace(temps[name], self._directory / name)
                del temps[name]
        except BaseException:
            for temp in temps.values():
                Path(temp).unlink(missing_ok=True)
            raise
