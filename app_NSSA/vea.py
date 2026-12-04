""" Visco-elastic analysis (VEA, AFM-DMA) of frequency sweeps. The code is NSFopen's (NSFopen.process.vea, NSFopen >=
2.6): this module is that module, so the app and scripts give the same numbers. """

import sys

from NSFopen.process import vea as _shared

sys.modules[__name__] = _shared
