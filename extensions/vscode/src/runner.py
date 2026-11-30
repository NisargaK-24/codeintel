"""
CodeIntel Headless Analysis Runner for VS Code Extension
Executes static analysis safely and writes clean JSON and HTML output to disk.
"""

import sys
import json
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from codeintel.service.orchestrator import AnalysisOrchestrator
from codeintel.reporting.reporter import ReportGenerator


def main():
    if len(sys.argv) < 3:
        print("Usage: python runner.py <target_path> <output_json_path> [output_html_path]", file=sys.stderr)
        sys.exit(1)

    target_path = Path(sys.argv[1]).resolve()
    out_json = Path(sys.argv[2]).resolve()
    out_html = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None

    try:
        orch = AnalysisOrchestrator()
        result = orch.analyze(target_path)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(result.model_dump_json(), encoding="utf-8")

        if out_html:
            out_html.parent.mkdir(parents=True, exist_ok=True)
            ReportGenerator.export_html_report(result, out_html)

        print("CODEINTEL_OK")
        sys.exit(0)
    except Exception as e:
        import traceback
        err_details = traceback.format_exc()
        print(f"CODEINTEL_ERROR: {e}\n{err_details}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
