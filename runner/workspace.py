"""The code of the projects and the work folder of every agent task (15.11.2026). Standard library only (git).

Layout under HUB_WORK_DIR (outside data/, same path inside and outside the runner, like the Claude folder):
    repos/<project>.git     the project's code, a bare repository with the branch main (made on first use)
    gitdirs/<task>.git      the git side of one task (owned by root, never mounted into a run)
    tasks/<task>/           the files of the task, owned by the run user: only the programmer's runs and the project's
                            tests after them see this folder (as /work)
    scratch/<run>/          a copy of it for a run of another role (tester, reviewer); deleted when the run ends, so
                            nothing such a run writes reaches the project or a later run

Safety: a run can change anything in its folder, but it never sees the task's git dir. Git's own settings and hooks
live there, where only the runner can reach them (core.hooksPath is switched off as well). A run can still make a
repository of its own inside its folder, and git reads such a repository's settings when it looks into it, filters and
other commands included. So every `.git` in the folder is removed before git works on it (`_drop_nested_git`). The runner commits after each run and pushes the task's branch to the
project. After the reviewer's ok main moves forward to the task's branch. Nothing else moves main and a project has
one task at a time (web/app/agents.take_next), so the branch is always ahead of it.
"""
import os
import re
import shutil
import stat
import subprocess
import time
import zipfile
from pathlib import Path

GIT = ["git", "-c", "core.hooksPath=/dev/null", "-c", "safe.directory=*", "-c", "user.name=Metope",
       "-c", "user.email=agents@metope.local", "-c", "commit.gpgsign=false", "-c", "core.fsmonitor=false"]
# What running the code leaves behind (first real run, 15.11.2026: __pycache__ ended up in the project). Written to the
# task's git dir on every commit; the project's own .gitignore counts in addition.
NEVER_COMMIT = (".hub-shots/", "__pycache__/", "*.pyc", ".pytest_cache/", ".mypy_cache/", "node_modules/", ".DS_Store",
                ".coverage", "coverage/", ".npm/", "target/", ".venv/",
                ".cargo-home/", ".pip-cache/", ".hub-cache/", ".rustup/", ".cargo/registry/", ".npm-cache/")
# New things too big to be a project's own work stay out as well: a tool a run downloaded into the folder (19.12.2026:
# 7 GB of compilers; saving the run's work failed on them). What the project already holds is never left out.
MAX_NEW_FILE = 50 * 1024 ** 2
MAX_NEW_FOLDER = 200 * 1024 ** 2   # a new folder at the top of the project, all its files together
GIT_SECONDS = 300             # one git command at most
TEST_SCRIPT = "hub-test.sh"   # the project's tests: the hub runs it after the programmer (runner.py, launcher.build_test_command)
MAX_IMPORT_FILES = 100_000    # files of an imported project's code (web/app/projectzip.py checks the same)
MAX_IMPORT_BYTES = 500 * 1024 ** 2
MAX_DIFF = 60000              # characters of a task's change that go to the hub (tester, reviewer, approval)
MAX_STAT = 4000


class Workspace:
    def __init__(self, base: str | Path):
        self.base = Path(base)

    def repo(self, project_id: int) -> Path:
        return self.base / "repos" / f"{int(project_id)}.git"

    def gitdir(self, task_id: int) -> Path:
        return self.base / "gitdirs" / f"{int(task_id)}.git"

    def tree(self, task_id: int) -> Path:
        return self.base / "tasks" / str(int(task_id))

    def _git(self, *args: str, git_dir: Path | None = None, work: Path | None = None,
             check: bool = True) -> subprocess.CompletedProcess:
        if work:
            self._drop_nested_git(work)
        where = ([f"--git-dir={git_dir}"] if git_dir else []) + ([f"--work-tree={work}"] if work else [])
        # errors="replace": a project's files need not be UTF-8 (a build's output in a diff broke every run, 17.12.2026)
        return subprocess.run([*GIT, *where, *args], capture_output=True, text=True, errors="replace", check=check,
                              timeout=GIT_SECONDS)

    @staticmethod
    def _unlock(git_dir: Path) -> None:
        """Take away the lock a killed git left behind (out of memory, a restart): it would block every later commit of
        the task (19.12.2026). Only one older than any git may run here (the time limit in _git)."""
        lock = git_dir / "index.lock"
        try:
            if time.time() - lock.lstat().st_mtime > GIT_SECONDS:
                lock.unlink()
        except FileNotFoundError:
            pass

    def _git_head(self, *args: str, git_dir: Path, work: Path, limit: int) -> str:
        """The first `limit` characters of a git command's output, read without holding all of it (a change can be
        hundreds of MB; the Pi has 1 GB)."""
        where = [f"--git-dir={git_dir}", f"--work-tree={work}"]
        with subprocess.Popen([*GIT, *where, *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                              errors="replace") as git:
            text = git.stdout.read(limit + 1)
            git.kill()
        return text

    @staticmethod
    def _drop_nested_git(tree: Path) -> None:
        """Remove everything called `.git` in a task's folder, at any depth, without following links. The runner runs
        as root, so nothing a run wrote may configure git. Fails closed: if a folder can not be read or an entry not
        removed, the error goes up and git does not run."""
        def unreadable(problem: OSError):
            raise problem

        if not os.path.isdir(tree):
            return
        for folder, dirs, names in os.walk(tree, onerror=unreadable):
            for name in [n for n in (*dirs, *names) if n.lower() == ".git"]:
                path = os.path.join(folder, name)
                if os.path.isdir(path) and not os.path.islink(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
            dirs[:] = [d for d in dirs if d.lower() != ".git"]

    def ensure_repo(self, project_id: int) -> Path:
        """The project's repository; a new one starts with an empty first commit on main."""
        repo = self.repo(project_id)
        if not (repo / "HEAD").is_file():
            repo.parent.mkdir(parents=True, exist_ok=True)
            self._git("init", "-q", "--bare", "-b", "main", str(repo))
            tree = subprocess.run([*GIT, f"--git-dir={repo}", "mktree"], input="", capture_output=True, text=True,
                                  check=True).stdout.strip()
            commit = self._git("commit-tree", tree, "-m", "Start", git_dir=repo).stdout.strip()
            self._git("update-ref", "refs/heads/main", commit, git_dir=repo)
        return repo

    def prepare(self, task_id: int, project_id: int, branch: str) -> Path:
        """The task's folder on its branch: made from main the first time, kept between the rounds."""
        repo, git_dir, tree = self.ensure_repo(project_id), self.gitdir(task_id), self.tree(task_id)
        if not (git_dir / "HEAD").is_file():
            git_dir.parent.mkdir(parents=True, exist_ok=True)
            self._git("init", "-q", "--bare", str(git_dir))
            self._git("config", "core.bare", "false", git_dir=git_dir)
            self._git("remote", "add", "origin", str(repo), git_dir=git_dir)
            self._git("fetch", "-q", "origin", git_dir=git_dir)
            tree.mkdir(parents=True, exist_ok=True)
            remote = self._git("rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}", git_dir=git_dir,
                               check=False).returncode == 0
            self._git("checkout", "-q", "-B", branch, f"origin/{branch}" if remote else "origin/main",
                      git_dir=git_dir, work=tree)
        tree.mkdir(parents=True, exist_ok=True)
        self._unlock(git_dir)
        return tree

    def copy(self, run_id: int) -> Path:
        return self.base / "scratch" / str(int(run_id))

    def scratch(self, task_id: int, run_id: int) -> Path:
        """A copy of the task's folder for one run that must not change it. Links stay links (never followed, they
        could point anywhere on the server); pipes and other special files, and screenshots of earlier runs, stay out."""
        source, target = self.tree(task_id), self.copy(run_id)
        self.drop_scratch(run_id)

        def left_out(folder: str, names: list[str]) -> set[str]:
            out = {n for n in names if n.lower() == ".git" or (folder == str(source) and n == ".hub-shots")}
            for name in names:
                path = os.path.join(folder, name)
                if not (os.path.islink(path) or os.path.isfile(path) or os.path.isdir(path)):
                    out.add(name)
            return out

        shutil.copytree(source, target, symlinks=True, ignore=left_out)
        return target

    def drop_scratch(self, run_id: int) -> None:
        shutil.rmtree(self.copy(run_id), ignore_errors=True)

    def clear_scratch(self) -> None:
        shutil.rmtree(self.base / "scratch", ignore_errors=True)

    def _too_big(self, git_dir: Path, tree: Path) -> list[str]:
        """What is new in the folder and too big to be committed (MAX_NEW_FILE, MAX_NEW_FOLDER), as paths in it."""
        skip = {name.rstrip("/") for name in NEVER_COMMIT if name.endswith("/")}
        known = set(self._git("ls-files", "-z", git_dir=git_dir, work=tree).stdout.split("\0"))
        tops = {name.split("/", 1)[0] for name in known}
        files, sums = [], {}
        for root, folders, names in os.walk(tree, followlinks=False):
            folders[:] = [f for f in folders if f not in skip]
            for name in names:
                path = os.path.relpath(os.path.join(root, name), tree)
                try:
                    info = os.lstat(os.path.join(root, name))
                except OSError:
                    continue
                if not stat.S_ISREG(info.st_mode) or path in known or "\n" in path:
                    continue
                if info.st_size > MAX_NEW_FILE:
                    files.append(path)
                top = path.split("/", 1)[0]
                if "/" in path and top not in tops:
                    sums[top] = sums.get(top, 0) + info.st_size
        big = sorted(top for top, size in sums.items() if size > MAX_NEW_FOLDER)
        return big + sorted(f for f in files if f.split("/", 1)[0] not in big)

    def commit(self, task_id: int, branch: str, message: str, left_out: list | None = None) -> bool:
        """Commit what the run changed and push the branch to the project. False if nothing changed. `left_out` gets
        the names of what was too big (_too_big)."""
        git_dir, tree = self.gitdir(task_id), self.tree(task_id)
        self._unlock(git_dir)
        (git_dir / "info").mkdir(exist_ok=True)              # outside the folder: a run can not change it
        exclude = git_dir / "info" / "exclude"
        exclude.write_text("\n".join(NEVER_COMMIT) + "\n")
        big = self._too_big(git_dir, tree)
        if left_out is not None:
            left_out += big
        never = git_dir / "info" / "never"
        never.write_text("\n".join(NEVER_COMMIT) + "\n")
        with exclude.open("a") as file:
            file.writelines("/" + re.sub(r"([\\*?\[\] ])", r"\\\1", name) + "\n" for name in big)
        self._git("add", "-A", git_dir=git_dir, work=tree)
        # Caches committed before this list existed stay tracked otherwise (15.11.2026); only what the list names.
        tracked = self._git("ls-files", "-z", "-c", "-i", f"--exclude-from={never}", git_dir=git_dir,
                            work=tree).stdout.split("\0")
        if any(tracked):
            self._git("rm", "-q", "-r", "--cached", "--", *[t for t in tracked if t], git_dir=git_dir, work=tree)
        if self._git("diff", "--cached", "--quiet", git_dir=git_dir, work=tree, check=False).returncode == 0:
            return False
        self._git("commit", "-q", "-m", message, git_dir=git_dir, work=tree)
        self._git("push", "-q", "origin", f"HEAD:refs/heads/{branch}", git_dir=git_dir)
        return True

    def diff(self, task_id: int) -> tuple[str, str]:
        """(stat, patch) of what the task changed against main: the files with their +/- lines and the change itself
        (cut to MAX_STAT / MAX_DIFF characters). The tester, the reviewer and the approval read it."""
        git_dir, tree = self.gitdir(task_id), self.tree(task_id)
        self._git("fetch", "-q", "origin", git_dir=git_dir)
        base = ["diff", "--no-color", "--no-ext-diff", "-M", "origin/main...HEAD"]
        stat = self._git_head(*base[:-1], "--stat=120", base[-1], git_dir=git_dir, work=tree, limit=MAX_STAT)
        patch = self._git_head(*base, git_dir=git_dir, work=tree, limit=MAX_DIFF)
        cut = lambda text, n: text if len(text) <= n else text[:n] + "\n[... cut]\n"
        return cut(stat, MAX_STAT), cut(patch, MAX_DIFF)

    def has_tests(self, task_id: int) -> bool:
        script = self.tree(task_id) / TEST_SCRIPT
        return script.is_file() and not script.is_symlink()

    def reset(self, task_id: int) -> None:
        """Back to the last commit after the tests ran: files they changed or left behind go (what NEVER_COMMIT names,
        such as node_modules, stays for the next round)."""
        git_dir, tree = self.gitdir(task_id), self.tree(task_id)
        self._git("checkout", "-q", "--", ".", git_dir=git_dir, work=tree, check=False)
        self._git("clean", "-q", "-f", "-d", git_dir=git_dir, work=tree, check=False)

    def archive(self, project_id: int, ref: str) -> bytes:
        """A ZIP of the project's code at `ref` ("main" or a task's branch "agent/task-N"). ValueError for another ref or
        a branch that is not there (yet)."""
        if ref != "main" and not re.fullmatch(r"agent/task-[0-9]{1,9}", ref):
            raise ValueError("ref")
        repo = self.repo(int(project_id))
        if not repo.is_dir() or self._git("rev-parse", "--verify", "-q", f"refs/heads/{ref}", git_dir=repo,
                                          check=False).returncode:
            raise ValueError("no such branch")
        done = subprocess.run([*GIT, f"--git-dir={repo}", "archive", "--format=zip", f"refs/heads/{ref}"],
                              capture_output=True, check=True, timeout=GIT_SECONDS)
        return done.stdout

    def merge(self, project_id: int, branch: str) -> bool:
        """Bring the approved branch into main, forward only. False if main is not behind it (nothing changes)."""
        repo = self.ensure_repo(project_id)
        if self._git("rev-parse", "--verify", "-q", f"refs/heads/{branch}", git_dir=repo, check=False).returncode:
            return True                                    # the agents committed nothing: nothing to merge
        if self._git("merge-base", "--is-ancestor", "refs/heads/main", f"refs/heads/{branch}", git_dir=repo,
                     check=False).returncode:
            return False
        self._git("update-ref", "refs/heads/main", f"refs/heads/{branch}", git_dir=repo)
        return True

    def import_code(self, project_id: int, archive: Path) -> bool:
        """The `code/` entries of the ZIP of an imported project become the first commit on main of its repository. The ZIP
        comes from somebody else and the runner is root: names must stay inside, no links, nothing under a `.git`, limits
        on the number and size; the files are written as plain files (no modes, no filters or hooks of the project), into a
        folder of their own that goes again. False if the code is not usable (nothing changes then)."""
        repo = self.ensure_repo(project_id)
        tree = self.base / "imports" / f"{int(project_id)}-{os.getpid()}"
        index = tree.with_name(tree.name + ".index")
        shutil.rmtree(tree, ignore_errors=True)
        tree.mkdir(parents=True, mode=0o700)
        try:
            total = 0
            with zipfile.ZipFile(archive) as source:
                entries = [i for i in source.infolist() if i.filename.startswith("code/") and not i.is_dir()]
                if len(entries) > MAX_IMPORT_FILES:
                    return False
                for info in entries:
                    name = info.filename[len("code/"):]
                    parts = name.split("/")
                    total += info.file_size
                    if (total > MAX_IMPORT_BYTES or not name or name.startswith("/") or "\\" in name or info.flag_bits & 1
                            or any(p in ("", ".", "..") or p.lower() == ".git" or any(ord(c) < 32 for c in p) for p in parts)
                            or stat.S_ISLNK(info.external_attr >> 16)):
                        return False
                    target = tree.joinpath(*parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    written = 0
                    with source.open(info) as data, open(target, "xb") as out:   # "x": never over a file that is there
                        while block := data.read(1 << 20):
                            written += len(block)
                            if written > info.file_size:
                                return False
                            out.write(block)
            env = {**os.environ, "GIT_DIR": str(repo), "GIT_WORK_TREE": str(tree), "GIT_INDEX_FILE": str(index)}

            def git(*args: str) -> str:
                return subprocess.run([*GIT, *args], env=env, cwd=tree, capture_output=True, text=True, check=True,
                                      timeout=GIT_SECONDS).stdout.strip()
            git("add", "-A", "--force")
            commit = git("commit-tree", git("write-tree"), "-p", "refs/heads/main", "-m", "Imported project")
            git("update-ref", "refs/heads/main", commit)
            return True
        except (OSError, zipfile.BadZipFile, subprocess.SubprocessError):
            return False
        finally:
            shutil.rmtree(tree, ignore_errors=True)
            index.unlink(missing_ok=True)

    def remove(self, task_id: int) -> bool:
        """The task is over: its folder and its git side go (the branch stays in the project's repository). True
        if nothing of them is left."""
        return self._delete(self.tree(task_id), self.gitdir(task_id))

    def remove_project(self, project_id: int) -> bool:
        """The project was deleted: its code repository goes for good. True if nothing of it is left."""
        return self._delete(self.repo(project_id))

    @staticmethod
    def _delete(*paths: Path) -> bool:
        for path in paths:
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)
        return not any(path.exists() for path in paths)
