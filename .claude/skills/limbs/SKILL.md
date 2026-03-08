---
name: limbs
description: >
  Docker-isolated GUI sandbox — run and automate GUI apps in a virtual X11 display.
  Use when the user asks to launch, test, click, screenshot, or interact with a
  desktop GUI application inside Docker. Keywords: gui, sandbox, docker, x11, xvfb,
  virtual display, click, screenshot, type, automation, vnc, desktop app, flutter,
  electron, chromium, headless.
user-invocable: true
---

# LIMBS — Docker GUI Sandbox Skill

Run GUI apps inside a Docker container with a virtual X11 display (Xvfb + i3 window manager). Interact programmatically from Python on the host — no manual Docker commands needed.

**Architecture:** Host Python (`skill_tools.py`) → `docker exec` → container (Xvfb :99 + i3 + xdotool + detection pipeline).

---

## 1. Always Start Here

```python
from src.skill.skill_tools import *

container_ensure_running()   # builds images on first run (~5-10 min), starts container, waits for Xvfb
```

This is **idempotent** — safe to call every session. It:
1. Checks if `limbs-base` and `limbs-runner` Docker images exist → builds them if missing
2. Checks if the `limbs-sandbox` container is running → starts it if stopped
3. Polls Xvfb on `:99` for up to 30 seconds → restarts container if unhealthy
4. Returns `True` when ready, `False` if bootstrap failed

---

## 2. Container Lifecycle

| Function | Returns | Description |
|----------|---------|-------------|
| `container_ensure_running()` | `bool` | Full bootstrap — always call first. Idempotent. |
| `container_status()` | `dict` | `{"base_image_exists": bool, "runner_image_exists": bool, "running": bool, "xvfb_ok": bool}` |
| `container_build()` | `bool` | Build `limbs-base` then `limbs-runner` (called automatically if images missing) |
| `container_start()` | `bool` | Start container, poll Xvfb for 30s |
| `container_stop()` | `bool` | Stop container via `docker compose down` |
| `container_restart()` | `bool` | Stop + start — fresh Xvfb + i3 + clean state |

**When to restart:** Frozen display, crashed app that won't `kill_app()`, corrupted X11 state, or blank screenshots.

---

## 3. Screenshots

```python
screenshot()
# Returns: "./screenshots/current.png" (host path, accessible to you)
```

- Captured inside the container via `python-mss` (~15-35ms)
- Written to `/screenshots/current.png` inside container → volume-mounted to `./screenshots/` on host
- **Always screenshot after every significant action** to verify the UI state changed as expected

Custom path:
```python
screenshot("/screenshots/after_login.png")
# Returns: "./screenshots/after_login.png"
```

---

## 4. Finding UI Elements

```python
result = find("Login button")
```

**Returns:**
```python
{
    "found": True,          # or False
    "x": 450,              # center x coordinate (pixels)
    "y": 320,              # center y coordinate (pixels)
    "width": 120,          # element width
    "height": 36,          # element height
    "confidence": 0.97,    # 0.0–1.0
    "method": "ocr"        # which tier succeeded (see below)
}
```

### Detection Pipeline (tried in order, stops at first success)

| Tier | Method | Speed | Accuracy | How It Works | Requirements |
|------|--------|-------|----------|--------------|--------------|
| 1 | **AT-SPI** | 5–15ms | 100% | Walks the accessibility tree, matches name/role against description | App must expose accessibility (GTK, Qt, most toolkits do) |
| 2 | **Template** | 10–50ms | 95–99% | OpenCV `matchTemplate` against pre-captured PNG crops | Template image must exist in `/workspace/templates/` |
| 3 | **OCR** | 100–500ms | 85–95% | Tesseract extracts all text, searches for matching words | Text must be legible on screen (≥12px, decent contrast) |
| 4 | **Vision** | 2–5s | 95%+ | Sends screenshot to Claude Vision API, asks for element coordinates | `ANTHROPIC_API_KEY` env var set (~$0.004/call) |

**Template naming convention:** `find("Login Button")` → looks for `/workspace/templates/login_button.png`. Description is lowercased, spaces replaced with underscores.

The `method` field tells you which tier succeeded — useful for debugging slow detection.

### Convenience: Find + Click

```python
result = find_and_click("Submit button")
# Same return dict as find(), plus "clicked": bool
```

Takes a fresh screenshot internally before searching.

---

## 5. Interaction Functions

### Mouse

```python
click(x, y)                         # Left-click at coordinates
click(x, y, button="right")         # Right-click (also: "middle")
```

### Keyboard

```python
type_text("user@example.com")       # Type into focused element (20ms inter-char delay)
key("Return")                       # Single key
key("ctrl+s")                       # Combo
key("alt+F4")                       # Close window
key("ctrl+shift+t")                 # Multi-modifier combo
key("Tab")                          # Navigate between fields
```

**Key names** follow xdotool conventions: `Return`, `Tab`, `Escape`, `BackSpace`, `Delete`, `space`, `Up`, `Down`, `Left`, `Right`, `Home`, `End`, `Page_Up`, `Page_Down`, `F1`–`F12`. Modifiers: `ctrl`, `alt`, `shift`, `super`.

### Typical Interaction Flow

```python
find_and_click("Email field")
type_text("user@example.com")
key("Tab")                          # Move to next field
type_text("password123")
key("Return")                       # Submit form
screenshot()                        # Verify result
```

---

## 6. Application Control

### Launch a binary

```python
launch("/app/my_app")                              # Run from mounted bundle
launch("/app/my_app", "--verbose --port 8080")     # With arguments
```

- Fire-and-forget (process is detached)
- **Always call `screenshot()` after a 1-2 second pause** — the app needs time to render its first frame

### Open a URL in Chrome

```python
open_url("http://localhost:3000")
open_url("https://example.com")
```

Uses `google-chrome-stable` with `--no-sandbox --disable-dev-shm-usage` (required in Docker).

### Kill an app

```python
kill_app("my_app")                  # Kills by process name (pkill -f)
kill_app("google-chrome")
```

Always returns `True` (whether process existed or not).

---

## 7. Configuration

### Inspect current config

```python
get_config()
# {
#     "container":        "limbs-sandbox",
#     "compose_file":     "/path/to/docker-compose.yml",
#     "app_bundle":       "/path/to/bundle",       # what's mounted at /app
#     "screenshots_dir":  "/path/to/screenshots",
#     "vnc_url":          "vnc://localhost:5900",
#     "anthropic_key_set": True                     # Vision tier available?
# }
```

### Change the app bundle

```python
set_app_bundle("/home/user/myapp/build/linux/x64/release/bundle")
# Restarts container with new path mounted at /app
# Returns True when container is back up and healthy
```

Or set `APP_BUNDLE` env var before starting.

### Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Enables Tier 4 Vision fallback (~$0.004/call) |
| `APP_BUNDLE` | `./bundle` | Host directory mounted at `/app` in container |
| `LIMBS_CONTAINER` | `limbs-sandbox` | Container name |
| `ENABLE_VNC` | `true` | Toggle x11vnc server |
| `LIMBS_COMPOSE_FILE` | `docker-compose.yml` | Override compose file path |

---

## 8. Element Not Found — Recovery Protocol

When `find_and_click()` returns `{"found": false}`:

1. **Screenshot first** — the UI may not have loaded yet
2. **Wait and retry** — up to 3 attempts with ~1-2 second pauses between:
   ```python
   import time
   for attempt in range(3):
       result = find_and_click("Submit")
       if result["found"]:
           break
       time.sleep(1.5)
       screenshot()  # check what's actually on screen
   ```
3. **Fall back to coordinates** — read the screenshot, estimate the element's position, click directly:
   ```python
   click(450, 320)
   ```
4. **Reconsider** — if the element genuinely isn't there, the app may be in an unexpected state. Screenshot and re-evaluate your approach.

---

## 9. Error Recovery

```python
# App crashed or screen is blank
kill_app("my_app")
launch("/app/my_app")
time.sleep(2)
screenshot()

# Container in a bad state (frozen display, X11 corruption)
container_restart()          # nukes everything, gives fresh Xvfb + i3
container_ensure_running()   # confirm it's back
screenshot()

# Check health at any time
status = container_status()
# {"base_image_exists": True, "runner_image_exists": True, "running": True, "xvfb_ok": True}
```

---

## 10. Complete Session Template

```python
from src.skill.skill_tools import *
import time

# 1. Bootstrap
container_ensure_running()

# 2. Inspect config
print(get_config())

# 3. (Optional) Point at a different app bundle
set_app_bundle("/path/to/build/output")
container_ensure_running()

# 4. See starting state
screenshot()

# 5. Launch the app
launch("/app/my_app")
time.sleep(2)
screenshot()

# 6. Interact
find_and_click("Get Started")
screenshot()

find_and_click("Email")
type_text("test@example.com")
find_and_click("Password")
type_text("hunter2")
find_and_click("Sign In")
time.sleep(1)
screenshot()

# 7. Verify outcome
result = find("Welcome")
print("Logged in:", result["found"])
```

---

## 11. Container Internals (Reference)

**Display:** Xvfb at `:99`, resolution `1920x1080x24` (configurable via `SCREEN_RES` env var in entrypoint)

**Resource limits:** 2 GB RAM, 2 CPUs (set in `docker-compose.yml`)

**Startup sequence** (handled by `entrypoint.sh`):
1. Xvfb starts on `:99` with specified resolution
2. Polls `xdpyinfo` until Xvfb responds (up to 10s)
3. i3 window manager starts
4. x11vnc starts on port 5900 (if `ENABLE_VNC=true`)
5. Executes the container command (`sleep infinity` — keeps container alive)

**Volume mounts:**
| Host | Container | Purpose |
|------|-----------|---------|
| `${APP_BUNDLE:-./bundle}` | `/app` | Your app's build output |
| `./screenshots` | `/screenshots` | Screenshot files |
| `./workspace` | `/workspace` | Shared files (templates, configs, scripts) |

**Non-root user:** Container runs as `limbs` (UID 1000). App bundle and screenshots directories are owned by this user.

**VNC:** Connect to `localhost:5900` with any VNC client (no password). Useful for live-watching what the agent does.

---

## 12. Docker Images

| Image | Base | Purpose |
|-------|------|---------|
| `limbs-base` | `ubuntu:22.04` | Xvfb + i3 + xdotool + Python + OpenCV + Tesseract + AT-SPI |
| `limbs-runner` | `limbs-base` | + Google Chrome + extra X11/GTK runtime libs. For hybrid workflow (build on host, run in container). |
| `limbs-flutter` | `limbs-base` | + Flutter SDK + Clang/CMake/Ninja. For full-Docker Flutter workflow. Activate with `--profile flutter`. |

---

## 13. Timing Guidelines

| After this action | Wait | Why |
|-------------------|------|-----|
| `launch()` | 1–3s | App needs time to render first frame |
| `open_url()` | 2–5s | Page load + render |
| `find_and_click()` | 0.5–1s | UI animation / transition |
| `type_text()` + `key("Return")` | 1–2s | Form submission / navigation |
| `container_restart()` | 0s (blocks) | Returns only when Xvfb is healthy |

Always follow waits with `screenshot()` to confirm the expected state.

---

## 14. Key Paths

| Location | Description |
|----------|-------------|
| `./screenshots/` | Screenshot files (host-accessible via volume mount) |
| `./workspace/` | Shared files between host and container |
| `./workspace/templates/` | Template images for Tier 2 detection |
| `./bundle/` | Default app bundle mount point |
| `/app` | App bundle inside the container |
| `/opt/limbs/core/` | LIMBS Python modules inside the container |
| `/usr/local/bin/limbs-find` | State detection CLI inside the container |

---

## 15. File Reference

| File | Layer | Purpose |
|------|-------|---------|
| `src/skill/skill_tools.py` | Host | All agent-callable API functions |
| `src/core/state_detector.py` | Container | 4-tier detection pipeline |
| `src/core/limbs_find.py` | Container | `limbs-find` CLI (wraps state_detector) |
| `src/core/screenshot.py` | Container | mss screen capture (~15-35ms) |
| `src/core/interaction.py` | Container | xdotool wrappers (click, type, key, launch) |
| `docker/base/Dockerfile` | Infra | Base image: Ubuntu + Xvfb + i3 + Python stack |
| `docker/runner/Dockerfile` | Infra | Runner: base + Chrome + runtime libs |
| `docker/flutter/Dockerfile` | Infra | Flutter: base + full Flutter SDK |
| `docker/base/entrypoint.sh` | Infra | Startup: Xvfb → i3 → VNC → exec |
| `docker-compose.yml` | Infra | Service definitions, volumes, resource limits |
| `scripts/install.sh` | Host | One-time setup: Docker, .env, optional pre-build |

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Docker not found | `bash scripts/install.sh` |
| Container won't start | `docker ps -a` to check state; `container_restart()` |
| Xvfb not responding | `container_restart()` — gets a fresh display |
| Screenshots are blank/black | App hasn't rendered yet — wait 1-2s and retry |
| Element not found | Screenshot to verify UI state; retry with delay; fall back to `click(x, y)` |
| Chrome crashes | Ensure `--disable-dev-shm-usage` (already set in `open_url()`). If persistent: `container_restart()` |
| Template not matching | Check `/workspace/templates/<name>.png` exists and is a recent crop of the element |
| Vision tier not available | Set `ANTHROPIC_API_KEY` in `.env` |
| Permission denied on /app | Container runs as `limbs` — ensure app bundle files are world-readable |
| VNC won't connect | Check `ENABLE_VNC=true` in `.env`; verify port 5900 isn't occupied |
