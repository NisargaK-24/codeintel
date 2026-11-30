import pytest
from pathlib import Path
from codeintel.tui.app import CodeIntelTUIApp
from codeintel.service.orchestrator import AnalysisOrchestrator


@pytest.mark.anyio
async def test_tui_app_mount_and_render():
    target = Path("tests/fixtures/sample_repo")
    app = CodeIntelTUIApp(initial_path=str(target))

    async with app.run_test() as pilot:
        assert app.is_mounted
        assert app.query_one("#lbl-health") is not None
        assert app.query_one("#table-zombies") is not None
        assert app.query_one("#table-quality") is not None
        assert app.query_one("#table-languages") is not None

        # Verify initial rendering can be triggered manually
        orch = AnalysisOrchestrator()
        res = orch.analyze(target)
        app._render_results(res)

        zomb_table = app.query_one("#table-zombies")
        assert len(zomb_table.rows) > 0
        qual_table = app.query_one("#table-quality")
        assert len(qual_table.rows) > 0
        lang_table = app.query_one("#table-languages")
        assert len(lang_table.rows) > 0
