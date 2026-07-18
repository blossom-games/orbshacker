"""
_entry.py – Shared entry logic for both ``orbshacker.py`` and ``-m orbshacker``.

Detects frozen vs source mode, GUI availability, and --timer-mode.
"""

import sys
import os
import traceback


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def _launch_gui():
    """Launch the CustomTkinter desktop GUI with dependency auto-install."""
    try:
        from .gui import run_gui  # noqa: F811
        run_gui()
    except ImportError:
        print("[orbshacker] GUI dependencies not found. Installing...")
        try:
            import subprocess
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "customtkinter>=5.2.0"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            from .gui import run_gui  # noqa: F811
            run_gui()
        except Exception:
            from .main import main
            main()


def run_app():
    """Determine execution mode and launch accordingly."""
    if "--timer-mode" in sys.argv:
        from .timer import run_timer
        run_timer()
    elif _is_frozen():
        _launch_gui()
    else:
        # Source mode — try GUI first, fall back to terminal UI
        try:
            import customtkinter  # noqa: F401
            _launch_gui()
        except ImportError:
            from .main import main
            main()
