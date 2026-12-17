"""Help tab content and search."""

from gui.help.content import TOPICS
from gui.help.gcode_reference import CODES, LATHE_ONLY, mock_simulates
from tests.gui.test_main_window import win  # noqa: F401


def test_topics_render_and_search(win):
    h = win.help
    assert "Modes and the banner" in h.browser.toPlainText()
    h.search.setText("tool change")
    item = h.tree.currentItem()
    assert item is not None and item.text(0) == "Tools and tool changes"
    assert "Tool is in: continue" in h.browser.toPlainText()
    h.search.setText("no such words anywhere")
    assert all(h.tree.topLevelItem(i).isHidden() for i in range(h.tree.topLevelItemCount()))


def test_code_filter_and_mock_column(win):
    h = win.help
    h.code_filter.setText("peck")
    visible = [CODES[r][0] for r in range(len(CODES)) if not h.codes.isRowHidden(r)]
    assert visible == ["G73", "G83"]
    assert mock_simulates("G1") and mock_simulates("M6")
    assert mock_simulates("G83") and mock_simulates("G81")        # drilling cycles (2026-12-17)
    assert not mock_simulates("G85") and not mock_simulates("G10 L2")


def test_no_lathe_only_codes():
    codes = {c[0].split()[0] for c in CODES}
    assert not codes & set(LATHE_ONLY)


def test_help_names_buttons_that_exist(win):
    """Help must not describe controls the GUI does not have."""
    text = " ".join(html for _c, _t, html in TOPICS)
    for label in ("Tool is in: continue", "Cancel (abort)", "Change to this tool",
                  "Make active", "Clear G92", "Load to controller", "Home All"):
        assert label in text
    assert win.tool_change.btn_confirm.text() == "Tool is in: continue"
    assert win.tool_change.btn_cancel.text() == "Cancel (abort)"
    assert "Run from line" in text and "Cancel resume" in text and "Arm resume" in text
    assert "<b>Check</b>" in text and win.edit.buttons["check"].text() == "Check"
    assert win.run.btn_run_from.text() == "Run from line"
    assert win.run.btn_cancel_resume.text() == "Cancel resume"
    assert win.tools.btn_change.text() == "Change to this tool"
    assert win.offsets.btn_activate.text() == "Make active"
    assert win.offsets.btn_clear_g92.text().startswith("Clear G92")
