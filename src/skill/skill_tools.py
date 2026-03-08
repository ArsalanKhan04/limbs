"""
skill_tools.py — AI agent interface for LIMBS (runs on HOST, not inside container).

The agent imports this module and calls these functions. No manual setup required —
container_ensure_running() handles everything: image build, container start, Xvfb health.

Standard operating procedure:
    1. container_ensure_running()   # always first; idempotent; handles full bootstrap
    2. screenshot()                 # see current state
    3. launch("/app/my_app")        # start the app
    4. find_and_click("button")     # interact
    5. screenshot()                 # verify result

See LIMBS_SKILL.md for the full operating manual.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration — all overridable via environment variables
# ---------------------------------------------------------------------------

CONTAINER_NAME = os.environ.get("LIMBS_CONTAINER", "limbs-sandbox")
COMPOSE_FILE   = os.environ.get("LIMBS_COMPOSE_FILE", "docker-compose.yml")
SCREENSHOTS_DIR = Path(os.environ.get("LIMBS_SCREENSHOTS_DIR", "./screenshots"))
DISPLAY        = ":99"

# Project root is three levels up from this file: src/skill/skill_tools.py
_ROOT = Path(__file__).resolve().parent.parent.parent


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _run(cmd: list[str], timeout: int = 120, cwd: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=cwd or str(_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _compose(*args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return _run(["docker", "compose", "-f", str(_ROOT / COMPOSE_FILE)] + list(args), timeout=timeout)


def _exec(command: str, timeout: int = 30) -> subprocess.CompletedProcess:
    """Run a shell command inside the container via docker exec."""
    return _run(
        [
            "docker", "exec", "-i",
            "-e", f"DISPLAY={DISPLAY}",
            "-e", f"ANTHROPIC_API_KEY={os.environ.get('ANTHROPIC_API_KEY', '')}",
            CONTAINER_NAME,
            "bash", "-c", command,
        ],
        timeout=timeout,
    )


def _docker_image_exists(name: str) -> bool:
    r = _run(["docker", "image", "inspect", name], timeout=10)
    return r.returncode == 0


def _container_running() -> bool:
    r = _run(
        ["docker", "inspect", "--format={{.State.Running}}", CONTAINER_NAME],
        timeout=10,
    )
    return r.stdout.strip() == "true"


def _xvfb_healthy() -> bool:
    r = _exec("xdpyinfo -display :99 >/dev/null 2>&1 && echo OK", timeout=5)
    return "OK" in r.stdout


# ---------------------------------------------------------------------------
# Category A: Container lifecycle (host-side, no docker exec required)
# ---------------------------------------------------------------------------

def container_status() -> dict:
    """
    Check the current state of the LIMBS sandbox.

    Returns:
        {
            "base_image_exists":   bool,  # limbs-base image built
            "runner_image_exists": bool,  # limbs-runner image built
            "running":             bool,  # container is up
            "xvfb_ok":             bool,  # Xvfb is responding on :99
        }
    """
    base_ok   = _docker_image_exists("limbs-base")
    runner_ok = _docker_image_exists("limbs-runner")
    running   = _container_running()
    xvfb_ok   = _xvfb_healthy() if running else False

    return {
        "base_image_exists":   base_ok,
        "runner_image_exists": runner_ok,
        "running":             running,
        "xvfb_ok":             xvfb_ok,
    }


def container_build() -> bool:
    """
    Build the Docker images in the correct order: limbs-base → limbs-runner.

    This is called automatically by container_ensure_running() when images are missing.
    Build takes ~5-10 minutes on first run (pulls ubuntu:22.04, installs packages).

    Returns:
        True on success.
    """
    # Step 1: Build limbs-base (the shared foundation image)
    print("[limbs] Building limbs-base image...")
    r = _run(
        ["docker", "build", "-t", "limbs-base", "-f", "docker/base/Dockerfile", "."],
        timeout=600,
    )
    if r.returncode != 0:
        print(f"[limbs] limbs-base build failed:\n{r.stderr}", file=sys.stderr)
        return False
    print("[limbs] limbs-base built.")

    # Step 2: Build limbs-runner (extends limbs-base, no SDK)
    print("[limbs] Building limbs-runner image...")
    r = _compose("build", "limbs-runner", timeout=300)
    if r.returncode != 0:
        print(f"[limbs] limbs-runner build failed:\n{r.stderr}", file=sys.stderr)
        return False
    print("[limbs] limbs-runner built.")

    return True


def container_start() -> bool:
    """
    Start the limbs-runner container and wait until Xvfb is healthy.

    Returns:
        True when ready for interaction.
    """
    print(f"[limbs] Starting container '{CONTAINER_NAME}'...")
    r = _compose("up", "-d", "limbs-runner", timeout=60)
    if r.returncode != 0:
        print(f"[limbs] Start failed:\n{r.stderr}", file=sys.stderr)
        return False

    # Poll until Xvfb is ready (up to 30s)
    for i in range(30):
        time.sleep(1)
        if _xvfb_healthy():
            print(f"[limbs] Container ready (Xvfb healthy after {i + 1}s)")
            return True

    print("[limbs] WARNING: Xvfb did not respond within 30s", file=sys.stderr)
    return False


def container_stop() -> bool:
    """Stop the container. Returns True on success."""
    print(f"[limbs] Stopping container '{CONTAINER_NAME}'...")
    r = _compose("down", timeout=30)
    return r.returncode == 0


def container_restart() -> bool:
    """
    Stop then start — gives a fresh Xvfb + i3 environment.

    Use when the container is in a bad state (crashed app, frozen display).
    """
    container_stop()
    return container_start()


def container_ensure_running() -> bool:
    """
    Full bootstrap — always call this first at the start of any session.

    Handles the complete lifecycle automatically:
        1. Checks if images exist → builds them if not (limbs-base then limbs-runner)
        2. Checks if container is running → starts it if not
        3. Waits until Xvfb is confirmed healthy on :99

    Idempotent: safe to call even if everything is already running.

    Returns:
        True when the sandbox is ready for interaction.
    """
    status = container_status()

    if not status["base_image_exists"] or not status["runner_image_exists"]:
        print("[limbs] Images missing — building (first run takes ~5-10 min)...")
        if not container_build():
            return False

    if not status["running"]:
        print("[limbs] Container not running — starting...")
        return container_start()

    if not status["xvfb_ok"]:
        print("[limbs] Container up but Xvfb unhealthy — restarting...")
        return container_restart()

    print(f"[limbs] '{CONTAINER_NAME}' is running and healthy.")
    return True


# ---------------------------------------------------------------------------
# Category B: Container interaction (all via docker exec)
# ---------------------------------------------------------------------------

def screenshot(path: str = "/screenshots/current.png") -> str:
    """
    Capture the current virtual display state.

    The file is written inside the container at `path` and is immediately
    accessible on the host via the volume mount at ./screenshots/.

    Returns:
        Host path to the screenshot (./screenshots/<filename>).
    """
    r = _exec(f"python3 /opt/limbs/core/screenshot.py {path}", timeout=15)
    if r.returncode != 0:
        print(f"[limbs] screenshot failed: {r.stderr}", file=sys.stderr)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    return str(SCREENSHOTS_DIR / Path(path).name)


def find(description: str) -> dict:
    """
    Find a UI element using the tiered detection pipeline.

    Tiers tried in order: AT-SPI → template matching → OCR → Claude Vision.
    Takes a fresh screenshot before searching.

    Args:
        description: Natural-language label, e.g. "Login button", "Email field".

    Returns:
        {"found": bool, "x": int, "y": int, "width": int, "height": int,
         "confidence": float, "method": str}
    """
    r = _exec(f"limbs-find {json.dumps(description)}", timeout=30)
    try:
        return json.loads(r.stdout.strip())
    except json.JSONDecodeError:
        return {"found": False, "method": "none", "error": r.stderr.strip()}


def click(x: int, y: int, button: str = "left") -> bool:
    """Click at (x, y) on the virtual display. button: 'left'|'right'|'middle'."""
    btn = {"left": "1", "middle": "2", "right": "3"}.get(button, "1")
    r = _exec(f"xdotool mousemove {x} {y} click {btn}")
    return r.returncode == 0


def type_text(text: str) -> bool:
    """Type text into the currently focused element."""
    escaped = text.replace("'", "'\"'\"'")
    r = _exec(f"xdotool type --delay=20 --clearmodifiers '{escaped}'")
    return r.returncode == 0


def key(combo: str) -> bool:
    """
    Send a key or key combo.

    Examples: key("Return"), key("ctrl+s"), key("alt+F4"), key("ctrl+shift+t")
    """
    r = _exec(f"xdotool key --clearmodifiers {combo}")
    return r.returncode == 0


def launch(binary_path: str, args: str = "") -> bool:
    """
    Launch an application inside the container on DISPLAY=:99.

    Fires and forgets — use screenshot() after a brief pause to confirm.

    Args:
        binary_path: Absolute path inside the container (e.g. "/app/my_app").
        args:        Additional arguments string.
    """
    cmd = f"DISPLAY=:99 {binary_path} {args} &>/dev/null &"
    r = _exec(cmd)
    return r.returncode == 0


def open_url(url: str) -> bool:
    """Open a URL in Google Chrome inside the container."""
    flags = (
        "--no-sandbox "
        "--disable-dev-shm-usage "   # Docker /dev/shm is only 64MB — Chrome needs this
        "--disable-gpu "
        "--disable-software-rasterizer "
        "--no-first-run "
        "--no-default-browser-check "
    )
    r = _exec(f"DISPLAY=:99 google-chrome {flags} '{url}' &>/dev/null &")
    return r.returncode == 0


def kill_app(name: str) -> bool:
    """Kill a running app by process name. Returns True whether or not it was found."""
    _exec(f"pkill -f '{name}'; true")
    return True


def find_and_click(description: str) -> dict:
    """
    Find a UI element and click its center. Convenience wrapper for find() + click().

    Returns:
        Detection result dict with an added "clicked": bool field.
    """
    detection = find(description)
    if not detection.get("found"):
        return {**detection, "clicked": False}
    clicked = click(detection["x"], detection["y"])
    return {**detection, "clicked": clicked}


# ---------------------------------------------------------------------------
# Configuration helpers — let the agent configure the session
# ---------------------------------------------------------------------------

def set_app_bundle(host_path: str) -> bool:
    """
    Point the container at a different app bundle directory on the host.

    Restarts the container with the new APP_BUNDLE volume mount.

    Args:
        host_path: Absolute path on the host to the app bundle directory.

    Returns:
        True when the container is back up with the new bundle mounted.
    """
    os.environ["APP_BUNDLE"] = host_path
    print(f"[limbs] APP_BUNDLE set to: {host_path}")
    print("[limbs] Restarting container to apply new bundle mount...")
    return container_restart()


def get_config() -> dict:
    """
    Return the current LIMBS configuration so the agent can inspect it.

    Returns:
        {"container": str, "app_bundle": str, "screenshots_dir": str,
         "vnc_url": str, "anthropic_key_set": bool}
    """
    return {
        "container":       CONTAINER_NAME,
        "compose_file":    str(_ROOT / COMPOSE_FILE),
        "app_bundle":      os.environ.get("APP_BUNDLE", str(_ROOT / "bundle")),
        "screenshots_dir": str(SCREENSHOTS_DIR.resolve()),
        "vnc_url":         "vnc://localhost:5900",
        "anthropic_key_set": bool(os.environ.get("ANTHROPIC_API_KEY")),
    }
