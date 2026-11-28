"""Slim monochrome dual-view nameplate: VOGLER (0 deg) / JARED (+45 deg).

Units are millimetres and radians throughout.

Coordinate frame (right-handed)
-------------------------------
X : length, positive to the FRONT viewer's right
Y : depth, front face of the plate is y = 0, the viewer stands at -Y
Z : up, the desk is z = 0

The front viewer looks along +Y.  The right-oblique viewer stands at
azimuth +theta (towards +X, -Y) and looks along (-sin theta, +cos theta, 0);
that viewer's horizontal image axis is u = x cos(theta) + y sin(theta).
"""

__version__ = "1.0.0"
