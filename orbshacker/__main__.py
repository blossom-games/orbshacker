"""Entry point for `python -m orbshacker`.

Same logic as ``orbshacker.py`` — detects frozen mode, GUI, or timer.
"""

import sys

if "--timer-mode" in sys.argv:
    from .timer import run_timer
    run_timer()
else:
    # Delegate to the same entry logic as orbshacker.py
    from . import _entry
    _entry.run_app()
