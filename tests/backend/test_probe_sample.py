"""Controller status can retain a trip even when a current HAL read fails."""
import pytest

from machine.interface import Freshness, OperatingMode
from machine.live_backend import LiveBackend, STALE_AFTER_S
from machine.probing import ProbeConfig
from tests.backend.test_live_backend import FakeComp, fake_linuxcnc, write_ini


@pytest.mark.parametrize("loss", ["probe-work", "probe-tool", "probe-fault", "probe-select",
                                  "short", "nonfinite", "operator", "nml", "earlier", None])
def test_probe_completion_requires_current_evidence(tmp_path, loss):
    module, st, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    backend._cmd.abort = lambda: calls.append("abort")
    backend._probe_cfg = ProbeConfig(work_probe=True, tool_setter=True)
    backend._comp = FakeComp({"probe-work": False, "probe-tool": False,
                              "probe-select": 1, "probe-fault": False})
    backend._bound = set(backend._comp)
    backend._probe_run = dict(kind="work", select=1, started=True, id="p",
                              other=["mill_work_slow_touch_ok"])
    st.probe_tripped = True
    st.probed_position = (1., 2., -0.6)
    if loss in backend._bound:
        del backend._comp[loss]
    elif loss == "short":
        st.probed_position = (1., 2.)
    elif loss == "nonfinite":
        st.probed_position = (1., 2., float("nan"))
    module.NML_ERROR, module.OPERATOR_ERROR, module.NML_TEXT = 1, 2, 3
    kind = {"operator": 2, "nml": 1, "earlier": 2}.get(loss, 3)
    channel = iter([(kind, "controller event")])
    backend._err.poll = lambda: next(channel, None)
    if loss == "earlier":
        st.inpos = False
        assert backend.poll().probe_busy
        st.inpos = True
    snap = backend.poll()
    assert snap.connected and not snap.probe_busy
    assert snap.probe_result.ok == (loss is None)
    assert snap.probe_result.machine_in == (() if loss else st.probed_position)
    if loss in ("operator", "nml", "earlier"):
        assert "controller event" in snap.probe_result.error
        assert not snap.probe_result.contacts
    assert backend._comp["probe-select"] == 0
    if loss in backend._bound:
        assert "abort" in calls


@pytest.mark.parametrize("failure", ["timer", "read", "disconnect"])
def test_probe_monitoring_gap_invalidates_retained_trip(tmp_path, failure):
    module, st, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    now = [100.0]
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module, clock=lambda: now[0])
    backend._probe_cfg = ProbeConfig(work_probe=True, tool_setter=True)
    backend._comp = FakeComp({"probe-work": False, "probe-tool": False,
                              "probe-select": 1, "probe-fault": False})
    backend._bound = set(backend._comp)
    backend._probe_run = dict(kind="work", select=1, started=True, id="gap",
                              other=["mill_work_slow_touch_ok"])
    st.inpos = False
    assert backend.poll().probe_busy
    st.probe_tripped = True
    st.probed_position = (1., 2., -0.6)
    if failure == "disconnect":
        backend.poll_failed("lost")
        assert not backend.poll().connected
    else:
        if failure == "read":
            st.poll = lambda: now.__setitem__(0, now[0] + STALE_AFTER_S + .01)
            assert backend.poll().freshness is Freshness.STALE
            st.poll = lambda: None
        else:
            now[0] += STALE_AFTER_S + .01
        assert backend.poll().probe_busy
        st.inpos = True
    snap = backend.poll()
    assert not snap.probe_busy and snap.probe_result.request_id == "gap"
    assert not snap.probe_result.ok and not snap.probe_result.machine_in
    assert not snap.probe_result.contacts
    assert backend._comp["probe-select"] == 0


@pytest.mark.parametrize("kind,values", [("bore", (6., 4., 5., 3.)),
                                         ("boss", (6., 4., 5., 3.)),
                                         ("corner", (6., 4.))])
@pytest.mark.parametrize("trip", [False, True])
def test_compound_report_requires_confirmed_trip(tmp_path, kind, values, trip):
    module, st, _ = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    backend._probe_cfg = ProbeConfig(work_probe=True, tool_setter=True)
    backend._comp = FakeComp({"probe-work": False, "probe-tool": False,
                              "probe-select": 1, "probe-fault": False})
    backend._bound = set(backend._comp)
    report = f"mill_probe_{kind} " + " ".join(map(str, values))
    backend._probe_run = dict(kind=kind, select=1, started=True, id="compound",
                              units="G20", other=[report], errors=[] if trip else ["aborted"])
    st.probe_tripped = trip
    st.probed_position = (1., 2., -0.6)
    result = backend.poll().probe_result
    assert result.ok is trip
    assert result.machine_in == (st.probed_position if trip else ())
    assert result.contacts == (values if trip else ())
    assert result.error == ("" if trip else "aborted")


def test_soft_limit_refusal_names_the_axis(tmp_path):
    """Mill PC, 2026-12-18: the setter's first move was refused with
    'Exceeded POSITIVE soft limit (0.00010) on joint 2' followed by the generic
    'Joint must be unhomed, jogged into limits, rehomed'. The result must keep
    the line that names the axis and value."""
    module, st, calls = fake_linuxcnc(write_ini(tmp_path, "sim"))
    backend = LiveBackend(OperatingMode.SIM, linuxcnc_module=module)
    backend._probe_cfg = ProbeConfig(work_probe=True, tool_setter=True)
    backend._comp = FakeComp({"probe-work": False, "probe-tool": False,
                              "probe-select": 2, "probe-fault": False})
    backend._bound = set(backend._comp)
    backend._probe_run = dict(kind="tool", select=2, started=True, id="t", t0=0.0)
    module.NML_ERROR, module.OPERATOR_ERROR, module.NML_TEXT = 1, 2, 3
    channel = iter([(1, "Exceeded POSITIVE soft limit (0.00010) on joint 2"),
                    (1, "Joint must be unhomed, jogged into limits, rehomed")])
    backend._err.poll = lambda: next(channel, None)
    snap = backend.poll()
    assert not snap.probe_busy and not snap.probe_result.ok
    assert "POSITIVE soft limit (0.00010) on joint 2" in snap.probe_result.error
