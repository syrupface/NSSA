""" 2026-12-03: Ringing Mode on the Spectroscopy page: the group for curves with a time channel, the values in the
results, frequency and Q from the map, and the force-time view with the ringing points. """

import math

import numpy as np
import pytest

import spectroscopy as sp
from test_files_and_gui import app, window  # noqa: F401 (fixtures)

K, FREQ, Q, RATE = 2.0, 430e3, 40.0, 3e6


def ringing_map(nx=3, ny=2, time=True):
    """ A map whose pixel n lets go at a restored adhesion of (1 + n) nN after a 10 nN pull-off. """
    t = np.arange(0, 40e-6, 1 / RATE)
    tau = Q / (math.pi * FREQ)
    segments = {"Approach": {"Z": [], "Deflection": [], "Time": []},
                "Retract": {"Z": [], "Deflection": [], "Time": []}}
    for n in range(nx * ny):
        restored = (1 + n) * 1e-9
        force = np.where(t < 3e-6, 5e-9 * (3e-6 - t) / 3e-6, -10e-9 * (t - 3e-6) / 3e-6)
        force = np.where(t >= 6e-6, -10e-9 + (10e-9 - restored) * (t - 6e-6) / 1.5e-6, force)
        free = -restored * np.exp(-(t - 7.5e-6) / tau) * np.cos(2 * np.pi * FREQ * (t - 7.5e-6))
        force = np.where(t >= 7.5e-6, free, force)
        x = 100e-9 - 2e-3 * t
        segments["Retract"]["Z"].append(x)
        segments["Retract"]["Deflection"].append(force / K)
        segments["Retract"]["Time"].append(t)
        segments["Approach"]["Z"].append(x[::-1])
        segments["Approach"]["Deflection"].append(np.clip(x[::-1] - 95e-9, 0, None) / K)
        segments["Approach"]["Time"].append(t - t[-1] - 1e-6)
    if not time:
        for channels in segments.values():
            del channels["Time"]
    return sp.SpecFile.from_curves("ringing.nhf", segments, {"Z": "m", "Deflection": "m", "Time": "s"},
                                   spring_constant=K, grid=(nx, ny))


def test_ringing_group_values_and_time_view(window):
    page = window._spectroscopy
    page.load(ringing_map(time=False))                      # no time channel: no Ringing Mode, no time axis
    assert not page._ringing_group.isVisibleTo(page) and "time" not in page._x_axis.keys()
    page.load(ringing_map())
    assert page._ringing_group.isVisibleTo(page) and "time" in page._x_axis.keys()
    assert not page._ringing_on.isChecked()                 # on by default only for WaveMode NMA
    assert not page._approach_ringing.isEnabled() and not page.force_settings().approach_ringing   # not periodic
    page._baseline.set_value("none")
    page._ringing_on.setChecked(True)
    settings = page.force_settings()
    assert settings.ringing and settings.ringing_frequency == 0 and settings.ringing_q == 0
    results = page.analyze_all()
    restored = results.map("restored adhesion")
    np.testing.assert_allclose(sorted(restored.ravel()), np.arange(1, 7) * 1e-9, rtol=0.05)
    assert page.ringing_from_map()
    assert page._ring_frequency.value() == pytest.approx(FREQ, rel=0.005)
    assert page._ring_q.value() == pytest.approx(Q, rel=0.05)
    assert page.force_settings().ringing_frequency == page._ring_frequency.value()
    page._x_axis.set_value("time")
    page.set_curve(2)
    page.refresh()
    ax = page.plot.figure.axes[0]
    assert ax.get_xlabel() == "time [µs]"
    labels = [line.get_label() for line in ax.get_lines()]
    assert {"retract", "ringing fit", "envelope", "pull-off", "disconnection"} <= set(labels)
    assert any(text.get_text().endswith("nN") and "release: lets go" in text.get_text() for text in ax.texts)
    # saved and restored with the other settings (settings files, batch)
    saved = page.batch_settings()
    frequency = page._ring_frequency.value()
    page._ringing_on.setChecked(False)
    page._ring_frequency.set_value(0.0)
    page.apply_settings(saved)
    assert page._ringing_on.isChecked() and page._ring_frequency.value() == frequency
