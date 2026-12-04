""" 2026-12-03: WaveMode NMA images (.nhf): the images in the Image tab, the curve of every pixel in the Spectroscopy
tab (read by NSFopen as force curves). A small file is written here with the layout of Studio files: a Hertz sample
that the tip touches near the bottom of the wave. """

import math

import h5py
import numpy as np
import pytest
from scipy.optimize import brentq

import imgdata
import spectroscopy as sp
from test_files_and_gui import app, window  # noqa: F401 (fixtures)

SENS, K, MODULUS = 2e-8, 0.5, 50e6


def _channel(group, key, name, values, low, high, unit, dtype):
    data = group.create_dataset(key, data=values, dtype=dtype, fillvalue=np.iinfo(dtype).min)   # 0 is a value
    data.attrs.update({"signal_name": name, "signal_id": name.lower(), "signal_selected": name.lower(),
                       "signal_calibration_min": low, "signal_calibration_max": high,
                       "signal_calibration_unit": unit, "signal_unit": "integer (int)",
                       "signal_minmax": [float(np.iinfo(dtype).min), float(np.iinfo(dtype).max)],
                       "dataset_element_type": np.dtype(dtype).name})


def nma_file(path, nx=4, ny=3, samples=120, amplitude=20e-9):
    """ Pixel n: the sample surface 15 nm below the center of the free wave, 0.2 nm higher than at pixel n-1. """
    wave = amplitude * np.cos(2 * np.pi * np.arange(samples) / samples)
    reduced = MODULUS / 0.75
    interaction = np.zeros((nx * ny, samples))
    for n in range(nx * ny):
        surface = -15e-9 + n * 0.2e-9
        for i, z in enumerate(wave):
            if surface - z > 0:
                pressing = surface - z
                interaction[n, i] = brentq(lambda d: K * d - 4 / 3 * reduced * math.sqrt(10e-9) *
                                           (pressing - d) ** 1.5, 0.0, pressing)
    volts = lambda v: np.round(np.asarray(v) / SENS / 5.0 * 32767).astype(np.int16)      # noqa: E731
    with h5py.File(path, "w") as f:
        f.attrs.update({"nsf_file_version_major": np.uint32(2), "nsf_file_version_minor": np.uint32(3)})
        g = f.create_group("group_0000")
        g.attrs.update({"group_type": "wavemode_nma", "measurement_name": "NMA", "rect_axis_range": [1e-6, 1e-6],
                        "scan_direction": "up", "spm_probe_calibration_deflection_sensitivity": SENS,
                        "spm_probe_calibration_spring_constant": K, "wavemode_frequency": 2e4})
        _channel(g, "dataset_0000", "WaveMode Free Wave", volts(wave), -5.0, 5.0, "volt (V)", np.int16)
        _channel(g, "dataset_0001", "WaveMode Free Wave Baseline", volts([0.0]), -5.0, 5.0, "volt (V)", np.int16)
        for k, scan in enumerate(("Forward", "Backward")):
            s = g.create_group(f"subgroup_000{k}")
            s.attrs.update({"segment_name": scan, "rect_axis_size": [ny, nx]})
            height = np.arange(nx * ny) * 1e-9
            _channel(s, "dataset_0000", "Topography", np.round(height / 1e-5 * 2147483647).astype(np.int32),
                     -1e-5, 1e-5, "meter (m)", np.int32)
            _channel(s, "dataset_0002", "NMA Deflection Baseline", volts(np.zeros(nx * ny)), -5.0, 5.0, "volt (V)",
                     np.int16)
            _channel(s, "dataset_0001", "Fast In Deflection (16bit)", volts((wave + interaction).ravel()),
                     -5.0, 5.0, "volt (V)", np.int16)


def test_nma_file_opens_in_both_tabs(window, tmp_path):
    path = tmp_path / "nma.nhf"
    nma_file(path)
    images = imgdata.open_image_file(path)
    assert "Topography (Forward)" in images.channels
    assert not any("Deflection (16bit)" in key for key in images.channels)      # the curves are not an image
    assert window.open_file(path)
    page = window._spectroscopy
    assert window._pages.currentWidget() is page
    assert window._doc is not None and "Topography (Forward)" in window._doc.keys
    assert page.spec.nma is not None and page.spec.grid == (4, 3) and page.spec.n_curves == 12
    assert page._nma_scan.isVisibleTo(page) and page._nma_scan.value() == "Forward"
    assert page.force_settings().retract_baseline == "approach"
    assert "map" not in page._thickness_mode.keys()            # no heights in NMA curves
    assert page.force_settings().approach_ringing                # the previous period's ringing out of the approach
    assert "WaveMode NMA" in page._file_label.text()
    assert page.maps.images and all(extent == (0.0, 1e-6, 0.0, 1e-6) for _, extent, _ in page.maps.images.values())
    page._model.set_value("hertz")
    page._shape.set_value("sphere")
    page._radius.set_value(10e-9)
    page._poisson.set_value(0.5)
    page._baseline.set_value("offset")
    results = page.analyze_all()
    assert len(results.rows) == 12
    assert np.nanmedian(results.map("E")) == pytest.approx(MODULUS, rel=0.05)
    page.set_curve(5)
    assert "column 2, line 2" in page._position.text()                         # line by line, not a snake
    page._nma_scan.set_value("Backward")
    assert page.spec.nma_scan == "Backward" and page.force_settings().baseline == "offset"


def test_other_files_keep_their_own_retract_baseline(window, tmp_path):
    path = tmp_path / "nma.nhf"
    nma_file(path)
    page = window._spectroscopy
    assert page.open_file(path) and page._retract_baseline.value() == "approach"
    from test_ringing_gui import ringing_map            # (not synthetic_map: it draws from the shared noise)
    page.load(ringing_map(time=False))
    assert page._retract_baseline.value() == "own" and not page._nma_scan.isVisibleTo(page)
