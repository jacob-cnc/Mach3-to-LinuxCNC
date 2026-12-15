"""Keyboard policy (gui/keyboard.py): Esc aborts, no key moves an axis,
no command button takes focus, Ctrl+n / F1 only navigate."""

import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QAbstractButton, QApplication

from machine.cycle import ProgramState
from tests.gui.test_main_window import make_ready, step, win  # noqa: F401
from tests.gui.test_run_resume import PROGRAM, press_start, ready_with_program


@pytest.fixture
def shown(win, qtbot):
    win.show()
    qtbot.waitExposed(win)
    win.activateWindow()
    QApplication.processEvents()
    return win


def key(w, k, mod=Qt.NoModifier):
    target = QApplication.focusWidget() or w
    QTest.keyClick(target, k, mod)
    QApplication.processEvents()


def positions(win):
    return [a.machine_in for a in win.backend.snapshot.axes]


def test_no_button_can_take_keyboard_focus(win):
    focusable = [b.text() or b.objectName() for b in win.findChildren(QAbstractButton)
                 if b.focusPolicy() != Qt.NoFocus]
    assert focusable == []
    assert win.tabs.tabBar().focusPolicy() == Qt.NoFocus


def test_esc_aborts_a_running_program(shown, clock, tmp_path):
    win = shown
    p = tmp_path / "part.ngc"
    p.write_text(PROGRAM)
    ready_with_program(win, clock, str(p))
    press_start(win, clock)
    step(win, clock, 0.3)
    assert win.backend.snapshot.program_state is ProgramState.RUNNING
    key(win, Qt.Key_Escape)
    step(win, clock, 0.1)
    assert win.backend.snapshot.program_state is ProgramState.IDLE
    assert any(r.command == "abort" for _t, r, _d in win.backend.command_log)


def test_esc_works_while_typing_in_mdi(shown, clock):
    win = shown
    make_ready(win, clock)
    assert win.backend.mdi("G53 G0 X10").ok
    step(win, clock, 0.2)
    assert not win.backend.snapshot.at_rest
    win.tabs.setCurrentWidget(win.manual)
    win.manual.mdi_line.setFocus()
    QApplication.processEvents()
    key(win, Qt.Key_Escape)
    step(win, clock, 0.3)
    s = win.backend.snapshot
    assert s.at_rest and s.axes[0].machine_in < 9.9


@pytest.mark.parametrize("k", [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down,
                               Qt.Key_PageUp, Qt.Key_PageDown, Qt.Key_Space, Qt.Key_Return,
                               Qt.Key_Plus, Qt.Key_Minus])
def test_no_key_moves_an_axis(shown, clock, k):
    win = shown
    make_ready(win, clock)
    before = positions(win)
    for tab in (win.manual, win.run, win.offsets):
        win.tabs.setCurrentWidget(tab)
        QApplication.processEvents()
        for _ in range(3):
            key(win, k)
        step(win, clock, 0.3)
    assert positions(win) == before
    assert win.backend.snapshot.program_state is ProgramState.IDLE


def test_ctrl_number_and_f1_only_navigate(shown, clock):
    win = shown
    make_ready(win, clock)
    before = positions(win)
    key(win, Qt.Key_3, Qt.ControlModifier)
    assert win.tabs.currentWidget() is win.edit
    key(win, Qt.Key_1, Qt.ControlModifier)
    assert win.tabs.currentWidget() is win.manual
    key(win, Qt.Key_F1)
    assert win.tabs.currentWidget() is win.help
    step(win, clock, 0.2)
    assert positions(win) == before


def test_help_lists_every_key():
    from gui.help.content import TOPICS
    from gui.keyboard import KEYS
    body = next(t[2] for t in TOPICS if t[1] == "Keyboard")
    for k, _what in KEYS:
        assert k in body, k
