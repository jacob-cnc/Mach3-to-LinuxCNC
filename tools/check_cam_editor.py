"""P4.6 offline CAM editor round trip. Supply a trusted GUI source directory."""
from dataclasses import replace
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile, ZIP_DEFLATED

from cam_review import review
from check_staged_cam import compare, compare_digest, read_report, verify_revisions

CAM = Path(__file__).resolve().parents[1] / "docs" / "cam"


class EditorReview(unittest.TestCase):
    def check_selection(self, report, backend, ed):
        snapshot = backend.poll()
        comparison = compare(report, Path(snapshot.program_file))
        self.assertTrue(comparison["matches"])
        if not run_digest:
            return
        from unittest.mock import patch
        from gui.run.run_tab import RunTab
        tab = RunTab(backend, UnitState(), ed.gate)
        try:
            tab.update_snapshot(snapshot)
            self.assertTrue(tab.btn_digest.isEnabled())
            # Capture the button output without touching the operator's clipboard.
            with patch("gui.run.run_tab.QApplication") as application:
                tab.btn_digest.click()
                application.clipboard.return_value.setText.assert_called_once_with(
                    comparison["expected"])
                copied = application.clipboard.return_value.setText.call_args.args[0]
                self.assertEqual(compare_digest(report, copied), comparison)
        finally:
            tab.close_review()
            tab.close()
            tab.deleteLater()

    def assert_selected(self, backend, snapshot, digest):
        selected = backend.poll().program_file
        self.assertEqual(selected, snapshot.path)
        self.assertEqual(hashlib.sha256(Path(selected).read_bytes()).hexdigest(), digest)

    def test_platform_revisions_need_explicit_load(self):
        root = CAM / "freecad/reconciled"
        names = {f"plate-{source}-v{revision}-G{code}.txt"
                 for source in ("mm", "inch") for revision in (1, 2) for code in (20, 21)}
        manifests = []
        for folder in (root, root / "windows"):
            rows = (folder / "SHA256SUMS").read_text().splitlines()
            self.assertEqual(len(rows), len(names))
            hashes = dict(line.split("  ")[::-1] for line in rows)
            self.assertEqual(set(hashes), names)
            self.assertEqual({p.name for p in folder.glob("*.txt")}, names)
            for name in names:
                data = (folder / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), hashes[name], name)
            manifests.append(hashes)
        for first in sorted(root / name for name in names):
            with self.subTest(name=first.name):
                second = root / "windows" / first.name
                self.assertNotEqual(first.read_bytes(), second.read_bytes())
                self.assertEqual(first.read_text(), second.read_text())
                backend = MockBackend()
                ed = EditTab(backend, UnitState())
                try:
                    self.assertTrue(ed.open_file(str(first)))
                    self.assertTrue(ed.load_to_controller().ok)
                    previous = ed.gate.loaded
                    self.assert_selected(backend, previous, manifests[0][first.name])
                    self.assertTrue(ed.open_file(str(second)))
                    ed.build_preview()
                    self.assertTrue(ed.editor_status().dirty)
                    self.assertIs(ed.gate.loaded, previous)
                    self.assert_selected(backend, previous, manifests[0][first.name])
                    self.assertEqual(Path(previous.path).read_bytes(), first.read_bytes())
                    self.assertEqual(len(backend.command_log), 1)
                    self.assertTrue(ed.load_to_controller().ok)
                    self.assertFalse(ed.editor_status().dirty)
                    self.assert_selected(backend, ed.gate.loaded, manifests[1][first.name])
                    self.assertEqual(Path(ed.gate.loaded.path).read_bytes(), second.read_bytes())
                    self.assertEqual(Path(previous.path).read_bytes(), first.read_bytes())
                    self.assertEqual(len(backend.command_log), 2)
                finally:
                    ed.close()
                    ed.deleteLater()
                    app.processEvents()

    def test_saved_programs(self):
        paths = sorted((CAM / "freecad/generic").glob("*.txt"))
        self.assertEqual(len(paths), 8)
        pure = sorted((CAM / "purecut/controlled").glob("*.txt"))
        self.assertEqual(len(pure), 4)
        for path in paths + pure:
            with self.subTest(path=path.name), tempfile.TemporaryDirectory() as tmp:
                self.exercise(path, Path(tmp))

    def test_active_snapshot(self):
        root = CAM / "freecad/generic"
        old = root / "plate-mm-v1-G21.txt"
        new = root / "plate-mm-v2-G21.txt"
        for state in (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                backend = MockBackend()
                ed = EditTab(backend, UnitState())
                try:
                    self.assertTrue(ed.open_file(str(old)))
                    ed.build_preview()
                    self.assertTrue(ed.load_to_controller().ok)
                    snapshot = ed.gate.loaded
                    staged = Path(snapshot.path)
                    idle = backend.poll()
                    self.assertEqual(idle.program_file, snapshot.path)
                    ed.update_snapshot(replace(idle, program_state=state))
                    self.assertTrue(ed.open_file(str(new)))
                    ed.editor.insertPlainText("(separate revision)\n")
                    copy = Path(tmp) / "next.ngc"
                    self.assertTrue(ed.save_to(str(copy)))
                    ed.build_preview()
                    self.assertTrue(ed.preview_current())
                    self.assertFalse(ed.buttons["load"].isEnabled())
                    self.assertIsNone(ed.load_to_controller())
                    self.assertEqual(len(backend.command_log), 1)
                    self.assertIs(ed.gate.loaded, snapshot)
                    self.assertEqual(staged.read_bytes(), old.read_bytes())
                    ed.update_snapshot(replace(idle, program_state=ProgramState.IDLE))
                    self.assertEqual(len(backend.command_log), 1)
                    self.assertTrue(ed.load_to_controller().ok)
                    self.assertEqual(Path(ed.gate.loaded.path).read_bytes(), copy.read_bytes())
                    self.assertEqual(staged.read_bytes(), old.read_bytes())
                finally:
                    ed.close()
                    ed.deleteLater()
                    app.processEvents()

    def test_reconciled_job_protected_from_previous_revision(self):
        root = CAM / "freecad/reconciled"
        for folder in (root, root / "windows"):
            manifest = dict(line.split("  ")[::-1]
                            for line in (folder / "SHA256SUMS").read_text().splitlines())
            jobs = sorted(folder.glob("*-v2-*.txt"))
            self.assertEqual(len(jobs), 4)
            for job in jobs:
                old = job.with_name(job.name.replace("-v2-", "-v1-"))
                for state in (ProgramState.RUNNING, ProgramState.PAUSED, ProgramState.STEP_WAIT):
                    with self.subTest(job=job, state=state):
                        self.protect_revision(job, old, manifest, state)

    def protect_revision(self, job, old, manifest, state):
        backend = MockBackend()
        ed = EditTab(backend, UnitState())
        try:
            self.assertTrue(ed.open_file(str(job)))
            ed.build_preview()
            self.assertTrue(ed.load_to_controller().ok)
            selected = ed.gate.loaded
            digest = manifest[job.name]
            self.assertEqual(selected.digest, digest)
            self.assert_selected(backend, selected, digest)
            # Inject both sides of the transition without executing any moves.
            backend._prog_state = state
            ed.update_snapshot(replace(backend.snapshot, program_state=state))
            self.assertTrue(ed.open_file(str(old)))
            ed.build_preview()
            self.assertTrue(ed.editor_status().dirty)
            self.assertFalse(ed.save_to(selected.path))
            self.assertFalse(ed.buttons["load"].isEnabled())
            self.assertIsNone(ed.load_to_controller())
            self.assertEqual(len(backend.command_log), 1)
            self.assertIs(ed.gate.loaded, selected)
            self.assertFalse(backend.load_program(str(old)).ok)
            backend._prog_state = ProgramState.IDLE
            self.assert_selected(backend, selected, digest)
            ed.update_snapshot(replace(backend.snapshot, program_state=ProgramState.IDLE))
            self.assertEqual(len(backend.command_log), 2)
            self.assertTrue(ed.load_to_controller().ok)
            self.assert_selected(backend, ed.gate.loaded, manifest[old.name])
            self.assertNotEqual(ed.gate.loaded.path, selected.path)
            self.assertEqual(Path(selected.path).read_bytes(), job.read_bytes())
        finally:
            ed.close()
            ed.deleteLater()
            app.processEvents()

    def test_same_path_regeneration(self):
        """A postprocessor replaces the source while the operator reviews it."""
        root = CAM / "freecad/reconciled"
        for folder in (root, root / "windows"):
            manifest = dict(line.split("  ")[::-1]
                            for line in (folder / "SHA256SUMS").read_text().splitlines())
            for old in sorted(folder.glob("*-v1-*.txt")):
                new = old.with_name(old.name.replace("-v1-", "-v2-"))
                with self.subTest(old=old), tempfile.TemporaryDirectory() as tmp:
                    source = Path(tmp) / "plate.ngc"
                    source.write_bytes(old.read_bytes())
                    backend = MockBackend()
                    ed = EditTab(backend, UnitState())
                    try:
                        self.assertTrue(ed.open_file(str(source)))
                        self.assertTrue(ed.load_to_controller().ok)
                        previous = ed.gate.loaded
                        self.assert_selected(backend, previous, manifest[old.name])
                        replacement = source.with_suffix(".tmp")
                        replacement.write_bytes(new.read_bytes())
                        replacement.replace(source)
                        self.assertIsNone(ed.load_to_controller())
                        self.assert_selected(backend, previous, manifest[old.name])
                        self.assertTrue(ed.open_file(str(source)))
                        ed.build_preview()
                        self.assertTrue(ed.editor_status().dirty)
                        self.assert_selected(backend, previous, manifest[old.name])
                        self.assertEqual(len(backend.command_log), 1)
                        self.assertTrue(ed.load_to_controller().ok)
                        self.assert_selected(backend, ed.gate.loaded, manifest[new.name])
                        self.assertEqual(len(backend.command_log), 2)
                        self.assertEqual(Path(previous.path).read_bytes(), old.read_bytes())
                    finally:
                        ed.close()
                        ed.deleteLater()
                        app.processEvents()

    def test_regeneration(self):
        root = CAM / "freecad"
        hashes = json.loads((root / "generic.json").read_text())
        retained = root / "reconciled"
        if os.linesep == "\r\n":
            retained = retained / "windows"
        manifest = dict(line.split("  ")[::-1] for line in
                        (retained / "SHA256SUMS").read_text().splitlines())
        paths = sorted((root / "generic").glob("*-v1-*.txt"))
        self.assertEqual(len(paths), 4)
        for old in paths:
            with self.subTest(name=old.name), tempfile.TemporaryDirectory() as tmp:
                new = old.with_name(old.name.replace("-v1-", "-v2-"))
                for post in (old, new):
                    self.assertEqual(hashlib.sha256(post.read_bytes()).hexdigest(),
                                     hashes[post.name]["review_sha256"])
                source = root / (new.stem.rsplit("-", 1)[0] + ".FCStd")
                backend = MockBackend()
                ed = EditTab(backend, UnitState())
                try:
                    edited = Path(tmp) / "operator.ngc"
                    final = Path(tmp) / "reconciled.ngc"
                    note = "(offline revision review)"
                    for post, target in ((old, edited), (new, final)):
                        self.assertTrue(ed.open_file(str(post)))
                        ed.editor.insertPlainText(note + "\n")
                        self.assertTrue(ed.save_to(str(target)))
                    for post, saved in ((old, edited), (new, final)):
                        expected = retained / post.name
                        self.assertEqual(saved.read_bytes(), expected.read_bytes())
                        self.assertEqual(hashlib.sha256(saved.read_bytes()).hexdigest(),
                                         manifest[post.name])
                    metric = new.stem.endswith("G21")
                    result = review(source, old, edited, new, reconciled=final,
                                    job=new.stem, units="mm" if metric else "inch",
                                    origin="G54 top center", tools="T1,T2",
                                    post="FreeCAD 26.3 generic")
                    self.assertTrue(result["review_required"])
                    self.assertIn("-" + note, result["replacing_edited"])
                    self.assertEqual([x for x in result["changes_from_regenerated"]
                                      if x.startswith(("+", "-"))][2:], ["+" + note])
                    depth = "Z-3.809999" if metric else "Z-0.150000"
                    for key in ("cam_changes", "changes_from_edited"):
                        self.assertTrue(any(x.startswith("+G1 " + depth)
                                            for x in result[key]))
                    self.assertFalse(backend.command_log)
                    self.assertTrue(ed.open_file(str(final)))
                    ed.build_preview()
                    self.assertTrue(ed.load_to_controller().ok)
                    staged = Path(ed.gate.loaded.path)
                    digest = result["files"]["reconciled"]["sha256"]
                    self.assert_selected(backend, ed.gate.loaded, digest)
                    self.assertEqual(hashlib.sha256(staged.read_bytes()).hexdigest(), digest)
                    self.assertTrue(ed.open_file(str(old)))
                    self.assert_selected(backend, ed.gate.loaded, digest)
                    self.assertEqual(hashlib.sha256(staged.read_bytes()).hexdigest(), digest)
                    self.assertEqual(ed.gate.loaded.path, str(staged))
                    self.assertEqual(len(backend.command_log), 1)
                finally:
                    ed.close()
                    ed.deleteLater()
                    app.processEvents()

    def test_retained_sim_selection(self):
        """Compare Run and staged bytes with actual SIM logs, preserving LF on Windows."""
        from check_plate_cycles import checked_samples

        root = CAM / "freecad"
        kept = root / "reconciled"
        hashes = checked_samples(kept)
        self.assertEqual(len(hashes), 4)
        for name, digest in hashes.items():
            with self.subTest(name=name):
                old = name.replace("-v2-", "-v1-")
                source = root / (Path(name).stem.rsplit("-", 1)[0] + ".FCStd")
                report = review(source, root / "generic" / old, kept / old,
                                root / "generic" / name, reconciled=kept / name,
                                job=Path(name).stem, units="mm" if "G21" in name else "inch",
                                origin="G54", tools="T1,T2", post="FreeCAD generic")
                self.assertEqual(report["files"]["reconciled"]["sha256"], digest)
                backend = MockBackend()
                self.assertFalse(backend.poll().program_file)
                ed = EditTab(backend, UnitState())
                try:
                    self.assertTrue(ed.open_file(str(kept / name)))
                    self.assertTrue(ed.load_to_controller().ok)
                    self.assert_selected(backend, ed.gate.loaded, digest)
                    self.check_selection(report, backend, ed)
                    for candidate in (kept / old, root / "generic" / name, kept / "windows" / name):
                        self.assertFalse(compare(report, candidate)["matches"])
                    print(name, digest, flush=True)
                finally:
                    ed.close()
                    ed.deleteLater()
                    app.processEvents()
        if restart:
            subprocess.run([sys.executable, "-B", __file__, gui_root,
                            *(["--run-digest"] if run_digest else []),
                            "EditorReview.test_retained_sim_selection"], check=True, timeout=120)

    def test_feed_edit_across_regeneration(self):
        root = CAM / "freecad"
        by_output = {}
        packets = {}
        for source in ("inch", "mm"):
            for code in (20, 21):
                with self.subTest(source=source, code=code), tempfile.TemporaryDirectory() as tmp:
                    posts = [root / "generic" / f"plate-{source}-v{v}-G{code}.txt" for v in (1, 2)]
                    saved = [Path(tmp) / f"edit{v}.ngc" for v in (1, 2)]
                    clock = FakeClock() if playback else None
                    backend = MockBackend(clock=clock) if playback else MockBackend()
                    ed = EditTab(backend, UnitState())
                    try:
                        # Synthetic offline edit to only the first pocket plunge.
                        feed, replacement = ("F100.00000", "F76.20000") if code == 21 else (
                            "F3.93701", "F3.00000")
                        for post, target in zip(posts, saved):
                            self.assertTrue(ed.open_file(str(post)))
                            ed.build_preview()
                            self.assertTrue(ed.preview_current())
                            text = ed.text()
                            line = next(s for s in text.splitlines() if s.startswith("G1 Z-"))
                            self.assertTrue(line.endswith(feed))
                            self.assertEqual(text.index(feed), text.index(line) + line.index(feed))
                            ed.editor.setPlainText(text.replace(feed, replacement, 1))
                            self.assertFalse(ed.preview_current())
                            self.assertTrue(ed.save_to(str(target)))
                            self.assertEqual(target.read_text(), post.read_text().replace(feed, replacement, 1))
                        revisions = (root / f"plate-{source}-v2.FCStd", posts[0], saved[0],
                                     posts[1], saved[1])
                        report = review(*revisions[:4], reconciled=saved[1],
                                        job=f"plate-{source}-v2", origin="G54", tools="T1 T2",
                                        post="FreeCAD generic", units="inch" if code == 20 else "mm")
                        record = saved[1].with_suffix(".json")
                        record.write_text(json.dumps(report), encoding="utf8")
                        self.assertTrue(report["review_required"])
                        self.assertFalse(compare(report, saved[0])["matches"])
                        self.assertFalse(compare(report, posts[1])["matches"])
                        self.assertTrue(any(s.startswith("+G1 " + ("Z-3.809999" if code == 21 else "Z-0.150000"))
                                            for s in report["changes_from_edited"]))
                        self.assertFalse(backend.command_log)
                        self.assertTrue(ed.open_file(str(saved[1])))
                        ed.build_preview()
                        self.assertTrue(ed.preview_current() and ed.preview._segments)
                        self.assertTrue(ed.load_to_controller().ok)
                        retained = read_report(record)
                        verify_revisions(retained, *revisions)
                        self.check_selection(retained, backend, ed)
                        self.assertEqual(len(backend.command_log), 1)
                        if playback:
                            initial = self.play_revision(backend, clock, retained)
                            if restart:
                                output = Path(tmp) / "replay.json"
                                subprocess.run([sys.executable, "-B", __file__, gui_root,
                                                "--reopen", record, output, *revisions,
                                                *(["--run-digest"] if run_digest else [])],
                                               check=True, timeout=120)
                                replay = json.loads(output.read_text(encoding="utf8"))
                                self.assertEqual(initial, replay)
                                if packet_path:
                                    packets[f"{source}-G{code}"] = {
                                        p.name: p.read_bytes() for p in (*revisions, record, output)
                                    }
                                # The CAD documents differ, but for a given post unit the
                                # two source systems describe the same synthetic plate.
                                signature = (initial["samples"], initial["trace_sha256"])
                                self.assertEqual(by_output.setdefault(code, signature), signature)
                                print(f"{source} G{code}: {initial['samples']} samples matched "
                                      f"after restart, trace {initial['trace_sha256']}")
                    finally:
                        ed.close()
                        ed.deleteLater()
                        app.processEvents()

        if restart:
            self.assertEqual(set(by_output), {20, 21})
            if packet_path:
                self.assertEqual(len(packets), 4)
                with ZipFile(packet_path, "x", compression=ZIP_DEFLATED) as archive:
                    archive.writestr("README.txt",
                        "OFFLINE REVIEW ONLY. Synthetic setup. Never run on a machine.\n"
                        "Each folder contains the v2 model, both original posts, edit1.ngc "
                        "(v1 edit), edit2.ngc (reviewed v2 edit), edit2.json (comparison) "
                        "and replay.json (mock restart result). Preserve exact bytes.\n"
                        "Folder prefix is CAD source units. G20/G21 is the output mode.\n")
                    for folder, files in packets.items():
                        for name, data in files.items():
                            archive.writestr(f"{folder}/{name}", data)

    def reopen(self, record, output, *revisions):
        report = read_report(record)
        verify_revisions(report, *revisions)
        clock = FakeClock()
        backend = MockBackend(clock=clock)
        cold = backend.poll()
        self.assertFalse(cold.all_homed or cold.program_file or cold.pending_start_request)
        units = UnitState()
        self.assertFalse(units.is_metric)
        ed = EditTab(backend, units)
        try:
            self.assertTrue(ed.open_file(str(revisions[-1])))
            ed.build_preview()
            self.assertTrue(ed.preview_current() and ed.preview._segments)
            self.assertFalse(backend.command_log)
            self.assertTrue(ed.load_to_controller().ok)
            self.assertEqual(len(backend.command_log), 1)
            self.check_selection(report, backend, ed)
            result = self.play_revision(backend, clock, report)
            with output.open("x", encoding="utf8") as stream:
                json.dump(result, stream, allow_nan=False)
        finally:
            ed.close()
            ed.deleteLater()
            app.processEvents()

    def play_revision(self, backend, clock, report):
        """Run the selected disposable edit only in the clock-driven mock."""
        path = Path(backend.snapshot.program_file)
        self.assertTrue(compare(report, path)["matches"])
        lines = path.read_text().splitlines()
        plunges = [i for i, line in enumerate(lines, 1) if line.startswith("G1 Z-")]
        first, depth = plunges[:2]
        ready(backend, clock)
        for entry in (ToolEntry(1, 1., .125), ToolEntry(2, .75, .25)):
            self.assertTrue(backend.set_tool(entry).ok)
        self.assertTrue(backend.set_work_offset("G54", {0: 3., 1: 3., 2: -2.}).ok)
        setup = run(backend, clock, .1)
        self.assertEqual(setup.program_file, str(path))
        self.assertTrue(compare(report, path)["matches"])
        backend.panel_buttons(start=True)
        request = run(backend, clock, .1).pending_start_request
        self.assertTrue(request)
        self.assertTrue(backend.run_program(request).ok)
        backend.panel_buttons(start=False)
        changes, feeds, levels = [], [], []
        trace = hashlib.sha256()
        for sample in range(1, 24001):
            clock.advance(.05)
            snap = backend.poll()
            self.assertEqual(snap.program_file, str(path))
            observation = [sample, snap.program_state.name, snap.program_line,
                           snap.program_units, snap.active_wcs, snap.tool,
                           snap.tool_change_request, snap.offsets.tool_length_in,
                           snap.current_feed_in_min, snap.spindle_dir, snap.spindle_rpm_cmd,
                           snap.flood_requested, snap.mist_requested,
                           [(axis.machine_in, axis.work_in) for axis in snap.axes]]
            trace.update((json.dumps(observation, allow_nan=False) + "\n").encode())
            for message in snap.messages:
                self.assertNotIn("not simulated", message)
                self.assertNotIn("Program stopped", message)
            self.assertIsNot(snap.program_state, ProgramState.FAULTED)
            if snap.tool_change_request is not None:
                changes.append(snap.tool_change_request)
                self.assertEqual(snap.spindle_dir, 0)
                self.assertTrue(backend.confirm_tool_change(changes[-1]).ok)
            if snap.program_line == first and snap.current_feed_in_min:
                feeds.append(snap.current_feed_in_min)
            if snap.program_line == depth:
                levels.append(snap.axes[2].work_in)
            if snap.program_state is ProgramState.IDLE:
                break
        else:
            self.fail(f"mock did not finish at line {snap.program_line}")
        self.assertEqual(changes, [1, 2, 1])
        self.assertTrue(feeds and levels)
        for feed in feeds:
            self.assertAlmostEqual(feed, 3.)
        self.assertAlmostEqual(min(levels), -.15, places=6)
        for axis, expected in zip(snap.axes, (0., -1.0625, 5 / 25.4), strict=True):
            self.assertAlmostEqual(axis.work_in, expected, places=6)
        self.assertEqual(snap.offsets.wcs, setup.offsets.wcs)
        self.assertEqual(snap.tools, setup.tools)
        self.assertEqual(snap.spindle_dir, 0)
        self.assertFalse(snap.flood_requested or snap.mist_requested)
        self.assertTrue(compare(report, path)["matches"])
        self.assertEqual(sum(r.command == "run_program" for _, r, _ in backend.command_log), 1)
        self.assertTrue(backend.machine_off().ok)
        self.assertEqual(run(backend, clock, .1).power, PowerState.OFF)
        return dict(samples=sample, trace_sha256=trace.hexdigest(), changes=changes,
                    program_sha256=compare(report, path)["actual"])

    def exercise(self, path, folder):
        backend = MockBackend()
        units = UnitState()
        ed = EditTab(backend, units)
        try:
            source = path.read_bytes()
            original = source.decode("utf-8")
            self.assertTrue(ed.open_file(str(path)))
            self.assertEqual(ed.text(), original)
            ed.build_preview()
            self.assertTrue(ed.preview_current() and ed.preview._segments)
            units.toggle()
            self.assertEqual(ed.text(), original)
            note = "(offline revision review)\n"
            ed.editor.insertPlainText(note)
            self.assertFalse(ed.preview_current())
            self.assertIsNone(ed.load_to_controller())
            ed.editor.undo()
            self.assertEqual(ed.text(), original)
            self.assertFalse(ed.preview_current())
            ed.editor.redo()
            self.assertEqual(ed.text(), note + original)
            copy = folder / "review.ngc"
            self.assertTrue(ed.save_to(str(copy)))
            ed.editor.insertPlainText("(unsaved)\n")
            ed.reload()
            self.assertEqual(ed.text(), note + original)
            self.assertFalse(ed.preview_current())
            ed.build_preview()
            self.assertTrue(ed.preview_current() and ed.preview._segments)
            self.assertFalse(backend.command_log)
            self.assertEqual(path.read_bytes(), source)
            self.assertTrue(scan(ed.text(), {1, 2}).ok)
            self.assertTrue(ed.load_to_controller().ok)
            self.assertEqual(Path(ed.gate.loaded.path).read_bytes(), copy.read_bytes())
            self.assertEqual([r.command for _, r, _ in backend.command_log], ["load_program"])
            copy.write_bytes(source)
            self.assertIsNone(ed.load_to_controller())
            self.assertEqual(len(backend.command_log), 1)
            self.assertEqual(path.read_bytes(), source)
        finally:
            ed.close()
            ed.deleteLater()
            app.processEvents()


if __name__ == "__main__":
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    gui_root = Path(sys.argv.pop(1)).resolve(strict=True)
    sys.path.insert(0, str(gui_root))
    from PyQt5.QtWidgets import QApplication
    from gui.edit.edit_tab import EditTab
    from gui.unit_state import UnitState
    from machine.cycle import ProgramState
    from machine.mock_backend import MockBackend
    from machine.program_subset import scan
    run_digest = "--run-digest" in sys.argv
    if run_digest:
        sys.argv.remove("--run-digest")
    child = sys.argv[1:2] == ["--reopen"]
    packet_path = None
    if not child and "--packet" in sys.argv:
        index = sys.argv.index("--packet")
        packet_path = Path(sys.argv[index + 1]).resolve()
        del sys.argv[index:index + 2]
        if packet_path.exists() or packet_path.suffix.lower() != ".zip":
            raise SystemExit("Supply a new .zip path for --packet")
        if "--restart" not in sys.argv:
            sys.argv.append("--restart")
    restart = "--restart" in sys.argv
    if restart:
        sys.argv.remove("--restart")
    playback = "--playback" in sys.argv or restart or child
    if "--playback" in sys.argv:
        sys.argv.remove("--playback")
    if playback:
        from machine.interface import PowerState, ToolEntry
        from tests.conftest import FakeClock, ready, run

    app = QApplication([])
    with tempfile.TemporaryDirectory() as staging:
        tempfile.tempdir = staging
        if child:
            EditorReview().reopen(*map(Path, sys.argv[2:]))
        else:
            unittest.main()
