"""
gui.py – Modern desktop GUI for orbshacker (CustomTkinter).
Replaces the terminal-based ``ui.py`` with a polished app.
"""

import sys
import os
import time
import threading
from pathlib import Path
from tkinter import messagebox, filedialog

import customtkinter as ctk

from . import config
from .discord_db import DiscordGamesDB
from .faker import GameFaker, manual_mode as _manual_terminal
from .steam import steam_quest_mode as _steam_terminal
from .updater import auto_update

# ── Appearance ──────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

FONT_FAMILY = "Segoe UI"
FONT_SIZE_SMALL = 12
FONT_SIZE_NORMAL = 14
FONT_SIZE_LARGE = 18
FONT_SIZE_HUGE = 28


# ── Icon (embedded as base64, or skip if not available) ────────────────────
def _try_set_icon(widget, path="icon.ico"):
    if os.path.isfile(path):
        try:
            widget.iconbitmap(path)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════════════
#  Console widget – captures print() style log lines
# ═══════════════════════════════════════════════════════════════════════════

class Console(ctk.CTkTextbox):
    """Read-only log/output console that auto-scrolls."""

    LEVEL_TAGS = {
        "OK":    ("#4ade80", "✓"),
        "INFO":  ("#60a5fa", "●"),
        "WARN":  ("#facc15", "▲"),
        "ERROR": ("#f87171", "✗"),
        "STEP":  ("#a78bfa", "→"),
    }

    def __init__(self, master, **kw):
        super().__init__(master, wrap="word", state="disabled", **kw)
        self._configure_tags()

    def _configure_tags(self):
        for level, (color, icon) in self.LEVEL_TAGS.items():
            self.tag_config(level, foreground=color)

    def write(self, text: str, level: str = "INFO"):
        """Append a line to the console with optional level styling."""
        icon = self.LEVEL_TAGS.get(level, ("#cccccc", ""))[1]
        self.configure(state="normal")
        self.insert("end", f"{icon} {text}\n", level)
        self.see("end")
        self.configure(state="disabled")

    def clear(self):
        self.configure(state="normal")
        self.delete("0.0", "end")
        self.configure(state="disabled")


# ═══════════════════════════════════════════════════════════════════════════
#  Process list widget
# ═══════════════════════════════════════════════════════════════════════════

class ActiveProcessesFrame(ctk.CTkFrame):
    """Shows running fake-game processes."""

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.processes: dict[str, list] = {}  # exe_name -> [timestamp, pid?]
        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(self, text="Active Processes", font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).pack(anchor="w", padx=8, pady=(8, 4))
        self._listbox = ctk.CTkTextbox(self, height=80, wrap="word", state="disabled", font=(FONT_FAMILY, FONT_SIZE_SMALL))
        self._listbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._listbox.tag_config("line", foreground="#4ade80")

    def add(self, exe_name: str):
        self.processes[exe_name] = [time.strftime("%H:%M:%S")]
        self._refresh()

    def remove(self, exe_name: str):
        self.processes.pop(exe_name, None)
        self._refresh()

    def _refresh(self):
        self._listbox.configure(state="normal")
        self._listbox.delete("0.0", "end")
        for name, meta in self.processes.items():
            self._listbox.insert("end", f"  {name}  (launched {meta[0]})\n", "line")
        if not self.processes:
            self._listbox.insert("end", "  No active processes\n")
        self._listbox.configure(state="disabled")


# ═══════════════════════════════════════════════════════════════════════════
#  Main Application
# ═══════════════════════════════════════════════════════════════════════════

class OrbshackerApp(ctk.CTk):
    """Main window."""

    # ── Page keys ─────────────────────────────────────────────────────────
    HOME = "home"
    DISCORD = "discord"
    MANUAL = "manual"
    STEAM = "steam"
    SETTINGS = "settings"
    ABOUT = "about"

    def __init__(self):
        super().__init__()
        self.title(f"Orbshacker v{config.VERSION}")
        self.geometry("1100x720")
        self.minsize(900, 600)

        # State
        self._db: DiscordGamesDB | None = None
        self._faker = GameFaker()
        self._current_page: ctk.CTkFrame | None = None
        self._nav_buttons: dict[str, ctk.CTkButton] = {}

        # Try icon
        _try_set_icon(self)

        # Build UI
        self._build_layout()
        self._init_backend()
        self._show_page(self.HOME)

        # Bind close
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Layout ────────────────────────────────────────────────────────────

    def _build_layout(self):
        self.grid_columnconfigure(0, weight=0, minsize=200)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self._sidebar = ctk.CTkFrame(self, corner_radius=0)
        self._sidebar.grid(row=0, column=0, sticky="nsew")
        self._sidebar.grid_rowconfigure(10, weight=1)

        # Logo / brand
        brand = ctk.CTkLabel(
            self._sidebar, text="orbshacker",
            font=(FONT_FAMILY, FONT_SIZE_HUGE, "bold"),
            text_color="#4ade80",
        )
        brand.grid(row=0, column=0, padx=20, pady=(24, 16))

        subtitle = ctk.CTkLabel(
            self._sidebar, text=f"v{config.VERSION}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#888888",
        )
        subtitle.grid(row=1, column=0, padx=20, pady=(0, 24))

        # Navigation buttons
        nav_items = [
            (self.HOME,    "🏠  Home"),
            (self.DISCORD, "🎮  Discord DB"),
            (self.MANUAL,  "⌨️  Manual Mode"),
            (self.STEAM,   "🔥  Steam Quest"),
            (self.SETTINGS, "⚙️  Settings"),
            (self.ABOUT,   "ℹ️  About"),
        ]
        for i, (key, label) in enumerate(nav_items, 2):
            btn = ctk.CTkButton(
                self._sidebar, text=label,
                anchor="w", corner_radius=8,
                font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                fg_color="transparent",
                hover_color=("#e0e0e0", "#2a2a2a"),
                command=lambda k=key: self._show_page(k),
            )
            btn.grid(row=i, column=0, padx=12, pady=3, sticky="ew")
            self._nav_buttons[key] = btn

        # Exit button at bottom
        ctk.CTkButton(
            self._sidebar, text="✕  Exit", anchor="w",
            corner_radius=8, fg_color="transparent",
            hover_color="#3a1a1a", text_color="#f87171",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL),
            command=self._on_close,
        ).grid(row=20, column=0, padx=12, pady=(0, 16), sticky="ew")

        # Right content area
        self._content_frame = ctk.CTkFrame(self, corner_radius=0, fg_color=("gray95", "gray10"))
        self._content_frame.grid(row=0, column=1, sticky="nsew")
        self._content_frame.grid_columnconfigure(0, weight=1)
        self._content_frame.grid_rowconfigure(0, weight=1)

        # Active processes bar (bottom)
        self._process_bar = ActiveProcessesFrame(self, fg_color=("gray90", "gray15"), height=100)
        self._process_bar.grid(row=1, column=0, columnspan=2, sticky="ew")

    # ── Backend init ──────────────────────────────────────────────────────

    def _init_backend(self):
        self._log("Initializing orbshacker…", "STEP")
        threading.Thread(target=self._load_db, daemon=True).start()

        # Auto-update in background
        if getattr(sys, "frozen", False):
            threading.Thread(target=self._check_update, daemon=True).start()

    def _load_db(self):
        try:
            self._db = DiscordGamesDB()
            self.after(0, lambda: self._log(f"Loaded {len(self._db.games)} games from {self._db.source}", "OK"))
            self.after(0, self._update_home_db_status)
        except Exception as e:
            self.after(0, lambda: self._log(f"Database load failed: {e}", "ERROR"))

    def _check_update(self):
        try:
            auto_update()
        except Exception:
            pass

    def _update_home_db_status(self):
        """Called after DB loads to update the home page status label."""
        pass  # handled by page refresh on show

    # ── Logging ───────────────────────────────────────────────────────────

    def log(self, text: str, level: str = "INFO"):
        """Thread-safe log from any module."""
        self.after(0, lambda: self._log(text, level))

    def _log(self, text: str, level: str = "INFO"):
        if hasattr(self, "_console") and self._console:
            self._console.write(text, level)

    def notify_fake_process(self, exe_name: str):
        """Register a launched fake process in the process bar."""
        self.after(0, lambda: (
            self._process_bar.add(exe_name),
            self._log(f"Fake process launched: {exe_name}", "OK"),
        ))

    # ── Page navigation ──────────────────────────────────────────────────

    def _show_page(self, key: str):
        # Destroy current page
        if self._current_page:
            self._current_page.destroy()

        # Update nav highlight
        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(fg_color=("#d0d0d0", "#333333"))
            else:
                btn.configure(fg_color="transparent")

        pages = {
            self.HOME:     self._build_home,
            self.DISCORD:  self._build_discord,
            self.MANUAL:   self._build_manual,
            self.STEAM:    self._build_steam,
            self.SETTINGS: self._build_settings,
            self.ABOUT:    self._build_about,
        }
        builder = pages.get(key, self._build_home)
        self._current_page = builder()
        self._current_page.grid(row=0, column=0, sticky="nsew")
        self._current_page.grid_columnconfigure(0, weight=1)

    # ── Page: Home ────────────────────────────────────────────────────────

    def _build_home(self) -> ctk.CTkFrame:
        frame = ctk.CTkScrollableFrame(self._content_frame, corner_radius=0, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Welcome
        ctk.CTkLabel(
            frame, text="Welcome to Orbshacker",
            font=(FONT_FAMILY, 24, "bold"), text_color="#4ade80",
        ).pack(anchor="w", padx=32, pady=(32, 8))

        ctk.CTkLabel(
            frame, text="Discord Orb Quest Faker — Educational Purposes Only",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#aaaaaa",
        ).pack(anchor="w", padx=32, pady=(0, 24))

        # Quick actions
        actions_frame = ctk.CTkFrame(frame, fg_color="transparent")
        actions_frame.pack(fill="x", padx=32, pady=8)
        actions_frame.grid_columnconfigure((0, 1, 2), weight=1)

        cards = [
            ("🎮  Search Discord DB", "Search the live Discord game\ndatabase by name or alias",
             lambda: self._show_page(self.DISCORD), "#1a3a1a", "#4ade80"),
            ("⌨️  Manual Mode", "Enter any executable name\nmanually to spoof",
             lambda: self._show_page(self.MANUAL), "#1a1a3a", "#60a5fa"),
            ("🔥  Steam Quest Mode", "Generate appmanifest + exe\nfor Steam-verified quests",
             lambda: self._show_page(self.STEAM), "#3a2a1a", "#facc15"),
        ]
        for col, (title, desc, cmd, bg, accent) in enumerate(cards):
            card = ctk.CTkFrame(actions_frame, fg_color=bg, corner_radius=12, border_width=1, border_color=accent)
            card.grid(row=0, column=col, padx=6, pady=6, sticky="nsew")
            ctk.CTkLabel(card, text=title, font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold"),
                         text_color=accent).pack(anchor="w", padx=16, pady=(16, 4))
            ctk.CTkLabel(card, text=desc, font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color="#cccccc", justify="left").pack(anchor="w", padx=16, pady=(0, 12))
            ctk.CTkButton(card, text="Open", command=cmd, fg_color=accent,
                          text_color="#000000", hover_color="#ffffff",
                          corner_radius=8, font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                          width=100, height=32).pack(anchor="w", padx=16, pady=(0, 16))

        # Status
        self._home_status_frame = ctk.CTkFrame(frame, fg_color=("gray90", "gray15"), corner_radius=12)
        self._home_status_frame.pack(fill="x", padx=32, pady=24)
        ctk.CTkLabel(self._home_status_frame, text="Status",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(anchor="w", padx=16, pady=(12, 4))
        self._home_db_status = ctk.CTkLabel(
            self._home_status_frame,
            text="Database: loading…" if not self._db else f"Database: {self._db.source} ({len(self._db.games)} games)",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL),
            text_color="#aaaaaa",
        )
        self._home_db_status.pack(anchor="w", padx=16, pady=(0, 4))
        ctk.CTkLabel(
            self._home_status_frame,
            text=f"Fake exe directory: ~/Desktop/{config.FAKE_EXE_DIR}",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#aaaaaa",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        # Console
        self._build_console(frame)

        self._refresh_home_db_status()
        return frame

    def _refresh_home_db_status(self):
        if self._db and hasattr(self, "_home_db_status"):
            self._home_db_status.configure(
                text=f"Database: {self._db.source} ({len(self._db.games)} games)"
            )

    def _build_console(self, parent):
        ctk.CTkLabel(parent, text="Console Log",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(anchor="w", padx=32, pady=(16, 4))
        console_frame = ctk.CTkFrame(parent, corner_radius=8, fg_color=("#f5f5f5", "#0d0d0d"))
        console_frame.pack(fill="both", expand=True, padx=32, pady=(0, 24))
        console_frame.grid_columnconfigure(0, weight=1)
        console_frame.grid_rowconfigure(0, weight=1)
        self._console = Console(console_frame, font=("Consolas", FONT_SIZE_SMALL))
        self._console.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        self._log("Ready", "OK")

    # ── Page: Discord DB Search ──────────────────────────────────────────

    def _build_discord(self) -> ctk.CTkFrame:
        from .gui_pages import DiscordPage
        return DiscordPage(
            self._content_frame, self._db, self._faker,
            log_func=self._log,
            notify_process=self.notify_fake_process,
            corner_radius=0, fg_color="transparent",
        )

    # ── Page: Manual Mode ─────────────────────────────────────────────────

    def _build_manual(self) -> ctk.CTkFrame:
        from .gui_pages import ManualPage
        return ManualPage(
            self._content_frame, self._faker,
            log_func=self._log,
            notify_process=self.notify_fake_process,
            corner_radius=0, fg_color="transparent",
        )

    # ── Page: Steam Quest ─────────────────────────────────────────────────

    def _build_steam(self) -> ctk.CTkFrame:
        from .gui_pages import SteamPage
        return SteamPage(
            self._content_frame, self._faker,
            log_func=self._log,
            notify_process=self.notify_fake_process,
            corner_radius=0, fg_color="transparent",
        )

    # ── Page: Settings ────────────────────────────────────────────────────

    def _build_settings(self) -> ctk.CTkFrame:
        from .gui_pages import SettingsPage
        return SettingsPage(
            self._content_frame,
            log_func=self._log,
            corner_radius=0, fg_color="transparent",
        )

    # ── Page: About ───────────────────────────────────────────────────────

    def _build_about(self) -> ctk.CTkFrame:
        from .gui_pages import AboutPage
        return AboutPage(
            self._content_frame,
            corner_radius=0, fg_color="transparent",
        )

    # ── Cleanup ───────────────────────────────────────────────────────────

    def _on_close(self):
        if messagebox.askokcancel("Exit", "Close Orbshacker? Active fake processes will keep running."):
            self.destroy()


# ═══════════════════════════════════════════════════════════════════════════
#  Entry point
# ═══════════════════════════════════════════════════════════════════════════

def run_gui():
    """Launch the desktop GUI."""
    app = OrbshackerApp()
    app.mainloop()


if __name__ == "__main__":
    run_gui()
