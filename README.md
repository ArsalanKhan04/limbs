# LIMBS

**Docker-isolated GUI sandbox for AI agents.**

LIMBS runs a virtual X11 display (Xvfb) and window manager (i3) inside a Docker container. You control everything from Python — launch apps, click buttons, type text, take screenshots — with no manual Docker or shell setup needed.

---

## How It Works

```
Host (your machine)                 Container (limbs-sandbox)
────────────────────                ──────────────────────────
skill_tools.py  ──docker exec──▶   Xvfb :99 + i3 + your app
                                    │
screenshot() ◀──volume mount────   ./screenshots/
```

The agent calls `container_ensure_running()` once and gets a fully working GUI sandbox. It then interacts via `find_and_click()`, `type_text()`, `screenshot()`, etc. — all from Python on the host.

---

## Requirements

- Linux (Ubuntu/Debian or Arch)
- Python 3.10+
- Docker (installed automatically by the install script)

---

## Quick Start

```bash
git clone https://github.com/ArsalanKhan04/limbs.git
cd limbs
bash scripts/install.sh
```

The script installs Docker, creates `.env`, and optionally pre-builds images. After it runs, re-login (or `newgrp docker`) then open Claude Code:

```bash
claude
```

In the session:

```python
from src.skill.skill_tools import *

container_ensure_running()   # builds images on first run (~5-10 min), then starts
screenshot()                 # see the virtual display
```

---

## Using Your App

```python
# Point at a pre-built binary on the host
set_app_bundle("/path/to/build/output")
container_ensure_running()
launch("/app/my_app")
screenshot()

# Interact
find_and_click("Login button")
type_text("user@example.com")
key("Return")
screenshot()
```

---

## API Reference

### Container lifecycle

| Function | Description |
|----------|-------------|
| `container_ensure_running()` | Full bootstrap — always call first. Idempotent. |
| `container_status()` | Returns image/container/Xvfb health dict |
| `container_build()` | Build `limbs-base` and `limbs-runner` images |
| `container_start()` | Start container, wait for Xvfb |
| `container_stop()` | Stop container |
| `container_restart()` | Fresh display — use after crashes |

### Interaction

| Function | Description |
|----------|-------------|
| `screenshot()` | Capture virtual display → `./screenshots/current.png` |
| `find(description)` | Find UI element by natural-language label |
| `find_and_click(description)` | Find + click convenience wrapper |
| `click(x, y)` | Click at coordinates |
| `type_text(text)` | Type into focused element |
| `key(combo)` | Send key/combo (`"Return"`, `"ctrl+s"`, `"alt+F4"`) |
| `launch(path)` | Launch binary inside container |
| `open_url(url)` | Open URL in Chrome |
| `kill_app(name)` | Kill process by name |

### Configuration

| Function | Description |
|----------|-------------|
| `get_config()` | Inspect current container/bundle/VNC config |
| `set_app_bundle(host_path)` | Mount a different directory at `/app` |

---

## Detection Pipeline

`find()` tries these tiers in order and stops at first success:

| Tier | Method | Speed | Cost |
|------|--------|-------|------|
| 1 | AT-SPI Accessibility API | 5–15ms | Free |
| 2 | OpenCV Template Matching | 10–50ms | Free |
| 3 | Tesseract OCR | 100–500ms | Free |
| 4 | Claude Vision API | 2–5s | ~$0.004 (requires `ANTHROPIC_API_KEY`) |

---

## Environment Variables

Copy `.env.example` to `.env` (done automatically by `scripts/install.sh`):

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Enables Tier 4 Vision fallback |
| `APP_BUNDLE` | `./bundle` | Host path mounted at `/app` in container |
| `LIMBS_CONTAINER` | `limbs-sandbox` | Container name override |
| `ENABLE_VNC` | `true` | Toggle x11vnc |

---

## VNC Live View

Connect any VNC client to `localhost:5900` (no password) to watch the virtual display in real time.

---

## Repository Structure

```
limbs/
├── src/
│   ├── skill/skill_tools.py      # Agent API (runs on host)
│   └── core/                     # Detection + interaction (baked into image)
│       ├── state_detector.py     # 4-tier detection pipeline
│       ├── limbs_find.py         # limbs-find CLI
│       ├── screenshot.py         # mss screen capture
│       └── interaction.py        # xdotool wrappers
├── docker/
│   ├── base/Dockerfile           # ubuntu:22.04 + Xvfb + i3 + Python stack
│   ├── base/entrypoint.sh        # Xvfb → i3 → x11vnc → exec
│   ├── base/i3.config            # Pre-baked i3 config (skips first-run wizard)
│   ├── runner/Dockerfile         # FROM limbs-base, no SDK
│   └── flutter/Dockerfile        # FROM limbs-base + Flutter SDK
├── scripts/
│   ├── install.sh                # One-time host setup
│   └── limbs-exec                # Manual docker exec wrapper
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── CLAUDE.md                     # Agent instructions
└── LIMBS_SKILL.md                # Full agent operating manual
```

---

## License

MIT
