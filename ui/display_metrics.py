"""Resolution-independent overlay geometry; Qt applies monitor DPI only once.

The reference is the user's 2560 x 1600 display at 150% Windows scaling.
Uniform fitting preserves shape proportions on ultrawide and portrait screens.
All persisted pixel values remain unchanged and refer to this reference surface.
"""

REFERENCE_WIDTH = 1707.0
REFERENCE_HEIGHT = 1067.0


def overlay_scale(width, height):
    return max(0.001, min(width / REFERENCE_WIDTH, height / REFERENCE_HEIGHT))
