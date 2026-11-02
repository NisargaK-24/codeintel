from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from codeintel.models.quality import QualityIssue, Severity
from codeintel.models.risk import CommitRiskReport, RiskTier
from codeintel.models.zombie import ZombieCandidate, ConfidenceLevel


class FindingExplanation(BaseModel):
    """Structured, human-readable breakdown explaining any static intelligence finding."""
    title: str = Field(description="Clear title of the finding")
    target: str = Field(description="Symbol name or file location")
    category: str = Field(description="Category (Zombie Code, Quality Defect, Commit Risk, etc.)")
    severity_or_confidence: str = Field(description="Severity or Confidence level")
    what_detected: str = Field(description="Plain-English explanation of what was found")
    where_detected: str = Field(description="Exact file and line span")
    why_detected: str = Field(description="Why the algorithm or heuristic flagged this item")
    rule_or_algorithm: str = Field(description="Name of rule or underlying algorithm")
    evidence_breakdown: List[str] = Field(default_factory=list, description="Individual supporting evidence points")
    what_it_means: str = Field(description="Architectural or operational implications")
    recommended_action: str = Field(description="Specific next step for the developer")
    technical_details: str = Field(description="Underlying static analysis algorithm details")


class Explainer:
    """
    Generates rich, contextual, human-readable explanations dynamically
    from actual analysis evidence and AST properties.
    """

    @staticmethod
    def explain_zombie(candidate: ZombieCandidate) -> FindingExplanation:
        """Generate comprehensive explanation for a detected potential zombie code symbol."""
        score = candidate.score
        confidence = candidate.confidence.value
        sym = candidate.symbol
        file_loc = candidate.file
        line_str = f"line {candidate.line_number}" if candidate.line_number else "module scope"

        # What was detected
        what = f"Function or method '{sym}' was identified as potentially dead / unused code."
        where = f"File: {file_loc} ({line_str})"

        # Evidence breakdown
        evidence_lines = []
        for e in candidate.evidence:
            sign = "+" if e.score_delta > 0 else ""
            evidence_lines.append(f"{e.rule_name} ({sign}{e.score_delta:.1f} pts): {e.reason}")

        why = (
            f"Evaluated against multi-factor static heuristics. The symbol scored a suspicion score of "
            f"{score:.1f}/100 based on lack of internal calls, absence of external imports, and zero identifier references."
        )

        what_means = (
            f"This function appears to have no callers inside the repository. "
            f"If it is indeed unused, keeping it inflates codebase cognitive load, increases maintenance burden, "
            f"and can mislead other developers."
        )

        recommendation = (
            f"CAUTION: Suspected zombie code is NOT automatically safe to delete. "
            f"Verify whether '{sym}' is dynamically called (e.g., via reflection, string lookup, framework routing, "
            f"or external API consumers). If you confirm it is obsolete, safely remove it or archive it."
        )

        tech_details = (
            "Detection Algorithm: AST node traversal + NetworkX caller-callee DiGraph query. "
            "Evaluates in-degree (fan-in = 0), AST Name identifier references, module import linkages, "
            "and applies false-positive shields for magic dunders, tests, framework decorators, and exported APIs."
        )

        return FindingExplanation(
            title=f"Potential Zombie Code: {sym}",
            target=sym,
            category="Zombie Code Detection",
            severity_or_confidence=confidence,
            what_detected=what,
            where_detected=where,
            why_detected=why,
            rule_or_algorithm="Multi-Factor Heuristic Zombie Detector & False-Positive Shields",
            evidence_breakdown=evidence_lines,
            what_it_means=what_means,
            recommended_action=recommendation,
            technical_details=tech_details
        )

    @staticmethod
    def explain_quality_issue(issue: QualityIssue) -> FindingExplanation:
        """Generate comprehensive explanation for a code quality or security defect."""
        rule_id = issue.rule_id
        sev = issue.severity.value
        file_loc = f"{issue.file}:{issue.line}"
        msg = issue.message

        rule_meta = {
            "CQ001": {
                "name": "Unused Import Statement",
                "meaning": "An import statement was declared in the file header, but its imported name is never referenced anywhere in the module body.",
                "harm": "Bloats module startup time, pollutes the namespace, and creates misleading dependency linkages in dependency graphs.",
                "action": "Remove the unused import statement or replace it with a local import if needed conditionally.",
                "tech": "Scans AST Import and ImportFrom nodes; checks imported symbol/alias against AST Name reference identifiers within the same file."
            },
            "CQ002": {
                "name": "Excessive Function Length",
                "meaning": "Function exceeds the recommended limit of 50 lines.",
                "harm": "Long functions violate the Single Responsibility Principle, making them difficult to unit test, debug, and reason about.",
                "action": "Refactor by decomposing the function into smaller, single-purpose helper functions with meaningful names.",
                "tech": "Measures total source lines spanning AST function definition from start line to end line."
            },
            "CQ003": {
                "name": "Excessive Parameter Count",
                "meaning": "Function accepts more than 5 formal parameters.",
                "harm": "Indicates high coupling and makes function calls error-prone due to argument position confusion.",
                "action": "Group related parameters into a dataclass, Pydantic model, or configuration dictionary.",
                "tech": "Counts positional, keyword, and varargs in AST arguments specification."
            },
            "CQ004": {
                "name": "High McCabe Cyclomatic Complexity",
                "meaning": "Function contains more than 10 linearly independent execution paths.",
                "harm": "High complexity sharply increases defect density and requires an excessive number of test cases to achieve full branch coverage.",
                "action": "Simplify branching logic: extract sub-routines, replace nested conditionals with guard clauses, or use dictionary lookups.",
                "tech": "Computes McCabe complexity v(G) = 1 + branches (If, While, For, ExceptHandler, BoolOp, IfExp)."
            },
            "CQ005": {
                "name": "Deep Block Nesting Depth",
                "meaning": "Block nesting level exceeds 4 nested scopes.",
                "harm": "Creates the 'pyramid of doom', making code flow extremely difficult for developers to follow and verify edge cases.",
                "action": "Apply early returns (guard clauses) at the top of the function to reduce indentation levels.",
                "tech": "Tracks maximum AST control-flow nesting depth (If/For/While/Try/With)."
            },
            "CQ006": {
                "name": "Naming Style Convention Violation",
                "meaning": "Identifier name does not follow PEP-8 snake_case for functions or PascalCase for classes.",
                "harm": "Inconsistent naming harms codebase readability and clashes with standard language tooling and linting.",
                "action": "Rename the symbol according to language conventions (snake_case for Python functions, camelCase for JS/TS).",
                "tech": "Regex pattern validation against canonical naming style standards."
            },
            "CQ007": {
                "name": "Missing Public Docstring",
                "meaning": "A public module, class, or function lacks an attached docstring.",
                "harm": "Forces developers and IDEs to reverse-engineer function intent, parameter types, and return contracts.",
                "action": "Add a clear docstring summarizing what the function does, its parameters, and what it returns.",
                "tech": "Checks ast.get_docstring() or Tree-sitter leading comment nodes."
            },
            "CQ008": {
                "name": "Hardcoded Secret / API Credential Detected",
                "meaning": "Plaintext API key, private key, token, or password found in source code.",
                "harm": "CRITICAL SECURITY VULNERABILITY: Committing secrets to version control risks credential theft, unauthorized access, and data breaches.",
                "action": "Immediately revoke and rotate the exposed secret. Move credentials into environment variables (.env) or a secret manager.",
                "tech": "Regex entropy and pattern matching for tokens, bearer headers, AWS keys, and RSA private keys."
            }
        }

        meta = rule_meta.get(rule_id, {
            "name": f"Quality Rule {rule_id}",
            "meaning": msg,
            "harm": "Violates software quality or design standards.",
            "action": "Review the indicated line and refactor as suggested.",
            "tech": "AST static inspection rule."
        })

        return FindingExplanation(
            title=f"[{rule_id}] {meta['name']}",
            target=file_loc,
            category="Static Code Quality Defect",
            severity_or_confidence=sev,
            what_detected=msg,
            where_detected=file_loc,
            why_detected=f"Rule {rule_id} triggered with severity {sev}: {meta['meaning']}",
            rule_or_algorithm=f"{rule_id}: {meta['name']}",
            evidence_breakdown=[
                f"Location: {file_loc}",
                f"Severity: {sev}",
                f"Impact: {meta['harm']}"
            ],
            what_it_means=meta['harm'],
            recommended_action=meta['action'],
            technical_details=meta['tech']
        )

    @staticmethod
    def explain_commit_risk(report: CommitRiskReport) -> FindingExplanation:
        """Generate comprehensive explanation for predictive commit defect risk."""
        h = report.commit_hash[:8]
        msg = report.commit_message
        score = report.risk_score
        tier = report.risk_tier.value
        prob_str = f"{(report.ml_defect_probability * 100):.1f}%" if report.ml_defect_probability is not None else "N/A"
        blast = report.blast_radius_metrics.get("impact_radius", 0)

        what = f"Commit {h} ('{msg}') was scored as {tier} risk ({score:.1f}/100)."
        where = f"Commit Hash: {report.commit_hash} by {report.author}"

        factors_list = []
        for f in report.top_risk_factors:
            factors_list.append(f"{f.name} (+{f.score_contribution:.1f} pts): {f.description}")

        recs_list = report.recommendations or ["Review diff hunks and run regression test suite."]

        why = (
            f"Evaluated using a blended composite formula: 65% multi-factor heuristics (blast radius, churn, "
            f"complexity, author experience) and 35% local Random Forest machine learning defect probability ({prob_str})."
        )

        what_means = (
            f"Changes in this commit have an impact radius of {blast} dependent components. "
            f"Higher risk scores indicate an increased likelihood of introducing regression defects, "
            f"unexpected side effects, or breaking downstream consumers."
        )

        recs_str = " ".join(recs_list)

        tech_details = (
            "Risk Modeling: CommitFeatureExtractor extracts 8 metrics (churn, files, entropy, blast radius, "
            "author history, defect density). Evaluated through CommitRiskEngine and local Random Forest model."
        )

        return FindingExplanation(
            title=f"Commit Risk: {h} [{tier}]",
            target=h,
            category="Predictive Commit Risk",
            severity_or_confidence=tier,
            what_detected=what,
            where_detected=where,
            why_detected=why,
            rule_or_algorithm="CommitRiskEngine + Local Random Forest Defect Model",
            evidence_breakdown=factors_list,
            what_it_means=what_means,
            recommended_action=recs_str,
            technical_details=tech_details
        )

