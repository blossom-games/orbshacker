"""
timer.py – Fake game process: a polished countdown timer window.

When orbshacker copies itself (or pythonw.exe) and renames it to a game's
executable name, the renamed copy runs this timer. Discord sees the process
name and thinks the game is running — all while this timer sits in your
system tray or taskbar looking like a real game window.
"""

import tkinter as tk
from tkinter import font as tkfont
import math

# ── Default constants (can be overridden via command line) ─────────────────
TIMER_MINUTES = 15
WINDOW_WIDTH   = 380
WINDOW_HEIGHT  = 380

# ── Colors ─────────────────────────────────────────────────────────────────
BG_COLOR        = "#0d1117"
FG_COLOR        = "#c9d1d9"
ACCENT_GREEN    = "#4ade80"
ACCENT_BLUE     = "#58a6ff"
ACCENT_GRAY     = "#484f58"
DIM_TEXT        = "#8b949e"
DONE_COLOR      = "#f85149"


class TimerApp:
    """A beautiful, modern countdown timer window."""

    def __init__(self, root):
        self.root = root
        self._setup_window()
        self._build_ui()
        self._tick()

    def _setup_window(self):
        self.root.title("orbshacker — Game Session")
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_COLOR)

        # Center on screen
        ws = self.root.winfo_screenwidth()
        hs = self.root.winfo_screenheight()
        x = (ws - WINDOW_WIDTH) // 2
        y = (hs - WINDOW_HEIGHT) // 2
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{x}+{y}")

        # Make it a "tool window" — smaller title bar on Windows
        try:
            self.root.attributes("-toolwindow", True)
        except Exception:
            pass

        # Stay on top briefly, then allow behind
        self.root.attributes("-topmost", True)
        self.root.after(2000, lambda: self.root.attributes("-topmost", False))

        # Prevent accidental close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        # Main container with padding
        self._main = tk.Frame(self.root, bg=BG_COLOR)
        self._main.pack(fill="both", expand=True, padx=30, pady=30)

        # ── Status indicator ────────────────────────────────────────────
        self._status_frame = tk.Frame(self._main, bg=BG_COLOR)
        self._status_frame.pack(fill="x", pady=(0, 20))

        # Status dot
        self._status_dot = tk.Canvas(self._status_frame, width=12, height=12,
                                     bg=BG_COLOR, highlightthickness=0)
        self._status_dot.pack(side="left", padx=(0, 8))
        self._dot = self._status_dot.create_oval(2, 2, 10, 10,
                                                  fill=ACCENT_GREEN, outline="")

        self._status_label = tk.Label(
            self._status_frame, text="ACTIVE — Game session running",
            font=("Segoe UI", 10), fg=ACCENT_GREEN, bg=BG_COLOR,
        )
        self._status_label.pack(side="left")

        # ── Progress ring (canvas) ──────────────────────────────────────
        self._canvas_size = 260
        self._canvas = tk.Canvas(self._main, width=self._canvas_size,
                                 height=self._canvas_size,
                                 bg=BG_COLOR, highlightthickness=0)
        self._canvas.pack(pady=10)

        center = self._canvas_size // 2
        radius = 110
        self._center = center
        self._radius = radius

        # Background arc (full grey ring)
        self._canvas.create_arc(
            center - radius, center - radius,
            center + radius, center + radius,
            start=90, extent=360,
            outline=ACCENT_GRAY, width=6, style="arc",
        )

        # Foreground progress arc
        self._progress_arc = self._canvas.create_arc(
            center - radius, center - radius,
            center + radius, center + radius,
            start=90, extent=0,
            outline=ACCENT_GREEN, width=6, style="arc",
        )

        # Timer text in center
        self._timer_text = self._canvas.create_text(
            center, center - 8,
            text="15:00",
            font=("Segoe UI", 42, "bold"),
            fill=FG_COLOR,
        )

        self._sub_text = self._canvas.create_text(
            center, center + 30,
            text="minutes remaining",
            font=("Segoe UI", 10),
            fill=DIM_TEXT,
        )

        # ── Details ─────────────────────────────────────────────────────
        self._details = tk.Label(
            self._main, text="",
            font=("Segoe UI", 9), fg=DIM_TEXT, bg=BG_COLOR,
            wraplength=300,
        )
        self._details.pack(pady=(10, 0))

        self._set_details("Keep this window open.\nDiscord will detect the game while this runs.")

    def _set_details(self, text: str):
        self._details.config(text=text)

    def _tick(self):
        if not hasattr(self, "remaining"):
            self.remaining = TIMER_MINUTES * 60

        m, s = divmod(self.remaining, 60)
        time_str = f"{m:02d}:{s:02d}"

        # Update progress arc
        total = TIMER_MINUTES * 60
        progress = self.remaining / total
        extent = progress * 360

        self._canvas.itemconfig(self._progress_arc, extent=extent)
        self._canvas.itemconfig(self._timer_text, text=time_str)

        # Color transition — green → yellow → red as time runs
        if self.remaining <= 60:
            color = DONE_COLOR
            sub = "seconds remaining — almost done!"
            self._canvas.itemconfig(self._progress_arc, outline=DONE_COLOR)
        elif self.remaining <= 300:
            color = "#facc15"  # yellow
            sub = "minutes remaining — getting close"
            self._canvas.itemconfig(self._progress_arc, outline=color)
        else:
            color = ACCENT_GREEN
            sub = "minutes remaining — game session active"
            self._canvas.itemconfig(self._progress_arc, outline=color)

        self._canvas.itemconfig(self._timer_text, fill=color)
        self._canvas.itemconfig(self._sub_text, text=f"{m} {sub}")

        # Pulse the status dot
        pulse = (self.remaining % 2 == 0)
        self._status_dot.itemconfig(self._dot, fill=color if pulse else BG_COLOR)

        if self.remaining > 0:
            self.remaining -= 1
            self.root.after(1000, self._tick)
        else:
            self._on_complete()

    def _on_complete(self):
        """Called when timer hits zero."""
        self._canvas.itemconfig(self._progress_arc, extent=0)
        self._canvas.itemconfig(self._timer_text, text="00:00", fill=DONE_COLOR)
        self._canvas.itemconfig(self._sub_text, text="Quest completed!", fill=DONE_COLOR)
        self._status_label.config(text="COMPLETE", fg=DONE_COLOR)
        self._status_dot.itemconfig(self._dot, fill=DONE_COLOR)
        self._set_details("Session complete. You can close this window.")

        # Flash window to get user attention
        self.root.attributes("-topmost", True)
        self.root.after(3000, lambda: self.root.attributes("-topmost", False))

    def _on_close(self):
        """Handle window close with a confirmation dialog."""
        from tkinter import messagebox
        remaining_str = self._canvas.itemcget(self._timer_text, "text")
        if messagebox.askokcancel(
            "Close Game Session?",
            f"Time remaining: {remaining_str}\n\n"
            "Closing this window will stop the fake game process.\n"
            "Discord may stop detecting the quest.",
            icon="warning",
        ):
            self.root.destroy()


def run_timer():
    """Entry point for the fake game process."""
    root = tk.Tk()
    TimerApp(root)
    root.mainloop()


if __name__ == "__main__":
    run_timer()
