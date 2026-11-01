"""A project repo as an install finds it: what bd init left, plus whatever a test changes."""
import json
import os
import shutil
import subprocess

from project_setup.a.beads_init import bd_init_claude_md, bd_init_settings

TEXT, ABSENT, FIFO, DIRECTORY = "text", "absent", "fifo", "directory"

MANAGED_FILES = (
    "script/context", "script/decisions", ".beads/PRIME.md", "CLAUDE.md",
    ".beads/workflow-project-areas.json", ".beads/workflow-project-setup.json",
)
LONG_AGO = 1_000_000_000


def _age_managed_files(root):
    """Sets every managed file's mtime to a fixed old time, so a rewrite shows in mtime_ns."""
    for relative in MANAGED_FILES:
        if (root / relative).exists():
            os.utime(root / relative, (LONG_AGO, LONG_AGO))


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
            # installer.py imports project_setup.a at load, so a top-level import here is circular
            from project_setup.installer import install_with_areas
            installed = install_with_areas(root)
            if installed.exit_code != 0:
                raise RuntimeError(f"install exited {installed.exit_code}: {installed.output}")
            env = {
                **os.environ,
                "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_COUNT": "3",
                "GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "Test Author",
                "GIT_CONFIG_KEY_1": "user.email", "GIT_CONFIG_VALUE_1": "author@example.com",
                "GIT_CONFIG_KEY_2": "commit.gpgsign", "GIT_CONFIG_VALUE_2": "false",
            }
            for argv in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "install"]):
                subprocess.run(["git", *argv], cwd=root, env=env, check=True, capture_output=True)
            _age_managed_files(root)
        self._steps.append(install_and_commit)
        return self

    def with_stamped_release(self, name):
        """After the install, the stamp names another release."""
        def restamp(root):
            path = root / ".beads" / "workflow-project-setup.json"
            stamp = json.loads(path.read_text())
            stamp["release"] = name
            path.write_text(json.dumps(stamp, indent=2) + "\n")
            _age_managed_files(root)
        self._steps.append(restamp)
        return self

    def without_stamp(self):
        """After the install, the stamp file is gone."""
        self._steps.append(lambda root: (root / ".beads" / "workflow-project-setup.json").unlink())
        return self

    def _with_stamp(self, make):
        def place(root):
            path = root / ".beads" / "workflow-project-setup.json"
            _replace(path)
            make(path)
        self._steps.append(place)
        return self

    def with_fifo_stamp(self):
        """The stamp is a FIFO, so reading it blocks."""
        return self._with_stamp(os.mkfifo)

    def with_stamp_directory(self):
        return self._with_stamp(lambda path: path.mkdir())

    def with_read_only_stamp(self):
        """The stamp is a readable file this user cannot write."""
        return self._with_stamp(lambda path: (path.write_text("{}\n"), path.chmod(0o444)))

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
