"""
screenshot.py — Screen capture for LIMBS (runs inside container).

Uses python-mss for fast, dependency-free capture of the virtual display.
Latency: ~15-35ms per frame.
"""

import os
import sys
import time
from pathlib import Path

import mss
import mss.tools


DEFAULT_OUTPUT = "/screenshots/current.png"
DISPLAY = os.environ.get("DISPLAY", ":99")


def capture(output_path: str = DEFAULT_OUTPUT, monitor: int = 1) -> str:
    """
    Capture the virtual display and save to output_path.

    Args:
        output_path: Destination file path (PNG).
        monitor:     Monitor index (1 = primary/first, 0 = all monitors combined).

    Returns:
        Absolute path to the saved screenshot.
    """
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with mss.mss() as sct:
        mon = sct.monitors[monitor]
        img = sct.grab(mon)
        mss.tools.to_png(img.rgb, img.size, output=str(output))

    return str(output.resolve())


def capture_region(
    x: int, y: int, width: int, height: int, output_path: str = DEFAULT_OUTPUT
) -> str:
    """
    Capture a specific region of the display.

    Args:
        x, y:        Top-left corner of the region.
        width, height: Region dimensions.
        output_path: Destination file path (PNG).

    Returns:
        Absolute path to the saved screenshot.
    """
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    region = {"left": x, "top": y, "width": width, "height": height}

    with mss.mss() as sct:
        img = sct.grab(region)
        mss.tools.to_png(img.rgb, img.size, output=str(output))

    return str(output.resolve())


if __name__ == "__main__":
    # CLI: python3 screenshot.py [output_path]
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUTPUT
    t0 = time.monotonic()
    result = capture(path)
    elapsed_ms = (time.monotonic() - t0) * 1000
    print(f"[screenshot] Saved to {result} ({elapsed_ms:.1f}ms)")
