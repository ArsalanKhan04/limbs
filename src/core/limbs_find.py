#!/usr/bin/env python3
"""
limbs-find — CLI entry point for the tiered state detection pipeline.

Usage (inside container):
    limbs-find "Login button"
    limbs-find "Submit" --screenshot /screenshots/custom.png
    limbs-find "Username field" --tiers 2,3

Output (stdout): JSON object
    {"found": true, "x": 450, "y": 320, "width": 120, "height": 36,
     "confidence": 0.97, "method": "ocr"}

    {"found": false, "method": "none"}

Exit codes:
    0  — element found
    1  — element not found
    2  — usage error
"""

import argparse
import json
import sys
import os

# Add /opt/limbs to path when running as installed CLI
sys.path.insert(0, "/opt/limbs")
sys.path.insert(0, os.path.dirname(__file__))

from screenshot import capture
from state_detector import find


def main():
    parser = argparse.ArgumentParser(
        prog="limbs-find",
        description="Find a UI element using tiered detection (atspi → template → ocr → vision)",
    )
    parser.add_argument("description", help="Natural-language description of the UI element")
    parser.add_argument(
        "--screenshot",
        default="/screenshots/current.png",
        help="Path to screenshot file (default: /screenshots/current.png)",
    )
    parser.add_argument(
        "--tiers",
        default="1,2,3,4",
        help="Comma-separated list of detection tiers to use (default: 1,2,3,4)",
    )
    parser.add_argument(
        "--no-capture",
        action="store_true",
        help="Skip taking a new screenshot; use existing file",
    )

    args = parser.parse_args()

    # Parse tiers
    try:
        tiers = [int(t.strip()) for t in args.tiers.split(",")]
    except ValueError:
        print(json.dumps({"found": False, "error": "Invalid --tiers value"}))
        sys.exit(2)

    # Capture fresh screenshot unless told not to
    if not args.no_capture:
        try:
            capture(args.screenshot)
        except Exception as e:
            print(json.dumps({"found": False, "error": f"Screenshot failed: {e}"}))
            sys.exit(2)

    # Run detection
    result = find(args.description, screenshot_path=args.screenshot, tiers=tiers)

    # Output JSON to stdout
    print(result.to_json())

    # Exit code reflects found/not-found
    sys.exit(0 if result.found else 1)


if __name__ == "__main__":
    main()
