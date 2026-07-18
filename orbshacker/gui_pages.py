"""
gui_pages.py – Individual application pages for the orbshacker GUI.
"""

import os
import threading
from pathlib import Path

import customtkinter as ctk

from . import config
from .discord_db import DiscordGamesDB
from .faker import GameFaker
from .steam import (
    search_steam_games, fetch_steam_app_info,
    get_steam_path, generate_appmanifest,
)

from .errors import DatabaseLoadError

FONT_FAMILY = "Segoe UI"
FONT_SIZE_SMALL = 12
FONT_SIZE_NORMAL = 14
FONT_SIZE_LARGE = 18

# ── Helpers ──────────────────────────────────────────────────────────────────

def _center_window(win, w, h):
    ws = win.winfo_screenwidth()
    hs = win.winfo_screenheight()
    x = (ws - w) // 2
    y = (hs - h) // 2
    win.geometry(f"{w}x{h}+{x}+{y}")


def _show_success_popup(title, msg):
    """Small success overlay."""
    popup = ctk.CTkToplevel()
    popup.title(title)
    popup.geometry("400x200")
    popup.resizable(False, False)
    _center_window(popup, 400, 200)
    popup.lift()
    popup.focus_force()

    ctk.CTkLabel(popup, text=msg,
                 font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold"),
                 text_color="#4ade80").pack(expand=True, pady=20)
    ctk.CTkButton(popup, text="OK", command=popup.destroy,
                  width=120, height=36).pack(pady=10)


# ═══════════════════════════════════════════════════════════════════════════
#  Discord DB Search Page
# ═══════════════════════════════════════════════════════════════════════════

class DiscordPage(ctk.CTkFrame):
    """Search the Discord database and launch fake games."""

    def __init__(self, master, db: DiscordGamesDB | None, faker: GameFaker,
                 log_func, notify_process, **kw):
        super().__init__(master, **kw)
        self._db = db
        self._faker = faker
        self._log = log_func
        self._notify_process = notify_process
        self._build()

    def _build(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(24, 8))
        ctk.CTkLabel(header, text="Search Discord Database",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#4ade80").pack(anchor="w")

        if self._db:
            ctk.CTkLabel(header,
                         text=f"Source: {self._db.source}  ·  {len(self._db.games)} games loaded",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888").pack(anchor="w")
        else:
            ctk.CTkLabel(header,
                         text="Database not loaded — check connection",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#f87171").pack(anchor="w")

        # Search bar
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=32, pady=12)

        self._search_entry = ctk.CTkEntry(
            search_frame, placeholder_text="Search by name or abbreviation (e.g. PUBG, Fortnite, League)",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), height=40, corner_radius=8,
        )
        self._search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._search_entry.bind("<Return>", lambda e: self._do_search())

        ctk.CTkButton(
            search_frame, text="Search", command=self._do_search,
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            height=40, width=120, corner_radius=8,
            fg_color="#4ade80", text_color="#000000",
            hover_color="#22c55e",
        ).pack(side="right")

        # Results area (scrollable)
        self._results_frame = ctk.CTkScrollableFrame(self, corner_radius=8,
                                                     fg_color=("gray90", "gray12"))
        self._results_frame.pack(fill="both", expand=True, padx=32, pady=12)
        self._results_frame.grid_columnconfigure(0, weight=1)

        # Detail / launch panel (bottom, shown on selection)
        self._detail_frame = ctk.CTkFrame(self, fg_color=("gray88", "gray18"),
                                          corner_radius=12, height=200)
        self._detail_frame.pack(fill="x", padx=32, pady=(0, 24))
        self._detail_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self._detail_frame, text="Game Info",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).grid(
            row=0, column=0, columnspan=3, padx=16, pady=(12, 8), sticky="w")

        self._detail_name = ctk.CTkLabel(self._detail_frame, text="",
                                         font=(FONT_FAMILY, FONT_SIZE_NORMAL))
        self._detail_name.grid(row=1, column=0, padx=16, pady=2, sticky="w")

        self._detail_exec = ctk.CTkLabel(self._detail_frame, text="",
                                         font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa")
        self._detail_exec.grid(row=2, column=0, padx=16, pady=2, sticky="w")

        self._launch_btn = ctk.CTkButton(
            self._detail_frame, text="🚀  Create & Launch",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            fg_color="#4ade80", text_color="#000000",
            hover_color="#22c55e", corner_radius=8,
            height=38, width=180,
            state="disabled",
            command=self._do_launch,
        )
        self._launch_btn.grid(row=1, column=2, rowspan=2, padx=16, pady=8, sticky="e")

        # State
        self._selected_game: dict | None = None
        self._selected_exe: str | None = None

        # Loading placeholder
        if self._db is None:
            ctk.CTkLabel(self._results_frame, text="⏳ Loading database…",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL)).pack(pady=40)

    def _do_search(self):
        query = self._search_entry.get().strip()
        if not query or not self._db:
            return

        # Clear results
        for w in self._results_frame.winfo_children():
            w.destroy()

        self._log(f"Searching for '{query}'…", "STEP")
        matches = self._db.search_games(query)

        if not matches:
            ctk.CTkLabel(self._results_frame, text="No games found. Try a different search term.",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color="#f87171").pack(pady=40)
            self._log(f"No results for '{query}'", "WARN")
            return

        self._log(f"Found {len(matches)} games for '{query}'", "OK")
        for game in matches:
            self._build_game_card(self._results_frame, game)

    def _build_game_card(self, parent, game: dict):
        card = ctk.CTkFrame(parent, corner_radius=10, fg_color=("gray85", "gray15"),
                            border_width=1, border_color=("gray70", "gray30"))
        card.grid_columnconfigure(1, weight=1)
        card.pack(fill="x", padx=8, pady=4)

        name = game.get("name", "Unknown")
        game_id = game.get("id", "")
        aliases = game.get("aliases", [])
        exe_name = self._db.get_win32_executable(game) if self._db else None

        ctk.CTkLabel(card, text=name, font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).grid(
            row=0, column=0, padx=(12, 4), pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"ID: {game_id}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888").grid(
            row=0, column=1, padx=4, pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"Executable: {exe_name or 'N/A'}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").grid(
            row=1, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")

        ctk.CTkButton(
            card, text="Select", width=80, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color="#2a2a2a",
            hover_color="#4ade80", text_color="#4ade80",
            command=lambda g=game: self._select_game(g),
        ).grid(row=0, column=2, rowspan=2, padx=12, pady=6, sticky="e")

    def _select_game(self, game: dict):
        self._selected_game = game
        name = game.get("name", "Unknown")
        exe = self._db.get_win32_executable(game) if self._db else None
        if not exe:
            self._log(f"No Windows executable found for '{name}'", "WARN")
            exe = f"{name.replace(' ', '')}.exe"  # fallback
        self._selected_exe = exe

        self._detail_name.configure(text=f"Game: {name}")
        self._detail_exec.configure(text=f"Executable: {exe}  →  ~/Desktop/{config.FAKE_EXE_DIR}/{exe}")
        self._launch_btn.configure(state="normal", text=f"🚀  Create & Launch {exe}")
        self._log(f"Selected: {name} ({exe})", "INFO")

    def _do_launch(self):
        if not self._selected_game or not self._selected_exe:
            return

        exe_name = self._selected_exe

        def work():
            self._log(f"Creating fake process: {exe_name}", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                self._faker.launch_executable(result)
                self._notify_process(exe_name)
                self._log(f"Fake game launched: {exe_name}", "OK")
                self.after(0, lambda: _show_success_popup(
                    "Launched", f"{exe_name}\nis now running in the background."))
            else:
                self._log(f"Failed to create {exe_name}", "ERROR")

        threading.Thread(target=work, daemon=True).start()


# ═══════════════════════════════════════════════════════════════════════════
#  Manual Mode Page
# ═══════════════════════════════════════════════════════════════════════════

class ManualPage(ctk.CTkFrame):
    """Manually enter an executable name to spoof."""

    def __init__(self, master, faker: GameFaker, log_func, notify_process, **kw):
        super().__init__(master, **kw)
        self._faker = faker
        self._log = log_func
        self._notify_process = notify_process
        self._build()

    def _build(self):
        # Header
        ctk.CTkLabel(self, text="Manual Mode",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#60a5fa").pack(
            anchor="w", padx=32, pady=(24, 8))
        ctk.CTkLabel(self, text="Enter the exact executable name Discord expects for the game.",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").pack(
            anchor="w", padx=32, pady=(0, 16))

        # Main card
        card = ctk.CTkFrame(self, corner_radius=12, fg_color=("gray90", "gray14"))
        card.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(card, text="Executable Name",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(20, 4))

        self._exe_entry = ctk.CTkEntry(
            card, placeholder_text="e.g. TslGame.exe, Overwatch.exe, League of Legends.exe",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), height=40, corner_radius=8,
        )
        self._exe_entry.pack(fill="x", padx=20, pady=8)

        # Examples
        examples_frame = ctk.CTkFrame(card, fg_color="transparent")
        examples_frame.pack(fill="x", padx=20, pady=(0, 8))
        examples = [("PUBG", "TslGame.exe"), ("Overwatch", "Overwatch.exe"),
                     ("League of Legends", "League of Legends.exe"),
                     ("Fortnite", "FortniteClient-Win64-Shipping.exe")]
        for col, (game, exe) in enumerate(examples):
            btn = ctk.CTkButton(examples_frame, text=game, width=110, height=30,
                                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                                corner_radius=6, fg_color="#1a1a3a",
                                hover_color="#60a5fa", text_color="#60a5fa",
                                command=lambda e=exe: self._fill_example(e))
            btn.grid(row=0, column=col, padx=4, pady=4)

        ctk.CTkButton(
            card, text="🚀  Create & Launch",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            fg_color="#60a5fa", text_color="#000000",
            hover_color="#3b82f6", corner_radius=8,
            height=42, width=200,
            command=self._do_manual,
        ).pack(anchor="w", padx=20, pady=(8, 20))

        # Info section
        info = ctk.CTkTextbox(self, height=120, wrap="word", state="disabled",
                              font=(FONT_FAMILY, FONT_SIZE_SMALL),
                              fg_color=("gray90", "gray10"), corner_radius=8)
        info.pack(fill="x", padx=32, pady=16)
        info.configure(state="normal")
        info.insert("end", "📋  How to find executable names:\n\n"
                    "• Check Discord quest details for game name\n"
                    "• Look in game install folder for .exe files\n"
                    "• Search online: 'What is the process name for [game]?'\n"
                    "• The name must match EXACTLY (case-sensitive on some systems)")
        info.configure(state="disabled")

    def _fill_example(self, exe: str):
        self._exe_entry.delete(0, "end")
        self._exe_entry.insert(0, exe)

    def _do_manual(self):
        exe_name = self._exe_entry.get().strip()
        if not exe_name:
            self._log("Please enter an executable name", "WARN")
            return

        def work():
            self._log(f"Creating manual executable: {exe_name}", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                path = self._faker.launch_executable(result)
                self._notify_process(exe_name)
                self._log(f"Manual process launched: {exe_name}", "OK")
                self.after(0, lambda: _show_success_popup(
                    "Launched", f"{exe_name}\nis now running in the background."))
            else:
                self._log(f"Failed to create {exe_name}", "ERROR")

        threading.Thread(target=work, daemon=True).start()


# ═══════════════════════════════════════════════════════════════════════════
#  Steam Quest Mode Page
# ═══════════════════════════════════════════════════════════════════════════

class SteamPage(ctk.CTkFrame):
    """Steam Quest Mode — generate appmanifest + fake exe."""

    def __init__(self, master, faker: GameFaker, log_func, notify_process, **kw):
        super().__init__(master, **kw)
        self._faker = faker
        self._log = log_func
        self._notify_process = notify_process
        self._steam_path: Path | None = get_steam_path()
        self._build()

    def _build(self):
        # Header
        ctk.CTkLabel(self, text="Steam Quest Mode",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#facc15").pack(
            anchor="w", padx=32, pady=(24, 8))
        ctk.CTkLabel(self, text="For games that check Steam manifests (Marathon, Toxic Commando…).",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").pack(
            anchor="w", padx=32, pady=(0, 16))

        # Search section
        search_frame = ctk.CTkFrame(self, fg_color="transparent")
        search_frame.pack(fill="x", padx=32, pady=8)

        self._steam_search_entry = ctk.CTkEntry(
            search_frame, placeholder_text="Search Steam store for a game…",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), height=40, corner_radius=8,
        )
        self._steam_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._steam_search_entry.bind("<Return>", lambda e: self._do_steam_search())

        ctk.CTkButton(
            search_frame, text="Search Steam", command=self._do_steam_search,
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            height=40, width=130, corner_radius=8,
            fg_color="#facc15", text_color="#000000",
            hover_color="#eab308",
        ).pack(side="right")

        # Results
        self._steam_results = ctk.CTkScrollableFrame(self, corner_radius=8,
                                                      fg_color=("gray90", "gray12"))
        self._steam_results.pack(fill="both", expand=True, padx=32, pady=8)
        self._steam_results.grid_columnconfigure(0, weight=1)

        self._steam_loading = ctk.CTkLabel(self._steam_results, text="Search for a game to begin.",
                                           font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888")
        self._steam_loading.pack(pady=40)

        # Steam path info
        path_text = str(self._steam_path) if self._steam_path else "Not found"
        ctk.CTkLabel(self, text=f"Steam path: {path_text}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL),
                     text_color=("#888888" if self._steam_path else "#f87171")).pack(
            anchor="w", padx=32, pady=(4, 24))

    def _do_steam_search(self):
        query = self._steam_search_entry.get().strip()
        if not query:
            return

        for w in self._steam_results.winfo_children():
            w.destroy()

        self._log(f"Searching Steam for '{query}'…", "STEP")
        ctk.CTkLabel(self._steam_results, text="Searching…",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(pady=40)

        def search():
            results = search_steam_games(query)
            self.after(0, lambda: self._show_steam_results(query, results))

        threading.Thread(target=search, daemon=True).start()

    def _show_steam_results(self, query: str, results: list):
        for w in self._steam_results.winfo_children():
            w.destroy()

        if not results:
            ctk.CTkLabel(self._steam_results, text=f"No results for '{query}'",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#f87171").pack(pady=40)
            self._log(f"No Steam results for '{query}'", "WARN")
            return

        self._log(f"Found {len(results)} Steam games for '{query}'", "OK")
        for game in results:
            self._build_steam_card(self._steam_results, game)

    def _build_steam_card(self, parent, game: dict):
        card = ctk.CTkFrame(parent, corner_radius=10, fg_color=("gray85", "gray15"),
                            border_width=1, border_color=("gray70", "gray30"))
        card.grid_columnconfigure(1, weight=1)
        card.pack(fill="x", padx=8, pady=4)

        name = game.get("name", "Unknown")
        appid = game.get("id", "")
        price = game.get("price", "")
        price_str = f"  ·  ${price}" if isinstance(price, (int, float)) else ""

        ctk.CTkLabel(card, text=name, font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).grid(
            row=0, column=0, padx=12, pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"AppID: {appid}{price_str}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888").grid(
            row=0, column=1, padx=4, pady=(8, 0), sticky="w")

        ctk.CTkButton(
            card, text="Select & Launch", width=130, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color="#3a2a1a",
            hover_color="#facc15", text_color="#facc15",
            command=lambda g=game: self._do_steam_launch(g),
        ).grid(row=0, column=2, rowspan=2, padx=12, pady=6, sticky="e")

    def _do_steam_launch(self, game: dict):
        appid = int(game["id"])
        name = game["name"]

        def work():
            self._log(f"Fetching Steam app info for '{name}' (AppID: {appid})…", "STEP")
            info = fetch_steam_app_info(appid)

            if not info:
                self._log(f"Could not fetch info for AppID {appid}", "WARN")
                self.after(0, lambda: self._log("Steam API may be rate-limited. Try again later.", "WARN"))
                return

            self.after(0, lambda: self._steam_launch_with_info(game, info))

        threading.Thread(target=work, daemon=True).start()

    def _steam_launch_with_info(self, game: dict, info: dict):
        name = info.get("name", game.get("name", "Unknown"))
        installdir = info.get("installdir", name)
        executable = info.get("executable", f"{installdir.split('/')[-1]}.exe")
        depot_id = info.get("depot_id")
        appid = int(game["id"])

        if not self._steam_path:
            self._log("Steam path not found. Cannot proceed.", "ERROR")
            return

        exe_full_path = f"{installdir}/{executable}"
        fake_exe_path = self._steam_path / "steamapps" / "common" / exe_full_path.replace("/", os.sep)

        self._log(f"Generating manifest for '{name}' (AppID: {appid})", "STEP")
        self._log(f"Executable: {executable}", "INFO")
        self._log(f"Target: {fake_exe_path}", "INFO")

        # Generate manifest
        acf = generate_appmanifest(appid, name, installdir, self._steam_path, depot_id)
        if not acf:
            self._log("Failed to create appmanifest", "ERROR")
            return

        # Copy executable
        try:
            self._faker.copy_exe_to(fake_exe_path)
            self._log(f"Fake exe created: {fake_exe_path}", "OK")
        except Exception as e:
            self._log(f"Failed to copy exe: {e}", "ERROR")
            return

        # Launch
        self._faker.launch_executable(fake_exe_path)
        self._notify_process(fake_exe_path.name)
        self._log(f"Steam quest process launched: {fake_exe_path.name}", "OK")
        self.after(0, lambda: _show_success_popup(
            "Steam Quest Launched",
            f"{name}\nappmanifest + fake exe created.\nProcess running in background."))


# ═══════════════════════════════════════════════════════════════════════════
#  Settings Page
# ═══════════════════════════════════════════════════════════════════════════

class SettingsPage(ctk.CTkFrame):
    """View / edit user settings."""

    def __init__(self, master, log_func, **kw):
        super().__init__(master, **kw)
        self._log = log_func
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="Settings",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#a78bfa").pack(
            anchor="w", padx=32, pady=(24, 16))

        settings = [
            ("Fake exe directory", f"~/Desktop/{config.FAKE_EXE_DIR}",
             "Where renamed executables are created"),
            ("Max search results", str(config.MAX_SEARCH_RESULTS),
             "Maximum games shown per search"),
            ("Request timeout", f"{config.REQUEST_TIMEOUT}s",
             "HTTP request timeout in seconds"),
            ("Version", config.VERSION, "Current application version"),
            ("Developer", config.DEVELOPER, "Project developer"),
            ("GitHub", f"{config.GITHUB_REPO_OWNER}/{config.GITHUB_REPO_NAME}",
             "Source repository"),
        ]

        for name, value, desc in settings:
            row = ctk.CTkFrame(self, corner_radius=8, fg_color=("gray90", "gray14"))
            row.pack(fill="x", padx=32, pady=4)

            ctk.CTkLabel(row, text=name, font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
                         width=180, anchor="w").pack(side="left", padx=16, pady=10)
            ctk.CTkLabel(row, text=value, font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color="#4ade80").pack(side="left", padx=8, pady=10)
            ctk.CTkLabel(row, text=desc, font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color="#888888").pack(side="right", padx=16, pady=10)

        # Edit button
        ctk.CTkButton(
            self, text="📝  Edit settings.py",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL),
            fg_color="#a78bfa", text_color="#000000",
            hover_color="#8b5cf6", corner_radius=8,
            height=38, width=200,
            command=self._edit_settings,
        ).pack(anchor="w", padx=32, pady=24)

    def _edit_settings(self):
        settings_path = Path(__file__).resolve().parent.parent / "settings.py"
        if not settings_path.exists():
            self._log("settings.py not found", "ERROR")
            return
        try:
            os.startfile(str(settings_path))
            self._log("Opening settings.py for editing", "INFO")
        except Exception:
            self._log(f"Edit manually: {settings_path}", "INFO")


# ═══════════════════════════════════════════════════════════════════════════
#  About Page
# ═══════════════════════════════════════════════════════════════════════════

class AboutPage(ctk.CTkFrame):
    """About / credits."""

    def __init__(self, master, **kw):
        super().__init__(master, **kw)
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="About Orbshacker",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#aaaaaa").pack(
            anchor="w", padx=32, pady=(24, 16))

        lines = [
            ("orbshacker", f"v{config.VERSION}", "#4ade80"),
            ("Developer", config.DEVELOPER, "#60a5fa"),
            ("Original idea & terminal UI", "Strykey", "#888888"),
            ("Purpose", "Discord Orb Quest Faker — Creates fake game processes so\n"
                        "Discord detects them as real games. Educational purposes only.", "#cccccc"),
            ("How it works",
             "1. Connects to Discord's API for game process names\n"
             "2. Copies exe → renames to match target game\n"
             "3. Launches in background — Discord sees the process name\n"
             "4. Wait 15 min — quest completes", "#cccccc"),
            ("Steam Quest Mode",
             "Some games verify Steam manifests. This generates a fake\n"
             "appmanifest_<id>.acf + places exe in steamapps/common/", "#cccccc"),
        ]

        for title, desc, color in lines:
            row = ctk.CTkFrame(self, corner_radius=8, fg_color=("gray90", "gray14"))
            row.pack(fill="x", padx=32, pady=4)
            ctk.CTkLabel(row, text=title, font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
                         text_color=color, width=160, anchor="w").pack(
                side="left", padx=16, pady=10)
            ctk.CTkLabel(row, text=desc, font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color="#cccccc", justify="left").pack(
                side="left", padx=8, pady=10)

        # Legal
        legal = ctk.CTkTextbox(self, height=100, wrap="word", state="disabled",
                               font=(FONT_FAMILY, FONT_SIZE_SMALL),
                               fg_color=("gray90", "#0d0d0d"), corner_radius=8,
                               text_color="#f87171")
        legal.pack(fill="x", padx=32, pady=16)
        legal.configure(state="normal")
        legal.insert("end",
                     "⚠  EDUCATIONAL PURPOSES ONLY\n\n"
                     "This tool is provided strictly for educational and research purposes. "
                     "Users are solely responsible for compliance with all applicable laws "
                     "and Discord's Terms of Service. The developers do not condone misuse "
                     "and are not responsible for any consequences resulting from use.")
        legal.configure(state="disabled")
