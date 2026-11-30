from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from codeintel.models.git import ChangeType, FileChange, GitCommit
from codeintel.models.impact import ChangeImpact
from codeintel.models.risk import RiskTier
from codeintel.risk.engine import CommitRiskEngine
from codeintel.web.app import create_app

FIXTURE_REPO_PATH = Path(__file__).parent / "fixtures" / "sample_repo"


def make_test_commit(h: str, msg: str, files: list[str], lines_add: int, lines_del: int) -> GitCommit:
    return GitCommit(
        hash=h,
        author_name="Alice",
        author_email="alice@test.com",
        timestamp=1700000000,
        message=msg,
        lines_added=lines_add,
        lines_deleted=lines_del,
        files_changed=len(files),
        changes=[
            FileChange(
                file_path=fp,
                change_type=ChangeType.MODIFIED,
                lines_added=lines_add // max(1, len(files)),
                lines_deleted=lines_del // max(1, len(files)),
                modified_line_ranges=[(1, 10)]
            )
            for fp in files
        ]
    )


class TestCommitRiskEngine:
    """Test suite for predictive commit risk evaluation and web portal API."""

    def test_low_risk_commit_evaluation(self):
        engine = CommitRiskEngine()
        commit = make_test_commit("c101", "docs: update install notes", ["docs/setup.md"], lines_add=5, lines_del=1)
        impact = ChangeImpact(
            commit_hash="c101",
            files_changed_count=1,
            symbols_changed_count=0,
            directly_affected_count=0,
            indirectly_affected_count=0,
            impact_radius=0,
            changed_files=["docs/setup.md"]
        )

        report = engine.evaluate_commit(commit, impact=impact, author_commit_count=20)
        assert report.risk_score < 40.0
        assert report.risk_tier in (RiskTier.LOW, RiskTier.MEDIUM)
        assert len(report.recommendations) > 0

    def test_high_risk_commit_evaluation(self):
        engine = CommitRiskEngine()
        commit = make_test_commit(
            "c999",
            "fix: refactor payments core engine and dispatchers",
            ["src/payment.py", "src/auth.py", "src/db.py", "src/api.py", "src/notify.py", "src/queue.py"],
            lines_add=650,
            lines_del=200
        )
        impact = ChangeImpact(
            commit_hash="c999",
            files_changed_count=6,
            symbols_changed_count=10,
            directly_affected_count=8,
            indirectly_affected_count=15,
            impact_radius=23,
            changed_files=["src/payment.py", "src/auth.py"],
            critical_components=["payment.process_charge", "auth.verify"]
        )

        report = engine.evaluate_commit(commit, impact=impact, author_commit_count=1)
        assert report.risk_score >= 50.0
        assert report.risk_tier in (RiskTier.HIGH, RiskTier.CRITICAL)

        factor_names = {f.name for f in report.top_risk_factors}
        assert "CRITICAL_BLAST_RADIUS" in factor_names or "ELEVATED_BLAST_RADIUS" in factor_names
        assert "MASSIVE_CHURN" in factor_names or "HIGH_CHURN" in factor_names

    def test_repository_risk_summary(self):
        engine = CommitRiskEngine()
        commits = [
            make_test_commit("h1", "fix bug", ["src/a.py"], 20, 5),
            make_test_commit("h2", "add feature", ["src/b.py", "src/c.py"], 550, 100),
            make_test_commit("h3", "style tweak", ["src/a.py"], 2, 2)
        ]
        summary = engine.evaluate_repository_commits(commits)
        assert summary.total_commits_evaluated == 3
        assert summary.average_risk_score > 0.0
        assert summary.risk_distribution[RiskTier.LOW.value] >= 0

    def test_web_portal_endpoints(self):
        app = create_app(str(FIXTURE_REPO_PATH))
        route_map = {r.path: r.endpoint for r in app.routes if hasattr(r, "path")}

        # GET /
        resp_home = route_map["/"]()
        assert resp_home.status_code == 200
        assert "CodeIntel" in resp_home.body.decode("utf-8")

        # GET /api/overview
        resp_overview = route_map["/api/overview"]()
        assert "total_files" in resp_overview
        assert "health_score" in resp_overview
        assert resp_overview["health_score"] > 0

        # GET /api/zombies
        resp_zombies = route_map["/api/zombies"]()
        assert "potential_zombies_count" in resp_zombies

        # GET /api/quality
        resp_quality = route_map["/api/quality"]()
        assert "total_issues" in resp_quality

        # GET /api/graph
        resp_graph = route_map["/api/graph"]()
        assert "summary" in resp_graph

        # GET /api/risk
        resp_risk = route_map["/api/risk"]()
        assert "available" in resp_risk

        # GET /api/commits
        resp_commits = route_map["/api/commits"]()
        assert "is_git" in resp_commits

        # GET /api/risk/working-tree
        resp_wt = route_map["/api/risk/working-tree"]()
        assert "has_changes" in resp_wt

    def test_working_tree_risk_evaluation(self):
        engine = CommitRiskEngine()
        wt_commit = make_test_commit("WORKING_TREE", "Uncommitted working tree changes", ["src/core.py"], lines_add=45, lines_del=10)
        report = engine.evaluate_working_tree(wt_commit)
        assert report.is_working_tree is True
        assert report.commit_hash == "WORKING_TREE"
        assert report.risk_score >= 0.0
        assert report.blast_radius >= 0
        assert len(report.remediation_checklist) > 0

    def test_non_git_baseline_evaluation(self):
        engine = CommitRiskEngine()
        baseline_commit = make_test_commit("BASELINE", "Initial codebase baseline snapshot (10 files)", ["a.py", "b.py"], lines_add=200, lines_del=0)
        summary = engine.evaluate_repository_commits(
            commits=[],
            working_tree_commit=baseline_commit,
            is_git_repository=False
        )
        assert summary.total_commits_evaluated == 0
        assert summary.average_risk_score > 0.0
        assert summary.is_git_repository is False
        assert summary.working_tree_risk is not None
        assert summary.working_tree_risk.commit_hash == "BASELINE"
