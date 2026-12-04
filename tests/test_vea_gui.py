""" 2026-12-03: the VEA tab (visco-elastic analysis, AFM-DMA): it follows the Spectroscopy tab, analyzes a sweep with
the static fit set there, shows moduli, transient and table, maps all points of a grid, and exports a CSV. The sweeps
are made here: a Kelvin-Voigt sample (E* = E0 + i w eta) under a sphere. """

import csv
import json
import math

import numpy as np
import pytest

import spectroscopy as sp
import vea
from test_files_and_gui import app, window  # noqa: F401 (fixtures)

K, SENS, R, NU = 0.15, 1e-7, 1e-6, 0.5          # N/m, m/V, m
E0, ETA = 2000.0, 3.0                            # Pa (reduced), Pa s
DEPTH, AMPLITUDE = 400e-9, 40e-9                 # m: the mean indentation and the piezo modulation
FREQUENCIES = (10.0, 100.0, 7)                   # logarithmic, downwards


def _config(output_id=0, direction=1, points=FREQUENCIES[2]):
    p = {"output_id": output_id, "start_frequency": FREQUENCIES[0], "end_frequency": FREQUENCIES[1],
         "frequency_datapoints": points, "sweep_type": 1, "sweep_direction": direction, "sines_number": 10,
         "modulation_amplitude": AMPLITUDE}
    return json.dumps({"property": {k: {"value": str(v)} for k, v in p.items()}})


def _sweep(drag=0.0, contact=True, rate=40):
    """ (time, Z, deflection in V, meta) of a sweep: 10 periods of rate samples per frequency, a marker sample at
        the end. Z falls towards the sample; the sample (contact) is a Kelvin-Voigt Hertz contact at DEPTH, the
        cantilever also feels a drag force -drag * dZ/dt (calibration: no contact). """
    frequencies = vea.SweepConfig.from_json(_config()).frequencies()
    stiffness_per_e = 2.0 * math.sqrt(R * DEPTH)                     # dg/dh of the sphere at DEPTH
    t_all, z_all, d_all, m_all, t0 = [], [], [], [], 0.0
    for i, f in enumerate(frequencies):
        w = 2 * math.pi * f
        t = t0 + np.arange(10 * rate) / (rate * f)
        s = (E0 + 1j * w * ETA) * stiffness_per_e if contact else 0.0   # complex contact stiffness
        # x = -Z towards the sample, x = A sin(wt); the tip: delta = x - F/k, F = s delta + drag on x
        x_hat = AMPLITUDE
        delta_hat = x_hat / (1.0 + s / K) if contact else 0.0
        force_hat = s * delta_hat + 1j * w * drag * x_hat
        phase = w * (t - t0)
        static_force = E0 * (4 / 3) * math.sqrt(R) * DEPTH ** 1.5 if contact else 0.0
        force = static_force + np.imag(force_hat * np.exp(1j * phase))  # A sin(wt + phi) = Im(A e^{i phi} e^{iwt})
        x = (DEPTH + static_force / K if contact else -1e-6) + np.imag(x_hat * np.exp(1j * phase))
        t_all.append(t), z_all.append(-x), d_all.append(force / K / SENS), m_all.append(np.full(t.size, i % 2 + 1))
        t0 = t[-1] + 1 / (rate * f)
    t_all.append([t0]), z_all.append([z_all[-1][-1]]), d_all.append([d_all[-1][-1]]), m_all.append([7])
    return [np.concatenate(v) for v in (t_all, z_all, d_all, m_all)]


def _approach():
    z = np.linspace(-2e-6, 800e-9, 400)                              # x towards the sample; contact at 0
    force = E0 * (4 / 3) * math.sqrt(R) * np.clip(z, 0, None) ** 1.5
    for _ in range(60):                                              # tip position: delta = x - F/k
        force = E0 * (4 / 3) * math.sqrt(R) * np.clip(z - force / K, 0, None) ** 1.5
    keep = z - force / K <= DEPTH * 1.05
    return -z[keep], force[keep] / K / SENS


def _file(name, drag=0.0, contact=True, output_id=0):
    t, z, d, meta = _sweep(drag, contact)
    segments = {"VEA Sweep 1": {"Position Z": [z], "Deflection": [d], "Time": [t], vea.META_CHANNEL: [meta]}}
    if contact:
        az, ad = _approach()
        segments = {"Advance to Setpoint 1": {"Position Z": [az], "Deflection": [ad], "Time": [np.arange(az.size)]},
                    **segments,
                    "Retract 1": {"Position Z": [az[::-1]], "Deflection": [ad[::-1]], "Time": [np.arange(az.size)]}}
    spec = sp.SpecFile.from_curves(name, segments, {"Position Z": "m", "Deflection": "V", "Time": "s"},
                                   spring_constant=K, sensitivity=SENS)
    spec._segment_attributes = {"VEA Sweep 1": {"segment_configuration": _config(output_id)}}
    return spec




def _grid_file():
    """ Two points side by side, the same sample. """
    one = _file("grid.nhf")
    segments = {name: {ch: one._arrays[name][ch] * 2 for ch in one._arrays[name]} for name in one._arrays}
    spec = sp.SpecFile.from_curves("grid.nhf", segments, {"Position Z": "m", "Deflection": "V", "Time": "s"},
                                   spring_constant=K, sensitivity=SENS, grid=(2, 1))
    spec._segment_attributes = one._segment_attributes
    return spec


def _hertz(page):
    page._model.set_value("hertz")
    page._shape.set_value("sphere")
    page._radius.set_value(R)
    page._poisson.set_value(NU)
    page._baseline.set_value("none")


def test_vea_tab_follows_and_analyzes(window, tmp_path):
    pages, view, spectroscopy = window._pages, window._vea, window._spectroscopy
    from test_ringing_gui import ringing_map
    spectroscopy.load(ringing_map())                        # no sweep: no VEA tab
    assert view.spec is None and not pages.isTabVisible(pages.indexOf(view))
    spectroscopy.load(_file("kv.nhf"))
    assert view.spec is not None and pages.isTabVisible(pages.indexOf(view))
    assert "Piezo-Modulation: 7 frequencies, 10 to 100 Hz" in view._sweep_label.text()
    _hertz(spectroscopy)
    result = view.analyze_current()
    assert result is not None and result.error == ""
    w = 2 * np.pi * result.frequencies
    np.testing.assert_allclose(result.storage, (1 - NU ** 2) * E0, rtol=0.03)
    np.testing.assert_allclose(result.loss, (1 - NU ** 2) * w * ETA, rtol=0.03)
    assert view.table.rowCount() == 7
    ax = view.moduli_plot.figure.axes[0]
    assert ax.get_xscale() == "log" and "static E" in ax.get_title()
    assert ax.get_ylabel() == "modulus [kPa]"                  # 2 kPa and 0.03-0.4 kPa: one prefix for both
    # the model of the sweep: Kelvin-Voigt is beta 0 with mu = eta; its crossover (106 Hz) is just above the sweep
    assert result.fit.beta == pytest.approx(0.0, abs=0.01)
    assert result.fit.mu == pytest.approx((1 - NU ** 2) * ETA, rel=0.03)
    assert "fluidity β = 0.0" in view._fit_label.text() and "extrapolated" in view._fit_label.text()
    labels = [line.get_label() for line in ax.get_lines()]
    assert "E' power law + viscosity" in labels
    view._model.set_value("none")
    assert view.results == {} and view.analyze_current().fit is None and view._fit_label.text().startswith("No")
    view._model.set_value("power_viscous")
    view.analyze_current()
    view._step.set_value("3")
    assert "Hz" in view.transient_plot.figure.axes[0].get_title()
    assert not view.tabs.isTabVisible(3)                    # one point: no map
    path = tmp_path / "vea.csv"
    assert view.export_csv(path)
    rows = list(csv.reader(open(path, encoding="utf-8")))
    assert len(rows) == 8 and rows[0][4].startswith("E'")
    assert "model fluidity β" in rows[0] and rows[1][rows[0].index("model crossover extrapolated")] == "yes"


def test_vea_grid_map(window):
    view, spectroscopy = window._vea, window._spectroscopy
    spectroscopy.load(_grid_file())
    _hertz(spectroscopy)
    results = view.analyze_all()
    assert len(results) == 2 and all(r.error == "" for r in results.values())
    assert view.tabs.isTabVisible(3)
    view._map_quantity.set_value("tangent")
    image = view.map_plot.figure.axes[0].images[0].get_array()
    assert image.shape == (1, 2) and np.all(np.isfinite(image))
    view._map_quantity.set_value("fit:viscosity μ")               # one value per point: no frequency to choose
    image = view.map_plot.figure.axes[0].images[0].get_array()
    np.testing.assert_allclose(image, (1 - NU ** 2) * ETA, rtol=0.03)
    assert not view._map_frequency.isEnabled()
    mean, (storage_sd, _) = view.summary()
    np.testing.assert_allclose(mean.storage, (1 - NU ** 2) * E0, rtol=0.03)
    view.set_curve(1)
    assert spectroscopy.current == 1                         # the two tabs show the same point
    spectroscopy.set_curve(0)
    assert view.current == 0
