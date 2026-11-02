import json
from pathlib import Path
from typing import Optional

from codeintel.reporting.explainer import Explainer
from codeintel.service.orchestrator import ComprehensiveAnalysisResult


class ReportGenerator:
    """
    Generates professional standalone HTML, JSON, and Markdown reports
    containing the actual, evidence-backed code intelligence findings.
    """

    @staticmethod
    def generate_html_report(result: ComprehensiveAnalysisResult) -> str:
        """Produce a complete, self-contained interactive HTML report."""
        scan = result.scan
        zombies = result.zombies
        quality = result.quality
        graph = result.graph_summary
        git = result.git_state
        risk = result.commit_risk

        # Language rows
        total_files = max(1, len(scan.files))
        lang_rows = ""
        for lang, count in sorted(scan.repository.languages.items(), key=lambda x: x[1], reverse=True):
            pct = (count / total_files) * 100.0
            lang_rows += f"""
            <tr>
              <td><strong>{lang}</strong></td>
              <td>{count}</td>
              <td>{pct:.1f}%</td>
              <td>{'AST Parsed' if lang in ('Python', 'TypeScript', 'JavaScript') else 'Scanned & Categorized'}</td>
            </tr>
            """

        # Zombie rows with explanations
        zombie_rows = ""
        if not zombies.candidates:
            zombie_rows = "<tr><td colspan='5' style='text-align:center; color:#10b981; padding:20px;'>Zero zombie code candidates detected! All functions have active callers or references.</td></tr>"
        else:
            for c in zombies.candidates:
                expl = Explainer.explain_zombie(c)
                badge_class = "badge-high" if c.confidence.value == "HIGH" else ("badge-med" if c.confidence.value == "MEDIUM" else "badge-low")
                evidence_html = "".join(f"<div class='evidence-chip'>• {item}</div>" for item in expl.evidence_breakdown)
                zombie_rows += f"""
                <tr>
                  <td><span class='score-pill'>{c.score:.1f}</span></td>
                  <td><span class='badge {badge_class}'>{c.confidence.value}</span></td>
                  <td><code>{c.symbol}</code></td>
                  <td><small>{c.file}</small></td>
                  <td>
                    {evidence_html}
                    <div class='recommendation-text'><strong>Guidance:</strong> {expl.recommended_action}</div>
                  </td>
                </tr>
                """

        # Quality rows with explanations
        quality_rows = ""
        if not quality.issues:
            quality_rows = "<tr><td colspan='5' style='text-align:center; color:#10b981; padding:20px;'>Clean bill of health! Zero code quality or security issues detected.</td></tr>"
        else:
            for iss in quality.issues:
                expl = Explainer.explain_quality_issue(iss)
                badge_class = "badge-high" if iss.severity.value == "HIGH" else ("badge-med" if iss.severity.value == "MEDIUM" else "badge-low")
                quality_rows += f"""
                <tr>
                  <td><span class='badge {badge_class}'>{iss.severity.value}</span></td>
                  <td><code>{iss.rule_id}</code></td>
                  <td>{iss.file}:{iss.line}</td>
                  <td><strong>{iss.message}</strong></td>
                  <td><small>{expl.recommended_action}</small></td>
                </tr>
                """

        # Top Fan-in rows
        fan_in_rows = ""
        for n in result.top_fan_in_nodes[:15]:
            fan_in_rows += f"""
            <tr>
              <td><code>{n['symbol']}</code></td>
              <td><strong>{n['fan_in']}</strong></td>
              <td>{n['fan_out']}</td>
              <td>{'High architectural ripple risk if modified.' if n['fan_in'] >= 3 else 'Standard component.'}</td>
            </tr>
            """

        # Commit Risk rows
        risk_rows = ""
        if not risk or not risk.commits:
            risk_rows = f"<tr><td colspan='6' style='text-align:center; color:#94a3b8; padding:20px;'>{result.git_status_message}</td></tr>"
        else:
            for c in risk.commits:
                expl = Explainer.explain_commit_risk(c)
                badge_class = "badge-high" if c.risk_tier.value in ("CRITICAL", "HIGH") else ("badge-med" if c.risk_tier.value == "MEDIUM" else "badge-low")
                prob_str = f"{(c.ml_defect_probability * 100):.1f}%" if c.ml_defect_probability is not None else "N/A"
                factors_html = "".join(f"<div>• {f}</div>" for f in expl.evidence_breakdown)
                risk_rows += f"""
                <tr>
                  <td><code>{c.commit_hash[:8]}</code><br><small>{c.commit_message[:40]}</small></td>
                  <td>{c.author}</td>
                  <td><strong>{c.risk_score:.1f}</strong></td>
                  <td><span class='badge {badge_class}'>{c.risk_tier.value}</span></td>
                  <td>{prob_str}</td>
                  <td>{factors_html}</td>
                </tr>
                """

        # Limitations list
        limitations_html = ""
        if result.limitations:
            limitations_html = "<div class='notice-box'><h3>Project Limitations & Skipped Modules</h3><ul>"
            for lim in result.limitations:
                limitations_html += f"<li>{lim}</li>"
            limitations_html += "</ul></div>"

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>CodeIntel Analysis Report — {result.project_name}</title>
  <style>
    :root {{
      --bg: #090d16;
      --card: #131b2e;
      --border: rgba(255, 255, 255, 0.08);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --cyan: #06b6d4;
      --emerald: #10b981;
      --amber: #f59e0b;
      --rose: #f43f5e;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 32px;
      line-height: 1.5;
    }}
    .container {{ max-width: 1200px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      border-bottom: 1px solid var(--border);
      padding-bottom: 20px;
      margin-bottom: 24px;
    }}
    h1 {{ font-size: 24px; color: #fff; }}
    .pill {{ background: rgba(6, 182, 212, 0.15); color: var(--cyan); border: 1px solid rgba(6, 182, 212, 0.3); padding: 4px 12px; border-radius: 20px; font-size: 13px; font-weight: 600; }}
    .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 24px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 20px; }}
    .card-title {{ font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; margin-bottom: 8px; }}
    .card-val {{ font-size: 32px; font-weight: 800; color: #fff; }}
    .card-sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
    .section-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 24px; margin-bottom: 24px; }}
    h2 {{ font-size: 18px; color: #fff; margin-bottom: 14px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; margin-top: 10px; }}
    th {{ text-align: left; padding: 10px 12px; font-size: 11px; text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--border); }}
    td {{ padding: 12px; border-bottom: 1px solid rgba(255, 255, 255, 0.04); vertical-align: top; }}
    tr:hover td {{ background: rgba(255, 255, 255, 0.02); }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
    .badge-high {{ background: rgba(244, 63, 94, 0.15); color: var(--rose); border: 1px solid rgba(244, 63, 94, 0.35); }}
    .badge-med {{ background: rgba(245, 158, 11, 0.15); color: var(--amber); border: 1px solid rgba(245, 158, 11, 0.35); }}
    .badge-low {{ background: rgba(16, 185, 129, 0.15); color: var(--emerald); border: 1px solid rgba(16, 185, 129, 0.35); }}
    .score-pill {{ font-weight: 800; font-size: 14px; color: var(--cyan); }}
    .evidence-chip {{ font-size: 11px; color: var(--muted); margin-bottom: 2px; }}
    .recommendation-text {{ margin-top: 6px; font-size: 11.5px; color: #38bdf8; }}
    .notice-box {{ background: rgba(245, 158, 11, 0.1); border: 1px solid rgba(245, 158, 11, 0.3); border-radius: 8px; padding: 16px; margin-bottom: 24px; }}
    .notice-box h3 {{ font-size: 14px; color: var(--amber); margin-bottom: 8px; }}
    .notice-box ul {{ padding-left: 20px; font-size: 13px; color: var(--muted); }}
    footer {{ text-align: center; color: var(--muted); font-size: 12px; margin-top: 40px; padding-top: 20px; border-top: 1px solid var(--border); }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>CodeIntel Analysis Report</h1>
        <div style="font-size: 13px; color: var(--muted); margin-top: 4px;">Target: <strong>{result.target_path}</strong></div>
      </div>
      <div>
        <span class="pill">Health Score: {result.health_score}/100</span>
      </div>
    </header>

    {limitations_html}

    <!-- 4 HERO METRICS -->
    <div class="grid-4">
      <div class="card">
        <div class="card-title">Architecture Health</div>
        <div class="card-val" style="color: var(--cyan);">{result.health_score}</div>
        <div class="card-sub">0 to 100 quality score</div>
      </div>
      <div class="card">
        <div class="card-title">Code Volume</div>
        <div class="card-val">{len(scan.files)}</div>
        <div class="card-sub">{scan.repository.total_lines:,} lines of code</div>
      </div>
      <div class="card">
        <div class="card-title">Zombie Functions</div>
        <div class="card-val" style="color: var(--amber);">{zombies.potential_zombies_count}</div>
        <div class="card-sub">{zombies.high_confidence_count} high confidence</div>
      </div>
      <div class="card">
        <div class="card-title">Quality Defects</div>
        <div class="card-val" style="color: var(--rose);">{quality.total_issues}</div>
        <div class="card-sub">{quality.high_severity_count} high severity</div>
      </div>
    </div>

    <!-- EXECUTIVE SUMMARY -->
    <div class="section-card">
      <h2>Executive Architecture Summary</h2>
      <p style="font-size: 14px; color: #cbd5e1; line-height: 1.6;">{result.executive_summary}</p>
    </div>

    <!-- LANGUAGES -->
    <div class="section-card">
      <h2>Languages & Scanned File Formats</h2>
      <table>
        <thead><tr><th>Language</th><th>Files</th><th>Percentage</th><th>Parser Capability</th></tr></thead>
        <tbody>{lang_rows}</tbody>
      </table>
    </div>

    <!-- ZOMBIE CODE -->
    <div class="section-card">
      <h2>Potential Zombie Code Candidates</h2>
      <p style="font-size: 12.5px; color: var(--muted); margin-bottom: 12px;">
        Functions or methods identified as potentially dead / unused code based on caller-callee in-degree, import linkages, and symbol references.
        <strong>Note:</strong> Items are not automatically safe to delete. Review dynamic usages before removing.
      </p>
      <table>
        <thead><tr><th>Score</th><th>Confidence</th><th>Symbol</th><th>Location</th><th>Evidence & Guidance</th></tr></thead>
        <tbody>{zombie_rows}</tbody>
      </table>
    </div>

    <!-- QUALITY DEFECTS -->
    <div class="section-card">
      <h2>Static Code Quality & Standards Issues</h2>
      <p style="font-size: 12.5px; color: var(--muted); margin-bottom: 12px;">
        Violations evaluated against rules CQ001–CQ008 including cyclomatic complexity, nesting depth, function length, and credentials.
      </p>
      <table>
        <thead><tr><th>Severity</th><th>Rule ID</th><th>Location</th><th>Diagnostic Message</th><th>Remediation Advice</th></tr></thead>
        <tbody>{quality_rows}</tbody>
      </table>
    </div>

    <!-- DEPENDENCY ANALYSIS -->
    <div class="section-card">
      <h2>Dependency Analysis & Central Hubs</h2>
      <p style="font-size: 12.5px; color: var(--muted); margin-bottom: 12px;">
        Total Nodes: <strong>{graph.total_nodes}</strong> | Call Edges: <strong>{graph.call_edges_count}</strong> | Cycles: <strong>{graph.cyclic_dependencies_count}</strong>
      </p>
      <table>
        <thead><tr><th>Component Symbol</th><th>Fan-In (Dependents)</th><th>Fan-Out (Dependencies)</th><th>Architectural Impact</th></tr></thead>
        <tbody>{fan_in_rows}</tbody>
      </table>
    </div>

    <!-- GIT & RISK ANALYSIS -->
    <div class="section-card">
      <h2>Predictive Commit Risk & Machine Learning (No-LLM)</h2>
      <table>
        <thead><tr><th>Commit Hash</th><th>Author</th><th>Score</th><th>Tier</th><th>Defect Likelihood</th><th>Risk Factors</th></tr></thead>
        <tbody>{risk_rows}</tbody>
      </table>
    </div>

    <footer>
      Generated by <strong>CodeIntel</strong> — Standalone Static Code Intelligence & Predictive Commit Risk Platform (100% Local / Zero LLMs).
    </footer>
  </div>
</body>
</html>
"""
        return html

    @classmethod
    def export_html_report(cls, result: ComprehensiveAnalysisResult, output_path: str | Path) -> Path:
        """Export HTML report to a file on disk."""
        p = Path(output_path).resolve()
        html = cls.generate_html_report(result)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
        return p

    @classmethod
    def export_json_report(cls, result: ComprehensiveAnalysisResult, output_path: str | Path) -> Path:
        """Export comprehensive JSON model to a file on disk."""
        p = Path(output_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return p

    @classmethod
    def export_markdown_report(cls, result: ComprehensiveAnalysisResult, output_path: str | Path) -> Path:
        """Export markdown summary report to a file on disk."""
        p = Path(output_path).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        md = f"""# CodeIntel Analysis Report: {result.project_name}

**Target Directory:** `{result.target_path}`  
**Architecture Health Score:** **{result.health_score} / 100**  
**Execution Duration:** {result.duration_seconds:.2f}s  

---

## Executive Summary
{result.executive_summary}

---

## Metrics Overview
- **Total Files Scanned:** {len(result.scan.files)} ({result.scan.repository.total_lines:,} lines of code)
- **Potential Zombie Code:** {result.zombies.potential_zombies_count} candidates ({result.zombies.high_confidence_count} high-confidence)
- **Code Quality Issues:** {result.quality.total_issues} issues ({result.quality.high_severity_count} high-severity)
- **Dependency Graph:** {result.graph_summary.total_nodes} nodes, {result.graph_summary.total_edges} edges, {result.graph_summary.cyclic_dependencies_count} cycles

---

*Generated by CodeIntel (100% Local / Zero LLMs).*
"""
        p.write_text(md, encoding="utf-8")
        return p

