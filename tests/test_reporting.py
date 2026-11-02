import json
from pathlib import Path
from codeintel.service.orchestrator import AnalysisOrchestrator
from codeintel.reporting.explainer import Explainer, FindingExplanation
from codeintel.reporting.reporter import ReportGenerator


def test_explainer_zombie_and_quality():
    target = Path("tests/fixtures/sample_repo")
    orch = AnalysisOrchestrator()
    res = orch.analyze(target)

    # Test Zombie Explanation
    assert len(res.zombies.candidates) > 0
    candidate = res.zombies.candidates[0]
    z_expl = Explainer.explain_zombie(candidate)

    assert isinstance(z_expl, FindingExplanation)
    assert z_expl.category == "Zombie Code Detection"
    assert z_expl.target == candidate.symbol
    assert "potentially" in z_expl.what_detected.lower()
    assert "CAUTION" in z_expl.recommended_action
    assert len(z_expl.evidence_breakdown) > 0

    # Test Quality Explanation
    assert len(res.quality.issues) > 0
    issue = res.quality.issues[0]
    q_expl = Explainer.explain_quality_issue(issue)

    assert isinstance(q_expl, FindingExplanation)
    assert q_expl.category == "Static Code Quality Defect"
    assert q_expl.rule_or_algorithm != ""
    assert q_expl.recommended_action != ""

    # Test Commit Risk Explanation (since sample_repo is git)
    if res.commit_risk and res.commit_risk.commits:
        c_risk = res.commit_risk.commits[0]
        r_expl = Explainer.explain_commit_risk(c_risk)
        assert isinstance(r_expl, FindingExplanation)
        assert r_expl.category == "Predictive Commit Risk"


def test_report_generation(tmp_path):
    target = Path("tests/fixtures/sample_repo")
    orch = AnalysisOrchestrator()
    res = orch.analyze(target)

    html_file = tmp_path / "report.html"
    md_file = tmp_path / "report.md"
    json_file = tmp_path / "report.json"

    ReportGenerator.export_html_report(res, html_file)
    ReportGenerator.export_markdown_report(res, md_file)
    ReportGenerator.export_json_report(res, json_file)

    assert html_file.exists()
    html_content = html_file.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in html_content
    assert res.project_name in html_content
    assert "Zombie Code" in html_content

    assert md_file.exists()
    md_content = md_file.read_text(encoding="utf-8")
    assert f"# CodeIntel Analysis Report: {res.project_name}" in md_content

    assert json_file.exists()
    parsed_json = json.loads(json_file.read_text(encoding="utf-8"))
    assert parsed_json["project_name"] == res.project_name
    assert "scan" in parsed_json
