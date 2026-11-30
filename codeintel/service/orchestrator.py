import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from codeintel.git.repository import GitRepository
from codeintel.graph.dependency_graph import DependencyGraph
from codeintel.graph.graph_analyzer import GraphAnalyzer
from codeintel.impact.analyzer import ImpactAnalyzer
from codeintel.ml.risk_model import CommitRiskModel
from codeintel.models.code import CodeIndex
from codeintel.models.git import GitRepositoryState
from codeintel.models.graph import GraphSummary
from codeintel.models.impact import ChangeImpact
from codeintel.models.quality import QualityReport
from codeintel.models.repository import ScanResult
from codeintel.models.risk import RepositoryRiskSummary
from codeintel.models.zombie import ZombieReport
from codeintel.parser.analyzer import CodeAnalyzer
from codeintel.quality.analyzer import QualityAnalyzer
from codeintel.risk.engine import CommitRiskEngine
from codeintel.scanner.scanner import RepositoryScanner
from codeintel.zombie.detector import ZombieDetector


class ComprehensiveAnalysisResult(BaseModel):
    """Unified container storing all 8 stages of repository code intelligence."""
    model_config = ConfigDict(arbitrary_types_allowed=True)

    target_path: str = Field(description="Resolved absolute repository path")
    project_name: str = Field(description="Name of the project folder")
    duration_seconds: float = Field(default=0.0, description="Total pipeline execution time")
    health_score: float = Field(default=100.0, description="Composite architecture health score (0-100)")
    
    # Core stage results
    scan: ScanResult
    code_index: CodeIndex
    graph_summary: GraphSummary
    zombies: ZombieReport
    quality: QualityReport
    
    # Optional Git-dependent results
    git_state: Optional[GitRepositoryState] = None
    head_impact: Optional[ChangeImpact] = None
    commit_risk: Optional[RepositoryRiskSummary] = None
    
    # Diagnostic & metadata
    is_git: bool = False
    git_status_message: str = "Git repository not found."
    top_fan_in_nodes: List[Dict[str, Any]] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    executive_summary: str = ""




class AnalysisCancelledException(Exception):
    """Raised when the analysis is cancelled by the user."""
    pass


class AnalysisOrchestrator:
    """
    Centralized service that coordinates the entire CodeIntel 8-stage analysis pipeline.
    Provides cancellation checks, progress callbacks, and graceful degradation.
    """

    def analyze(
        self,
        target_path: str | Path,
        progress_callback: Optional[Callable[[str, float, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        baseline_risk: bool = False
    ) -> ComprehensiveAnalysisResult:
        """
        Execute the complete analysis pipeline on any given local source code directory.
        """
        start_time = time.perf_counter()
        target = Path(target_path).resolve()

        if not target.exists():
            raise FileNotFoundError(f"Target directory does not exist: {target}")
        if not target.is_dir():
            raise NotADirectoryError(f"Target path is not a directory: {target}")

        def update_progress(stage: str, pct: float, msg: str):
            if cancel_check and cancel_check():
                raise AnalysisCancelledException("Analysis was cancelled by user.")
            if progress_callback:
                progress_callback(stage, pct, msg)

        # -------------------------------------------------------------
        # STAGE 1: Repository Scanner & Language Categorization
        # -------------------------------------------------------------
        update_progress("Scanning Files", 0.05, f"Discovering source files in {target.name}...")
        scanner = RepositoryScanner()
        scan_result = scanner.scan(target)

        if not scan_result.files:
            update_progress("Empty Repository", 1.0, "No supported source files discovered.")

        # -------------------------------------------------------------
        # STAGE 2: Multi-Language AST Parsing (Python, TS, JS)
        # -------------------------------------------------------------
        update_progress("Parsing AST", 0.20, f"Parsing {len(scan_result.files)} files with AST & Tree-sitter...")
        code_analyzer = CodeAnalyzer()
        code_index = code_analyzer.analyze_repository(target, scan_result)

        # -------------------------------------------------------------
        # STAGE 3: Multi-Relational Dependency Graph (NetworkX)
        # -------------------------------------------------------------
        update_progress("Building Graph", 0.40, "Constructing dependency & call graph...")
        dep_graph = DependencyGraph()
        dep_graph.build_from_index(code_index)
        graph_analyzer = GraphAnalyzer(dep_graph)
        graph_summary = dep_graph.get_summary()

        # Top Fan-In Central Hubs
        call_nodes = list(graph_analyzer.call_subgraph.nodes)
        sorted_nodes = sorted(call_nodes, key=lambda n: graph_analyzer.get_fan_in(n), reverse=True)[:25]
        top_fan_in = [
            {
                "symbol": sym,
                "fan_in": graph_analyzer.get_fan_in(sym),
                "fan_out": graph_analyzer.get_fan_out(sym)
            }
            for sym in sorted_nodes
        ]

        # -------------------------------------------------------------
        # STAGE 4: Zombie Code Detection (Dead Code Heuristics)
        # -------------------------------------------------------------
        update_progress("Hunting Zombie Code", 0.55, "Evaluating dead code suspicion heuristics...")
        file_mtimes = {f.relative_path: f.modified_at for f in scan_result.files}
        zombie_detector = ZombieDetector()
        zombie_report = zombie_detector.analyze(code_index, graph_analyzer, file_mtimes)

        # -------------------------------------------------------------
        # STAGE 5: Code Quality & Security Standards (CQ001 - CQ008)
        # -------------------------------------------------------------
        update_progress("Checking Code Quality", 0.70, "Analyzing cyclomatic complexity, nesting & secrets...")
        quality_analyzer = QualityAnalyzer()
        quality_report = quality_analyzer.analyze(code_index, target)

        # -------------------------------------------------------------
        # STAGE 6: Local Git Intelligence & Churn
        # -------------------------------------------------------------
        update_progress("Git Inspection", 0.80, "Inspecting local Git commit logs and diff hunks...")
        git_repo = GitRepository(target)
        git_state = None
        is_git = git_repo.is_git
        working_tree_commit = None
        limitations: List[str] = []

        if is_git:
            git_status_msg = "Git repository detected and analyzed."
            try:
                git_state = git_repo.get_repository_state(limit_history=25)
            except Exception as e:
                git_status_msg = f"Git repository present but encountered read error: {e}"
                limitations.append(git_status_msg)
            try:
                working_tree_commit = git_repo.get_working_tree_diff()
            except Exception as e:
                limitations.append(f"Working-tree diff extraction failed: {e}")
        else:
            git_status_msg = "Not a Git repository (.git not found). Commit risk and blast radius analysis are skipped."
            limitations.append("Git analysis skipped: target folder is not version controlled with Git.")
            if baseline_risk:
                git_status_msg = "Not a Git repository (.git not found). Baseline codebase snapshot evaluated for risk."
                try:
                    working_tree_commit = GitRepository.create_baseline_pseudo_commit(scan_result)
                except Exception as e:
                    limitations.append(f"Baseline pseudo-commit generation failed: {e}")

        # -------------------------------------------------------------
        # STAGE 7: Change Impact Analysis
        # -------------------------------------------------------------
        head_impact = None
        if is_git and (working_tree_commit or (git_state and git_state.commits)):
            update_progress("Change Impact Analysis", 0.88, "Tracing commit blast radius through call graph...")
            try:
                impact_analyzer = ImpactAnalyzer(code_index, graph_analyzer)
                target_eval = working_tree_commit or git_state.commits[0]
                head_impact = impact_analyzer.analyze_commit(target_eval)
            except Exception as e:
                limitations.append(f"Impact analysis on target commit failed: {e}")

        # -------------------------------------------------------------
        # STAGE 8: Predictive Commit Risk Engine (Local ML + JIT-DP)
        # -------------------------------------------------------------
        risk_summary = None
        if is_git and (git_state and git_state.commits):
            update_progress("Predictive Risk Modeling", 0.94, "Evaluating defect risk scores with calibrated local ML...")
            try:
                impact_analyzer = ImpactAnalyzer(code_index, graph_analyzer)
                commits = git_state.commits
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
            except Exception as e:
                limitations.append(f"Commit risk evaluation failed: {e}")
        elif not is_git and baseline_risk and working_tree_commit:
            update_progress("Predictive Risk Modeling", 0.94, "Evaluating baseline risk scores with calibrated local ML...")
            try:
                impact_analyzer = ImpactAnalyzer(code_index, graph_analyzer)
                risk_engine = CommitRiskEngine()
                risk_summary = risk_engine.evaluate_repository_commits(
                    commits=[],
                    impact_analyzer=impact_analyzer,
                    code_index=code_index,
                    quality_report=quality_report,
                    working_tree_commit=working_tree_commit,
                    is_git_repository=False
                )
            except Exception as e:
                limitations.append(f"Baseline risk evaluation failed: {e}")

        # Compute Architecture Health Score
        total_issues = quality_report.total_issues
        high_issues = quality_report.high_severity_count
        zombie_count = zombie_report.potential_zombies_count
        files_count = max(1, len(code_index.files))

        penalty = (high_issues * 3.0 + (total_issues - high_issues) * 0.5 + zombie_count * 1.5) / files_count
        health_score = max(10.0, min(100.0, round(100.0 - penalty, 1)))

        duration = time.perf_counter() - start_time
        update_progress("Complete", 1.0, f"Analysis finished in {duration:.2f}s.")

        # Build Executive Summary
        exec_summary = (
            f"CodeIntel analyzed {len(scan_result.files)} files ({scan_result.repository.total_lines:,} lines of code) "
            f"in {duration:.2f} seconds. Architecture Health Score is {health_score}/100. "
            f"Identified {zombie_count} potentially dead functions ({zombie_report.high_confidence_count} high-confidence), "
            f"{total_issues} code quality issues ({high_issues} high-severity), "
            f"and mapped {graph_summary.total_nodes} nodes with {graph_summary.total_edges} caller-callee edges."
        )

        return ComprehensiveAnalysisResult(
            target_path=str(target),
            project_name=target.name,
            duration_seconds=round(duration, 3),
            health_score=health_score,
            scan=scan_result,
            code_index=code_index,
            graph_summary=graph_summary,
            zombies=zombie_report,
            quality=quality_report,
            git_state=git_state,
            head_impact=head_impact,
            commit_risk=risk_summary,
            is_git=is_git,
            git_status_message=git_status_msg,
            top_fan_in_nodes=top_fan_in,
            limitations=limitations,
            executive_summary=exec_summary
        )
