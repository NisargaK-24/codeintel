"""
CodeIntel Terminal User Interface (TUI)
Full-screen interactive terminal dashboard for CodeIntel static code intelligence.

100% Local / Zero LLMs.
"""

from pathlib import Path
from typing import Optional

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical, ScrollableContainer
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    Static,
    TabbedContent,
    TabPane,
)
from textual import work

from codeintel.service.orchestrator import AnalysisOrchestrator, ComprehensiveAnalysisResult
from codeintel.reporting.explainer import Explainer
from codeintel.reporting.reporter import ReportGenerator


TUI_CSS = """
Screen {
    background: #0f172a;
    color: #f8fafc;
}

Header {
    background: #1e293b;
    color: #38bdf8;
    text-style: bold;
}

Footer {
    background: #1e293b;
    color: #94a3b8;
}

#top-bar {
    height: 4;
    background: #1e293b;
    padding: 0 1;
    margin-bottom: 1;
    align: left middle;
}

#target-input {
    width: 60%;
    border: tall #334155;
    background: #0f172a;
    color: #f8fafc;
}

#target-input:focus {
    border: tall #38bdf8;
}

#btn-analyze {
    margin-left: 1;
    background: #38bdf8;
    color: #0f172a;
    text-style: bold;
    min-width: 14;
}

#btn-export {
    margin-left: 1;
    background: #334155;
    color: #f8fafc;
    min-width: 14;
}

#status-bar {
    height: 1;
    padding: 0 1;
    color: #38bdf8;
    background: #1e293b;
}

/* Metric Cards */
.metrics-row {
    height: 6;
    margin-bottom: 1;
}

.card {
    height: 100%;
    background: #1e293b;
    border: round #334155;
    padding: 0 1;
    margin-right: 1;
}

.card-title {
    color: #94a3b8;
    text-style: bold;
}

.card-value {
    color: #38bdf8;
    text-style: bold;
}

.card-health {
    color: #34d399;
}

.card-zombie {
    color: #fbbf24;
}

.card-quality {
    color: #f43f5e;
}

#languages-col {
    width: 40%;
}

#overview-summary-box {
    width: 60%;
    padding: 1;
}

/* Tab panes and tables */
TabbedContent {
    height: 1fr;
}

TabPane {
    padding: 0;
}

DataTable {
    height: 14;
    background: #1e293b;
    border: round #334155;
}

DataTable:focus {
    border: round #38bdf8;
}

#inspector-box {
    height: 1fr;
    background: #1e293b;
    border: round #334155;
    padding: 1;
    margin-top: 1;
    overflow-y: scroll;
}

.inspector-title {
    color: #38bdf8;
    text-style: bold;
    margin-bottom: 1;
}

.inspector-body {
    color: #e2e8f0;
}

.warning-text {
    color: #fbbf24;
    text-style: bold;
}
"""


class CodeIntelTUIApp(App):
    """Interactive full-screen Textual TUI for CodeIntel."""

    TITLE = "CodeIntel — Static Code Intelligence Platform"
    SUB_TITLE = "Interactive Terminal UI (100% Local / Zero LLMs)"
    CSS = TUI_CSS

    BINDINGS = [
        Binding("q", "quit", "Quit", show=True),
        Binding("r", "analyze", "Analyze", show=True),
        Binding("e", "export_report", "Export HTML", show=True),
        Binding("1", "tab_overview", "Overview", show=False),
        Binding("2", "tab_zombies", "Zombies", show=False),
        Binding("3", "tab_quality", "Quality", show=False),
        Binding("4", "tab_graph", "Graph", show=False),
        Binding("5", "tab_git", "Git", show=False),
        Binding("6", "tab_risk", "Risk", show=False),
    ]

    def __init__(self, initial_path: str = ".", **kwargs):
        super().__init__(**kwargs)
        self.target_path = str(Path(initial_path).resolve())
        self.orchestrator = AnalysisOrchestrator()
        self.current_result: Optional[ComprehensiveAnalysisResult] = None
        self.is_busy = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Horizontal(id="top-bar"):
            yield Input(value=self.target_path, placeholder="Target repository folder...", id="target-input")
            yield Button("🚀 Analyze", id="btn-analyze", variant="primary")
            yield Button("📑 Export HTML", id="btn-export")

        yield Static("Ready. Press 'Analyze' or [r] to inspect the repository.", id="status-bar")

        with TabbedContent(id="tabs"):
            with TabPane("📊 Overview", id="pane-overview"):
                with Horizontal(classes="metrics-row"):
                    with Vertical(classes="card"):
                        yield Label("Architecture Health", classes="card-title")
                        yield Label("-- / 100", id="lbl-health", classes="card-value card-health")
                    with Vertical(classes="card"):
                        yield Label("Total Files Scanned", classes="card-title")
                        yield Label("-- Files", id="lbl-files", classes="card-value")
                    with Vertical(classes="card"):
                        yield Label("Zombie Candidates", classes="card-title")
                        yield Label("-- Candidates", id="lbl-zombies", classes="card-value card-zombie")
                    with Vertical(classes="card"):
                        yield Label("Quality Deficiencies", classes="card-title")
                        yield Label("-- Deficiencies", id="lbl-quality", classes="card-value card-quality")

                with Horizontal():
                    with Vertical(id="languages-col"):
                        yield Label("Languages Detected", classes="inspector-title")
                        yield DataTable(id="table-languages")
                    with Vertical(id="overview-summary-box", classes="card"):
                        yield Label("Executive Summary", classes="inspector-title")
                        yield Static("Run analysis to generate dynamic executive summary.", id="txt-executive-summary")

            with TabPane("🧟 Zombie Code", id="pane-zombies"):
                yield DataTable(id="table-zombies")
                with ScrollableContainer(id="inspector-box-zombie", classes="card"):
                    yield Label("Zombie Code Detailed Inspector (Select a row above)", classes="inspector-title")
                    yield Static("Select any suspected zombie symbol above to view its evidence breakdown, callers count, and refactoring safety guidance.", id="txt-zombie-inspector")

            with TabPane("🛡️ Code Quality", id="pane-quality"):
                yield DataTable(id="table-quality")
                with ScrollableContainer(id="inspector-box-quality", classes="card"):
                    yield Label("Quality & Security Defect Inspector", classes="inspector-title")
                    yield Static("Select any code quality defect above to inspect cyclomatic complexity, nesting depth, or credentials impact.", id="txt-quality-inspector")

            with TabPane("🕸️ Dependency Graph", id="pane-graph"):
                with Horizontal(classes="metrics-row"):
                    with Vertical(classes="card"):
                        yield Label("Graph Nodes", classes="card-title")
                        yield Label("--", id="lbl-graph-nodes", classes="card-value")
                    with Vertical(classes="card"):
                        yield Label("Call Edges", classes="card-title")
                        yield Label("--", id="lbl-graph-edges", classes="card-value")
                    with Vertical(classes="card"):
                        yield Label("Import Edges", classes="card-title")
                        yield Label("--", id="lbl-graph-imports", classes="card-value")
                    with Vertical(classes="card"):
                        yield Label("Circular Cycles", classes="card-title")
                        yield Label("--", id="lbl-graph-cycles", classes="card-value card-zombie")
                yield Label("Top Central Component Hubs (Highest Fan-In):", classes="inspector-title")
                yield DataTable(id="table-graph-hubs")

            with TabPane("📜 Git History", id="pane-git"):
                yield Static("Git Status: Not evaluated yet.", id="lbl-git-status", classes="inspector-title")
                yield DataTable(id="table-git")

            with TabPane("⚡ Commit Risk (ML)", id="pane-risk"):
                yield Static("Predictive Commit Risk & Machine Learning (100% Local / Zero LLMs):", classes="inspector-title")
                yield DataTable(id="table-risk")
                with ScrollableContainer(id="inspector-box-risk", classes="card"):
                    yield Label("Commit Risk Factors & Recommendations", classes="inspector-title")
                    yield Static("Select a commit above to inspect blast radius, ML defect likelihood, and churn factors.", id="txt-risk-inspector")

            with TabPane("💥 Change Impact", id="pane-impact"):
                yield Static("HEAD Commit Blast Radius & Upstream Ripple Chains:", classes="inspector-title", id="lbl-impact-title")
                yield DataTable(id="table-impact")

        yield Footer()

    def on_mount(self) -> None:
        """Initialize data tables when the app launches."""
        self._init_tables()
        # Automatically trigger initial analysis on mount
        self.action_analyze()

    def _init_tables(self) -> None:
        # Languages Table
        table_lang = self.query_one("#table-languages", DataTable)
        table_lang.add_columns("Language", "Files", "Percent")
        table_lang.cursor_type = "row"

        # Zombies Table
        table_zomb = self.query_one("#table-zombies", DataTable)
        table_zomb.add_columns("Score", "Confidence", "Symbol", "File", "Primary Reason")
        table_zomb.cursor_type = "row"

        # Quality Table
        table_qual = self.query_one("#table-quality", DataTable)
        table_qual.add_columns("Severity", "Rule ID", "Location", "Message")
        table_qual.cursor_type = "row"

        # Graph Hubs Table
        table_hubs = self.query_one("#table-graph-hubs", DataTable)
        table_hubs.add_columns("Component Symbol", "Fan-In", "Fan-Out", "Architectural Role")
        table_hubs.cursor_type = "row"

        # Git Table
        table_git = self.query_one("#table-git", DataTable)
        table_git.add_columns("Commit", "Author", "Churn", "Message")
        table_git.cursor_type = "row"

        # Risk Table
        table_risk = self.query_one("#table-risk", DataTable)
        table_risk.add_columns("Commit", "Author", "Score", "Tier", "ML Defect %", "Blast", "Risk Factors")
        table_risk.cursor_type = "row"

        # Impact Table
        table_impact = self.query_one("#table-impact", DataTable)
        table_impact.add_columns("Type", "Symbol", "Depth", "Fan-In", "Dependency Chain")
        table_impact.cursor_type = "row"

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-analyze":
            self.action_analyze()
        elif event.button.id == "btn-export":
            self.action_export_report()

    def action_analyze(self) -> None:
        if self.is_busy:
            return
        inp = self.query_one("#target-input", Input)
        path_str = inp.value.strip() or "."
        self.target_path = str(Path(path_str).resolve())
        self._run_analysis_worker(self.target_path)

    @work(thread=True)
    def _run_analysis_worker(self, target: str) -> None:
        """Run analysis in background worker thread to keep TUI 100% responsive."""
        self.is_busy = True
        self.app.call_from_thread(self._update_status, f"Analyzing {Path(target).name}... Scanning repository files")

        def progress_cb(stage: str, pct: float, msg: str):
            self.app.call_from_thread(self._update_status, f"[{int(pct*100)}%] {stage}: {msg}")

        try:
            result = self.orchestrator.analyze(target, progress_callback=progress_cb)
            self.app.call_from_thread(self._render_results, result)
        except Exception as e:
            self.app.call_from_thread(self._update_status, f"Error: {e}")
        finally:
            self.is_busy = False

    def _update_status(self, msg: str) -> None:
        status = self.query_one("#status-bar", Static)
        status.update(msg)

    def _render_results(self, result: ComprehensiveAnalysisResult) -> None:
        self.current_result = result

        # 1. Overview Cards
        self.query_one("#lbl-health", Label).update(f"{result.health_score} / 100")
        self.query_one("#lbl-files", Label).update(f"{len(result.scan.files)} Files")
        self.query_one("#lbl-zombies", Label).update(f"{result.zombies.potential_zombies_count} Candidates")
        self.query_one("#lbl-quality", Label).update(f"{result.quality.total_issues} Deficiencies")

        # Overview Executive Summary
        exec_text = f"{result.executive_summary}\n\nTarget: {result.target_path}\nDuration: {result.duration_seconds:.3f}s"
        if result.limitations:
            exec_text += "\n\nLimitations:\n" + "\n".join(f"• {l}" for l in result.limitations)
        self.query_one("#txt-executive-summary", Static).update(exec_text)

        # Languages Table
        table_lang = self.query_one("#table-languages", DataTable)
        table_lang.clear()
        tot = max(1, len(result.scan.files))
        for lang, count in sorted(result.scan.repository.languages.items(), key=lambda x: x[1], reverse=True):
            pct = (count / tot) * 100.0
            table_lang.add_row(lang, str(count), f"{pct:.1f}%")

        # 2. Zombies Table
        table_zomb = self.query_one("#table-zombies", DataTable)
        table_zomb.clear()
        for c in result.zombies.candidates:
            reason = c.reasons[0] if c.reasons else "No direct callers"
            table_zomb.add_row(
                f"{c.score:.1f}",
                c.confidence.value,
                c.symbol,
                c.file,
                reason,
                key=c.symbol
            )

        # 3. Quality Table
        table_qual = self.query_one("#table-quality", DataTable)
        table_qual.clear()
        for idx, iss in enumerate(result.quality.issues):
            table_qual.add_row(
                iss.severity.value,
                iss.rule_id,
                f"{iss.file}:{iss.line}",
                iss.message,
                key=f"qual_{idx}"
            )

        # 4. Graph Metrics & Hubs
        self.query_one("#lbl-graph-nodes", Label).update(str(result.graph_summary.total_nodes))
        self.query_one("#lbl-graph-edges", Label).update(str(result.graph_summary.call_edges_count))
        self.query_one("#lbl-graph-imports", Label).update(str(result.graph_summary.import_edges_count))
        self.query_one("#lbl-graph-cycles", Label).update(str(result.graph_summary.cyclic_dependencies_count))

        table_hubs = self.query_one("#table-graph-hubs", DataTable)
        table_hubs.clear()
        for item in result.top_fan_in_nodes[:20]:
            role = f"Central Hub ({item['fan_in']} callers)" if item["fan_in"] >= 3 else "Standard Symbol"
            table_hubs.add_row(item["symbol"], str(item["fan_in"]), str(item["fan_out"]), role)

        # 5. Git Table
        table_git = self.query_one("#table-git", DataTable)
        table_git.clear()
        if result.is_git and result.git_state:
            self.query_one("#lbl-git-status", Static).update(
                f"Git Active: Branch '{result.git_state.branch or 'HEAD'}' — {len(result.git_state.commits)} commits analyzed"
            )
            for c in result.git_state.commits:
                table_git.add_row(
                    c.hash[:8],
                    c.author_name[:16],
                    f"+{c.lines_added}/-{c.lines_deleted}",
                    c.message[:50]
                )
        else:
            self.query_one("#lbl-git-status", Static).update(f"Git Notice: {result.git_status_message}")

        # 6. Risk Table
        table_risk = self.query_one("#table-risk", DataTable)
        table_risk.clear()
        if result.commit_risk and result.commit_risk.commits:
            for rep in result.commit_risk.commits:
                prob = f"{rep.ml_defect_probability*100:.1f}%" if rep.ml_defect_probability is not None else "N/A"
                factors = ", ".join(f.name for f in rep.top_risk_factors) if rep.top_risk_factors else "Normal churn"
                blast = str(rep.blast_radius_metrics.get("impact_radius", 0))
                table_risk.add_row(
                    rep.commit_hash[:8],
                    rep.author[:14],
                    f"{rep.risk_score:.1f}",
                    rep.risk_tier.value,
                    prob,
                    blast,
                    factors[:40],
                    key=rep.commit_hash
                )

        # 7. Impact Table
        table_impact = self.query_one("#table-impact", DataTable)
        table_impact.clear()
        if result.head_impact:
            imp = result.head_impact
            self.query_one("#lbl-impact-title", Static).update(
                f"HEAD ({imp.commit_hash[:8]}): Modified {imp.symbols_changed_count} symbols | Blast Radius: {imp.impact_radius} components"
            )
            all_aff = [(aff, "Direct") for aff in imp.directly_affected] + [(aff, "Indirect") for aff in imp.indirectly_affected]
            for aff, imp_type in all_aff:
                path_str = " -> ".join(aff.dependency_path) if aff.dependency_path else "Direct dependency"
                table_impact.add_row(
                    imp_type,
                    aff.symbol,
                    str(aff.depth),
                    str(aff.fan_in),
                    path_str
                )
        else:
            self.query_one("#lbl-impact-title", Static).update("Change Impact: Skipped (Not a Git repository)")

        self._update_status(f"Completed analysis of '{result.project_name}' in {result.duration_seconds:.2f}s.")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle row selection across tables to display rich explanations."""
        if not self.current_result:
            return

        table_id = event.data_table.id

        # Zombie Selection
        if table_id == "table-zombies":
            row_key = event.row_key.value
            cand = next((c for c in self.current_result.zombies.candidates if c.symbol == row_key), None)
            if cand:
                expl = Explainer.explain_zombie(cand)
                detail = f"""[bold cyan]{expl.title}[/bold cyan]
[bold]Category:[/bold] {expl.category} | [bold]Confidence:[/bold] {expl.severity_or_confidence}
[bold]Location:[/bold] {expl.where_detected}

[bold yellow]What Was Detected:[/bold yellow]
{expl.what_detected}

[bold yellow]Why Flagged:[/bold yellow]
{expl.why_detected}

[bold yellow]Evidence Points:[/bold yellow]
""" + "\n".join(f"  • {e}" for e in expl.evidence_breakdown) + f"""

[bold yellow]Architectural Meaning:[/bold yellow]
{expl.what_it_means}

[bold green]Recommended Action:[/bold green]
{expl.recommended_action}
"""
                self.query_one("#txt-zombie-inspector", Static).update(detail)

        # Quality Selection
        elif table_id == "table-quality":
            try:
                idx = int(str(event.row_key.value).replace("qual_", ""))
                issue = self.current_result.quality.issues[idx]
                expl = Explainer.explain_quality_issue(issue)
                detail = f"""[bold red]{expl.title}[/bold red]
[bold]Rule ID:[/bold] {issue.rule_id} | [bold]Severity:[/bold] {issue.severity.value}
[bold]Location:[/bold] {expl.where_detected}

[bold yellow]Diagnostic Message:[/bold yellow]
{expl.what_detected}

[bold yellow]Why Flagged & Underlying Meaning:[/bold yellow]
{expl.what_it_means}

[bold green]Recommended Fix:[/bold green]
{expl.recommended_action}
"""
                self.query_one("#txt-quality-inspector", Static).update(detail)
            except Exception:
                pass

        # Risk Selection
        elif table_id == "table-risk":
            commit_hash = event.row_key.value
            if self.current_result.commit_risk:
                rep = next((c for c in self.current_result.commit_risk.commits if c.commit_hash == commit_hash), None)
                if rep:
                    expl = Explainer.explain_commit_risk(rep)
                    detail = f"""[bold red]{expl.title}[/bold red]
[bold]Commit Hash:[/bold] {rep.commit_hash} | [bold]Author:[/bold] {rep.author}
[bold]Risk Score:[/bold] {rep.risk_score:.1f}/100 ([bold]{rep.risk_tier.value}[/bold])

[bold yellow]Risk Factors:[/bold yellow]
""" + "\n".join(f"  • {e}" for e in expl.evidence_breakdown) + f"""

[bold green]Review Recommendations:[/bold green]
{expl.recommended_action}
"""
                    self.query_one("#txt-risk-inspector", Static).update(detail)

    def action_export_report(self) -> None:
        if not self.current_result:
            self._update_status("Run analysis first before exporting report.")
            return
        out_file = Path(self.target_path) / "codeintel_report.html"
        ReportGenerator.export_html_report(self.current_result, out_file)
        self._update_status(f"HTML Report exported successfully to: {out_file}")

    def action_tab_overview(self) -> None:
        self.query_one("#tabs", TabbedContent).active = "pane-overview"

    def action_tab_zombies(self) -> None:
        self.query_one("#tabs", TabbedContent).active = "pane-zombies"

    def action_tab_quality(self) -> None:
        self.query_one("#tabs", TabbedContent).active = "pane-quality"

    def action_tab_graph(self) -> None:
        self.query_one("#tabs", TabbedContent).active = "pane-graph"

    def action_tab_git(self) -> None:
        self.query_one("#tabs", TabbedContent).active = "pane-git"

    def action_tab_risk(self) -> None:
        self.query_one("#tabs", TabbedContent).active = "pane-risk"


def run_tui(target_path: str = "."):
    """Launch CodeIntel Interactive TUI."""
    app = CodeIntelTUIApp(initial_path=target_path)
    app.run()


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "."
    run_tui(path)
