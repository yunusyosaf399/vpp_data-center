"""Convert Pillow TIFF rational metadata to validated JSON-compatible floats."""
import math

def normalized_dpi(value):
    dpi = [float(v) for v in value]
    if len(dpi) != 2 or not all(math.isfinite(v) and v > 0 for v in dpi):
        raise ValueError(f"Invalid image resolution: {value}")
    return dpi
