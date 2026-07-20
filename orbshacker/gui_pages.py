"""
gui_pages.py – Individual application pages for the orbshacker GUI.

Pages:
- Discord DB Search (with favorites, batch mode)
- Manual Mode (with batch mode)
- Steam Quest Mode
- Process Manager (NEW)
- History (NEW)
- Settings (with theme toggle, custom directory)
- About
"""

import os
import threading
from pathlib import Path
from tkinter import messagebox, filedialog

import customtkinter as ctk

from . import config
from .discord_db import DiscordGamesDB
from .faker import GameFaker
from .steam import (
    search_steam_games, fetch_steam_app_info,
    get_steam_path, generate_appmanifest,
)
from .data import (
    get_favorites, add_favorite, remove_favorite, is_favorite,
    get_history, add_history, clear_history,
    get_setting, set_setting,
    get_all_settings, export_all_data, import_all_data,
    clear_search_history, add_search_history, get_search_history,
    clear_favorites,
)
from .themes import THEMES, get_theme, get_all_themes, DEFAULT_THEME
from .errors import DatabaseLoadError

FONT_FAMILY = "Segoe UI"
FONT_SIZE_SMALL = 12
FONT_SIZE_NORMAL = 14
FONT_SIZE_LARGE = 18

# ── Colors ───────────────────────────────────────────────────────────────────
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
    """Search the Discord database and launch fake games.
    Features: Favorites, Batch Mode, better cards."""

    def __init__(self, master, db: DiscordGamesDB | None, faker: GameFaker,
                 log_func, notify_process, **kw):
        super().__init__(master, **kw)
        self._db = db
        self._faker = faker
        self._log = log_func
        self._notify_process = notify_process
        self._batch_mode = False
        self._batch_selections: list[dict] = []
        self._build()

    def _build(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(24, 8))

        title_row = ctk.CTkFrame(header, fg_color="transparent")
        title_row.pack(fill="x")

        ctk.CTkLabel(title_row, text="🎮  Search Discord Database",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#4ade80").pack(side="left")

        # Batch mode toggle
        self._batch_toggle = ctk.CTkSwitch(
            title_row, text="Batch Mode",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            command=self._toggle_batch_mode,
        )
        self._batch_toggle.pack(side="right", padx=8)

        # Favorites button
        ctk.CTkButton(
            title_row, text="⭐ Favorites", width=100, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["yellow_dark"], text_color="#000000",
            hover_color=COLORS["yellow"], corner_radius=6,
            command=self._show_favorites,
        ).pack(side="right", padx=8)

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
            search_frame, text="🔍 Search", command=self._do_search,
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            height=40, width=120, corner_radius=8,
            fg_color="#4ade80", text_color="#000000",
            hover_color="#22c55e",
        ).pack(side="right")

        # Batch action bar (hidden by default)
        self._batch_bar = ctk.CTkFrame(self, fg_color=("#e8f5e9", "#1a2e1a"),
                                        corner_radius=8, height=50)
        self._batch_count_label = ctk.CTkLabel(
            self._batch_bar, text="0 games selected",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), text_color="#4ade80",
        )
        self._batch_count_label.pack(side="left", padx=16)

        ctk.CTkButton(
            self._batch_bar, text="🚀 Launch All Selected", width=180, height=34,
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            fg_color="#4ade80", text_color="#000000",
            hover_color="#22c55e", corner_radius=8,
            command=self._do_batch_launch,
        ).pack(side="right", padx=16, pady=8)

        ctk.CTkButton(
            self._batch_bar, text="Clear Selection", width=120, height=34,
            font=(FONT_FAMILY, FONT_SIZE_NORMAL),
            fg_color=COLORS["gray_dark"], text_color="#ffffff",
            hover_color=COLORS["red"], corner_radius=8,
            command=self._clear_batch,
        ).pack(side="right", padx=8, pady=8)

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

        ctk.CTkLabel(self._detail_frame, text="📋  Game Info",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).grid(
            row=0, column=0, columnspan=3, padx=16, pady=(12, 8), sticky="w")

        self._detail_name = ctk.CTkLabel(self._detail_frame, text="",
                                         font=(FONT_FAMILY, FONT_SIZE_NORMAL))
        self._detail_name.grid(row=1, column=0, padx=16, pady=2, sticky="w")

        self._detail_exec = ctk.CTkLabel(self._detail_frame, text="",
                                         font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa")
        self._detail_exec.grid(row=2, column=0, padx=16, pady=2, sticky="w")

        btn_frame = ctk.CTkFrame(self._detail_frame, fg_color="transparent")
        btn_frame.grid(row=1, column=2, rowspan=2, padx=16, pady=8, sticky="e")

        self._fav_btn = ctk.CTkButton(
            btn_frame, text="⭐ Favorite", width=100, height=34,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["yellow_dark"], text_color="#000000",
            hover_color=COLORS["yellow"], corner_radius=8,
            command=self._toggle_favorite,
        )
        self._fav_btn.pack(side="top", pady=(0, 4))

        self._launch_btn = ctk.CTkButton(
            btn_frame, text="🚀  Create & Launch",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            fg_color="#4ade80", text_color="#000000",
            hover_color="#22c55e", corner_radius=8,
            height=38, width=180,
            state="disabled",
            command=self._do_launch,
        )
        self._launch_btn.pack(side="top")

        # State
        self._selected_game: dict | None = None
        self._selected_exe: str | None = None
        self._game_cards: list = []

        # Loading placeholder
        if self._db is None:
            ctk.CTkLabel(self._results_frame, text="⏳ Loading database…",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL)).pack(pady=40)

    def _toggle_batch_mode(self):
        """Toggle batch selection mode."""
        self._batch_mode = self._batch_toggle.get()
        if self._batch_mode:
            self._batch_bar.pack(fill="x", padx=32, pady=(0, 8), before=self._results_frame)
            self._log("Batch mode enabled — select multiple games", "INFO")
        else:
            self._batch_bar.pack_forget()
            self._clear_batch()
            self._log("Batch mode disabled", "INFO")

    def _clear_batch(self):
        """Clear all batch selections."""
        self._batch_selections.clear()
        self._batch_count_label.configure(text="0 games selected")
        # Uncheck all batch checkboxes
        for card in self._game_cards:
            if hasattr(card, "_batch_var"):
                card._batch_var.set(False)
                card._batch_frame.configure(fg_color="transparent")

    def _show_favorites(self):
        """Show favorites in the results area."""
        for w in self._results_frame.winfo_children():
            w.destroy()

        favorites = get_favorites()
        if not favorites:
            ctk.CTkLabel(self._results_frame, text="No favorites yet.\nSearch for games and click ⭐ to add favorites.",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color="#888888").pack(pady=40)
            return

        ctk.CTkLabel(self._results_frame, text=f"⭐ {len(favorites)} Favorite Games",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold"),
                     text_color=COLORS["yellow"]).pack(anchor="w", padx=8, pady=8)

        for fav in favorites:
            self._build_favorite_card(self._results_frame, fav)

    def _build_favorite_card(self, parent, fav: dict):
        """Build a card for a favorite game."""
        card = ctk.CTkFrame(parent, corner_radius=10,
                            fg_color=(COLORS["yellow_dark"], "#2a2a1a"),
                            border_width=1, border_color=COLORS["yellow"])
        card.grid_columnconfigure(1, weight=1)
        card.pack(fill="x", padx=8, pady=4)

        name = fav.get("name", "Unknown")
        exe_name = fav.get("exe_name", "N/A")
        source = fav.get("source", "discord")

        ctk.CTkLabel(card, text=f"⭐ {name}",
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).grid(
            row=0, column=0, padx=(12, 4), pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"Source: {source}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888").grid(
            row=0, column=1, padx=4, pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"Executable: {exe_name}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").grid(
            row=1, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")

        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=2, rowspan=2, padx=12, pady=6, sticky="e")

        ctk.CTkButton(
            btn_frame, text="🚀 Launch", width=80, height=28,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color=COLORS["accent"],
            text_color="#000000", hover_color=COLORS["accent_dark"],
            command=lambda: self._launch_favorite(fav),
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            btn_frame, text="🗑️", width=30, height=28,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            corner_radius=6, fg_color=COLORS["red_dark"],
            text_color="#ffffff", hover_color=COLORS["red"],
            command=lambda: self._remove_favorite_and_refresh(fav),
        ).pack(side="left")

    def _launch_favorite(self, fav: dict):
        """Launch a favorite game."""
        exe_name = fav.get("exe_name", "")
        if not exe_name:
            return

        def work():
            self._log(f"Launching favorite: {exe_name}", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                self._faker.launch_executable(result)
                self._notify_process(exe_name)
                add_history(fav.get("name", exe_name), exe_name, fav.get("source", "discord"))
                self._log(f"Favorite launched: {exe_name}", "OK")
                self.after(0, lambda: _show_success_popup(
                    "Launched", f"{exe_name}\nis now running in the background."))
            else:
                self._log(f"Failed to create {exe_name}", "ERROR")

        threading.Thread(target=work, daemon=True).start()

    def _remove_favorite_and_refresh(self, fav: dict):
        """Remove a favorite and refresh the list."""
        remove_favorite(fav.get("id", ""), fav.get("source", "discord"))
        self._log(f"Removed {fav.get('name')} from favorites", "INFO")
        self._show_favorites()

    def _do_search(self):
        query = self._search_entry.get().strip()
        if not query or not self._db:
            return

        # Clear results
        for w in self._results_frame.winfo_children():
            w.destroy()
        self._game_cards.clear()

        self._log(f"Searching for '{query}'…", "STEP")
        add_search_history(query)  # Track search
        matches = self._db.search_games(query)

        if not matches:
            ctk.CTkLabel(self._results_frame, text="No games found. Try a different search term.",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color="#f87171").pack(pady=40)
            self._log(f"No results for '{query}'", "WARN")
            return

        self._log(f"Found {len(matches)} games for '{query}'", "OK")
        for game in matches:
            card = self._build_game_card(self._results_frame, game)
            self._game_cards.append(card)

    def _build_game_card(self, parent, game: dict):
        """Build a game card with batch selection support."""
        card = ctk.CTkFrame(parent, corner_radius=10, fg_color=("gray85", "gray15"),
                            border_width=1, border_color=("gray70", "gray30"))
        card.grid_columnconfigure(1, weight=1)
        card.pack(fill="x", padx=8, pady=4)

        name = game.get("name", "Unknown")
        game_id = game.get("id", "")
        aliases = game.get("aliases", [])
        exe_name = self._db.get_win32_executable(game) if self._db else None
        fav = is_favorite(game_id, "discord")

        # Batch checkbox (hidden when not in batch mode)
        card._batch_var = ctk.BooleanVar(value=False)
        card._batch_frame = ctk.CTkFrame(card, fg_color="transparent", width=30)
        card._batch_frame.grid(row=0, column=0, rowspan=2, padx=(8, 0), pady=8, sticky="w")
        card._batch_frame.grid_propagate(False)

        card._batch_cb = ctk.CTkCheckBox(
            card._batch_frame, text="", variable=card._batch_var,
            width=28, height=28, corner_radius=4,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_dark"],
            command=lambda: self._on_batch_toggle(card, game, exe_name),
        )
        card._batch_cb.pack(padx=2, pady=2)
        if not self._batch_mode:
            card._batch_frame.grid_remove()

        # Game info
        name_col = 2 if self._batch_mode else 0

        name_text = f"⭐ {name}" if fav else name
        name_color = COLORS["yellow"] if fav else None
        ctk.CTkLabel(card, text=name_text, font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
                     text_color=name_color).grid(
            row=0, column=name_col, padx=(12, 4), pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"ID: {game_id}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888").grid(
            row=0, column=name_col + 1, padx=4, pady=(8, 0), sticky="w")
        ctk.CTkLabel(card, text=f"Executable: {exe_name or 'N/A'}",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").grid(
            row=1, column=name_col, columnspan=2, padx=12, pady=(0, 4), sticky="w")

        # Action buttons
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=3, rowspan=2, padx=12, pady=6, sticky="e")

        fav_icon = "💛" if fav else "⭐"
        ctk.CTkButton(
            btn_frame, text=fav_icon, width=30, height=28,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            corner_radius=6, fg_color=COLORS["yellow_dark"] if fav else COLORS["gray_dark"],
            text_color="#000000" if fav else "#ffffff",
            hover_color=COLORS["yellow"],
            command=lambda g=game, ex=exe_name, f=fav: self._toggle_game_favorite(g, ex, f),
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            btn_frame, text="Select", width=80, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color=COLORS["accent"],
            text_color="#000000", hover_color=COLORS["accent_dark"],
            command=lambda g=game: self._select_game(g),
        ).pack(side="left")

        return card

    def _on_batch_toggle(self, card, game, exe_name):
        """Handle batch checkbox toggle."""
        if card._batch_var.get():
            self._batch_selections.append({"game": game, "exe": exe_name})
        else:
            self._batch_selections = [
                s for s in self._batch_selections
                if s["game"].get("id") != game.get("id")
            ]
        self._batch_count_label.configure(text=f"{len(self._batch_selections)} games selected")

    def _do_batch_launch(self):
        """Launch all selected games in batch mode."""
        if not self._batch_selections:
            self._log("No games selected for batch launch", "WARN")
            return

        count = len(self._batch_selections)
        self._log(f"Batch launching {count} games…", "STEP")

        def work():
            launched = 0
            for sel in self._batch_selections:
                exe_name = sel["exe"]
                game_name = sel["game"].get("name", exe_name)
                try:
                    result = self._faker.create_fake_game(exe_name)
                    if result:
                        self._faker.launch_executable(result)
                        self._notify_process(exe_name)
                        add_history(game_name, exe_name, "discord")
                        launched += 1
                        self._log(f"  ✓ Launched: {game_name}", "OK")
                except Exception as e:
                    self._log(f"  ✗ Failed: {game_name} — {e}", "ERROR")

            self.after(0, lambda: _show_success_popup(
                "Batch Launch Complete",
                f"Successfully launched {launched} of {count} games."))
            self.after(0, self._clear_batch)

        threading.Thread(target=work, daemon=True).start()

    def _toggle_game_favorite(self, game: dict, exe_name: str, is_fav: bool):
        """Toggle favorite status for a game."""
        game_id = game.get("id", "")
        if is_fav:
            remove_favorite(game_id, "discord")
            self._log(f"Removed {game.get('name')} from favorites", "INFO")
        else:
            add_favorite(game, exe_name, "discord")
            self._log(f"Added {game.get('name')} to favorites ⭐", "OK")
        # Refresh search results
        self._do_search()

    def _toggle_favorite(self):
        """Toggle favorite for the currently selected game."""
        if not self._selected_game or not self._selected_exe:
            return
        game_id = self._selected_game.get("id", "")
        if is_favorite(game_id, "discord"):
            remove_favorite(game_id, "discord")
            self._fav_btn.configure(text="⭐ Favorite", fg_color=COLORS["yellow_dark"])
            self._log(f"Removed {self._selected_game.get('name')} from favorites", "INFO")
        else:
            add_favorite(self._selected_game, self._selected_exe, "discord")
            self._fav_btn.configure(text="💛 Favorited", fg_color=COLORS["yellow"])
            self._log(f"Added {self._selected_game.get('name')} to favorites ⭐", "OK")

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

        # Update favorite button
        game_id = game.get("id", "")
        if is_favorite(game_id, "discord"):
            self._fav_btn.configure(text="💛 Favorited", fg_color=COLORS["yellow"])
        else:
            self._fav_btn.configure(text="⭐ Favorite", fg_color=COLORS["yellow_dark"])

        self._log(f"Selected: {name} ({exe})", "INFO")

    def _do_launch(self):
        if not self._selected_game or not self._selected_exe:
            return

        exe_name = self._selected_exe
        game_name = self._selected_game.get("name", exe_name)

        def work():
            self._log(f"Creating fake process: {exe_name}", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                self._faker.launch_executable(result)
                self._notify_process(exe_name)
                add_history(game_name, exe_name, "discord")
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
    """Manually enter an executable name to spoof.
    Features: Quick presets, batch input (multi-line)."""

    def __init__(self, master, faker: GameFaker, log_func, notify_process, **kw):
        super().__init__(master, **kw)
        self._faker = faker
        self._log = log_func
        self._notify_process = notify_process
        self._build()

    def _build(self):
        # Header
        ctk.CTkLabel(self, text="⌨️  Manual Mode",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#60a5fa").pack(
            anchor="w", padx=32, pady=(24, 8))
        ctk.CTkLabel(self, text="Enter executable name(s) Discord expects for the game.",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").pack(
            anchor="w", padx=32, pady=(0, 16))

        # Main card
        card = ctk.CTkFrame(self, corner_radius=12, fg_color=("gray90", "gray14"))
        card.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(card, text="Executable Name(s)",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(20, 4))

        self._exe_entry = ctk.CTkEntry(
            card, placeholder_text="e.g. TslGame.exe  (single mode)",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL), height=40, corner_radius=8,
        )
        self._exe_entry.pack(fill="x", padx=20, pady=8)

        # Quick presets
        ctk.CTkLabel(card, text="Quick Presets (click to add to input):",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                     text_color=COLORS["gray"]).pack(anchor="w", padx=20, pady=(8, 4))

        presets_frame = ctk.CTkFrame(card, fg_color="transparent")
        presets_frame.pack(fill="x", padx=20, pady=(0, 8))

        presets = [
            ("PUBG", "TslGame.exe", "#f87171"),
            ("Overwatch", "Overwatch.exe", "#fb923c"),
            ("League", "League of Legends.exe", "#facc15"),
            ("Fortnite", "FortniteClient-Win64-Shipping.exe", "#4ade80"),
            ("Valorant", "VALORANT-Win64-Shipping.exe", "#60a5fa"),
            ("Minecraft", "javaw.exe", "#a78bfa"),
            ("CS2", "cs2.exe", "#f97316"),
            ("Apex", "r5apex.exe", "#ef4444"),
        ]
        for col, (game, exe, color) in enumerate(presets):
            btn = ctk.CTkButton(presets_frame, text=game, width=90, height=28,
                                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                                corner_radius=6, fg_color=color + "33",
                                hover_color=color, text_color=color,
                                command=lambda e=exe: self._fill_entry(e))
            btn.grid(row=col // 4, column=col % 4, padx=4, pady=3)

        # Launch buttons
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(8, 20))

        ctk.CTkButton(
            btn_row, text="🚀  Create & Launch",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            fg_color="#60a5fa", text_color="#000000",
            hover_color="#3b82f6", corner_radius=8,
            height=42, width=200,
            command=self._do_manual,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_row, text="🚀  Batch Launch (comma-separated)",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            fg_color=COLORS["accent"], text_color="#000000",
            hover_color=COLORS["accent_dark"], corner_radius=8,
            height=42, width=280,
            command=self._do_batch_manual,
        ).pack(side="left")

        # Info section
        info = ctk.CTkTextbox(self, height=120, wrap="word", state="disabled",
                              font=(FONT_FAMILY, FONT_SIZE_SMALL),
                              fg_color=("gray90", "gray10"), corner_radius=8)
        info.pack(fill="x", padx=32, pady=16)
        info.configure(state="normal")
        info.insert("end", "📋  How to find executable names:\n\n"
                    "• Check Discord quest details for game name\n"
                    "• Look in game install folder for .exe files\n"
                    "• Search online: 'What is the process name for [game]?\n"
                    "• The name must match EXACTLY (case-sensitive on some systems)\n"
                    "• Batch mode: separate multiple names with commas\n"
                    "  Example: TslGame.exe, cs2.exe, javaw.exe")
        info.configure(state="disabled")

    def _fill_entry(self, exe: str):
        current = self._exe_entry.get().strip()
        if current:
            self._exe_entry.delete(0, "end")
            self._exe_entry.insert(0, f"{current}, {exe}")
        else:
            self._exe_entry.delete(0, "end")
            self._exe_entry.insert(0, exe)
        self._exe_entry.focus_set()

    def _do_manual(self):
        exe_name = self._exe_entry.get().strip()
        if not exe_name:
            self._log("Please enter an executable name", "WARN")
            return

        def work():
            self._log(f"Creating manual executable: {exe_name}", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                self._faker.launch_executable(result)
                self._notify_process(exe_name)
                add_history(exe_name.replace(".exe", ""), exe_name, "manual")
                self._log(f"Manual process launched: {exe_name}", "OK")
                self.after(0, lambda: _show_success_popup(
                    "Launched", f"{exe_name}\nis now running in the background."))
            else:
                self._log(f"Failed to create {exe_name}", "ERROR")

        threading.Thread(target=work, daemon=True).start()

    def _do_batch_manual(self):
        """Launch multiple executables from comma-separated input."""
        raw = self._exe_entry.get().strip()
        if not raw:
            self._log("Please enter executable name(s)", "WARN")
            return

        exes = [e.strip() for e in raw.split(",") if e.strip()]
        if not exes:
            self._log("No valid executable names found", "WARN")
            return

        count = len(exes)
        self._log(f"Batch launching {count} executables…", "STEP")

        def work():
            launched = 0
            for exe_name in exes:
                try:
                    result = self._faker.create_fake_game(exe_name)
                    if result:
                        self._faker.launch_executable(result)
                        self._notify_process(exe_name)
                        add_history(exe_name.replace(".exe", ""), exe_name, "manual")
                        launched += 1
                        self._log(f"  ✓ Launched: {exe_name}", "OK")
                except Exception as e:
                    self._log(f"  ✗ Failed: {exe_name} — {e}", "ERROR")

            self.after(0, lambda: _show_success_popup(
                "Batch Launch Complete",
                f"Successfully launched {launched} of {count} executables."))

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
        ctk.CTkLabel(self, text="🔥  Steam Quest Mode",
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
            search_frame, text="🔍 Search Steam", command=self._do_steam_search,
            font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
            height=40, width=140, corner_radius=8,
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
            card, text="🚀 Select & Launch", width=140, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color=COLORS["yellow_dark"],
            text_color="#000000", hover_color=COLORS["yellow"],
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
        add_history(name, fake_exe_path.name, "steam")
        self._log(f"Steam quest process launched: {fake_exe_path.name}", "OK")
        self.after(0, lambda: _show_success_popup(
            "Steam Quest Launched",
            f"{name}\nappmanifest + fake exe created.\nProcess running in background."))


# ═══════════════════════════════════════════════════════════════════════════
#  Process Manager Page (NEW)
# ═══════════════════════════════════════════════════════════════════════════

class ProcessesPage(ctk.CTkFrame):
    """View and manage active fake game processes."""

    def __init__(self, master, process_bar, log_func, **kw):
        super().__init__(master, **kw)
        self._process_bar = process_bar
        self._log = log_func
        self._build()

    def _build(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(24, 8))

        ctk.CTkLabel(header, text="📋  Process Manager",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#a78bfa").pack(side="left")

        # Action buttons
        ctk.CTkButton(
            header, text="🔄 Refresh", width=100, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["blue"], text_color="#000000",
            hover_color=COLORS["blue_dark"], corner_radius=6,
            command=self._refresh_list,
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            header, text="⏹️ Kill All", width=100, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["red_dark"], text_color="#ffffff",
            hover_color=COLORS["red"], corner_radius=6,
            command=self._kill_all,
        ).pack(side="right", padx=4)

        ctk.CTkLabel(header, text="Manage your active fake game processes.",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").pack(
            anchor="w", pady=(4, 0))

        # Process list
        self._list_frame = ctk.CTkScrollableFrame(self, corner_radius=8,
                                                   fg_color=("gray90", "gray12"))
        self._list_frame.pack(fill="both", expand=True, padx=32, pady=12)
        self._list_frame.grid_columnconfigure(0, weight=1)

        # Info label
        self._info_label = ctk.CTkLabel(
            self, text="Processes launched from Orbshacker will appear here.",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888",
        )
        self._info_label.pack(pady=(0, 24))

        self._refresh_list()

    def _refresh_list(self):
        """Refresh the process list."""
        for w in self._list_frame.winfo_children():
            w.destroy()

        processes = self._process_bar.processes
        if not processes:
            ctk.CTkLabel(self._list_frame, text="No active processes",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color="#888888").pack(pady=40)
            return

        ctk.CTkLabel(self._list_frame, text=f"📊  {len(processes)} Active Process(es)",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold"),
                     text_color="#a78bfa").pack(anchor="w", padx=8, pady=8)

        for exe_name, meta in processes.items():
            self._build_process_card(self._list_frame, exe_name, meta)

    def _build_process_card(self, parent, exe_name: str, meta: dict):
        """Build a card for a single process."""
        card = ctk.CTkFrame(parent, corner_radius=10,
                            fg_color=("gray85", "gray15"),
                            border_width=1, border_color=("gray70", "gray30"))
        card.grid_columnconfigure(1, weight=1)
        card.pack(fill="x", padx=8, pady=4)

        # Status dot
        dot = ctk.CTkLabel(card, text="🟢", font=(FONT_FAMILY, FONT_SIZE_SMALL))
        dot.grid(row=0, column=0, padx=(12, 4), pady=8, sticky="w")

        # Process info
        ctk.CTkLabel(card, text=exe_name,
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).grid(
            row=0, column=1, padx=4, pady=(8, 0), sticky="w")

        ts = meta.get("timestamp", "unknown")
        pid = meta.get("pid")
        pid_str = f"  ·  PID: {pid}" if pid else ""
        path_str = meta.get("path", "")
        detail = f"Launched at {ts}{pid_str}"
        if path_str:
            detail += f"\nPath: {path_str}"

        ctk.CTkLabel(card, text=detail,
                     font=(FONT_FAMILY, FONT_SIZE_SMALL),
                     text_color="#888888", justify="left").grid(
            row=1, column=1, padx=4, pady=(0, 4), sticky="w")

        # Kill button
        ctk.CTkButton(
            card, text="⏹️ Kill", width=80, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color=COLORS["red_dark"],
            text_color="#ffffff", hover_color=COLORS["red"],
            command=lambda n=exe_name: self._kill_process(n),
        ).grid(row=0, column=2, rowspan=2, padx=12, pady=8, sticky="e")

    def _kill_process(self, exe_name: str):
        """Kill a specific process."""
        if messagebox.askyesno("Kill Process",
                               f"Kill '{exe_name}'?\n\nThe process will stop running."):
            self._process_bar.kill_process(exe_name)
            self._log(f"Killed process: {exe_name}", "WARN")
            self._refresh_list()

    def _kill_all(self):
        """Kill all active processes."""
        count = len(self._process_bar.processes)
        if count == 0:
            self._log("No active processes to kill", "INFO")
            return

        if messagebox.askyesno("Kill All Processes",
                               f"Kill all {count} active process(es)?\n\nThis will stop all fake game processes."):
            self._process_bar.kill_all()
            self._log(f"Killed all {count} processes", "WARN")
            self._refresh_list()


# ═══════════════════════════════════════════════════════════════════════════
#  History Page (NEW)
# ═══════════════════════════════════════════════════════════════════════════

class HistoryPage(ctk.CTkFrame):
    """View launch history with re-launch support."""

    def __init__(self, master, log_func, notify_process=None, faker=None, **kw):
        super().__init__(master, **kw)
        self._log = log_func
        self._notify_process = notify_process
        self._faker = faker
        self._build()

    def _build(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(24, 8))

        ctk.CTkLabel(header, text="🕐  Launch History",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#facc15").pack(side="left")

        ctk.CTkButton(
            header, text="🗑️ Clear History", width=120, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["red_dark"], text_color="#ffffff",
            hover_color=COLORS["red"], corner_radius=6,
            command=self._clear_history,
        ).pack(side="right", padx=4)

        ctk.CTkLabel(header, text="Track of games you've launched. Click ▶️ to re-launch.",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#aaaaaa").pack(
            anchor="w", pady=(4, 0))

        # History list
        self._list_frame = ctk.CTkScrollableFrame(self, corner_radius=8,
                                                   fg_color=("gray90", "gray12"))
        self._list_frame.pack(fill="both", expand=True, padx=32, pady=12)
        self._list_frame.grid_columnconfigure(0, weight=1)

        self._refresh_list()

    def _refresh_list(self):
        """Refresh the history list."""
        for w in self._list_frame.winfo_children():
            w.destroy()

        history = get_history()
        if not history:
            ctk.CTkLabel(self._list_frame, text="No launch history yet.",
                         font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color="#888888").pack(pady=40)
            return

        ctk.CTkLabel(self._list_frame, text=f"📊  {len(history)} Launch(es)",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold"),
                     text_color="#facc15").pack(anchor="w", padx=8, pady=8)

        for entry in history:
            self._build_history_card(self._list_frame, entry)

    def _build_history_card(self, parent, entry: dict):
        """Build a card for a history entry with re-launch button."""
        card = ctk.CTkFrame(parent, corner_radius=10,
                            fg_color=("gray85", "gray15"),
                            border_width=1, border_color=("gray70", "gray30"))
        card.grid_columnconfigure(1, weight=1)
        card.pack(fill="x", padx=8, pady=4)

        game_name = entry.get("game_name", "Unknown")
        exe_name = entry.get("exe_name", "N/A")
        source = entry.get("source", "discord")
        launched_at = entry.get("launched_at", "")

        # Source badge
        source_colors = {
            "discord": COLORS["accent"],
            "manual": COLORS["blue"],
            "steam": COLORS["yellow"],
            "tray": COLORS["purple"],
        }
        source_color = source_colors.get(source, COLORS["gray"])

        ctk.CTkLabel(card, text=f"🎮 {game_name}",
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold")).grid(
            row=0, column=0, padx=(12, 4), pady=(8, 0), sticky="w")

        ctk.CTkLabel(card, text=f"  [{source}]",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL),
                     text_color=source_color).grid(
            row=0, column=1, padx=4, pady=(8, 0), sticky="w")

        # Format timestamp
        try:
            dt = launched_at.split("T")
            date_str = dt[0] if dt else ""
            time_str = dt[1][:8] if len(dt) > 1 else ""
            detail = f"Executable: {exe_name}  ·  {date_str} {time_str}"
        except Exception:
            detail = f"Executable: {exe_name}"

        ctk.CTkLabel(card, text=detail,
                     font=(FONT_FAMILY, FONT_SIZE_SMALL),
                     text_color="#888888").grid(
            row=1, column=0, columnspan=2, padx=12, pady=(0, 4), sticky="w")

        # Re-launch button
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=2, rowspan=2, padx=12, pady=6, sticky="e")

        ctk.CTkButton(
            btn_frame, text="▶️ Re-launch", width=100, height=28,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            corner_radius=6, fg_color=COLORS["accent"],
            text_color="#000000", hover_color=COLORS["accent_dark"],
            command=lambda e=entry: self._re_launch(e),
        ).pack(side="right")

    def _re_launch(self, entry: dict):
        """Re-launch a game from history."""
        if not self._faker or not self._notify_process:
            self._log("Cannot re-launch: faker not available", "WARN")
            return

        exe_name = entry.get("exe_name", "")
        game_name = entry.get("game_name", exe_name)

        def work():
            self._log(f"Re-launching: {game_name}", "STEP")
            result = self._faker.create_fake_game(exe_name)
            if result:
                self._faker.launch_executable(result)
                self._notify_process(exe_name)
                add_history(game_name, exe_name, entry.get("source", "discord"))
                self._log(f"Re-launched: {exe_name}", "OK")
                self.after(0, lambda: _show_success_popup(
                    "Re-launched", f"{exe_name}\nis now running in the background."))
            else:
                self._log(f"Failed to re-launch {exe_name}", "ERROR")

        threading.Thread(target=work, daemon=True).start()

    def _clear_history(self):
        """Clear all history."""
        if messagebox.askyesno("Clear History",
                               "Clear all launch history?\n\nThis cannot be undone."):
            clear_history()
            self._log("History cleared", "INFO")
            self._refresh_list()


# ═══════════════════════════════════════════════════════════════════════════
#  Settings Page (Enhanced with Theme Grid)
# ═══════════════════════════════════════════════════════════════════════════

class SettingsPage(ctk.CTkFrame):
    """View / edit user settings with theme grid, export/import, data management."""

    def __init__(self, master, log_func, on_theme_change=None, **kw):
        super().__init__(master, **kw)
        self._log = log_func
        self._on_theme_change = on_theme_change
        self._selected_theme = get_setting("custom_theme", DEFAULT_THEME)
        self._build()

    def _build(self):
        # Header
        ctk.CTkLabel(self, text="⚙️  Settings",
                     font=(FONT_FAMILY, 22, "bold"), text_color="#a78bfa").pack(
            anchor="w", padx=32, pady=(24, 16))

        # Scrollable content
        scroll = ctk.CTkScrollableFrame(self, corner_radius=0, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=0, pady=0)
        scroll.grid_columnconfigure(0, weight=1)

        # ── Theme Section ─────────────────────────────────────────────────
        self._build_theme_section(scroll)

        # ── Appearance Mode ───────────────────────────────────────────────
        self._build_appearance_section(scroll)

        # ── Directory Section ─────────────────────────────────────────────
        self._build_directory_section(scroll)

        # ── Preferences Section ───────────────────────────────────────────
        self._build_preferences_section(scroll)

        # ── Data Management Section ───────────────────────────────────────
        self._build_data_section(scroll)

        # ── Info Section ──────────────────────────────────────────────────
        self._build_info_section(scroll)

    def _build_theme_section(self, parent):
        """Build the theme grid with previews."""
        theme_frame = ctk.CTkFrame(parent, corner_radius=12, fg_color=("gray90", "gray14"))
        theme_frame.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(theme_frame, text="🎨  Themes",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8))
        ctk.CTkLabel(theme_frame, text="Click a theme to apply it instantly.",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#888888").pack(
            anchor="w", padx=20, pady=(0, 8))

        # Theme grid (scrollable)
        grid_frame = ctk.CTkFrame(theme_frame, fg_color="transparent")
        grid_frame.pack(fill="x", padx=20, pady=(0, 16))

        themes = get_all_themes()
        cols = 3
        grid_frame.grid_columnconfigure(tuple(range(cols)), weight=1)

        for idx, (tid, theme) in enumerate(themes.items()):
            row, col = idx // cols, idx % cols
            self._build_theme_card(grid_frame, tid, theme, row, col)

    def _build_theme_card(self, parent, tid: str, theme, row: int, col: int):
        """Build a theme preview card."""
        is_selected = (tid == self._selected_theme)
        border_color = theme.colors.get("accent", "#4ade80") if is_selected else ("gray70", "gray30")
        border_w = 2 if is_selected else 1

        card = ctk.CTkFrame(parent, corner_radius=10,
                            fg_color=theme.preview.get("bg", "#1a1a1a"),
                            border_width=border_w, border_color=border_color,
                            cursor="hand2")
        card.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
        card.bind("<Button-1>", lambda e, t=tid: self._apply_theme(t))

        # Color swatches row
        swatches = ctk.CTkFrame(card, fg_color="transparent")
        swatches.pack(fill="x", padx=12, pady=(10, 4))

        for swatch_key in ["accent", "bg", "fg"]:
            color = theme.preview.get(swatch_key, "#888888")
            swatch = ctk.CTkFrame(swatches, width=24, height=24,
                                  fg_color=color, corner_radius=12)
            swatch.pack(side="left", padx=2)
            swatch.pack_propagate(False)

        # Theme name
        ctk.CTkLabel(card, text=theme.name,
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
                     text_color=theme.preview.get("fg", "#ffffff")).pack(
            anchor="w", padx=12, pady=(4, 0))

        # Description
        ctk.CTkLabel(card, text=theme.description,
                     font=(FONT_FAMILY, 10),
                     text_color=theme.colors.get("fg_secondary", "#888888"),
                     wraplength=200, justify="left").pack(
            anchor="w", padx=12, pady=(0, 10))

        # Selected indicator
        if tid == self._selected_theme:
            ctk.CTkLabel(card, text="✓ Active",
                         font=(FONT_FAMILY, 10, "bold"),
                         text_color=theme.colors.get("accent", "#4ade80")).pack(
                anchor="e", padx=12, pady=(0, 4))

    def _apply_theme(self, theme_id: str):
        """Apply a selected theme."""
        self._selected_theme = theme_id
        set_setting("custom_theme", theme_id)
        theme = get_theme(theme_id)
        # Map theme accent to appearance mode
        if "bg_primary" in theme.colors:
            bg = theme.colors["bg_primary"]
            # Dark if bg is dark, light if light
            brightness = sum(int(bg[i:i+2], 16) for i in (1, 3, 5))
            mode = "dark" if brightness < 384 else "light"
            if self._on_theme_change:
                self._on_theme_change(mode)
        self._log(f"Theme applied: {theme.name}", "OK")
        # Rebuild to update selection indicators
        for w in self.winfo_children():
            w.destroy()
        self._build()

    def _build_appearance_section(self, parent):
        """Build appearance mode toggle."""
        appearance_frame = ctk.CTkFrame(parent, corner_radius=12, fg_color=("gray90", "gray14"))
        appearance_frame.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(appearance_frame, text="🌓  Appearance Mode",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8))

        theme_row = ctk.CTkFrame(appearance_frame, fg_color="transparent")
        theme_row.pack(fill="x", padx=20, pady=(0, 16))

        current_mode = get_setting("theme", "dark")
        self._mode_var = ctk.StringVar(value=current_mode)

        for mode, label in [("dark", "🌙 Dark"), ("light", "☀️ Light"), ("system", "🖥️ System")]:
            ctk.CTkRadioButton(
                theme_row, text=label, variable=self._mode_var, value=mode,
                font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                fg_color=COLORS["accent"], hover_color=COLORS["accent_dark"],
                command=self._on_mode_select,
            ).pack(side="left", padx=8)

    def _on_mode_select(self):
        """Handle appearance mode selection."""
        mode = self._mode_var.get()
        if self._on_theme_change:
            self._on_theme_change(mode)
        self._log(f"Appearance mode: {mode}", "INFO")

    def _build_directory_section(self, parent):
        """Build the fake exe directory section."""
        dir_frame = ctk.CTkFrame(parent, corner_radius=12, fg_color=("gray90", "gray14"))
        dir_frame.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(dir_frame, text="📁  Fake Exe Directory",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8))

        dir_row = ctk.CTkFrame(dir_frame, fg_color="transparent")
        dir_row.pack(fill="x", padx=20, pady=(0, 16))

        self._dir_var = ctk.StringVar(value=f"~/Desktop/{config.FAKE_EXE_DIR}")
        ctk.CTkLabel(dir_row, textvariable=self._dir_var,
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                     text_color=COLORS["accent"]).pack(side="left", padx=(0, 16))

        ctk.CTkButton(
            dir_row, text="📂 Browse", width=100, height=30,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["blue"], text_color="#000000",
            hover_color=COLORS["blue_dark"], corner_radius=6,
            command=self._browse_directory,
        ).pack(side="right")

    def _build_preferences_section(self, parent):
        """Build preferences section with toggles."""
        pref_frame = ctk.CTkFrame(parent, corner_radius=12, fg_color=("gray90", "gray14"))
        pref_frame.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(pref_frame, text="🔧  Preferences",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8))

        # Minimize to tray
        tray_row = ctk.CTkFrame(pref_frame, fg_color="transparent")
        tray_row.pack(fill="x", padx=20, pady=4)
        ctk.CTkLabel(tray_row, text="Minimize to system tray",
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL)).pack(side="left")
        self._tray_switch = ctk.CTkSwitch(
            tray_row, text="", width=50,
            onvalue=True, offvalue=False,
            command=self._toggle_tray,
        )
        self._tray_switch.pack(side="right")
        self._tray_switch.select() if get_setting("minimize_to_tray", True) else self._tray_switch.deselect()

        # Sound effects
        sound_row = ctk.CTkFrame(pref_frame, fg_color="transparent")
        sound_row.pack(fill="x", padx=20, pady=4)
        ctk.CTkLabel(sound_row, text="Sound effects",
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL)).pack(side="left")
        self._sound_switch = ctk.CTkSwitch(
            sound_row, text="", width=50,
            onvalue=True, offvalue=False,
            command=self._toggle_sound,
        )
        self._sound_switch.pack(side="right")
        self._sound_switch.select() if get_setting("sound_enabled", True) else self._sound_switch.deselect()

        # Auto cleanup
        cleanup_row = ctk.CTkFrame(pref_frame, fg_color="transparent")
        cleanup_row.pack(fill="x", padx=20, pady=(4, 16))
        ctk.CTkLabel(cleanup_row, text="Auto-cleanup dead processes",
                     font=(FONT_FAMILY, FONT_SIZE_NORMAL)).pack(side="left")
        self._cleanup_switch = ctk.CTkSwitch(
            cleanup_row, text="", width=50,
            onvalue=True, offvalue=False,
            command=self._toggle_cleanup,
        )
        self._cleanup_switch.pack(side="right")
        self._cleanup_switch.select() if get_setting("auto_cleanup_enabled", True) else self._cleanup_switch.deselect()

    def _toggle_tray(self):
        set_setting("minimize_to_tray", self._tray_switch.get())
        self._log(f"Minimize to tray: {'ON' if self._tray_switch.get() else 'OFF'}", "INFO")

    def _toggle_sound(self):
        set_setting("sound_enabled", self._sound_switch.get())
        self._log(f"Sound effects: {'ON' if self._sound_switch.get() else 'OFF'}", "INFO")

    def _toggle_cleanup(self):
        set_setting("auto_cleanup_enabled", self._cleanup_switch.get())
        self._log(f"Auto-cleanup: {'ON' if self._cleanup_switch.get() else 'OFF'}", "INFO")

    def _build_data_section(self, parent):
        """Build data management section with export/import."""
        data_frame = ctk.CTkFrame(parent, corner_radius=12, fg_color=("gray90", "gray14"))
        data_frame.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(data_frame, text="💾  Data Management",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8))

        btn_row = ctk.CTkFrame(data_frame, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkButton(
            btn_row, text="📤 Export Data", width=130, height=34,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            fg_color=COLORS["blue"], text_color="#000000",
            hover_color=COLORS["blue_dark"], corner_radius=8,
            command=self._export_data,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_row, text="📥 Import Data", width=130, height=34,
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            fg_color=COLORS["accent"], text_color="#000000",
            hover_color=COLORS["accent_dark"], corner_radius=8,
            command=self._import_data,
        ).pack(side="left", padx=(0, 8))

        clear_row = ctk.CTkFrame(data_frame, fg_color="transparent")
        clear_row.pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkButton(
            clear_row, text="🗑️ Clear History", width=130, height=34,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["red_dark"], text_color="#ffffff",
            hover_color=COLORS["red"], corner_radius=8,
            command=self._clear_history,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            clear_row, text="⭐ Clear Favorites", width=130, height=34,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["yellow_dark"], text_color="#000000",
            hover_color=COLORS["yellow"], corner_radius=8,
            command=self._clear_favorites,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            clear_row, text="🔍 Clear Searches", width=130, height=34,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color=COLORS["gray_dark"], text_color="#ffffff",
            hover_color=COLORS["gray"], corner_radius=8,
            command=self._clear_searches,
        ).pack(side="left")

    def _export_data(self):
        """Export all data to a JSON file."""
        filepath = filedialog.asksaveasfilename(
            title="Export Orbshacker Data",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile="orbshacker_export.json",
        )
        if not filepath:
            return

        try:
            data = export_all_data()
            import json
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self._log(f"Data exported to: {filepath}", "OK")
            _show_success_popup("Export Complete", f"Data saved to:\n{filepath}")
        except Exception as e:
            self._log(f"Export failed: {e}", "ERROR")

    def _import_data(self):
        """Import data from a JSON file."""
        filepath = filedialog.askopenfilename(
            title="Import Orbshacker Data",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not filepath:
            return

        try:
            import json
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if import_all_data(data):
                self._log(f"Data imported from: {filepath}", "OK")
                _show_success_popup("Import Complete", "Data imported successfully.\nRestart the app for full effect.")
            else:
                self._log("Import failed: invalid data format", "ERROR")
        except Exception as e:
            self._log(f"Import failed: {e}", "ERROR")

    def _clear_history(self):
        if messagebox.askyesno("Clear History", "Clear all launch history?\n\nThis cannot be undone."):
            clear_history()
            self._log("History cleared", "INFO")

    def _clear_favorites(self):
        if messagebox.askyesno("Clear Favorites", "Remove all favorites?\n\nThis cannot be undone."):
            clear_favorites()
            self._log("Favorites cleared", "INFO")

    def _clear_searches(self):
        clear_search_history()
        self._log("Search history cleared", "INFO")

    def _build_info_section(self, parent):
        """Build application info section."""
        info_frame = ctk.CTkFrame(parent, corner_radius=12, fg_color=("gray90", "gray14"))
        info_frame.pack(fill="x", padx=32, pady=8)

        ctk.CTkLabel(info_frame, text="ℹ️  Application Info",
                     font=(FONT_FAMILY, FONT_SIZE_LARGE, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8))

        settings_info = [
            ("Max search results", str(config.MAX_SEARCH_RESULTS),
             "Maximum games shown per search"),
            ("Request timeout", f"{config.REQUEST_TIMEOUT}s",
             "HTTP request timeout in seconds"),
            ("Version", config.VERSION, "Current application version"),
            ("Developer", config.DEVELOPER, "Project developer"),
            ("GitHub", f"{config.GITHUB_REPO_OWNER}/{config.GITHUB_REPO_NAME}",
             "Source repository"),
        ]

        for name, value, desc in settings_info:
            row = ctk.CTkFrame(info_frame, corner_radius=8, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=2)

            ctk.CTkLabel(row, text=name, font=(FONT_FAMILY, FONT_SIZE_NORMAL, "bold"),
                         width=180, anchor="w").pack(side="left", padx=(0, 8), pady=8)
            ctk.CTkLabel(row, text=value, font=(FONT_FAMILY, FONT_SIZE_NORMAL),
                         text_color=COLORS["accent"]).pack(side="left", padx=8, pady=8)
            ctk.CTkLabel(row, text=desc, font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color=COLORS["gray"]).pack(side="right", padx=8, pady=8)

        # Edit settings button
        ctk.CTkButton(
            info_frame, text="📝  Edit settings.py",
            font=(FONT_FAMILY, FONT_SIZE_NORMAL),
            fg_color="#a78bfa", text_color="#000000",
            hover_color="#8b5cf6", corner_radius=8,
            height=38, width=200,
            command=self._edit_settings,
        ).pack(anchor="w", padx=20, pady=(8, 16))

    def _browse_directory(self):
        """Browse for a custom directory."""
        directory = filedialog.askdirectory(
            title="Select Fake Exe Directory",
            initialdir=str(Path.home() / "Desktop"),
        )
        if directory:
            self._dir_var.set(directory)
            config.FAKE_EXE_DIR = Path(directory).name
            self._log(f"Fake exe directory set to: {directory}", "OK")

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
        ctk.CTkLabel(self, text="ℹ️  About Orbshacker",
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
