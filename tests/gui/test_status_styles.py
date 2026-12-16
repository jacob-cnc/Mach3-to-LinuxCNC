from gui.components.widgets import Chip, Lamp


def test_repeated_status_keeps_style_and_updates_text(qtbot, monkeypatch):
    chip, lamp = Chip("Ready", "ok"), Lamp("Start")
    for widget in (chip, lamp):
        qtbot.addWidget(widget)
    lamp.set(True)
    writes = []

    def watch(widget):
        original = widget.setStyleSheet

        def record(style):
            writes.append(widget)
            original(style)

        monkeypatch.setattr(widget, "setStyleSheet", record)

    watch(chip)
    watch(lamp)
    chip.set("Running", "ok")
    lamp.set(True)
    assert chip.text() == "Running" and lamp.on
    assert not writes

    chip.set("Fault", "error")
    lamp.set(True, "status_warning")
    lamp.set(False)
    assert writes == [chip, lamp, lamp]
    assert chip.level == "error" and not lamp.on


def test_stationary_tool_redraws_for_units_and_plane(qtbot):
    from gui.edit.edit_tab import PreviewPlot
    from gui.unit_state import UnitState
    import pytest

    units = UnitState()
    plot = PreviewPlot(units)
    qtbot.addWidget(plot)
    plot.set_tool((1., 2., 3.))
    marker = plot._tool_item
    plot.set_tool((1., 2., 3.))
    assert plot._tool_item is marker
    plot.plane.setCurrentText("XZ")
    units.toggle()
    x, y = plot._tool_item.getData()
    assert (x[0], y[0]) == pytest.approx((25.4, 76.2))
    plot.set_tool((2., 2., 3.))
    assert plot._tool_item.getData()[0][0] == pytest.approx(50.8)
    plot.set_tool(None)
    assert plot._tool_item is None
