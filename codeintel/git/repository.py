import difflib
from pathlib import Path
from typing import Any, List, Optional
from dulwich import porcelain
from dulwich.repo import Repo

from codeintel.git.diff import parse_unified_diff
from codeintel.git.history import create_pseudo_commit, extract_commit_data, is_source_file
from codeintel.models.git import ChangeType, FileChange, GitCommit, GitRepositoryState


class GitRepository:
    """Local Git repository inspector without external AI or network calls."""

    def __init__(self, repo_path: str | Path):
        self.root_path = Path(repo_path).resolve()
        self._repo: Optional[Repo] = None
        self._is_git = (self.root_path / ".git").is_dir()

    @property
    def is_git(self) -> bool:
        return self._is_git

    def _get_repo(self) -> Repo:
        if not self._is_git:
            raise ValueError(f"Path '{self.root_path}' is not a Git repository.")
        if self._repo is None:
            self._repo = Repo(str(self.root_path))
        return self._repo

    def get_current_branch(self) -> Optional[str]:
        """Determine active branch name or None if detached/empty."""
        if not self._is_git:
            return None
        head_path = self.root_path / ".git" / "HEAD"
        if head_path.is_file():
            try:
                head_text = head_path.read_text(encoding="utf-8", errors="ignore").strip()
                if head_text.startswith("ref: refs/heads/"):
                    return head_text[len("ref: refs/heads/"):]
                elif len(head_text) == 40:
                    return head_text[:8]
            except OSError:
                pass
        return None

    def get_commit_history(self, limit: int = 50) -> List[GitCommit]:
        """Fetch chronological commit history starting from HEAD."""
        if not self._is_git:
            return []

        commits: List[GitCommit] = []
        try:
            repo = self._get_repo()
            walker = repo.get_walker(max_entries=limit)
            for entry in walker:
                commit_data = extract_commit_data(repo, entry.commit.id)
                if commit_data:
                    commits.append(commit_data)
        except Exception:
            pass

        return commits

    def get_commit(self, commit_hash: str) -> Optional[GitCommit]:
        """Retrieve details and diff for a specific commit hash (or prefix)."""
        if not self._is_git:
            return None
        try:
            repo = self._get_repo()
            # If short hash, search objects or refs
            target_sha = commit_hash.encode("utf-8")
            if len(commit_hash) < 40:
                for entry in repo.get_walker():
                    sha_str = entry.commit.id.decode("utf-8")
                    if sha_str.startswith(commit_hash):
                        target_sha = entry.commit.id
                        break
            return extract_commit_data(repo, target_sha)
        except Exception:
            return None

    def get_repository_state(self, limit_history: int = 10) -> GitRepositoryState:
        """Query working-tree cleanliness, untracked files, and recent history."""
        if not self._is_git:
            return GitRepositoryState(
                is_git=False,
                branch=None,
                current_commit=None,
                is_dirty=False,
                untracked_files=[],
                total_commits=0,
                commits=[]
            )

        branch = self.get_current_branch()
        repo = self._get_repo()

        current_commit: Optional[str] = None
        try:
            head_bytes = repo.head()
            current_commit = head_bytes.decode("utf-8")
        except Exception:
            pass

        # Check status (untracked and modified)
        untracked: List[str] = []
        is_dirty = False
        try:
            status = porcelain.status(str(self.root_path))
            # status has .untracked, .staged, .unstaged
            untracked = [p.decode("utf-8", errors="replace") if isinstance(p, bytes) else str(p) for p in status.untracked]
            has_staged = bool(status.staged.get("add") or status.staged.get("modify") or status.staged.get("delete"))
            has_unstaged = bool(status.unstaged)
            is_dirty = has_staged or has_unstaged
        except Exception:
            pass

        all_commits = self.get_commit_history(limit=limit_history)

        return GitRepositoryState(
            is_git=True,
            branch=branch,
            current_commit=current_commit,
            is_dirty=is_dirty,
            untracked_files=untracked,
            total_commits=len(all_commits),
            commits=all_commits
        )

    def _get_tree_blob_bytes(self, repo: Repo, tree_id: bytes, rel_path: str) -> Optional[bytes]:
        try:
            norm = rel_path.replace("\\", "/").strip("/")
            parts = norm.split("/")
            curr_obj = repo[tree_id]
            for p in parts[:-1]:
                mode, sub_id = curr_obj[p.encode("utf-8")]
                curr_obj = repo[sub_id]
            mode, blob_id = curr_obj[parts[-1].encode("utf-8")]
            return repo[blob_id].data
        except Exception:
            return None

    def get_working_tree_diff(self) -> Optional[GitCommit]:
        """
        Inspect local uncommitted staged, unstaged, and untracked modifications,
        extracting them into a working-tree pseudo-commit for real-time risk analysis.
        Returns None if the working tree is clean.
        """
        if not self._is_git:
            return None

        try:
            repo = self._get_repo()
            status = porcelain.status(str(self.root_path))
        except Exception:
            return None

        staged_adds = [p.decode("utf-8", errors="replace") if isinstance(p, bytes) else str(p) for p in status.staged.get("add", [])]
        staged_modifies = [p.decode("utf-8", errors="replace") if isinstance(p, bytes) else str(p) for p in status.staged.get("modify", [])]
        staged_deletes = [p.decode("utf-8", errors="replace") if isinstance(p, bytes) else str(p) for p in status.staged.get("delete", [])]
        unstaged = [p.decode("utf-8", errors="replace") if isinstance(p, bytes) else str(p) for p in status.unstaged]
        untracked = [p.decode("utf-8", errors="replace") if isinstance(p, bytes) else str(p) for p in status.untracked]

        has_changes = bool(staged_adds or staged_modifies or staged_deletes or unstaged or untracked)
        if not has_changes:
            return None

        head_tree_id = None
        try:
            head_sha = repo.head()
            head_tree_id = repo[head_sha].tree
        except Exception:
            head_tree_id = None

        all_diff_chunks: List[str] = []

        # 1. Process modified / deleted unstaged & staged files
        modified_or_deleted = set(staged_modifies + unstaged + staged_deletes)
        for rel_file in modified_or_deleted:
            full_path = self.root_path / rel_file
            norm_rel = rel_file.replace("\\", "/")

            old_bytes = self._get_tree_blob_bytes(repo, head_tree_id, norm_rel) if head_tree_id else None
            old_lines = old_bytes.decode("utf-8", errors="replace").splitlines(keepends=True) if old_bytes is not None else []

            if full_path.exists() and full_path.is_file():
                try:
                    new_text = full_path.read_text(encoding="utf-8", errors="replace")
                    new_lines = new_text.splitlines(keepends=True)
                except Exception:
                    new_lines = []

                udiff = list(difflib.unified_diff(
                    old_lines,
                    new_lines,
                    fromfile=f"a/{norm_rel}",
                    tofile=f"b/{norm_rel}"
                ))
                if udiff:
                    all_diff_chunks.append(f"diff --git a/{norm_rel} b/{norm_rel}\n" + "".join(udiff))
            else:
                # File deleted
                udiff = list(difflib.unified_diff(
                    old_lines,
                    [],
                    fromfile=f"a/{norm_rel}",
                    tofile="/dev/null"
                ))
                if udiff:
                    all_diff_chunks.append(f"diff --git a/{norm_rel} b/{norm_rel}\ndeleted file mode 100644\n" + "".join(udiff))

        # 2. Process added (staged adds + untracked source files)
        new_files = set(staged_adds + [u for u in untracked if is_source_file(u)])
        for rel_file in new_files:
            full_path = self.root_path / rel_file
            norm_rel = rel_file.replace("\\", "/")
            if full_path.exists() and full_path.is_file():
                try:
                    # Ignore massive files > 2MB
                    if full_path.stat().st_size > 2 * 1024 * 1024:
                        continue
                    new_text = full_path.read_text(encoding="utf-8", errors="replace")
                    new_lines = new_text.splitlines(keepends=True)
                    udiff = list(difflib.unified_diff(
                        [],
                        new_lines,
                        fromfile="/dev/null",
                        tofile=f"b/{norm_rel}"
                    ))
                    if udiff:
                        all_diff_chunks.append(f"diff --git a/{norm_rel} b/{norm_rel}\nnew file mode 100644\n" + "".join(udiff))
                except Exception:
                    pass

        raw_diff = "\n".join(all_diff_chunks)
        file_changes = parse_unified_diff(raw_diff)

        if not file_changes:
            return None

        return create_pseudo_commit(
            commit_hash="WORKING_TREE",
            message="Uncommitted working tree changes",
            file_changes=file_changes,
            author_name="Local Working Tree",
            author_email="local@working-tree"
        )

    @staticmethod
    def create_baseline_pseudo_commit(scan_result: Any) -> GitCommit:
        """
        Construct a baseline pseudo-commit representing the entire scanned codebase
        for repositories that do not use Git or have 0 commits.
        """
        file_changes: List[FileChange] = []
        files = getattr(scan_result, "files", [])

        for sf in files:
            lines = getattr(sf, "line_count", 0)
            rel_p = getattr(sf, "relative_path", "")
            if not rel_p:
                continue
            file_changes.append(FileChange(
                file_path=rel_p.replace("\\", "/"),
                change_type=ChangeType.ADDED,
                lines_added=lines,
                lines_deleted=0,
                modified_line_ranges=[(1, max(1, lines))],
                diff_text=""
            ))

        total_files = len(file_changes)
        return create_pseudo_commit(
            commit_hash="BASELINE",
            message=f"Initial codebase baseline snapshot ({total_files} files)",
            file_changes=file_changes,
            author_name="Local Baseline",
            author_email="baseline@codeintel"
        )
