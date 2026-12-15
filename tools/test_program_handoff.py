"""P4.7 executable specification. No controller, file loading or motion commands."""
from dataclasses import dataclass, replace
from hashlib import sha256
import unittest


@dataclass(frozen=True)
class Snapshot:
    session: int
    load: int
    digest: str
    setup: str  # Revision of pose, offsets, INI, limits, tools and interpreter state
    profile: str = "sim"


class Review:
    def __init__(self):
        self.generation = 0
        self.pending = self.passed = None

    def invalidate(self):
        self.generation += 1
        self.pending = self.passed = None

    def begin(self, loaded):
        self.invalidate()
        self.pending = (self.generation, loaded)
        return self.pending

    def finish(self, ticket, current, outcome):
        if ticket is None or ticket != self.pending:
            return
        self.pending = None
        if current == ticket[1] and outcome == "pass":
            self.passed = current

    def eligible(self, current, *, fresh_edge, ready):
        return bool(fresh_edge and ready and current and current.profile == "sim"
                    and current.digest and current.setup and self.passed == current)


class TestProgramHandoff(unittest.TestCase):
    def setUp(self):
        self.loaded = Snapshot(1, 1, sha256(b"fixture-A").hexdigest(), "setup-1")
        self.review = Review()
        self.ticket = self.review.begin(self.loaded)

    def allowed(self, snapshot):
        return self.review.eligible(snapshot, fresh_edge=True, ready=True)

    def test_identity_and_profile(self):
        self.review.finish(self.ticket, self.loaded, "pass")
        self.assertTrue(self.allowed(self.loaded))
        for change in (dict(load=2), dict(session=2), dict(setup="touch-off"),
                       dict(digest=sha256(b"fixture-B").hexdigest()),
                       dict(profile="mock"), dict(profile="live")):
            with self.subTest(change=change):
                self.assertFalse(self.allowed(replace(self.loaded, **change)))

    def test_rejected_check_and_replayed_result(self):
        for outcome in ("timeout", "unsupported", "partial", "error", "unknown"):
            ticket = self.review.begin(self.loaded)
            self.review.finish(ticket, self.loaded, outcome)
            self.review.finish(ticket, self.loaded, "pass")
            self.assertFalse(self.allowed(self.loaded))

    def test_out_of_order_completion(self):
        newer = self.review.begin(self.loaded)
        self.review.finish(self.ticket, self.loaded, "pass")
        self.assertFalse(self.allowed(self.loaded))
        self.review.finish(newer, self.loaded, "pass")
        self.assertTrue(self.allowed(self.loaded))
        self.review.begin(self.loaded)
        self.assertFalse(self.allowed(self.loaded))

    def test_setup_changes_during_check(self):
        self.review.finish(self.ticket, replace(self.loaded, setup="tool edit"), "pass")
        self.assertFalse(self.allowed(self.loaded))

    def test_cancel_discards_pending(self):
        self.review.invalidate()
        self.review.finish(self.ticket, self.loaded, "pass")
        self.assertFalse(self.allowed(self.loaded))

    def test_held_button_and_existing_inhibits(self):
        self.review.finish(self.ticket, self.loaded, "pass")
        for edge, ready in ((False, True), (True, False), (False, False)):
            self.assertFalse(self.review.eligible(self.loaded, fresh_edge=edge, ready=ready))
