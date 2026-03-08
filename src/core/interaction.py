"""
interaction.py — GUI interaction primitives for LIMBS (runs inside container).

Wraps xdotool for mouse/keyboard actions on the virtual display.
All coordinates are in virtual display pixels (DISPLAY=:99).
"""

import os
import shlex
import subprocess
import sys
import time

DISPLAY = os.environ.get("DISPLAY", ":99")


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run a command with DISPLAY set, return CompletedProcess."""
    env = os.environ.copy()
    env["DISPLAY"] = DISPLAY
    return subprocess.run(cmd, env=env, capture_output=True, text=True, check=check)


# ---------------------------------------------------------------------------
# Mouse
# ---------------------------------------------------------------------------

def click(x: int, y: int, button: str = "left") -> bool:
    """
    Move the mouse to (x, y) and click.

    Args:
        x, y:   Display coordinates.
        button: "left" | "right" | "middle"

    Returns:
        True on success.
    """
    button_map = {"left": "1", "middle": "2", "right": "3"}
    btn = button_map.get(button.lower(), "1")
    result = _run(["xdotool", "mousemove", str(x), str(y), "click", btn], check=False)
    return result.returncode == 0


def double_click(x: int, y: int) -> bool:
    """Double-click at (x, y)."""
    result = _run(
        ["xdotool", "mousemove", str(x), str(y), "click", "--repeat", "2", "1"],
        check=False,
    )
    return result.returncode == 0


def right_click(x: int, y: int) -> bool:
    """Right-click at (x, y)."""
    return click(x, y, button="right")


def drag(x1: int, y1: int, x2: int, y2: int) -> bool:
    """Click and drag from (x1, y1) to (x2, y2)."""
    result = _run(
        [
            "xdotool",
            "mousemove", str(x1), str(y1),
            "mousedown", "1",
            "mousemove", str(x2), str(y2),
            "mouseup", "1",
        ],
        check=False,
    )
    return result.returncode == 0


def scroll(x: int, y: int, direction: str = "down", clicks: int = 3) -> bool:
    """
    Scroll at (x, y).

    Args:
        direction: "up" | "down"
        clicks:    Number of scroll steps.
    """
    btn = "5" if direction == "down" else "4"
    cmds = ["xdotool", "mousemove", str(x), str(y)]
    for _ in range(clicks):
        cmds += ["click", btn]
    result = _run(cmds, check=False)
    return result.returncode == 0


# ---------------------------------------------------------------------------
# Keyboard
# ---------------------------------------------------------------------------

def type_text(text: str, delay_ms: int = 20) -> bool:
    """
    Type text into the currently focused element.

    Args:
        text:     Text to type.
        delay_ms: Inter-character delay in milliseconds.
    """
    result = _run(
        ["xdotool", "type", f"--delay={delay_ms}", "--clearmodifiers", text],
        check=False,
    )
    return result.returncode == 0


def key(combo: str) -> bool:
    """
    Send a key or key combo.

    Examples:
        key("Return")
        key("ctrl+s")
        key("alt+F4")
        key("ctrl+shift+t")
    """
    result = _run(["xdotool", "key", "--clearmodifiers", combo], check=False)
    return result.returncode == 0


def focus_window(window_id: str) -> bool:
    """Bring a window to focus by its X window ID."""
    result = _run(["xdotool", "windowfocus", "--sync", window_id], check=False)
    return result.returncode == 0


# ---------------------------------------------------------------------------
# Application lifecycle
# ---------------------------------------------------------------------------

def launch(binary_path: str, args: str = "") -> bool:
    """
    Launch an application on the virtual display.

    The process is detached (fire-and-forget). Use screenshot() to confirm
    the app is visible.

    Args:
        binary_path: Absolute path to the binary inside the container.
        args:        Additional arguments string.

    Returns:
        True if process was spawned (not yet confirmed visible).
    """
    env = os.environ.copy()
    env["DISPLAY"] = DISPLAY

    cmd = [binary_path] + shlex.split(args) if args else [binary_path]

    try:
        subprocess.Popen(
            cmd,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(0.5)  # brief pause so the process starts
        return True
    except (FileNotFoundError, PermissionError) as e:
        print(f"[interaction] launch failed: {e}", file=sys.stderr)
        return False


def open_url(url: str, browser: str = "chromium-browser") -> bool:
    """
    Open a URL in a browser inside the container.

    Args:
        url:     URL to open.
        browser: Browser binary name (default: chromium-browser).
    """
    env = os.environ.copy()
    env["DISPLAY"] = DISPLAY

    # Try chromium-browser, then chromium, then firefox
    for candidate in [browser, "chromium-browser", "chromium", "firefox"]:
        if subprocess.run(
            ["which", candidate], capture_output=True
        ).returncode == 0:
            try:
                subprocess.Popen(
                    [candidate, "--no-sandbox", url],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return True
            except Exception as e:
                print(f"[interaction] open_url failed with {candidate}: {e}", file=sys.stderr)
    return False


def kill_app(name: str) -> bool:
    """
    Kill a running application by process name.

    Args:
        name: Process name (e.g. "my_app", "chromium").
    """
    result = subprocess.run(["pkill", "-f", name], capture_output=True, check=False)
    return result.returncode in (0, 1)  # 0=killed, 1=no process found (both ok)
