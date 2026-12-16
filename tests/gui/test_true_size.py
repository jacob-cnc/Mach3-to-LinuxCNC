"""Offline/SIM window drawn at the 15.6 inch panel's physical size."""

import os

from gui import true_size
from gui.true_size import scale_factor


def test_panel_itself_needs_no_scaling():
    assert scale_factor((1920, 1080), (344, 194)) is None        # 15.6 in 1080p


def test_low_density_monitor_keeps_pixels():
    # Qt 5 below scale 1.0 shrinks widgets but not text, so the mode picker
    # opened tiny with clipped text (Jacob, 2026-12-16). Never shrink.
    assert scale_factor((1920, 1080), (531, 299)) is None         # 24 in 1080p, ~92 dpi
    assert scale_factor((2560, 1440), (597, 336)) is None         # 27 in QHD, ~109 dpi


def test_factor_is_never_below_one():
    for px in ((1366, 768), (1920, 1080), (2560, 1440), (3840, 2160)):
        for diag_in in range(11, 44):
            w_mm = diag_in * 25.4 * 16 / (16 ** 2 + 9 ** 2) ** 0.5
            f = scale_factor(px, (w_mm, w_mm * 9 / 16))
            assert f is None or f >= 1.0, (px, diag_in, f)


def test_dense_monitor_draws_larger_but_still_fits():
    f = scale_factor((3840, 2160), (597, 336))                    # 27 in 4K, ~163 dpi
    assert 1.1 < f < 1.2
    assert f * 1920 <= 3840 and f * 1080 <= 2160


def test_enlargement_is_capped_to_fit_the_monitor():
    assert scale_factor((1920, 1080), (300, 169)) is None         # dense 13 in: pixel-exact
    f = scale_factor((2560, 1440), (300, 169))                    # dense 13 in QHD, ~217 dpi
    assert f * 1080 <= 1440 - true_size.FRAME_ALLOWANCE_PX[1]


def test_unknown_monitor_size_keeps_pixels():
    assert scale_factor((1920, 1080), (0, 0)) is None
    assert scale_factor((1920, 1080), (16, 9)) is None            # EDID aspect only


def test_live_and_non_windows_never_scale(monkeypatch):
    monkeypatch.delenv("QT_SCALE_FACTOR", raising=False)
    monkeypatch.setattr(true_size.sys, "platform", "win32")
    monkeypatch.setattr(true_size, "_windows_primary_monitor",
                        lambda: ((3840, 2160), (597, 336)))
    assert true_size.apply("live") is None
    assert "QT_SCALE_FACTOR" not in os.environ
    assert true_size.apply("sim") is not None
    assert "QT_SCALE_FACTOR" in os.environ
    monkeypatch.delenv("QT_SCALE_FACTOR")
    monkeypatch.setattr(true_size.sys, "platform", "linux")
    assert true_size.apply("offline") is None
