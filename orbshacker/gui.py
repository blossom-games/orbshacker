"""
gui.py – Enhanced Modern Desktop GUI for orbshacker (CustomTkinter).

Features:
- System tray icon (minimize to tray)
- Dark/Light theme toggle
- Process manager integration
- History & favorites
- Batch mode
- Polished UI with animations
"""

import sys
import os
import signal
import time
import threading
import subprocess
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from . import config
from .discord_db import DiscordGamesDB
from .faker import GameFaker
from .updater import auto_update
from .data import (
    get_favorites, add_favorite, remove_favorite, is_favorite,
    get_history, add_history, clear_history,
    get_profiles, create_profile, delete_profile,
    get_search_history, add_search_history,
    get_setting, set_setting, save_window_state, get_window_state,
)

# ── System Tray ──────────────────────────────────────────────────────────────
_HAS_TRAY = False
try:
    import pystray
    from PIL import Image, ImageDraw
    _HAS_TRAY = True
except ImportError:
    pass

# ── Appearance ──────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")

FONT_FAMILY = "Segoe UI"
FONT_SIZE_SMALL = 12
FONT_SIZE_NORMAL = 14
FONT_SIZE_LARGE = 18
FONT_SIZE_HUGE = 28

# ── Color Palette ────────────────────────────────────────────────────────────
COLORS = {
    "accent":      "#4ade80",
    "accent_dark": "#22c55e",
    "blue":        "#60a5fa",
    "blue_dark":   "#3b82f6",
    "yellow":      "#facc15",
    "yellow_dark": "#eab308",
    "purple":      "#a78bfa",
    "purple_dark": "#8b5cf6",
    "red":         "#f87171",
    "red_dark":    "#ef4444",
    "orange":      "#fb923c",
    "gray":        "#888888",
    "gray_light":  "#cccccc",
    "gray_dark":   "#444444",
}

# ── Sound Effects ────────────────────────────────────────────────────────────
_SOUNDS_ENABLED = True


def _play_sound(sound_type: str = "launch"):
    """Play a sound effect (Windows beep as fallback)."""
    if not _SOUNDS_ENABLED:
        return
    try:
        import winsound
        if sound_type == "launch":
            winsound.MessageBeep(winsound.MB_OK)
        elif sound_type == "success":
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        elif sound_type == "error":
            winsound.MessageBeep(winsound.MB_ICONHAND)
        elif sound_type == "warning":
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        pass  # Silently fail on non-Windows or if sound unavailable


# ── Icon (embedded as base64, or skip if not available) ────────────────────
def _try_set_icon(widget, path="icon.ico"):
    if os.path.isfile(path):
        try:
            widget.iconbitmap(path)
        except Exception:
            pass


def _create_tray_icon_image(size=64) -> "Image.Image":
    """Create a simple green circle icon for the system tray."""
    if not _HAS_TRAY:
        return None
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Green circle
    draw.ellipse([4, 4, size - 4, size - 4], fill="#4ade80", outline="#22c55e", width=2)
    # White "O" in center
    try:
        from PIL import ImageFont
        font = ImageFont.truetype("arial.ttf", size // 2)
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), "O", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) // 2, (size - th) // 2 - 2), "O", fill="white", font=font)
    return img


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
    """Shows running fake-game processes with kill buttons."""

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self.processes: dict[str, dict] = {}  # exe_name -> {timestamp, pid, path}
        self._build_ui()

    def _build_ui(self):
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", padx=12, pady=(8, 4))

        ctk.CTkLabel(header_frame, text="Active Processes",
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).pack(side="left")

        self._count_label = ctk.CTkLabel(header_frame, text="0 running",
                                         font=(FONT_FAMILY, FONT_SIZE_SMALL),
                                         text_color=COLORS["gray"])
        self._count_label.pack(side="right")

        self._listbox = ctk.CTkTextbox(self, height=80, wrap="word", state="disabled",
                                       font=(FONT_FAMILY, FONT_SIZE_SMALL))
        self._listbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._listbox.tag_config("line", foreground="#4ade80")

    def add(self, exe_name: str, pid: int = None, path: str = None):
        self.processes[exe_name] = {
            "timestamp": time.strftime("%H:%M:%S"),
            "pid": pid,
            "path": path,
        }
        self._refresh()

    def remove(self, exe_name: str):
        self.processes.pop(exe_name, None)
        self._refresh()

    def kill_all(self):
        """Kill all tracked processes."""
        for exe_name in list(self.processes.keys()):
            self.kill_process(exe_name)

    def kill_process(self, exe_name: str):
        """Kill a specific process by name."""
        info = self.processes.get(exe_name)
        # Try killing by PID first
        if info and info.get("pid"):
            try:
                if sys.platform == "win32":
                    # Use taskkill on Windows (more reliable than os.kill)
                    subprocess.run(
                        ["taskkill", "/F", "/PID", str(info["pid"])],
                        capture_output=True, timeout=5
                    )
                else:
                    os.kill(info["pid"], signal.SIGTERM)
            except (OSError, ProcessLookupError, subprocess.TimeoutExpired):
                pass
        self.remove(exe_name)

    def _refresh(self):
        count = len(self.processes)
        self._count_label.configure(text=f"{count} running")
        self._listbox.configure(state="normal")
        self._listbox.delete("0.0", "end")
        for name, meta in self.processes.items():
            ts = meta["timestamp"]
            pid_str = f"  PID: {meta['pid']}" if meta.get("pid") else ""
            self._listbox.insert("end", f"  {name}  (launched {ts}{pid_str})\n", "line")
        if not self.processes:
            self._listbox.insert("end", "  No active processes\n")
        self._listbox.configure(state="disabled")


# ═══════════════════════════════════════════════════════════════════════════
#  Main Application
# ═══════════════════════════════════════════════════════════════════════════

class OrbshackerApp(ctk.CTk):
    """Main window with sidebar navigation, system tray, and all features."""

    # ── Page keys ─────────────────────────────────────────────────────────
    HOME = "home"
    DISCORD = "discord"
    MANUAL = "manual"
    STEAM = "steam"
    PROCESSES = "processes"
    HISTORY = "history"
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
        self._current_page_key: str | None = None
        self._tray_icon = None
        self._minimize_to_tray = get_setting("minimize_to_tray", True)
        self._initialized = False  # Track if window is fully initialized

        # Try icon
        _try_set_icon(self)

        # Build UI
        self._build_layout()
        self._init_backend()

        # Restore window state BEFORE binding minimize to avoid triggering Unmap
        self._restore_window_state()

        self._show_page(self.HOME)

        # Bind minimize to tray (CustomTkinter uses <Unmap> for minimize)
        # Use a short delay to ensure window is fully mapped first
        if self._minimize_to_tray:
            self.after(500, self._bind_minimize)

        # Bind keyboard shortcuts
        self._bind_shortcuts()

        # Auto-cleanup timer
        self._auto_cleanup_timer = None
        if get_setting("auto_cleanup_enabled", True):
            self._start_auto_cleanup()

        # Bind close (after all init so _on_close has everything it needs)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Layout ────────────────────────────────────────────────────────────

    def _build_layout(self):
        self.grid_columnconfigure(0, weight=0, minsize=200)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self._sidebar = ctk.CTkFrame(self, corner_radius=0)
        self._sidebar.grid(row=0, column=0, sticky="nsew")
        self._sidebar.grid_rowconfigure(15, weight=1)

        # Logo / brand
        brand = ctk.CTkLabel(
            self._sidebar, text="⚡ orbshacker",
            font=(FONT_FAMILY, FONT_SIZE_HUGE, "bold"),
            text_color="#4ade80",
        )
        brand.grid(row=0, column=0, padx=20, pady=(24, 8))

        subtitle = ctk.CTkLabel(
            self._sidebar, text=f"v{config.VERSION}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#888888",
        )
        subtitle.grid(row=1, column=0, padx=20, pady=(0, 24))

        # Separator
        sep = ctk.CTkFrame(self._sidebar, height=1, fg_color=COLORS["gray_dark"])
        sep.grid(row=2, column=0, padx=16, pady=(0, 8), sticky="ew")

        # Navigation buttons
        nav_items = [
            (self.HOME,      "🏠  Home"),
            (self.DISCORD,   "🎮  Discord DB"),
            (self.MANUAL,    "⌨️  Manual Mode"),
            (self.STEAM,     "🔥  Steam Quest"),
            (self.PROCESSES, "📋  Processes"),
            (self.HISTORY,   "🕐  History"),
            (self.SETTINGS,  "⚙️  Settings"),
            (self.ABOUT,     "ℹ️  About"),
        ]
        for i, (key, label) in enumerate(nav_items, 3):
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
            self.after(0, lambda: self._log(
                f"Loaded {len(self._db.games)} games from {self._db.source}", "OK"))
            self.after(0, self._update_home_db_status)
        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda: self._log(f"Database load failed: {err_msg}", "ERROR"))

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

    def notify_fake_process(self, exe_name: str, pid: int = None, path: str = None):
        """Register a launched fake process in the process bar."""
        self.after(0, lambda: (
            self._process_bar.add(exe_name, pid=pid, path=path),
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
                btn.configure(fg_color=(COLORS["gray_light"], COLORS["gray_dark"]))
            else:
                btn.configure(fg_color="transparent")

        pages = {
            self.HOME:      self._build_home,
            self.DISCORD:   self._build_discord,
            self.MANUAL:    self._build_manual,
            self.STEAM:     self._build_steam,
            self.PROCESSES: self._build_processes,
            self.HISTORY:   self._build_history,
            self.SETTINGS:  self._build_settings,
            self.ABOUT:     self._build_about,
        }
        builder = pages.get(key, self._build_home)
        self._current_page = builder()
        self._current_page.grid(row=0, column=0, sticky="nsew")
        self._current_page.grid_columnconfigure(0, weight=1)
        self._current_page_key = key

    # ── Page: Home ────────────────────────────────────────────────────────

    def _build_home(self) -> ctk.CTkFrame:
        frame = ctk.CTkScrollableFrame(self._content_frame, corner_radius=0, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Welcome banner
        banner = ctk.CTkFrame(frame, fg_color=("#e8f5e9", "#1a2e1a"), corner_radius=16,
                              border_width=1, border_color=COLORS["accent"])
        banner.pack(fill="x", padx=32, pady=(32, 16))

        ctk.CTkLabel(
            banner, text="⚡ Welcome to Orbshacker",
            font=(FONT_FAMILY, 26, "bold"), text_color="#4ade80",
        ).pack(anchor="w", padx=24, pady=(20, 4))

        ctk.CTkLabel(
            banner, text="Discord Orb Quest Faker — Educational Purposes Only",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#aaaaaa",
        ).pack(anchor="w", padx=24, pady=(0, 20))

        # Quick actions
        actions_frame = ctk.CTkFrame(frame, fg_color="transparent")
        actions_frame.pack(fill="x", padx=32, pady=8)
        actions_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)

        cards = [
            ("🎮  Search Discord DB", "Search the live Discord game\ndatabase by name or alias",
             lambda: self._show_page(self.DISCORD), "#1a3a1a", "#4ade80"),
            ("⌨️  Manual Mode", "Enter any executable name\nmanually to spoof",
             lambda: self._show_page(self.MANUAL), "#1a1a3a", "#60a5fa"),
            ("🔥  Steam Quest Mode", "Generate appmanifest + exe\nfor Steam-verified quests",
             lambda: self._show_page(self.STEAM), "#3a2a1a", "#facc15"),
            ("📋  Process Manager", "View and manage active\nfake game processes",
             lambda: self._show_page(self.PROCESSES), "#2a1a2a", "#a78bfa"),
        ]
        for col, (title, desc, cmd, bg, accent) in enumerate(cards):
            card = ctk.CTkFrame(actions_frame, fg_color=bg, corner_radius=12,
                                border_width=1, border_color=accent)
            card.grid(row=0, column=col, padx=6, pady=6, sticky="nsew")
            ctk.CTkLabel(card, text=title, font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold"),
                         text_color=accent).pack(anchor="w", padx=16, pady=(16, 4))
            ctk.CTkLabel(card, text=desc, font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color="#cccccc", justify="left").pack(anchor="w", padx=16, pady=(0, 12))
            ctk.CTkButton(card, text="Open", command=cmd, fg_color=accent,
                          text_color="#000000", hover_color="#ffffff",
                          corner_radius=8, font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                          width=100, height=32).pack(anchor="w", padx=16, pady=(0, 16))

        # Status section
        status_frame = ctk.CTkFrame(frame, fg_color=("gray90", "gray15"), corner_radius=12)
        status_frame.pack(fill="x", padx=32, pady=16)

        ctk.CTkLabel(status_frame, text="📊  Status",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(anchor="w", padx=16, pady=(12, 8))

        # Status grid
        status_grid = ctk.CTkFrame(status_frame, fg_color="transparent")
        status_grid.pack(fill="x", padx=16, pady=(0, 12))
        status_grid.grid_columnconfigure((0, 1, 2), weight=1)

        # Database status
        db_status = "✅ Loaded" if self._db else "⏳ Loading…"
        db_text = f"{db_status}" + (f" ({len(self._db.games)} games)" if self._db else "")
        self._home_db_status = ctk.CTkLabel(
            status_grid, text=f"Database: {db_text}",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#aaaaaa",
        )
        self._home_db_status.grid(row=0, column=0, padx=8, pady=4, sticky="w")

        # Process count
        proc_count = len(self._process_bar.processes)
        ctk.CTkLabel(
            status_grid, text=f"Active Processes: {proc_count}",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#aaaaaa",
        ).grid(row=0, column=1, padx=8, pady=4, sticky="w")

        # Favorites count
        fav_count = len(get_favorites())
        ctk.CTkLabel(
            status_grid, text=f"Favorites: {fav_count}",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#aaaaaa",
        ).grid(row=0, column=2, padx=8, pady=4, sticky="w")

        ctk.CTkLabel(
            status_frame,
            text=f"Fake exe directory: ~/Desktop/{config.FAKE_EXE_DIR}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        # Recently Launched section
        self._build_recently_launched(frame)

        # Console
        self._build_console(frame)

        self._refresh_home_db_status()
        return frame

    def _refresh_home_db_status(self):
        if self._db and hasattr(self, "_home_db_status"):
            self._home_db_status.configure(
                text=f"Database: ✅ {self._db.source} ({len(self._db.games)} games)"
            )

    def _build_recently_launched(self, parent):
        """Build the recently launched games section on the Home page."""
        history = get_history()[:3]  # Last 3 launches
        if not history:
            return

        recent_frame = ctk.CTkFrame(parent, fg_color=("gray90", "gray15"), corner_radius=12)
        recent_frame.pack(fill="x", padx=32, pady=(0, 16))

        ctk.CTkLabel(recent_frame, text="🕐  Recently Launched",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=16, pady=(12, 8))

        for entry in history:
            game_name = entry.get("game_name", "Unknown")
            exe_name = entry.get("exe_name", "N/A")
            source = entry.get("source", "discord")
            launched_at = entry.get("launched_at", "")

            # Format timestamp
            try:
                dt = launched_at.split("T")
                time_str = dt[1][:5] if len(dt) > 1 else ""
                date_str = dt[0] if dt else ""
            except Exception:
                time_str = ""
                date_str = ""

            row = ctk.CTkFrame(recent_frame, corner_radius=8, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=2)

            ctk.CTkLabel(row, text=f"🎮  {game_name}",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).pack(
                side="left", padx=(0, 8))

            # Source badge
            source_colors = {
                "discord": COLORS["accent"],
                "manual": COLORS["blue"],
                "steam": COLORS["yellow"],
                "tray": COLORS["purple"],
            }
            source_color = source_colors.get(source, COLORS["gray"])
            ctk.CTkLabel(row, text=f"[{source}]",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color=source_color).pack(side="left", padx=(0, 8))

            if time_str:
                ctk.CTkLabel(row, text=f"{date_str} {time_str}",
                             font=(FONT_FAMILY, FONT_SIZE_SMALL),
                             text_color=COLORS["gray"]).pack(side="left")

            # Re-launch button
            btn = ctk.CTkButton(
                row, text="▶️", width=32, height=26,
                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                corner_radius=6, fg_color=COLORS["accent"],
                text_color="#000000", hover_color=COLORS["accent_dark"],
                command=lambda e=entry: self._re_launch_from_home(e),
            )
            btn.pack(side="right")

    def launch_game(self, exe_name: str, game_name: str, source: str = "discord"):
        """Shared helper to launch a game in a background thread."""
        def work():
            self._log(f"Launching: {game_name} ({exe_name})", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                self._faker.launch_executable(result)
                self.notify_fake_process(exe_name)
                add_history(game_name, exe_name, source)
                _play_sound("launch")
                self._log(f"Launched: {exe_name}", "OK")
                self.after(0, lambda: self._show_toast(
                    f"Launched {game_name}", "success"))
            else:
                self._log(f"Failed to launch {exe_name}", "ERROR")
                self.after(0, lambda: self._show_toast(
                    f"Failed to launch {game_name}", "error"))
        threading.Thread(target=work, daemon=True).start()

    def _re_launch_from_home(self, entry: dict):
        """Re-launch a game from the home page recent section."""
        self.launch_game(
            entry.get("exe_name", ""),
            entry.get("game_name", entry.get("exe_name", "")),
            entry.get("source", "discord"),
        )

    def _build_console(self, parent):
        console_header = ctk.CTkFrame(parent, fg_color="transparent")
        console_header.pack(fill="x", padx=32, pady=(16, 4))

        ctk.CTkLabel(console_header, text="🖥️  Console Log",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(side="left")

        ctk.CTkButton(
            console_header, text="Clear", width=60, height=28,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["gray_dark"], hover_color=COLORS["red"],
            corner_radius=6,
            command=lambda: self._console.clear() if hasattr(self, "_console") else None,
        ).pack(side="right")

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

    # ── Page: Process Manager ─────────────────────────────────────────────

    def _build_processes(self) -> ctk.CTkFrame:
        from .gui_pages import ProcessesPage
        return ProcessesPage(
            self._content_frame, self._process_bar,
            log_func=self._log,
            corner_radius=0, fg_color="transparent",
        )

    # ── Page: History ─────────────────────────────────────────────────────

    def _build_history(self) -> ctk.CTkFrame:
        from .gui_pages import HistoryPage
        return HistoryPage(
            self._content_frame,
            log_func=self._log,
            notify_process=self.notify_fake_process,
            faker=self._faker,
            corner_radius=0, fg_color="transparent",
        )

    # ── Page: Settings ────────────────────────────────────────────────────

    def _build_settings(self) -> ctk.CTkFrame:
        from .gui_pages import SettingsPage
        return SettingsPage(
            self._content_frame,
            log_func=self._log,
            on_theme_change=self._on_theme_change,
            corner_radius=0, fg_color="transparent",
        )

    def _on_theme_change(self, theme: str):
        """Handle theme change from settings."""
        ctk.set_appearance_mode(theme)
        set_setting("theme", theme)

    # ── Page: About ───────────────────────────────────────────────────────

    def _build_about(self) -> ctk.CTkFrame:
        from .gui_pages import AboutPage
        return AboutPage(
            self._content_frame,
            corner_radius=0, fg_color="transparent",
        )

    # ── System Tray ───────────────────────────────────────────────────────

    def _bind_minimize(self):
        """Bind minimize event after window is fully initialized."""
        self._initialized = True
        if self._minimize_to_tray:
            self.bind("<Unmap>", self._on_minimize)

    def _on_minimize(self, event=None):
        """Minimize to system tray."""
        # Ignore if not fully initialized
        if not self._initialized:
            return
        # Ignore if window is not currently viewable
        if not self.winfo_viewable():
            return
        self.after(100, self._hide_to_tray)

    def _hide_to_tray(self):
        """Hide window and show tray icon."""
        self.withdraw()
        if _HAS_TRAY and self._tray_icon is None:
            self._create_tray_icon()

    def _create_tray_icon(self):
        """Create and run the system tray icon."""
        if not _HAS_TRAY:
            return

        icon_image = _create_tray_icon_image()

        # Build menu with favorites for quick launch
        favorites = get_favorites()[:5]  # Top 5 favorites
        menu_items = [
            pystray.MenuItem("Show Orbshacker", self._show_from_tray, default=True),
        ]

        if favorites:
            menu_items.append(pystray.Menu.SEPARATOR)
            for fav in reversed(favorites):  # Most recent first
                game_name = fav.get("name", "Unknown")
                exe_name = fav.get("exe_name", "")
                menu_items.append(
                    pystray.MenuItem(
                        f"🚀 {game_name}",
                        lambda i, e=exe_name, n=game_name: self._tray_quick_launch(e, n),
                    )
                )

        menu_items.append(pystray.Menu.SEPARATOR)
        menu_items.append(pystray.MenuItem("Exit", self._tray_exit))

        menu = pystray.Menu(*menu_items)

        self._tray_icon = pystray.Icon(
            "orbshacker",
            icon_image,
            f"Orbshacker v{config.VERSION}",
            menu,
        )

        # Run tray icon in a separate thread
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def _tray_quick_launch(self, exe_name: str, game_name: str):
        """Launch a game from tray menu."""
        self.after(0, lambda: self._do_tray_launch(exe_name, game_name))

    def _do_tray_launch(self, exe_name: str, game_name: str):
        """Actually launch a game from tray."""
        self.launch_game(exe_name, game_name, "tray")

    def _show_from_tray(self, icon=None, item=None):
        """Show the main window from tray."""
        self.after(0, self._restore_from_tray)

    def _restore_from_tray(self):
        """Restore the window from tray."""
        self.deiconify()
        self.lift()
        self.focus_force()
        if self._tray_icon:
            self._tray_icon.stop()
            self._tray_icon = None

    def _tray_exit(self, icon=None, item=None):
        """Exit from tray."""
        self.after(0, self._force_exit)

    def _force_exit(self):
        """Force exit the application."""
        if self._tray_icon:
            self._tray_icon.stop()
            self._tray_icon = None
        self.destroy()

    # ── Keyboard Shortcuts ────────────────────────────────────────────────

    def _bind_shortcuts(self):
        """Bind keyboard shortcuts to the main window."""
        self.bind("<Control-q>", lambda e: self._on_close())
        self.bind("<Control-Q>", lambda e: self._on_close())
        self.bind("<Control-r>", lambda e: self._refresh_current_page())
        self.bind("<Control-R>", lambda e: self._refresh_current_page())
        self.bind("<F1>", lambda e: self._show_page(self.ABOUT))

    def _refresh_current_page(self):
        """Refresh the current page by re-showing it."""
        if self._current_page_key:
            self._show_page(self._current_page_key)

    # ── Window State Persistence ──────────────────────────────────────────

    def _restore_window_state(self):
        """Restore saved window geometry."""
        state = get_window_state()
        w = state.get("width", 1100)
        h = state.get("height", 720)
        x = state.get("x")
        y = state.get("y")
        if w and h:
            if x is not None and y is not None:
                # Check if position is still on screen
                sw = self.winfo_screenwidth()
                sh = self.winfo_screenheight()
                if 0 <= x < sw - 100 and 0 <= y < sh - 100:
                    self.geometry(f"{w}x{h}+{x}+{y}")
                else:
                    self.geometry(f"{w}x{h}")
            else:
                self.geometry(f"{w}x{h}")

    def _save_window_state(self):
        """Save current window geometry."""
        try:
            geo = self.geometry()
            parts = geo.replace("+", "x").split("x")
            if len(parts) >= 4:
                w, h = int(parts[0]), int(parts[1])
                x, y = int(parts[2]), int(parts[3])
                save_window_state(w, h, x, y)
        except Exception:
            pass

    # ── Auto Cleanup Timer ────────────────────────────────────────────────

    def _start_auto_cleanup(self):
        """Start periodic cleanup of dead processes."""
        self._cleanup_processes()
        cleanup_minutes = get_setting("auto_cleanup_minutes", 15)
        cleanup_ms = max(cleanup_minutes, 1) * 60 * 1000  # Convert to ms, min 1 min
        self._auto_cleanup_timer = self.after(cleanup_ms, self._start_auto_cleanup)

    def _cleanup_processes(self):
        """Remove dead processes from the tracking list."""
        to_remove = []
        for exe_name, meta in list(self._process_bar.processes.items()):
            pid = meta.get("pid")
            if pid:
                try:
                    if sys.platform == "win32":
                        result = subprocess.run(
                            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                            capture_output=True, text=True, timeout=5
                        )
                        if str(pid) not in result.stdout:
                            to_remove.append(exe_name)
                    else:
                        os.kill(pid, 0)  # Check if process exists
                except (OSError, ProcessLookupError, subprocess.TimeoutExpired):
                    to_remove.append(exe_name)
        for name in to_remove:
            self._process_bar.remove(name)
            self._log(f"Cleaned up dead process: {name}", "INFO")

    # ── Toast Notifications ───────────────────────────────────────────────

    def _show_toast(self, message: str, level: str = "info", duration: int = 3000):
        """Show a toast notification in the bottom-right corner with stacking."""
        colors = {
            "info":    (COLORS["blue"], "#1a1a3a"),
            "success": (COLORS["accent"], "#1a2e1a"),
            "warning": (COLORS["yellow"], "#3a3a1a"),
            "error":   (COLORS["red"], "#3a1a1a"),
        }
        icons = {
            "info": "ℹ️", "success": "✅", "warning": "⚠️", "error": "❌",
        }
        bg_color = colors.get(level, colors["info"])[1]
        fg_color = colors.get(level, colors["info"])[0]
        icon = icons.get(level, "ℹ️")

        # Track active toasts for stacking
        if not hasattr(self, "_active_toasts"):
            self._active_toasts = []

        toast = ctk.CTkToplevel(self)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        toast.configure(fg_color=bg_color)

        # Stack toasts vertically
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        y_offset = sh - 80 - (len(self._active_toasts) * 60)
        toast.geometry(f"320x50+{sw - 340}+{y_offset}")
        self._active_toasts.append(toast)

        ctk.CTkLabel(
            toast, text=f"{icon}  {message}",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL),
            text_color=fg_color,
        ).pack(expand=True, padx=16)

        # Auto-dismiss and remove from tracking
        def dismiss():
            if toast in self._active_toasts:
                self._active_toasts.remove(toast)
            toast.destroy()
        toast.after(duration, dismiss)

    # ── Cleanup ───────────────────────────────────────────────────────────

    def _on_close(self):
        # Save window state before closing
        self._save_window_state()

        # Cancel cleanup timer
        if self._auto_cleanup_timer:
            self.after_cancel(self._auto_cleanup_timer)
            self._auto_cleanup_timer = None

        if self._minimize_to_tray and _HAS_TRAY:
            self._hide_to_tray()
        else:
            if messagebox.askokcancel("Exit", "Close Orbshacker? Active fake processes will keep running."):
                if self._tray_icon:
                    self._tray_icon.stop()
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
