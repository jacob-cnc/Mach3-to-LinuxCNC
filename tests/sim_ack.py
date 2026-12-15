"""Opt-in observation of the SIM backend only. Never poll or send for the trace."""
import json
import os
import sys
import threading
import time


class CommandTrace:
    def __init__(self, backend, index, events):
        self.target = backend._cmd
        self.stat = backend._stat
        self.index = index
        self.events = events
        self.waiters = 0
        self.after_timeout = False

    def record(self, event, **fields):
        def number(obj, name):
            try:
                value = getattr(obj, name, None)
            except Exception:
                return None
            return value if isinstance(value, (int, float)) else None

        self.events.append(dict(ns=time.monotonic_ns(), test=os.getenv("PYTEST_CURRENT_TEST"),
                                connection=self.index, thread=threading.get_ident(),
                                event=event, waiting=self.waiters,
                                serial=number(self.target, "serial"),
                                cached={k: number(self.stat, k) for k in (
                                    "echo_serial_number", "task_mode", "task_state",
                                    "interp_state", "state", "exec_state", "heartbeat")},
                                **fields))

    def __getattr__(self, name):
        method = getattr(self.target, name)
        if not callable(method):
            return method

        def observed(*args, **kwargs):
            wait = name == "wait_complete"
            fields = dict(method=name, caller=sys._getframe(1).f_code.co_name)
            if name == "mode" and args and isinstance(args[0], int):
                fields["mode"] = args[0]
            self.record("begin", **fields)
            if wait:
                self.waiters += 1
            try:
                result = method(*args, **kwargs)
            except BaseException as error:
                self.record("error", exception=type(error).__name__, **fields)
                raise
            finally:
                if wait:
                    self.waiters -= 1
            if wait:
                fields["result"] = result if isinstance(result, int) else None
                if result == -1:
                    self.after_timeout = True
            self.record("end", **fields)
            return result

        return observed


def traced_class(base, events, first_timeout=None):
    class TracedBackend(base):
        connections = 0
        captured = False

        def _connect(self):
            super()._connect()
            if self._cmd is not None:
                self.connections += 1
                self._cmd = CommandTrace(self, self.connections, events)
                self._cmd.record("connected")

        def poll(self):
            snap = super().poll()
            if self._cmd is not None and self._cmd.after_timeout:
                self._cmd.record("poll_after_timeout", connected=snap.connected,
                                 freshness=snap.freshness.value)
                self._cmd.after_timeout = False
                if first_timeout is not None and not self.captured:
                    self.captured = True
                    save_trace(first_timeout, events)
            return snap

    return TracedBackend


def save_trace(path, events):
    with path.open("x", encoding="utf8") as output:
        for event in events:
            print(json.dumps(event), file=output)
