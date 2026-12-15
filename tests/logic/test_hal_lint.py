"""HAL lint rules (tools/hal_lint.py) on netlists in halcmd -s format."""

import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("hal_lint", os.path.join(ROOT, "tools",
                                                                       "hal_lint.py"))
hal_lint = importlib.util.module_from_spec(spec)
sys.modules["hal_lint"] = hal_lint          # dataclasses look the module up
spec.loader.exec_module(hal_lint)

GOOD_SIG = """\
bit    TRUE  estop-ok ==> estop-chain.in-00 ==> mill-gui.estop-ok
bit    FALSE  estop-enable <== estop-chain.and ==> iocontrol.0.emc-enable-in
bit    FALSE  tool-change-request <== iocontrol.0.tool-change ==> tc-request-n.in ==> mill-gui.tool-change-request
s32    0  tool-change-number <== iocontrol.0.tool-prep-number ==> mill-gui.tool-change-number
bit    FALSE  tool-changed <== mill-gui.tool-changed ==> tc-ack-edge.in
bit    FALSE  tool-change-acked ==> iocontrol.0.tool-changed <=> tc-ack-latch.out ==> mill-gui.tool-change-acked
"""
GOOD_PIN = """\
iocontrol bit   IN FALSE iocontrol.0.emc-enable-in <== estop-enable
iocontrol bit   OUT FALSE iocontrol.0.tool-change ==> tool-change-request
iocontrol bit   IN FALSE iocontrol.0.tool-changed <== tool-change-acked
iocontrol s32   OUT 0 iocontrol.0.tool-prep-number ==> tool-change-number
iocontrol bit   OUT FALSE iocontrol.0.coolant-flood
iocontrol bit   OUT FALSE iocontrol.0.coolant-mist
mill-gui bit   IN TRUE mill-gui.estop-ok <== estop-ok
mill-gui bit   IN FALSE mill-gui.tool-change-request <== tool-change-request
mill-gui s32   IN 0 mill-gui.tool-change-number <== tool-change-number
mill-gui bit   OUT FALSE mill-gui.tool-changed ==> tool-changed
mill-gui bit   IN FALSE mill-gui.tool-change-acked <== tool-change-acked
"""


def run(sig=GOOD_SIG, pin=GOOD_PIN, **kw):
    return hal_lint.lint(hal_lint.parse_signals(sig), hal_lint.parse_pins(pin), **kw)


def test_good_netlist_is_clean():
    r = run()
    assert r.errors == [] and r.warnings == []
    assert "0 error(s)" in r.text()


def test_io_pin_counts_as_writer():
    s = hal_lint.parse_signals(GOOD_SIG)["tool-change-acked"]
    assert s.writers == ["tc-ack-latch.out"]
    assert "iocontrol.0.tool-changed" in s.readers


def test_writerless_internal_signal_is_an_error_but_field_inputs_are_not():
    r = run(GOOD_SIG + "bit    FALSE  estop-ok-valid ==> estop-valid-sink.in0\n"
            "bit    FALSE  jog-ok-1 ==> jog-ok-b.in0\n")
    assert len(r.errors) == 1 and "jog-ok-1: no writer" in r.errors[0]


def test_two_writers_and_dead_ends():
    r = run(GOOD_SIG + "bit    FALSE  x <== a.out <== b.out ==> c.in\n"
            "bit    FALSE  y <== d.out\n")
    assert any("x: 2 writers" in e for e in r.errors)
    assert r.warnings == ["signal y: written by d.out but read by nothing"]


def test_gui_pins_must_link_to_their_own_name():
    pin = GOOD_PIN.replace("mill-gui.estop-ok <== estop-ok", "mill-gui.estop-ok <== estop-x")
    pin += "mill-gui bit   IN FALSE mill-gui.cycle-start\n"
    r = run(pin=pin)
    assert any("mill-gui.estop-ok: linked to estop-x" in e for e in r.errors)
    assert any("mill-gui.cycle-start: not linked" in e for e in r.errors)
    assert any("no mill-gui" in e for e in run(pin="").errors)
    assert not any("no mill-gui" in e for e in run(pin="", gui_required=False).errors)


def test_coolant_must_stay_unlinked_review_d():
    pin = GOOD_PIN.replace("iocontrol.0.coolant-flood", "iocontrol.0.coolant-flood ==> pump")
    assert any("coolant-flood" in e and "review D" in e for e in run(pin=pin).errors)


def test_direct_gui_acknowledgement_is_refused_r15():
    sig = GOOD_SIG.replace(
        "bit    FALSE  tool-changed <== mill-gui.tool-changed ==> tc-ack-edge.in",
        "bit    FALSE  tool-changed <== mill-gui.tool-changed ==> iocontrol.0.tool-changed")
    pin = GOOD_PIN.replace("iocontrol.0.tool-changed <== tool-change-acked",
                           "iocontrol.0.tool-changed <== tool-changed")
    assert any("R15" in e for e in run(sig, pin).errors)


def test_missing_required_link():
    pin = GOOD_PIN.replace("iocontrol.0.emc-enable-in <== estop-enable",
                           "iocontrol.0.emc-enable-in")
    assert any("emc-enable-in: must be linked" in e for e in run(pin=pin).errors)


def test_raw_probe_on_motion_input_is_refused_r17():
    pin = GOOD_PIN + "motion bit   IN FALSE motion.probe-input <== probe-tool\n"
    sig = GOOD_SIG + "bit    FALSE  probe-tool ==> motion.probe-input\n"
    assert any("R17" in e for e in run(sig, pin).errors)
    ok_pin = GOOD_PIN + "motion bit   IN FALSE motion.probe-input <== probe-input\n"
    ok_sig = GOOD_SIG + "bit    FALSE  probe-input <== probe-any.out ==> motion.probe-input\n"
    assert not any("R17" in e for e in run(ok_sig, ok_pin).errors)
