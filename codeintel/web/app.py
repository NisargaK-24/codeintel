from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import uvicorn

from codeintel.git.repository import GitRepository
from codeintel.graph.dependency_graph import DependencyGraph
from codeintel.graph.graph_analyzer import GraphAnalyzer
from codeintel.impact.analyzer import ImpactAnalyzer
from codeintel.ml.risk_model import CommitRiskModel
from codeintel.parser.analyzer import CodeAnalyzer
from codeintel.quality.analyzer import QualityAnalyzer
from codeintel.risk.engine import CommitRiskEngine
from codeintel.scanner.scanner import RepositoryScanner
from codeintel.zombie.detector import ZombieDetector


def create_app(repo_path: str = ".") -> FastAPI:
    """Create and configure the CodeIntel FastAPI application for a repository."""
    app = FastAPI(
        title="CodeIntel Intelligence Portal",
        description="Local Code Intelligence, Zombie Code Detection, and Predictive Commit Risk Analysis",
        version="0.1.0"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    root = Path(repo_path).resolve()
    _cache: Dict[str, Any] = {}

    def get_analysis_data(target_path: Optional[str] = None) -> Dict[str, Any]:
        """Lazy load and cache repository analysis for given path."""
        target = Path(target_path).resolve() if target_path else root
        cache_key = str(target)
        if cache_key in _cache:
            return _cache[cache_key]

        scanner = RepositoryScanner()
        scan_res = scanner.scan(target)

        analyzer = CodeAnalyzer()
        code_index = analyzer.analyze_repository(target, scan_res)

        dep_graph = DependencyGraph()
        dep_graph.build_from_index(code_index)
        graph_analyzer = GraphAnalyzer(dep_graph)

        file_mtimes = {f.relative_path: f.modified_at for f in scan_res.files}
        zombie_detector = ZombieDetector()
        zombie_report = zombie_detector.analyze(code_index, graph_analyzer, file_mtimes)

        quality_analyzer = QualityAnalyzer()
        quality_report = quality_analyzer.analyze(code_index, target)

        git_repo = GitRepository(target)
        git_state = git_repo.get_repository_state(limit_history=15) if git_repo.is_git else None

        # Risk Analysis
        risk_summary = None
        impact_analyzer = ImpactAnalyzer(code_index, graph_analyzer)
        if git_repo.is_git:
            working_tree_commit = git_repo.get_working_tree_diff()
            commits = git_state.commits if git_state else []
            ml_model = CommitRiskModel()
            if len(commits) >= 5:
                ml_model.train_on_commits(commits)
            risk_engine = CommitRiskEngine(ml_model)
            risk_summary = risk_engine.evaluate_repository_commits(
                commits=commits,
                impact_analyzer=impact_analyzer,
                code_index=code_index,
                quality_report=quality_report,
                working_tree_commit=working_tree_commit,
                is_git_repository=True
            )
        else:
            baseline_commit = GitRepository.create_baseline_pseudo_commit(scan_res)
            risk_engine = CommitRiskEngine()
            risk_summary = risk_engine.evaluate_repository_commits(
                commits=[],
                impact_analyzer=impact_analyzer,
                code_index=code_index,
                quality_report=quality_report,
                working_tree_commit=baseline_commit,
                is_git_repository=False
            )

        data = {
            "root": str(target),
            "scan": scan_res,
            "index": code_index,
            "graph": dep_graph,
            "graph_analyzer": graph_analyzer,
            "zombies": zombie_report,
            "quality": quality_report,
            "git": git_state,
            "risk": risk_summary
        }
        _cache[cache_key] = data
        return data

    @app.get("/", response_class=HTMLResponse)
    def serve_dashboard():
        html_file = Path(__file__).parent / "static" / "index.html"
        if not html_file.exists():
            return HTMLResponse("<h1>CodeIntel Web Portal</h1><p>UI assets not found.</p>", status_code=404)
        return HTMLResponse(html_file.read_text(encoding="utf-8"))

    @app.get("/api/scan")
    def get_scan(path: Optional[str] = None):
        target = Path(path).resolve() if path else root
        scanner = RepositoryScanner()
        res = scanner.scan(target)
        return res.model_dump()

    @app.get("/api/analyze")
    def get_full_analysis(path: Optional[str] = None):
        d = get_analysis_data(path)
        scan_res = d["scan"]
        index = d["index"]
        quality_rep = d["quality"]
        zombies_rep = d["zombies"]
        risk_sum = d["risk"]

        total_issues = quality_rep.total_issues
        high_issues = quality_rep.high_severity_count
        zombie_count = zombies_rep.potential_zombies_count
        files_count = max(1, len(index.files))

        penalty = (high_issues * 3.0 + (total_issues - high_issues) * 0.5 + zombie_count * 1.5) / files_count
        health_score = max(10.0, min(100.0, round(100.0 - penalty, 1)))

        overview = {
            "repository_path": d["root"],
            "total_files": len(scan_res.files),
            "total_lines": scan_res.repository.total_lines,
            "languages": scan_res.repository.languages,
            "parsed_files": len(index.files),
            "health_score": health_score,
            "classes_count": len(index.classes),
            "functions_count": len(index.functions),
            "methods_count": len(index.methods),
            "interfaces_count": len(index.interfaces),
            "imports_count": len(index.imports),
            "resolved_imports": index.resolved_imports_count,
            "unresolved_imports": index.unresolved_imports_count,
            "calls_count": len(index.calls),
            "potential_zombies_count": zombies_rep.potential_zombies_count,
            "quality_issues_count": total_issues,
            "average_complexity": quality_rep.average_complexity,
            "max_complexity": quality_rep.max_complexity,
            "average_risk_score": risk_sum.average_risk_score if risk_sum else None,
            "language_stats": index.language_stats,
            "unsupported_languages": index.unsupported_languages
        }

        graph_summary = d["graph"].get_summary().model_dump()
        graph_summary["cycles_count"] = graph_summary.get("cyclic_dependencies_count", 0)
        analyzer: GraphAnalyzer = d["graph_analyzer"]
        top_fan_in = analyzer.get_top_central_hubs(code_index=index, limit=25)
        visual_data = analyzer.get_visual_subgraph(code_index=index, max_nodes=25)

        return {
            "overview": overview,
            "zombies": zombies_rep.model_dump(),
            "quality": quality_rep.model_dump(),
            "graph": {
                "summary": graph_summary,
                "top_fan_in_nodes": top_fan_in,
                "nodes": visual_data["nodes"],
                "edges": visual_data["edges"],
                "module_nodes": visual_data.get("module_nodes", []),
                "module_edges": visual_data.get("module_edges", [])
            },
            "risk": {
                "available": bool(risk_sum),
                "data": risk_sum.model_dump() if risk_sum else None
            }
        }

    @app.get("/api/overview")
    def get_overview(path: Optional[str] = None):
        d = get_analysis_data(path)
        scan_res = d["scan"]
        index = d["index"]
        quality_rep = d["quality"]
        zombies_rep = d["zombies"]
        risk_sum = d["risk"]

        # Health score calculation (0 to 100)
        total_issues = quality_rep.total_issues
        high_issues = quality_rep.high_severity_count
        zombie_count = zombies_rep.potential_zombies_count
        files_count = max(1, len(index.files))

        penalty = (high_issues * 3.0 + (total_issues - high_issues) * 0.5 + zombie_count * 1.5) / files_count
        health_score = max(10.0, min(100.0, round(100.0 - penalty, 1)))

        return {
            "repository_path": d["root"],
            "total_files": len(scan_res.files),
            "total_lines": scan_res.repository.total_lines,
            "languages": scan_res.repository.languages,
            "parsed_files": len(index.files),
            "health_score": health_score,
            "classes_count": len(index.classes),
            "functions_count": len(index.functions),
            "methods_count": len(index.methods),
            "interfaces_count": len(index.interfaces),
            "imports_count": len(index.imports),
            "resolved_imports": index.resolved_imports_count,
            "unresolved_imports": index.unresolved_imports_count,
            "calls_count": len(index.calls),
            "potential_zombies_count": zombies_rep.potential_zombies_count,
            "quality_issues_count": total_issues,
            "average_complexity": quality_rep.average_complexity,
            "max_complexity": quality_rep.max_complexity,
            "average_risk_score": risk_sum.average_risk_score if risk_sum else None,
            "language_stats": index.language_stats,
            "unsupported_languages": index.unsupported_languages
        }

    @app.get("/api/zombies")
    def get_zombies(path: Optional[str] = None):
        d = get_analysis_data(path)
        rep = d["zombies"]
        return rep.model_dump()

    @app.get("/api/quality")
    def get_quality(path: Optional[str] = None):
        d = get_analysis_data(path)
        rep = d["quality"]
        return rep.model_dump()

    @app.get("/api/graph")
    def get_graph(path: Optional[str] = None):
        d = get_analysis_data(path)
        summary = d["graph"].get_summary().model_dump()
        summary["cycles_count"] = summary.get("cyclic_dependencies_count", 0)
        analyzer: GraphAnalyzer = d["graph_analyzer"]
        top_fan_in = analyzer.get_top_central_hubs(code_index=d["index"], limit=25)
        visual_data = analyzer.get_visual_subgraph(code_index=d["index"], max_nodes=25)
        return {
            "summary": summary,
            "top_fan_in_nodes": top_fan_in,
            "nodes": visual_data["nodes"],
            "edges": visual_data["edges"],
            "module_nodes": visual_data.get("module_nodes", []),
            "module_edges": visual_data.get("module_edges", [])
        }

    @app.get("/api/risk")
    def get_risk(path: Optional[str] = None):
        d = get_analysis_data(path)
        if not d["risk"]:
            return {"available": False, "message": "Risk assessment unavailable."}
        return {"available": True, "data": d["risk"].model_dump()}

    @app.get("/api/risk/working-tree")
    def get_working_tree_risk(path: Optional[str] = None):
        d = get_analysis_data(path)
        risk_sum = d.get("risk")
        if not risk_sum or not risk_sum.working_tree_risk:
            return {"has_changes": False, "report": None}
        return {
            "has_changes": True,
            "report": risk_sum.working_tree_risk.model_dump()
        }

    @app.get("/api/commits")
    def get_commits(path: Optional[str] = None):
        d = get_analysis_data(path)
        if not d["git"]:
            return {"is_git": False, "commits": []}
        return {
            "is_git": True,
            "branch": d["git"].branch,
            "commits": [c.model_dump() for c in d["git"].commits]
        }

    @app.get("/api/browse_folder")
    def browse_folder():
        try:
            from codeintel.desktop.webview_app import ask_native_folder_dialog
            folder = ask_native_folder_dialog(str(root))
            return {"path": folder if folder else ""}
        except Exception as e:
            return {"path": "", "error": str(e)}

    @app.get("/api/open_vscode")
    def open_vscode(file_path: str, line: int = 1):
        import webbrowser
        try:
            p = Path(file_path)
            if not p.is_absolute():
                p = root / p
            target = p.resolve()
            posix_path = target.as_posix()
            webbrowser.open(f"vscode://file/{posix_path}:{line}")
            return {"status": "ok", "target": str(target), "line": line}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    @app.get("/api/export_report")
    def export_report_endpoint(path: Optional[str] = None):
        from codeintel.service.orchestrator import AnalysisOrchestrator
        from codeintel.reporting.reporter import ReportGenerator
        target = Path(path).resolve() if path else root
        orch = AnalysisOrchestrator()
        result = orch.analyze(target)
        dest = target / "codeintel_report.html"
        ReportGenerator.export_html_report(result, dest)
        return {"status": "ok", "path": str(dest)}

    return app


def run_server(repo_path: str, host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run local uvicorn server for CodeIntel Web Intelligence Portal."""
    app = create_app(repo_path)
    uvicorn.run(app, host=host, port=port, log_level="info")
