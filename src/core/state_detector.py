"""
state_detector.py — Tiered UI element detection for LIMBS (runs inside container).

Detection pipeline (cheapest to most expensive):

    Tier 1  pyatspi (Accessibility API)   5–15ms    100% accuracy when available
    Tier 2  OpenCV template matching       10–50ms   95–99% accuracy
    Tier 3  Tesseract OCR                 100–500ms  85–95% accuracy
    Tier 4  Claude Vision API             2–5s       95%+ accuracy (cost: ~$0.004/check)

Each tier is tried in order. The first success is returned.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import pytesseract
from PIL import Image

DISPLAY = os.environ.get("DISPLAY", ":99")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")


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


# ---------------------------------------------------------------------------
# Tier 1: Accessibility API (pyatspi)
# ---------------------------------------------------------------------------

def _detect_atspi(description: str) -> Optional[DetectionResult]:
    """Find element via AT-SPI accessibility tree."""
    try:
        import gi  # type: ignore
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi as pyatspi  # type: ignore

        desktop = pyatspi.get_desktop(0)

        def search(node, text: str):
            try:
                name = (node.get_name() or "").lower()
                role_name = node.get_role_name().lower()
            except Exception:
                return None
            if text.lower() in name or text.lower() in role_name:
                try:
                    component = node.get_component()
                    if component:
                        extents = component.get_extents(pyatspi.CoordType.SCREEN)
                        if extents.width > 0 and extents.height > 0:
                            return extents
                except Exception:
                    pass
            try:
                for i in range(node.get_child_count()):
                    result = search(node.get_child_at_index(i), text)
                    if result:
                        return result
            except Exception:
                pass
            return None

        extents = search(desktop, description)
        if extents:
            cx = extents.x + extents.width // 2
            cy = extents.y + extents.height // 2
            return DetectionResult(
                found=True,
                x=cx, y=cy,
                width=extents.width, height=extents.height,
                confidence=1.0, method="atspi"
            )
    except Exception as e:
        pass  # AT-SPI unavailable or element not found
    return None


# ---------------------------------------------------------------------------
# Tier 2: OpenCV template matching
# ---------------------------------------------------------------------------

def _detect_template(
    description: str,
    screenshot_path: str,
    template_dir: str = "/workspace/templates",
    threshold: float = 0.85,
) -> Optional[DetectionResult]:
    """
    Find element via template matching.

    Templates should be pre-captured PNG crops named after the UI element,
    e.g., /workspace/templates/login_button.png.

    The description is converted to a filename: "Login Button" → "login_button.png".
    """
    slug = description.lower().replace(" ", "_").replace("/", "_")
    template_path = Path(template_dir) / f"{slug}.png"

    if not template_path.exists():
        return None

    try:
        screen = cv2.imread(screenshot_path, cv2.IMREAD_COLOR)
        template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)

        if screen is None or template is None:
            return None

        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= threshold:
            th, tw = template.shape[:2]
            cx = max_loc[0] + tw // 2
            cy = max_loc[1] + th // 2
            return DetectionResult(
                found=True,
                x=cx, y=cy,
                width=tw, height=th,
                confidence=float(max_val), method="template"
            )
    except Exception as e:
        pass
    return None


# ---------------------------------------------------------------------------
# Tier 3: Tesseract OCR
# ---------------------------------------------------------------------------

def _detect_ocr(description: str, screenshot_path: str) -> Optional[DetectionResult]:
    """Find element by searching for its text via OCR."""
    try:
        img = Image.open(screenshot_path)
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)

        search = description.lower()
        words = [w.lower() for w in data["text"]]
        text_joined = " ".join(words)

        if search not in text_joined:
            return None

        # Find the bounding box of the matching word(s)
        search_words = search.split()
        for i, word in enumerate(words):
            if word == search_words[0]:
                # Check consecutive words match
                match = True
                for j, sw in enumerate(search_words[1:], 1):
                    if i + j >= len(words) or words[i + j] != sw:
                        match = False
                        break

                if match and int(data["conf"][i]) > 40:
                    x = data["left"][i]
                    y = data["top"][i]
                    w = sum(data["width"][i + k] for k in range(len(search_words)))
                    h = data["height"][i]
                    confidence = int(data["conf"][i]) / 100.0

                    return DetectionResult(
                        found=True,
                        x=x + w // 2, y=y + h // 2,
                        width=w, height=h,
                        confidence=confidence, method="ocr"
                    )
    except Exception as e:
        pass
    return None


# ---------------------------------------------------------------------------
# Tier 4: Claude Vision API
# ---------------------------------------------------------------------------

def _detect_vision(description: str, screenshot_path: str) -> Optional[DetectionResult]:
    """Find element using Claude Vision API as the last-resort fallback."""
    if not ANTHROPIC_API_KEY:
        return None

    try:
        import anthropic

        with open(screenshot_path, "rb") as f:
            image_b64 = base64.standard_b64encode(f.read()).decode()

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

        prompt = (
            f"You are analyzing a screenshot of a GUI application. "
            f"Find the UI element described as: '{description}'.\n\n"
            f"If found, respond with ONLY valid JSON in this exact format:\n"
            f'{{\"found\": true, \"x\": <center_x>, \"y\": <center_y>, '
            f'\"width\": <width>, \"height\": <height>, \"confidence\": <0.0-1.0>}}\n\n'
            f"If NOT found, respond with: {{\"found\": false}}\n\n"
            f"Coordinates are in pixels relative to the top-left of the image. "
            f"x and y should be the CENTER of the element."
        )

        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=200,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_b64,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )

        raw = response.content[0].text.strip()
        data = json.loads(raw)

        if data.get("found"):
            return DetectionResult(
                found=True,
                x=data.get("x", 0), y=data.get("y", 0),
                width=data.get("width", 0), height=data.get("height", 0),
                confidence=data.get("confidence", 0.9), method="vision"
            )
        return DetectionResult(found=False, method="vision")

    except Exception as e:
        return DetectionResult(found=False, method="vision", error=str(e))


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def find(
    description: str,
    screenshot_path: str = "/screenshots/current.png",
    tiers: list[int] | None = None,
) -> DetectionResult:
    """
    Run the tiered detection pipeline.

    Args:
        description:     Natural-language description of the UI element.
        screenshot_path: Path to screenshot for vision-based tiers.
        tiers:           List of tier numbers to run (default: [1, 2, 3, 4]).

    Returns:
        DetectionResult with the first successful match, or found=False.
    """
    if tiers is None:
        tiers = [1, 2, 3, 4]

    detectors = {
        1: lambda: _detect_atspi(description),
        2: lambda: _detect_template(description, screenshot_path),
        3: lambda: _detect_ocr(description, screenshot_path),
        4: lambda: _detect_vision(description, screenshot_path),
    }

    for tier in tiers:
        if tier not in detectors:
            continue
        t0 = time.monotonic()
        result = detectors[tier]()
        elapsed_ms = (time.monotonic() - t0) * 1000

        if result and result.found:
            print(
                f"[state_detector] Tier {tier} found '{description}' "
                f"at ({result.x}, {result.y}) in {elapsed_ms:.0f}ms",
                file=sys.stderr,
            )
            return result

    return DetectionResult(found=False, method="none")
