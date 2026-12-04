""" The VEA tab (visco-elastic analysis, Nanosurf's AFM-DMA): the frequency sweep of the spectroscopy file open in the
Spectroscopy tab, demodulated into storage and loss modulus and loss tangent against frequency. The static fit of every
point (contact point, contact model, tip, spring constant and sensitivity) is the Spectroscopy tab's. The computations
are in vea.py (NSFopen.process.vea). """

import csv
import math
import pathlib
from typing import Optional

import numpy as np
from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt, Signal

import plot_style
import spectroscopy as sp
import vea
from plots import PlotBase
import spec_maps
from spec_maps import _scaled
from widgets import ComboEdit, SciEdit

PANEL_WIDTH = 400
QUANTITIES = [("storage", "E' (storage)", "Pa"), ("loss", "E'' (loss)", "Pa"), ("tangent", "tan δ", ""),
              ("indentation", "Mean indentation", "m"), ("phase", "Phase", "°")]
# one value per point (no frequency): the model fit and the crossover
FIT_QUANTITIES = [("fit:E0", "E0 (model)", "Pa"), ("fit:fluidity β", "Fluidity β (model)", ""),
                  ("fit:viscosity μ", "Viscosity μ (model)", "Pa·s"), ("fit:crossover", "Crossover (model)", "Hz"),
                  ("measured_crossover", "Crossover (measured)", "Hz")]
MODEL_HELP = ("Fitted to the whole sweep: E*(f) = E0 (i 2πf t0)^β + i 2πf μ with t0 = 1 s (as Ana2's power-law fit of "
              "force curves). β, the fluidity, goes from 0 (elastic solid) to 1 (liquid); μ is a Newtonian viscosity. "
              "The crossover is where E' = E'' (tan δ = 1): solid-like below, liquid-like above; 1/(2π f) is a "
              "relaxation time. A crossover outside the sweep is extrapolated from the model.")
VEA_HELP = ("VEA (visco-elastic analysis, AFM-DMA): at every point the tip is held in the sample while a small "
            "modulation is swept over frequencies. Deflection and indentation are demodulated at every frequency; "
            "their ratio is the dynamic contact stiffness, which with the contact geometry of the static fit gives "
            "E' (stored, elastic), E'' (lost, viscous) and tan δ = E''/E'.")
CALIBRATION_HELP = {vea.OUTPUT_PIEZO: "Optional for Piezo-Modulation: a sweep of the free cantilever in the same "
                                      "medium removes the hydrodynamic drag (it looks like loss).",
                    vea.OUTPUT_FORCE: "Not used for Force-Modulation.",
                    vea.OUTPUT_CLEANDRIVE: "Required for CleanDrive Modulation: the free cantilever is the reference "
                                           "of the response."}


def _group(title: str, *widgets) -> QtWidgets.QGroupBox:
    box = QtWidgets.QGroupBox(title)
    layout = QtWidgets.QVBoxLayout(box)
    for widget in widgets:
        if isinstance(widget, QtWidgets.QLayout):
            layout.addLayout(widget)
        else:
            layout.addWidget(widget)
    return box


def _row(*widgets) -> QtWidgets.QHBoxLayout:
    row = QtWidgets.QHBoxLayout()
    for widget in widgets:
        row.addWidget(widget)
    return row


def _help(text: str) -> QtWidgets.QLabel:
    label = QtWidgets.QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: #9a9a9a;")
    return label


def draw_moduli(ax, result: vea.VEAResult, title: str = "", spread: Optional[tuple] = None):
    """ E' and E'' against frequency (log), tan δ on the right axis. spread: (storage sd, loss sd) error bars. """
    order = np.argsort(result.frequencies)
    f = result.frequencies[order]
    colors = plot_style.CYCLE if hasattr(plot_style, "CYCLE") else ["#4fd1c5", "#f472b6", "#a3e635"]
    scale, unit = _scaled(np.concatenate([result.storage, result.loss]), "Pa")     # one prefix for both: kPa, MPa
    storage, loss = result.storage[order] * scale, result.loss[order] * scale
    if spread is None:
        ax.plot(f, storage, "o-", ms=4, color=colors[0], label="E' (storage)")
        ax.plot(f, loss, "s--", ms=4, color=colors[1], label="E'' (loss)")
    else:
        ax.errorbar(f, storage, spread[0][order] * scale, fmt="o-", ms=4, capsize=2, color=colors[0],
                    label="E' (storage), mean ± sd")
        ax.errorbar(f, loss, spread[1][order] * scale, fmt="s--", ms=4, capsize=2, color=colors[1],
                    label="E'' (loss), mean ± sd")
    fit = getattr(result, "fit", None)
    if fit is not None:
        low, high = f.min() / 1.5, f.max() * 1.5
        if math.isfinite(fit.crossover):
            low, high = min(low, fit.crossover / 1.5), max(high, fit.crossover * 1.5)
        grid = np.geomspace(low, high, 200)
        model = fit.modulus(grid) * scale
        name = dict(vea.MODELS).get(fit.model, fit.model).lower()
        ax.plot(grid, model.real, "-", lw=0.9, color=colors[0], alpha=0.6, label=f"E' {name}")
        ax.plot(grid, model.imag, "-", lw=0.9, color=colors[1], alpha=0.6, label=f"E'' {name}")
        if math.isfinite(fit.crossover):
            ax.axvline(fit.crossover, color=plot_style.MUTED, ls=":", lw=1.0)
            note = " (extrapolated)" if fit.extrapolated else ""
            ax.annotate(f"crossover {fit.crossover:.3g} Hz{note}", (fit.crossover, 0.98),
                        xycoords=("data", "axes fraction"), rotation=90, ha="right", va="top", fontsize=8,
                        color=plot_style.MUTED)
        text = (f"E0 = {sp.format_value(fit.e0, 'Pa', 3)}, β = {fit.beta:.3f}"
                + (f", μ = {fit.mu:.3g} Pa·s" if fit.model == "power_viscous" else "") + f", R² = {fit.r2:.3f}")
        ax.text(0.99, 0.02, text, transform=ax.transAxes, ha="right", va="bottom", fontsize=8,
                bbox=dict(boxstyle="round", fc=ax.get_facecolor(), ec="none", alpha=0.8))
    measured = getattr(result, "crossover", math.nan)
    if math.isfinite(measured):
        ax.axvline(measured, color=plot_style.HIGHLIGHT, ls="--", lw=1.0, label=f"tan δ = 1 at {measured:.3g} Hz")
    ax.set_xscale("log")
    ax.set_xlabel("frequency [Hz]")
    ax.set_ylabel(f"modulus [{unit}]")
    ax.grid(True, which="both", lw=0.3)
    twin = ax.twinx()
    twin.plot(f, result.tangent[order], "^-", ms=4, lw=1.0, color=colors[2], label="tan δ")
    twin.set_ylabel("tan δ")
    lines = ax.get_legend_handles_labels()
    other = twin.get_legend_handles_labels()
    ax.legend(lines[0] + other[0], lines[1] + other[1], loc="upper left", fontsize=8)
    ax.set_title(title)


def draw_transient(ax, t, force, indentation, used, frequency: float, title: str = ""):
    """ One frequency step: force (left) and indentation (right) against time; the part used for the fit is solid. """
    colors = plot_style.CYCLE if hasattr(plot_style, "CYCLE") else ["#4fd1c5", "#f472b6"]
    ms = t * 1e3
    ax.plot(ms, force * 1e9, lw=0.6, color=colors[0], alpha=0.35)
    ax.plot(np.where(used, ms, np.nan), np.where(used, force * 1e9, np.nan), lw=1.2, color=colors[0], label="force")
    ax.set_xlabel("time in the step [ms]")
    ax.set_ylabel("force [nN]")
    twin = ax.twinx()
    twin.plot(ms, indentation * 1e9, lw=0.6, color=colors[1], alpha=0.35)
    twin.plot(np.where(used, ms, np.nan), np.where(used, indentation * 1e9, np.nan), lw=1.2, color=colors[1],
              label="indentation")
    twin.set_ylabel("indentation [nm]")
    ax.grid(True, lw=0.3)
    lines, other = ax.get_legend_handles_labels(), twin.get_legend_handles_labels()
    ax.legend(lines[0] + other[0], lines[1] + other[1], loc="upper right", fontsize=8)
    ax.set_title(title or f"{frequency:.4g} Hz: the solid part is demodulated")


def point_value(result: vea.VEAResult, key: str) -> float:
    """ A value of a point without frequency: 'measured_crossover' or 'fit:<name of vea.MODEL_VALUES>'. """
    if key == "measured_crossover":
        return result.crossover
    if key.startswith("fit:") and result.fit is not None:
        return result.fit.values().get(key[4:], (math.nan, ""))[0]
    return math.nan


def fit_text(result: vea.VEAResult) -> str:
    """ The model fit and crossover of a point, for the panel. """
    lines = []
    if math.isfinite(result.crossover):
        lines.append(f"tan δ = 1 at {result.crossover:.4g} Hz (measured)")
    fit = result.fit
    if fit is None:
        return "\n".join(lines) or "No crossover in the sweep."
    lines.append(f"E0 = {sp.format_value(fit.e0, 'Pa', 4)}, fluidity β = {fit.beta:.3f}")
    if fit.model == "power_viscous":
        lines.append(f"viscosity μ = {fit.mu:.4g} Pa·s")
    if math.isfinite(fit.crossover):
        where = "extrapolated, outside the sweep" if fit.extrapolated else "inside the sweep"
        lines.append(f"crossover {fit.crossover:.4g} Hz ({where}), relaxation time "
                     f"{sp.format_value(fit.relaxation_time, 's', 3)}")
    else:
        lines.append("no crossover in the model" + (" (β ≥ 0.5: liquid-like everywhere)" if fit.beta >= 0.5 else ""))
    lines.append(f"R² = {fit.r2:.3f}")
    return "\n".join(lines)


class VEAPlot(PlotBase):
    def show_moduli(self, result, title="", spread=None):
        ax = self.new_axes()
        draw_moduli(ax, result, title, spread)
        self.canvas.draw_idle()

    def show_transient(self, *args, **kwargs):
        ax = self.new_axes()
        draw_transient(ax, *args, **kwargs)
        self.canvas.draw_idle()

    def show_message(self, text: str):
        ax = self.new_axes()
        ax.text(0.5, 0.5, text, transform=ax.transAxes, ha="center", va="center", wrap=True)
        ax.set_axis_off()
        self.canvas.draw_idle()


class VEAMapPlot(spec_maps.ColorMenu, VEAPlot):
    """ The map of a VEA value, with Color map and Color range in its right-click menu. """

    def __init__(self):
        super().__init__()
        self._init_color()

    def show_message(self, text: str):
        self.shown = None
        super().show_message(text)

    def show_map(self, values: np.ndarray, extent, label: str, title: str, scale: float = 1.0, unit: str = ""):
        """ values: already multiplied by scale (the SI prefix of unit, shown on the color bar). """
        ax = self.new_axes()
        limits = self.display.limits(values, scale)
        image = ax.imshow(values, origin="lower", extent=extent, cmap=self.display.cmap(plot_style.DEFAULT_COLORMAP),
                          vmin=limits[0], vmax=limits[1], aspect="equal")
        self.shown = (values, scale, unit, limits)
        bar = self.figure.colorbar(image, ax=ax)
        bar.set_label(label)
        ax.set_xlabel("x [µm]")
        ax.set_ylabel("y [µm]")
        ax.set_title(title)
        self.canvas.draw_idle()


class VEAView(QtWidgets.QWidget):
    """ The VEA tab. It follows the Spectroscopy tab: its file, its current curve and its force settings. """

    status = Signal(str)
    message = Signal(str, str)
    available = Signal(bool)                     # the file in the Spectroscopy tab has a VEA sweep (show the tab)

    def __init__(self, spectroscopy):
        super().__init__()
        self.spectroscopy = spectroscopy
        self.spec: Optional[sp.SpecFile] = None
        self.calibration_path: Optional[pathlib.Path] = None
        self.results: dict = {}                  # curve number -> VEAResult
        self.current = 0
        self._build()
        spectroscopy.loaded.connect(self.follow)
        spectroscopy.curve_selected.connect(self._curve_from_spectroscopy)

    # ---- layout ----
    def _build(self):
        self._file_label = QtWidgets.QLabel("Open a spectroscopy file with a VEA sweep (File, Open).")
        self._file_label.setWordWrap(True)
        self._segment = ComboEdit("Sweep", [], "", tooltip="The VEA sweep segment to analyze")
        self._segment.value_changed.connect(lambda _: self._reset())
        self._sweep_label = QtWidgets.QLabel("")
        self._sweep_label.setWordWrap(True)
        static_help = _help("The static fit (contact point, contact model, tip, spring constant, sensitivity) is "
                            "the one set in the Spectroscopy tab.")

        self._calibration_button = QtWidgets.QPushButton("Open calibration file...")
        self._calibration_button.clicked.connect(lambda _=False: self.open_calibration())
        self._calibration_clear = QtWidgets.QPushButton("Clear")
        self._calibration_clear.clicked.connect(lambda _=False: self.set_calibration(None))
        self._calibration_label = QtWidgets.QLabel("No calibration")
        self._calibration_label.setWordWrap(True)
        self._calibration_help = _help("")

        self._portion = SciEdit("Sine fit portion [%]", "", 40.0, 5.0, 100.0, use_prefix=False,
                                tooltip="The central part of every frequency step that is demodulated: the start "
                                        "and the end (transients) are left out")
        self._z_delay = SciEdit("Z delay [µs]", "", 0.0, -10000.0, 10000.0, use_prefix=False,
                                tooltip="Delay of the Z position signal behind the deflection (positive: Z lags); "
                                        "removed from the indentation. Not for CleanDrive")
        self._reference = QtWidgets.QCheckBox("Use the reference channel (Analyzer 2 Reference)")
        self._reference.setToolTip("Removes the phase of the excitation at the start of every step; needed when "
                                   "sample and calibration are compared (CleanDrive)")
        self._reference.setChecked(True)
        self._model = ComboEdit("Model", vea.MODELS, "power_viscous", tooltip=MODEL_HELP)
        self._model.value_changed.connect(lambda _: self._reset())
        self._fit_label = QtWidgets.QLabel("")
        self._fit_label.setWordWrap(True)
        self._fit_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._lowpass = QtWidgets.QCheckBox("Low-pass the raw data (Butterworth, 2 f)")
        self._smooth = QtWidgets.QCheckBox("Smooth over the frequencies (Savitzky-Golay)")
        for widget in (self._portion, self._z_delay):
            widget.value_changed.connect(lambda _: self._reset())
        for box in (self._reference, self._lowpass, self._smooth):
            box.toggled.connect(lambda _: self._reset())

        self._curve = QtWidgets.QSpinBox()
        self._curve.setMinimum(1)
        self._curve.valueChanged.connect(lambda v: self.set_curve(v - 1))
        self._position = QtWidgets.QLabel("")
        self._analyze_button = QtWidgets.QPushButton("Analyze this point")
        self._analyze_button.clicked.connect(lambda _=False: self.analyze_current())
        self._analyze_all_button = QtWidgets.QPushButton("Analyze all points")
        self._analyze_all_button.clicked.connect(lambda _=False: self.analyze_all())
        self._export_button = QtWidgets.QPushButton("Export CSV...")
        self._export_button.clicked.connect(lambda _=False: self.export_csv())

        panel = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(panel)
        layout.addWidget(_group("File", self._file_label, self._segment, self._sweep_label, static_help))
        layout.addWidget(_group("Calibration (free cantilever)", _row(self._calibration_button,
                                                                      self._calibration_clear),
                                self._calibration_label, self._calibration_help))
        layout.addWidget(_group("Demodulation", _row(self._portion, self._z_delay), self._reference, self._lowpass,
                                self._smooth))
        layout.addWidget(_group("Model of the sweep", self._model, self._fit_label, _help(MODEL_HELP)))
        point_row = QtWidgets.QHBoxLayout()
        point_row.addWidget(QtWidgets.QLabel("Point"))
        point_row.addWidget(self._curve)
        point_row.addWidget(self._position, 1)
        layout.addWidget(_group("Analysis", point_row, _row(self._analyze_button, self._analyze_all_button),
                                self._export_button))
        layout.addWidget(_help(VEA_HELP))
        layout.addStretch(1)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(panel)
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(PANEL_WIDTH)

        self.moduli_plot = VEAPlot()
        self.transient_plot = VEAPlot()
        self._step = ComboEdit("Frequency step", [], "", tooltip="The step whose signals are shown")
        self._step.value_changed.connect(lambda _: self._show_transient())
        transient = QtWidgets.QWidget()
        t_layout = QtWidgets.QVBoxLayout(transient)
        t_layout.addWidget(self._step)
        t_layout.addWidget(self.transient_plot, 1)
        self.table = QtWidgets.QTableWidget()
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.map_plot = VEAMapPlot()
        self.map_plot.on_display_changed = self._show_map
        self._map_quantity = ComboEdit("Show", [(k, label) for k, label, _ in QUANTITIES + FIT_QUANTITIES],
                                       "storage")
        self._map_frequency = ComboEdit("at", [], "")
        self._map_quantity.value_changed.connect(lambda _: self._map_quantity_changed())
        self._map_frequency.value_changed.connect(lambda _: self._show_map())
        maps = QtWidgets.QWidget()
        m_layout = QtWidgets.QVBoxLayout(maps)
        m_layout.addLayout(_row(self._map_quantity, self._map_frequency))
        m_layout.addWidget(self.map_plot, 1)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self.moduli_plot, "Moduli")
        self.tabs.addTab(transient, "Transient")
        self.tabs.addTab(self.table, "Table")
        self.tabs.addTab(maps, "Map")

        main = QtWidgets.QHBoxLayout(self)
        main.addWidget(scroll)
        main.addWidget(self.tabs, 1)
        self._enable(False)

    def _enable(self, on: bool):
        for widget in (self._analyze_button, self._analyze_all_button, self._export_button, self._curve,
                       self._calibration_button, self._calibration_clear, self._segment):
            widget.setEnabled(on)

    # ---- following the Spectroscopy tab ----
    def follow(self):
        """ The Spectroscopy tab opened a file: take it if it has a VEA sweep. """
        spec = self.spectroscopy.spec
        names = vea.sweep_segments(spec) if spec is not None else []
        self.spec = spec if names else None
        self.results = {}
        self.set_calibration(None, quiet=True)
        if self.spec is None:
            self._file_label.setText("The file in the Spectroscopy tab has no VEA sweep.")
            self._enable(False)
            self.moduli_plot.show_message("No VEA sweep")
            self.available.emit(False)
            return
        self._segment.set_entries([(n, n) for n in names])
        self._segment.set_value(names[0])
        self._file_label.setText(f"{spec.path.name}: {spec.n_curves} point{'s' if spec.n_curves > 1 else ''}"
                                 + (f", grid of {spec.grid[0]} × {spec.grid[1]}" if spec.grid else ""))
        self._curve.blockSignals(True)
        self._curve.setMaximum(max(spec.n_curves, 1))
        self._curve.setValue(1)
        self._curve.blockSignals(False)
        self._analyze_all_button.setVisible(spec.n_curves > 1)
        self.tabs.setTabVisible(3, spec.grid is not None)
        self._enable(True)
        self._show_sweep()
        self.available.emit(True)
        self.set_curve(self.spectroscopy.current if hasattr(self.spectroscopy, "current") else 0)

    def _curve_from_spectroscopy(self, n: int):
        if self.spec is not None and n != self.current:
            self.set_curve(n)

    def config(self) -> Optional[vea.SweepConfig]:
        try:
            return vea.sweep_config(self.spec, self._segment.value()) if self.spec is not None else None
        except vea.VEAError:
            return None

    def _show_sweep(self):
        config = self.config()
        if config is None:
            self._sweep_label.setText("The sweep has no usable configuration.")
            return
        f = config.frequencies()
        kind = "logarithmic" if config.sweep_type == 1 else "linear"
        amplitude = f", amplitude {sp.format_value(config.amplitude, 'm', 3)}" if math.isfinite(config.amplitude) \
            else ""
        self._sweep_label.setText(f"{config.mode}: {config.frequency_points} frequencies, {f.min():g} to "
                                  f"{f.max():g} Hz ({kind}, {'down' if config.sweep_direction else 'up'})"
                                  f"{amplitude}")
        self._calibration_help.setText(CALIBRATION_HELP.get(config.output_id, ""))
        self._calibration_button.setEnabled(config.output_id != vea.OUTPUT_FORCE)
        self._z_delay.setEnabled(config.output_id != vea.OUTPUT_CLEANDRIVE)
        self._step.set_entries([(str(i), f"{v:.4g} Hz") for i, v in enumerate(f)])

    def settings(self) -> vea.VEASettings:
        return vea.VEASettings(portion=self._portion.value() / 100.0, z_delay=self._z_delay.value() * 1e-6,
                               use_reference=self._reference.isChecked(), lowpass=self._lowpass.isChecked(),
                               smooth=self._smooth.isChecked(), model=self._model.value())

    def _reset(self):
        self.results = {}
        if self.spec is not None:
            self._show_sweep()
            self.refresh()

    # ---- calibration ----
    def open_calibration(self, path=None) -> bool:
        if path is None:
            start = str(self.spec.path.parent) if self.spec is not None else ""
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Calibration measurement (free cantilever)", start,
                                                            "Nanosurf files (*.nhf)")
            if not path:
                return False
        return self.set_calibration(pathlib.Path(path))

    def set_calibration(self, path: Optional[pathlib.Path], quiet: bool = False) -> bool:
        if path is not None:
            try:
                self._vea_analysis(pathlib.Path(path))         # checks the file: sweep, mode and frequencies
            except Exception as e:
                self.message.emit("Calibration file", str(e))
                return False
        self.calibration_path = pathlib.Path(path) if path is not None else None
        self._calibration_label.setText(self.calibration_path.name if self.calibration_path else "No calibration")
        self.results = {}
        if not quiet:
            self.refresh()
        return True

    # ---- analysis ----
    def _vea_analysis(self, calibration_path=None) -> vea.VEAAnalysis:
        analysis = self.spectroscopy.analysis()
        if not isinstance(analysis, sp.ForceAnalysis):
            raise vea.VEAError("Set the Spectroscopy tab to force curves.")
        config = vea.sweep_config(self.spec, self._segment.value())
        path = calibration_path or self.calibration_path
        if config.output_id == vea.OUTPUT_CLEANDRIVE and path is None:
            raise vea.VEAError("CleanDrive Modulation needs a calibration measurement: open the calibration file.")
        result = vea.VEAAnalysis(analysis, self._segment.value(), self.settings())
        if path is not None and config.output_id != vea.OUTPUT_FORCE:
            calibration = sp.SpecFile(path)
            try:
                result.load_calibration(calibration, path.name)
            finally:
                calibration.close()
        return result

    def analyze_current(self) -> Optional[vea.VEAResult]:
        if self.spec is None:
            return None
        try:
            result = self._vea_analysis().analyze(self.current)
        except Exception as e:
            self.message.emit("VEA", str(e))
            return None
        self.results[self.current] = result
        self.refresh()
        if result.error:
            self.status.emit(f"VEA of point {self.current + 1}: {result.error}")
        return result

    def analyze_all(self) -> dict:
        if self.spec is None:
            return {}
        try:
            analysis = self._vea_analysis()
        except Exception as e:
            self.message.emit("VEA", str(e))
            return {}
        progress = QtWidgets.QProgressDialog("Analyzing the VEA sweeps...", "Stop", 0, self.spec.n_curves, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(400)
        failed = 0
        for n in range(self.spec.n_curves):
            if progress.wasCanceled():
                break
            progress.setValue(n)
            QtWidgets.QApplication.processEvents()
            self.results[n] = analysis.analyze(n)
            failed += bool(self.results[n].error)
        progress.setValue(self.spec.n_curves)
        self.status.emit(f"VEA of {len(self.results)} points" + (f", {failed} without a result" if failed else ""))
        self.refresh()
        if self.spec.grid is not None:
            self.tabs.setCurrentIndex(3)
        return self.results

    # ---- display ----
    def set_curve(self, n: int):
        if self.spec is None:
            return
        n = min(max(int(n), 0), self.spec.n_curves - 1)
        self.current = n
        if self._curve.value() != n + 1:
            self._curve.blockSignals(True)
            self._curve.setValue(n + 1)
            self._curve.blockSignals(False)
        if self.spec.grid is not None:
            row, col = self.spec.cell(n)
            self._position.setText(f"column {col + 1}, line {row + 1}")
        else:
            self._position.setText("")
        if self.spectroscopy.current != n:
            self.spectroscopy.set_curve(n)
        self.refresh()

    def refresh(self):
        if self.spec is None:
            return
        result = self.results.get(self.current)
        self._fit_label.setText(fit_text(result) if result is not None and not result.error else "")
        if result is None:
            self.moduli_plot.show_message(f"Point {self.current + 1}: press Analyze")
            self.table.setRowCount(0)
        elif result.error:
            self.moduli_plot.show_message(f"Point {self.current + 1}: {result.error}")
            self.table.setRowCount(0)
        else:
            static = f", static E = {sp.format_value(result.static.modulus, 'Pa', 3)}" if result.static else ""
            calibration = f", drag from {self.calibration_path.name}" if self.calibration_path and \
                result.config.output_id == vea.OUTPUT_PIEZO else ""
            self.moduli_plot.show_moduli(result, f"{self.spec.path.name}, point {self.current + 1}{static}"
                                                 f"{calibration}")
            self._fill_table(result)
        self._show_transient()
        self._show_map()

    def _fill_table(self, result: vea.VEAResult):
        names = ["frequency"] + [name for name, _ in vea.VALUES]
        units = ["Hz"] + [unit for _, unit in vea.VALUES]
        self.table.setColumnCount(len(names))
        self.table.setHorizontalHeaderLabels([f"{n} [{u}]" if u else n for n, u in zip(names, units)])
        self.table.setRowCount(len(result.frequencies))
        for i, f in enumerate(result.frequencies):
            values = result.values(i)
            cells = [f"{f:.4g}"] + [sp.format_value(values[n][0], values[n][1], 4) if values[n][1] not in ("", "°")
                                    else f"{values[n][0]:.4g}" for n, _ in vea.VALUES]
            for j, text in enumerate(cells):
                self.table.setItem(i, j, QtWidgets.QTableWidgetItem(text))
        self.table.resizeColumnsToContents()

    def _show_transient(self):
        if self.spec is None or self._step.value() == "":
            return
        result = self.results.get(self.current)
        try:
            analysis = self._vea_analysis() if result is None or result.error == "" else None
            if analysis is None:
                self.transient_plot.show_message(result.error)
                return
            step = int(self._step.value())
            t, force, indentation, used = analysis.transient(self.current, step)
            frequency = analysis.config.frequencies()[step]
            self.transient_plot.show_transient(t, force, indentation, used, frequency)
        except Exception as e:
            self.transient_plot.show_message(str(e))

    def _map_quantity_changed(self):
        """ A manual color range belonged to the old value (its unit): back to the full range. """
        if self.map_plot.display.mode == "manual":
            self.map_plot.display.mode = "full"
        self._show_map()

    def _show_map(self):
        if self.spec is None or self.spec.grid is None:
            return
        config = self.config()
        if config is None:
            return
        self._map_frequency.set_entries([(str(i), f"{v:.4g} Hz") for i, v in enumerate(config.frequencies())])
        if not self.results:
            self.map_plot.show_message("Analyze all points for the maps")
            return
        key = self._map_quantity.value()
        step = int(self._map_frequency.value() or 0)
        per_point = key not in dict((k, 0) for k, _, _ in QUANTITIES)
        self._map_frequency.setEnabled(not per_point)
        values = np.full(self.spec.n_curves, np.nan)
        for n, result in self.results.items():
            if not result.error:
                values[n] = point_value(result, key) if per_point else getattr(result, key)[step]
        grid = sp.to_map(values, self.spec.n_curves, self.spec.grid, self.spec.snake)
        x, y = self.spec.positions[:, 0], self.spec.positions[:, 1]
        extent = (x.min() * 1e6, x.max() * 1e6, y.min() * 1e6, y.max() * 1e6)
        label, unit = next((label, unit) for k, label, unit in QUANTITIES + FIT_QUANTITIES if k == key)
        scale, unit = _scaled(grid, unit) if unit not in ("", "°", "Pa·s") else (1.0, unit)
        title = label if per_point else f"{label} at {config.frequencies()[step]:.4g} Hz"
        self.map_plot.show_map(grid * scale, extent, f"{label} [{unit}]" if unit else label, title, scale, unit)

    def summary(self) -> Optional[tuple]:
        """ (mean result, (storage sd, loss sd)) over the analyzed points, or None. """
        good = [r for r in self.results.values() if not r.error]
        if not good:
            return None
        stack = lambda key: np.vstack([getattr(r, key) for r in good])           # noqa: E731
        mean = vea.VEAResult(-1, good[0].segment, good[0].config, good[0].frequencies, stack("storage").mean(0),
                             stack("loss").mean(0), stack("tangent").mean(0), stack("indentation").mean(0),
                             stack("indentation_amplitude").mean(0), stack("force_amplitude").mean(0),
                             stack("phase").mean(0), stack("response").mean(0))
        return mean, (stack("storage").std(0), stack("loss").std(0))

    def export_csv(self, path=None) -> bool:
        if not self.results:
            self.message.emit("Export", "Analyze first.")
            return False
        if path is None:
            start = self.spec.path.with_name(self.spec.path.stem + "_vea.csv")
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export VEA results", str(start), "CSV (*.csv)")
            if not path:
                return False
        names = [name for name, _ in vea.VALUES]
        units = dict(vea.VALUES)
        try:
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                fit_names = [name for name, _ in vea.MODEL_VALUES]
                fit_units = dict(vea.MODEL_VALUES)
                writer.writerow(["point", "x [m]", "y [m]", "frequency [Hz]"]
                                + [f"{n} [{units[n]}]" if units[n] else n for n in names]
                                + ["crossover measured [Hz]"]
                                + [f"model {n} [{fit_units[n]}]" if fit_units[n] else f"model {n}" for n in fit_names]
                                + ["model crossover extrapolated", "error"])
                for n in sorted(self.results):
                    result = self.results[n]
                    x, y = (self.spec.positions[n] if self.spec.positions is not None else (math.nan, math.nan))
                    fit = result.fit.values() if result.fit is not None else {}
                    fit_cells = [f"{fit[name][0]:.6g}" if name in fit else "" for name in fit_names]
                    extrapolated = "" if result.fit is None or not math.isfinite(result.fit.crossover) else \
                        ("yes" if result.fit.extrapolated else "no")
                    for i, f in enumerate(result.frequencies):
                        values = result.values(i)
                        writer.writerow([n + 1, f"{x:.6g}", f"{y:.6g}", f"{f:.6g}"]
                                        + [f"{values[name][0]:.6g}" for name in names]
                                        + [f"{result.crossover:.6g}"] + fit_cells + [extrapolated, result.error])
        except OSError as e:
            self.message.emit("Export", str(e))
            return False
        self.status.emit(f"VEA results saved: {pathlib.Path(path).name}")
        return True
