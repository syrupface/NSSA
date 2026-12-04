""" Spectroscopy and VEA maps: color map and color range from the right-click menu (as for images), kept per map,
used by the report; a manual range is asked in the unit of the color bar. """

import pathlib

import numpy as np
import pytest
from PySide6 import QtWidgets

from test_files_and_gui import app, window  # noqa: F401 (fixtures)


def _menu_titles(plot):
    menu = QtWidgets.QMenu()
    plot._extend_menu(menu)
    return [action.text() for action in menu.actions()]


def test_color_map_and_range_of_the_maps(window, monkeypatch):  # noqa: F811
    import NSFopen
    import spec_maps
    page = window._spectroscopy
    window.open_file(pathlib.Path(NSFopen.__file__).parent / "example" / "Force_Spectroscopy" / "spectroscopy.nid")
    page.analyze_all()
    maps = page.maps
    maps.set_count(2)
    maps.set_parameter(0, "height (contact)")
    plot = maps.plots[0]
    assert {"Color map", "Color range"} <= set(_menu_titles(plot))
    image = plot.ax.images[0]
    shown = np.ma.filled(image.get_array(), np.nan)
    assert image.get_cmap().name.startswith("viridis")               # the default: viridis, full range
    assert image.get_clim() == (np.nanmin(shown), np.nanmax(shown))
    plot.set_display_colormap("magma")
    plot.set_display_range("p1")
    image = plot.ax.images[0]
    assert image.get_cmap().name.startswith("magma")
    assert image.get_clim() == tuple(np.percentile(shown[np.isfinite(shown)], (1, 99)))
    assert maps.plots[1].display.colormap == ""                       # per map
    # manual, typed in the unit of the color bar (nm here), kept in m
    values, scale, unit, _ = plot.shown
    span = float(np.nanmax(values) - np.nanmin(values))
    low, high = float(np.nanmin(values)) + 0.2 * span, float(np.nanmax(values)) - 0.2 * span

    class Typed(spec_maps.ManualRangeDialog):
        def exec(self):
            self.low.set_value(low)
            self.high.set_value(high)
            return QtWidgets.QDialog.Accepted
    monkeypatch.setattr(spec_maps, "ManualRangeDialog", Typed)
    plot.set_display_range("manual")
    assert plot.ax.images[0].get_clim() == pytest.approx((low, high))
    assert maps.display(0).low == pytest.approx(low / scale) and maps.display(0).mode == "manual"
    # the report draws with the same colors
    import matplotlib.figure
    figure = matplotlib.figure.Figure()
    drawn = spec_maps.draw_map(figure, figure.add_subplot(), page.results.map("height (contact)"), page.results.view(),
                               maps.origin(), "height (contact)", "m", display=maps.display(0))
    assert drawn[3] == pytest.approx((low, high)) and figure.axes[0].images[0].get_cmap().name.startswith("magma")
    # another value: the manual range belonged to the old unit, back to full; the color map stays
    maps.set_parameter(0, "adhesion (minimum retract)")
    assert maps.display(0).mode == "full" and plot.ax.images[0].get_cmap().name.startswith("magma")
    # images of the file: Sky by default, the same menu
    maps.set_parameter(1, "image:" + next(iter(maps.images)))
    assert maps.plots[1].ax.images[0].get_cmap().name.startswith(spec_maps.plot_style.HEIGHT_COLORMAP)
    maps.plots[1].set_display_colormap("gray")
    assert maps.plots[1].ax.images[0].get_cmap().name.startswith("gray")


def test_vea_map_colors(window):  # noqa: F811
    import test_vea_gui
    import vea_view
    plot = vea_view.VEAMapPlot()
    redraws = []
    plot.on_display_changed = lambda: redraws.append(1)
    plot.show_message("nothing yet")
    assert "Color map" not in _menu_titles(plot)
    values = np.array([[1.0, 2.0], [3.0, 4.0]])
    plot.show_map(values, (0, 1, 0, 1), "E' [kPa]", "E'", 1e-3, "kPa")
    assert {"Color map", "Color range"} <= set(_menu_titles(plot))
    plot.set_display_colormap("plasma")
    plot.set_display_range("manual", 1500.0, 3500.0)             # Pa
    assert len(redraws) == 2
    plot.show_map(values, (0, 1, 0, 1), "E' [kPa]", "E'", 1e-3, "kPa")
    image = plot.ax.images[0]
    assert image.get_clim() == (1.5, 3.5) and image.get_cmap().name.startswith("plasma")
    assert test_vea_gui is not None
