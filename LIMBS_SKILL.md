# LIMBS Skill — AI Operating Manual

LIMBS is a Docker-isolated GUI sandbox. It runs a virtual X11 display (Xvfb) + window manager (i3) inside a container, letting you interact with GUI apps programmatically. You control it entirely from Python — no manual shell setup needed.

---

## One Rule

**Always call `container_ensure_running()` first.** Everything else follows from there.

```python
from src.skill.skill_tools import *

container_ensure_running()
```

This is idempotent and handles the full bootstrap automatically:
- Detects missing images → builds `limbs-base` then `limbs-runner` (5-10 min first run)
- Detects stopped container → starts it
- Waits until Xvfb is confirmed healthy on `:99`
- Returns `True` when ready, `False` if something failed

---

## Checking Configuration

Always check config at session start to understand the current state:

```python
get_config()
# Returns:
# {
#   "container":        "limbs-sandbox",
#   "app_bundle":       "/home/user/project/bundle",   ← what's mounted at /app
#   "screenshots_dir":  "/home/user/project/screenshots",
#   "vnc_url":          "vnc://localhost:5900",
#   "anthropic_key_set": True                          ← Vision tier available
# }
```

---

## Pointing at an App Bundle (Hybrid Workflow)

If the user has a pre-built app (Flutter, Electron, native binary) on the host:

```python
# Point the container at the build output directory
set_app_bundle("/home/user/myapp/build/linux/x64/release/bundle")
# ↑ restarts the container with this path mounted at /app inside the container

container_ensure_running()   # confirm healthy after restart
launch("/app/my_app")        # run the binary
```

Or set the `APP_BUNDLE` environment variable before starting and skip `set_app_bundle()`.

---

## Seeing the Screen

```python
screenshot()   # → ./screenshots/current.png  (accessible on host)
```

Read this file after every major action to understand the GUI state.

---

## Launching Apps

```python
launch("/app/my_app")                              # pre-built binary at /app
launch("/app/my_app", "--verbose --port 8080")    # with args
open_url("http://localhost:3000")                  # browser (Chromium)
```

After `launch()`, call `screenshot()` with a brief pause — the process is fire-and-forget.

---

## Interacting with the GUI

```python
# Recommended: find by description, then click
find_and_click("Login button")
find_and_click("Email input")

# Type into the focused element
type_text("user@example.com")

# Key combos
key("Tab")
key("Return")
key("ctrl+s")
key("alt+F4")

# Direct coordinate click (when you know from screenshot where to click)
click(450, 320)
click(450, 320, button="right")

# Just find, without clicking
result = find("Save button")
# {"found": true, "x": 450, "y": 320, "width": 80, "height": 32,
#  "confidence": 0.97, "method": "ocr"}
```

---

## Detection Tiers

`find()` and `find_and_click()` try these in order, stopping at first success:

| Tier | Method | Speed | Cost |
|------|--------|-------|------|
| 1 | AT-SPI Accessibility API | 5–15ms | Free |
| 2 | OpenCV Template Matching | 10–50ms | Free |
| 3 | Tesseract OCR | 100–500ms | Free |
| 4 | Claude Vision API | 2–5s | ~$0.004 (requires ANTHROPIC_API_KEY) |

The `method` field in results tells you which tier succeeded.

---

## Element Not Found — Retry Protocol

If `find_and_click()` returns `{"found": false}`:

1. `screenshot()` — UI may not have loaded yet
2. Retry up to 3 times total with ~1s between attempts
3. If still not found: read the screenshot, estimate coordinates, `click(x, y)` directly
4. If element genuinely absent: app may be in an unexpected state — `screenshot()` and reconsider

---

## Handling Problems

```python
# App crashed or screen is blank
kill_app("my_app")
launch("/app/my_app")
screenshot()

# Container in a bad state (frozen, corrupted display)
container_restart()          # fresh Xvfb + i3, all processes killed

# Check exact state at any time
container_status()
# {"base_image_exists": true, "runner_image_exists": true,
#  "running": true, "xvfb_ok": true}
```

---

## Complete Session Template

```python
from src.skill.skill_tools import *

# 1. Always first
container_ensure_running()

# 2. Optional: inspect config
print(get_config())

# 3. Optional: point at a specific app bundle
set_app_bundle("/path/to/build/output")
container_ensure_running()

# 4. See starting state
screenshot()

# 5. Launch your app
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
screenshot()

# 7. Verify
result = find("Welcome")
print("Logged in:", result["found"])
```

---

## VNC Live View

Connect any VNC client to `localhost:5900` (no password) to watch the virtual display in real time while the agent interacts with it.

---

## Key Paths

| Location | Description |
|----------|-------------|
| `./screenshots/` | Screenshot files (host-accessible via volume mount) |
| `./workspace/` | Shared files between host and container |
| `./bundle/` | Default app bundle mount point |
| `/app` | App bundle inside the container |
| `/opt/limbs/core/` | LIMBS Python modules inside the container |
| `/usr/local/bin/limbs-find` | State detection CLI inside the container |
