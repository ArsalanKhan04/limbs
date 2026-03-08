# AGENTS.md — Agent Operating Guide for LIMBS

This file provides guidelines for AI agents working on the LIMBS codebase.

## Project Overview

LIMBS is a Docker-isolated GUI sandbox for AI agents. It runs GUI applications inside a container with a virtual X11 display (Xvfb), controllable via Python APIs.

## Build Commands

### Docker Image Build
```bash
# Build all images
docker-compose build

# Build specific images
docker build -t limbs-base -f docker/base/Dockerfile .
docker compose build limbs-runner

# Full rebuild (no cache)
docker compose build --no-cache limbs-runner
```

### Development Setup
```bash
# First-time setup (installs Docker, creates .env)
bash scripts/install.sh

# Start the container
docker compose up -d limbs-runner

# Stop the container
docker compose down
```

### Running the Python Code
```bash
# Import the skill tools in Python
from src.skill.skill_tools import *

# Initialize and use
container_ensure_running()
screenshot()
```

### Running Single Tests
This project currently has **no test suite**. There are no test files or testing framework configured.

## Code Style Guidelines

### Imports
- Use `from __future__ import annotations` for forward compatibility
- Group imports: stdlib first, then third-party
- Use absolute imports: `from pathlib import Path` (not `import Path`)
```python
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
```

### Formatting
- Use 4 spaces for indentation (no tabs)
- Maximum line length: 100 characters (soft limit, use 120 if needed)
- Use blank lines to separate logical sections (top-level functions get 2 blank lines)
- Put docstrings in triple quotes with proper section headers

### Type Hints
Use Python 3.10+ syntax:
```python
def func(x: int, y: str) -> dict[str, int]: ...
def func2(items: list[int] | None = None) -> tuple[int, bool]: ...
```
Use `Optional[X]` instead of `X | None` for compatibility with older tooling if needed.

### Naming Conventions
- **Constants**: `UPPER_SNAKE_CASE` (e.g., `CONTAINER_NAME`, `DISPLAY`)
- **Functions/methods**: `snake_case` (e.g., `container_ensure_running`, `_xvfb_healthy`)
- **Private functions**: Prefix with underscore (e.g., `_detect_atspi`)
- **Classes**: `PascalCase` (e.g., `DetectionResult`)
- **Dataclasses**: Use for structured data with `from dataclasses import dataclass, asdict`

### Error Handling
- Use try/except blocks with specific exception types when possible
- Return `bool` from functions that indicate success/failure
- Include error information in return dicts when applicable
```python
def some_action() -> bool:
    try:
        # action code
        return True
    except FileNotFoundError:
        return False
```
- Log errors to stderr with context: `print(f"[module] error: {e}", file=sys.stderr)`

### Dataclasses Pattern
Use dataclasses for structured return values:
```python
from dataclasses import dataclass, asdict

@dataclass
class DetectionResult:
    found: bool
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    confidence: float = 0.0
    method: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict())
```

### Docstrings
Follow Google-style docstrings:
```python
def function_name(arg1: str, arg2: int) -> bool:
    """
    Short one-line description.

    Longer description if needed.

    Args:
        arg1: Description of first argument.
        arg2: Description of second argument.

    Returns:
        True on success, False otherwise.
    """
```

### File Organization
- **Host-side code** (`src/skill/`): Runs on the host machine, handles Docker orchestration
- **Core code** (`srcaked into Docker image/core/`): B, runs inside container
- Put private helpers at the bottom of modules after public functions

### Docker/Container Code
- Use `subprocess.run` with proper timeout defaults
- Check `returncode` for command success
- Use environment variables for configuration: `os.environ.get("VAR_NAME", "default")`
- All paths inside container use absolute paths

### Shell Commands in Python
```python
def _run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
```

## Key Files

| File | Purpose |
|------|---------|
| `src/skill/skill_tools.py` | Agent API (runs on host) |
| `src/core/state_detector.py` | 4-tier UI element detection |
| `src/core/interaction.py` | xdotool wrappers |
| `src/core/screenshot.py` | Screen capture |
| `docker/base/Dockerfile` | Base image definition |
| `docker-compose.yml` | Container orchestration |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_BUNDLE` | `./bundle` | Host path mounted at `/app` |
| `ANTHROPIC_API_KEY` | — | Enables Vision API fallback |
| `LIMBS_CONTAINER` | `limbs-sandbox` | Container name |
| `LIMBS_COMPOSE_FILE` | `docker-compose.yml` | Compose file path |
| `DISPLAY` | `:99` | Virtual display number |
