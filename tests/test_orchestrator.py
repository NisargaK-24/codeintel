import pytest
from pathlib import Path
from codeintel.service.orchestrator import (
    AnalysisOrchestrator,
    ComprehensiveAnalysisResult,
    AnalysisCancelledException,
)


def test_orchestrator_sample_repo_git():
    target = Path("tests/fixtures/sample_repo")
    orch = AnalysisOrchestrator()
    stages = []

    def on_progress(stage, pct, msg):
        stages.append((stage, pct))

    result = orch.analyze(target, progress_callback=on_progress)

    assert isinstance(result, ComprehensiveAnalysisResult)
    assert result.project_name == "sample_repo"
    assert len(result.scan.files) > 0
    assert result.graph_summary.total_nodes > 0
    assert result.graph_summary.call_edges_count > 0
    assert result.is_git is True
    assert result.git_state is not None
    assert len(result.git_state.commits) > 0
    assert result.commit_risk is not None
    assert result.health_score > 0
    assert len(stages) > 0
    assert result.executive_summary != ""


def test_orchestrator_non_git(tmp_path):
    # Create a simple python file in a non-git directory
    py_file = tmp_path / "hello.py"
    py_file.write_text("def hello():\n    return 'world'\n", encoding="utf-8")

    orch = AnalysisOrchestrator()
    result = orch.analyze(tmp_path)

    assert result.is_git is False
    assert "not found" in result.git_status_message.lower() or "not a git" in result.git_status_message.lower()
    assert result.head_impact is None
    assert result.commit_risk is None
    assert len(result.scan.files) == 1
    assert result.health_score >= 90.0


def test_orchestrator_non_git_baseline_risk(tmp_path):
    py_file = tmp_path / "app.py"
    py_file.write_text("def run():\n    return 42\n", encoding="utf-8")

    orch = AnalysisOrchestrator()
    result = orch.analyze(tmp_path, baseline_risk=True)

    assert result.is_git is False
    assert result.commit_risk is not None
    assert result.commit_risk.is_git_repository is False
    assert result.commit_risk.average_risk_score >= 0.0
    assert result.commit_risk.working_tree_risk is not None
    assert result.commit_risk.working_tree_risk.commit_hash == "BASELINE"


def test_orchestrator_cancellation():
    target = Path("tests/fixtures/sample_repo")
    orch = AnalysisOrchestrator()

    # Cancel immediately
    with pytest.raises(AnalysisCancelledException):
        orch.analyze(target, cancel_check=lambda: True)


def test_orchestrator_non_existent():
    orch = AnalysisOrchestrator()
    with pytest.raises(FileNotFoundError):
        orch.analyze("non_existent_folder_xyz_123")

