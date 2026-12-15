from machine.cycle import CycleAction, CycleLogic, ProgramState

S = ProgramState


def drive(logic, seq, state, t0=0.0, dt=0.01):
    """seq: list of (start, pause, seconds). Returns all events."""
    t = t0
    events = []
    for start, pause, secs in seq:
        for _ in range(int(round(secs / dt))):
            t += dt
            events += logic.update(start, pause, t, state)
    return events


def actions(events):
    return [e.action for e in events if e.action is not None]


def test_press_from_idle_requests_validation_once():
    lg = CycleLogic()
    ev = drive(lg, [(False, False, 0.1), (True, False, 1.0)], S.IDLE)
    assert actions(ev) == [CycleAction.START_REQUEST]


def test_button_held_at_startup_is_not_a_press():
    lg = CycleLogic()
    ev = drive(lg, [(True, False, 1.0)], S.IDLE)
    assert actions(ev) == []
    ev = drive(lg, [(False, False, 0.1), (True, False, 0.1)], S.IDLE, t0=2)
    assert actions(ev) == [CycleAction.START_REQUEST]


def test_bounce_is_filtered():
    lg = CycleLogic(debounce_s=0.03)
    seq = [(False, False, 0.1)] + [(True, False, 0.01), (False, False, 0.01)] * 5
    assert actions(drive(lg, seq, S.IDLE)) == []


def test_state_dependent_start():
    for state, expect in [(S.PAUSED, [CycleAction.RESUME]),
                          (S.STEP_WAIT, [CycleAction.STEP]),
                          (S.RUNNING, []), (S.FAULTED, []), (S.NOT_READY, [])]:
        lg = CycleLogic()
        ev = drive(lg, [(False, False, 0.1), (True, False, 0.1)], state)
        assert actions(ev) == expect, state
        if not expect:
            assert ev and ev[0].reason.startswith("start ignored")


def test_step_advances_once_per_press():
    lg = CycleLogic()
    seq = [(False, False, 0.1), (True, False, 0.1), (False, False, 0.1),
           (True, False, 0.1)]
    assert actions(drive(lg, seq, S.STEP_WAIT)) == [CycleAction.STEP, CycleAction.STEP]


def test_pause_holds_only_while_running_and_never_resumes():
    lg = CycleLogic()
    ev = drive(lg, [(False, False, 0.1), (False, True, 0.1)], S.RUNNING)
    assert actions(ev) == [CycleAction.HOLD]
    lg = CycleLogic()
    ev = drive(lg, [(False, False, 0.1), (False, True, 0.1)], S.PAUSED)
    assert actions(ev) == []


def test_start_ignored_while_pause_held():
    lg = CycleLogic()
    ev = drive(lg, [(False, False, 0.1), (False, True, 0.1), (True, True, 0.1)], S.PAUSED)
    assert actions(ev) == []


def test_reset_requires_fresh_release():
    lg = CycleLogic()
    drive(lg, [(False, False, 0.1)], S.IDLE)
    lg.reset()
    assert actions(drive(lg, [(True, False, 0.5)], S.IDLE, t0=1)) == []
