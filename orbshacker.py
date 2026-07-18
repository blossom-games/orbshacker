#!/usr/bin/env python3
"""
orbshacker – main entry point.

Delegates to ``orbshacker._entry.run_app()`` which detects frozen vs source
mode and launches the appropriate UI (GUI or terminal).
"""

import sys
import os
import traceback

# ── Safety: redirect stdio when running without console ─────────────────────
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
if sys.stdin is None:
    sys.stdin = open(os.devnull, "r")


def main():
    from orbshacker._entry import run_app
    run_app()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[!] Interrupted")
        sys.exit(0)
    except Exception as e:
        print(f"\n[ERROR] Fatal: {e}")
        traceback.print_exc()
        input("\nPress Enter to exit...")
        sys.exit(1)
