# CLAUDE.md

## What is LIMBS

LIMBS is a Docker-isolated GUI sandbox. It lets you run GUI apps inside a container with a virtual display, interact with them programmatically, and watch via VNC. You control everything through Python — no manual Docker or shell commands needed.

**New machine?** Run `bash scripts/install.sh` first — it installs Docker, creates `.env`, and optionally pre-builds images.

**Read `LIMBS_SKILL.md` before doing anything.** It is the complete operating manual.

---

## Starting Any Session

```python
from src.skill.skill_tools import *

container_ensure_running()   # always first — builds images if needed, starts container, waits for Xvfb
get_config()                 # inspect current configuration
screenshot()                 # see what's on the virtual display
```

That's it. The agent handles the full lifecycle.

---

## Common Tasks

```python
# Run a pre-built app from the host
set_app_bundle("/path/to/build/output")   # mounts it at /app in the container
container_ensure_running()
launch("/app/my_app")
screenshot()

# Interact
find_and_click("Login button")
type_text("user@example.com")
key("Return")
screenshot()

# Recovery
container_restart()          # fresh display when things go wrong
```

---

## Repository Structure

### Skill layer (start here)

| File | Description |
|------|-------------|
| `LIMBS_SKILL.md` | **Full operating manual** — read this first |
| `src/skill/skill_tools.py` | All agent-callable functions |

### Core (runs inside the container, baked into image)

| File | Description |
|------|-------------|
| `src/core/state_detector.py` | 4-tier detection: atspi → template → OCR → Vision |
| `src/core/limbs_find.py` | `limbs-find` CLI (at `/usr/local/bin/limbs-find` in image) |
| `src/core/screenshot.py` | Screen capture (python-mss, ~15-35ms) |
| `src/core/interaction.py` | xdotool wrappers (click, type, key, launch) |

### Docker infrastructure

| File | Description |
|------|-------------|
| `docker/base/Dockerfile` | Base image: ubuntu:22.04 + Xvfb + i3 + tools + Python stack |
| `docker/runner/Dockerfile` | Runner image: FROM limbs-base, no SDK (hybrid workflow) |
| `docker/flutter/Dockerfile` | Flutter image: FROM limbs-base + Flutter SDK |
| `docker/base/entrypoint.sh` | Container startup: Xvfb → i3 → VNC → exec |
| `docker-compose.yml` | Service definitions |
| `requirements.txt` | Python deps baked into the image |

### Host convenience tools

| File | Description |
|------|-------------|
| `scripts/install.sh` | One-time setup: installs Docker, creates `.env`, optionally pre-builds images |
| `scripts/limbs-exec` | Manual `docker exec` wrapper (optional; agents use skill_tools.py directly) |

### Research docs (background reading, not required for operation)

All in `agent_plan/`:
`manual_control_architecture.md`, `manual_control_comparison_matrix.md`,
`linux_implementation_guide.md`, `agentic_skills_research.md`,
`vision_screen_state_detection_research.md`, `gui_automation_research.md`,
`screen_capture_research.md`, `headless_gui_research.md`,
`docker_x11_analysis.md`, `host_docker_communication_guide.md`

---

## Tiered Detection Pipeline

| Tier | Method | Speed | Cost |
|------|--------|-------|------|
| 1 | AT-SPI Accessibility API | 5–15ms | Free |
| 2 | OpenCV Template Matching | 10–50ms | Free |
| 3 | Tesseract OCR | 100–500ms | Free |
| 4 | Claude Vision API | 2–5s | ~$0.004/check |

---

## VNC

Connect to `localhost:5900` to watch the virtual display live. No password.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_BUNDLE` | `./bundle` | Host path mounted at `/app` in container |
| `ANTHROPIC_API_KEY` | — | Enables Tier 4 Vision fallback |
| `LIMBS_CONTAINER` | `limbs-sandbox` | Container name override |
| `ENABLE_VNC` | `true` | Toggle x11vnc |
