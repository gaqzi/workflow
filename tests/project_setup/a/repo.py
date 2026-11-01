"""A project repo as an install finds it: what bd init left, plus whatever a test changes."""
import os
import shutil
import subprocess

from project_setup.a.beads_init import bd_init_claude_md, bd_init_settings

TEXT, ABSENT, FIFO, DIRECTORY = "text", "absent", "fifo", "directory"


def _replace(path):
    """Clears the way for a different kind of entry at path."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


class RepoBuilder:
    def __init__(self):
        self._claude_md = (TEXT, bd_init_claude_md())
        self._claude_md_mode = 0o644
        self._settings = (TEXT, bd_init_settings())
        self._steps = []
        self._root_mode = None

    def with_claude_md(self, text):
        self._claude_md = (TEXT, text)
        return self

    def without_claude_md(self):
        self._claude_md = (ABSENT, None)
        return self

    def with_claude_md_mode(self, mode):
        self._claude_md_mode = mode
        return self

    def with_claude_md_directory(self):
        self._claude_md = (DIRECTORY, None)
        return self

    def with_read_only_claude_md(self):
        return self.with_claude_md_mode(0o444)

    def with_settings(self, text):
        self._settings = (TEXT, text)
        return self

    def without_settings(self):
        self._settings = (ABSENT, None)
        return self

    def with_fifo_settings(self):
        self._settings = (FIFO, None)
        return self

    def with_script_dir(self):
        self._steps.append(lambda root: (root / "script").mkdir(exist_ok=True))
        return self

    def with_symlink(self, relative, target):
        def link(root):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            _replace(path)
            path.symlink_to(target)
        self._steps.append(link)
        return self

    def with_committed_install(self):
        """Installed at the current release with areas api and web, then git init and one commit."""
        def install_and_commit(root):
            from project_setup.installer import install_with_areas  # installer imports this package
            install_with_areas(root)
            for argv in (
                ["init", "-q"],
                ["add", "-A"],
                ["-c", "user.name=Test Author", "-c", "user.email=author@example.com",
                 "-c", "commit.gpgsign=false", "commit", "-q", "-m", "install"],
            ):
                subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True)
        self._steps.append(install_and_commit)
        return self

    def with_read_only_root(self):
        self._root_mode = 0o555
        return self

    def build(self, root):
        """Creates the repo at root, which the caller owns; returns root."""
        (root / ".beads").mkdir(parents=True)
        (root / ".claude").mkdir()
        self._write(root / "CLAUDE.md", *self._claude_md, mode=self._claude_md_mode)
        self._write(root / ".claude" / "settings.json", *self._settings)
        for step in self._steps:
            step(root)
        os.chmod(root, self._root_mode or 0o755)
        return root

    @staticmethod
    def _write(path, kind, text, mode=None):
        writers = {
            TEXT: lambda: (path.write_text(text), path.chmod(mode or 0o644)),
            ABSENT: lambda: None,
            FIFO: lambda: os.mkfifo(path),
            DIRECTORY: lambda: path.mkdir(),
        }
        writers[kind]()


def repo():
    return RepoBuilder()
