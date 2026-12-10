# Change log

## 1.2.0 (not released yet)

Needs NSFopen 2.6.0 (not released yet: install it from the NSFopen folder).

- **WaveMode NMA** (`.nhf`, mode `wavemode_nma`): the images in the Image page, the curve of every pixel in the
  Spectroscopy page as a force map, with all models, masks, regions and maps. *Scan* chooses the forward or backward
  lines. The curve data of NMA files is no longer shown as images (it was cut into image-sized pieces before).
- **VEA tab** (visco-elastic analysis, AFM-DMA): files with a VEA sweep get a VEA tab next to Spectroscopy. Storage
  and loss modulus and loss tangent against frequency for Piezo-, Force- and CleanDrive Modulation, with the static fit
  of the Spectroscopy tab, a calibration file (drag, CleanDrive), Z delay, reference channel, transient view, table,
  maps of grids and CSV export. The sweep is fitted with a power law and a viscous term (E0, fluidity β, viscosity
  μ) and the crossover frequency (E' = E'') is given, measured within the sweep or extrapolated from the model.
  Moduli with SI prefixes (kPa, MPa, GPa).
- **Fixed: forces of .nhf spectroscopy files** were about 1e-8 too small (the deflection was converted to force twice);
  the spring constant and sensitivity set in the Calibration group now apply to .nhf files too.
- **Retract baseline** (Processing): the retract can use the approach baseline; set for NMA files.
- **Ringing Mode** (curves with a time channel, on by default for NMA): restored adhesion, pull-off neck height,
  disconnection distance, disconnection energy loss, the heights at the zero-force, pull-off and disconnection points,
  and the ringing frequency, Q, amplitude and fit R². *Frequency and Q from the map* fixes them to the map's medians.
  New X axis **Time** shows the ringing fit and the points. **Release** (snap, gradual or still attached),
  **release time** and **residual force**: curves whose force creeps back to zero after the pull-off (sticky polymers)
  are followed into the next period instead of failing, and the ones that never let go still get the residual force
  and neck height. Restored adhesion and disconnection energy loss are measured from the centre of the ringing, as in
  Dokukin and Sokolov 2017 (a shifted background, such as the drag of a fast ramp, no longer lowers them).
- Adhesion and snap-in force come from the first attractive dip next to the contact: ringing (WaveMode NMA) deeper
  than the pull-off no longer becomes the adhesion. Ordinary curves give the same values as before.
- WaveMode NMA: no heights from the curves (contact point (piezo), height (contact), the Ringing Mode heights, Thin:
  from the height), since the scanner stands still within a period; pull-off distance in tip position.
- WaveMode NMA: **Take the ringing out of the approach** (on for NMA): the previous period's ringing is fitted and
  subtracted from the approach before its baseline, contact point and snap-in. The contact point of NMA curves is the
  start of the steep rise (from the last time the force passes 20 % of the maximum, so ringing before the contact,
  with the ringing left in the approach, does not move it to the start). Elastic fits take at least 10 points (stiff
  contacts sampled by few points).
- Grids measured line by line (not as a snake) are mapped correctly.
- **Spectroscopy and VEA maps: color map and color range** (right-click a map), like images: percentiles, full range,
  ± 3 σ or manual; per map, and used by the report.

## 1.1.0 (November 8, 2026)

Needs NSFopen 2.5.0.

- **Tools - Curvature:** principal radii of curvature and their directions, the center and the bow of a surface from a
  quadratic fit (on all pixels, the masked ones or the rest), with the profiles along both directions; *Subtract the fit*.
  The center can be set by hand (click, drag or type it): the fit is then made with its vertex there.
- **Tools - Terrace analysis:** the terraces of a stepped surface, their heights and the common step height, with the
  background (tilt, bow) fitted together with the terraces. Steps found from the slopes or drawn into the mask; a known
  step height can be given. *Level the image* adds the operation *Terrace level* (undo, macros, batch); the table can be
  copied or saved as CSV.
- **Spectroscopy - Maugis-Dugdale** contact model (sphere, retract curve): the modulus, the work of adhesion and the
  Maugis parameter λ (with the Tabor parameter and the adhesive stress), between DMT and JKR.
- **Spectroscopy - thin samples (bottom effect):** Hertz, Sneddon and DMT can correct for the hard substrate under a
  thin sample: one thickness for all curves, or (maps) the height of every curve above the substrate, taken from the
  masked curves. Bonded or not bonded; sphere, cone, pyramid and cylinder punch.
- **Spectroscopy maps - Display leveling:** line offset, line fit, plane or polynomial 2 / 3 removed from a map (or an
  image of the file) for the display only; the results keep the measured values.
- **Spectroscopy:** the value *adhesion force* is now called *adhesion (minimum retract)*, next to *adhesion (fit)* of
  JKR, DMT and Maugis-Dugdale.
- **Spectroscopy - faster fits:** long analyses (many curves, JKR, Maugis-Dugdale) run in several processes at once;
  Hertz, Sneddon and DMT fit about twice as fast.
- **Tools - Curvature:** *Highest point* / *Lowest point* buttons for the center.
- **Zoom with a box** in every graph (profile, histogram, PSD, force and I-V curves, statistics): drag with the left
  button; a flat box zooms along x only, a narrow one along y only. The right or middle button pans; images and maps
  still pan with the left button.
- **Spectroscopy - Basic / Advanced:** Basic shows only File, Curve, Calibration, Contact model (I-V: Analysis) and
  Analyze. The switch is shared with the Image page.
- **Spectroscopy:** *All curves* is split into the groups *Analyze* and *Export*.
- **Spectroscopy:** *Fit regions* renamed *Model regions* (files `_model_regions.json`, format `nssa-model-regions`;
  older region files still open).

## 1.0.0 (November 4, 2026)

First public version.
