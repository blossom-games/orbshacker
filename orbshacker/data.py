"""
data.py – Persistent data storage for history, favorites, profiles, and preferences.

Stores data in a JSON file in the user's AppData directory.
"""

import json
import os
from pathlib import Path
from datetime import datetime


def _get_data_dir() -> Path:
    """Get the application data directory."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path.home() / ".config"
    data_dir = base / "orbshacker"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def _get_data_file() -> Path:
    return _get_data_dir() / "data.json"


def _load_data() -> dict:
    """Load data from JSON file."""
    path = _get_data_file()
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return _default_data()
    return _default_data()


def _save_data(data: dict) -> None:
    """Save data to JSON file."""
    path = _get_data_file()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _default_data() -> dict:
    return {
        "favorites": [],
        "history": [],
        "profiles": [],
        "search_history": [],
        "settings": {
            "theme": "dark",
            "fake_exe_dir": "Win64",
            "minimize_to_tray": True,
            "sound_enabled": True,
            "auto_cleanup_enabled": True,
            "auto_cleanup_minutes": 15,
            "auto_launch_enabled": False,
            "auto_launch_favorites": [],
            "discord_status_enabled": False,
            "discord_status_text": "Playing {game_name}",
            "window_width": 1100,
            "window_height": 720,
            "window_x": None,
            "window_y": None,
            "first_run_complete": False,
        },
    }


# ═══════════════════════════════════════════════════════════════════════════
#  Favorites
# ═══════════════════════════════════════════════════════════════════════════

def get_favorites() -> list[dict]:
    """Return list of favorite games."""
    data = _load_data()
    return data.get("favorites", [])


def add_favorite(game: dict, exe_name: str, source: str = "discord") -> None:
    """Add a game to favorites."""
    data = _load_data()
    favorites = data.get("favorites", [])

    # Check if already exists
    game_id = game.get("id", "")
    for fav in favorites:
        if fav.get("id") == game_id and fav.get("source") == source:
            return  # Already a favorite

    favorite = {
        "id": game_id,
        "name": game.get("name", "Unknown"),
        "exe_name": exe_name,
        "source": source,
        "aliases": game.get("aliases", []),
        "added_at": datetime.now().isoformat(),
    }
    favorites.append(favorite)
    data["favorites"] = favorites
    _save_data(data)


def remove_favorite(game_id: str, source: str = "discord") -> None:
    """Remove a game from favorites."""
    data = _load_data()
    favorites = data.get("favorites", [])
    data["favorites"] = [
        f for f in favorites
        if not (f.get("id") == game_id and f.get("source") == source)
    ]
    _save_data(data)


def is_favorite(game_id: str, source: str = "discord") -> bool:
    """Check if a game is in favorites."""
    favorites = get_favorites()
    return any(
        f.get("id") == game_id and f.get("source") == source
        for f in favorites
    )


def clear_favorites() -> None:
    """Clear all favorites."""
    data = _load_data()
    data["favorites"] = []
    _save_data(data)


# ═══════════════════════════════════════════════════════════════════════════
#  History
# ═══════════════════════════════════════════════════════════════════════════

def add_history(game_name: str, exe_name: str, source: str = "discord") -> None:
    """Add an entry to launch history."""
    data = _load_data()
    history = data.get("history", [])

    entry = {
        "game_name": game_name,
        "exe_name": exe_name,
        "source": source,
        "launched_at": datetime.now().isoformat(),
    }
    history.insert(0, entry)  # Most recent first

    # Keep only last 50 entries
    data["history"] = history[:50]
    _save_data(data)


def get_history() -> list[dict]:
    """Return launch history (most recent first)."""
    data = _load_data()
    return data.get("history", [])


def clear_history() -> None:
    """Clear all history."""
    data = _load_data()
    data["history"] = []
    _save_data(data)


# ═══════════════════════════════════════════════════════════════════════════
#  Game Profiles
# ═══════════════════════════════════════════════════════════════════════════

def get_profiles() -> list[dict]:
    """Return list of game profiles."""
    data = _load_data()
    return data.get("profiles", [])


def create_profile(name: str, games: list[dict]) -> dict:
    """Create a new game profile."""
    data = _load_data()
    profiles = data.get("profiles", [])

    profile = {
        "id": f"profile_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "name": name,
        "games": games,
        "created_at": datetime.now().isoformat(),
    }
    profiles.append(profile)
    data["profiles"] = profiles
    _save_data(data)
    return profile


def update_profile(profile_id: str, name: str = None, games: list[dict] = None) -> None:
    """Update an existing profile."""
    data = _load_data()
    profiles = data.get("profiles", [])

    for profile in profiles:
        if profile.get("id") == profile_id:
            if name is not None:
                profile["name"] = name
            if games is not None:
                profile["games"] = games
            profile["updated_at"] = datetime.now().isoformat()
            break

    data["profiles"] = profiles
    _save_data(data)


def delete_profile(profile_id: str) -> None:
    """Delete a profile."""
    data = _load_data()
    profiles = data.get("profiles", [])
    data["profiles"] = [p for p in profiles if p.get("id") != profile_id]
    _save_data(data)


def get_profile(profile_id: str) -> dict | None:
    """Get a profile by ID."""
    profiles = get_profiles()
    for profile in profiles:
        if profile.get("id") == profile_id:
            return profile
    return None


# ═══════════════════════════════════════════════════════════════════════════
#  Search History
# ═══════════════════════════════════════════════════════════════════════════

def add_search_history(query: str) -> None:
    """Add a search query to history."""
    data = _load_data()
    search_history = data.get("search_history", [])

    # Remove if already exists (to move to top)
    search_history = [s for s in search_history if s.get("query") != query]

    # Add to beginning
    search_history.insert(0, {
        "query": query,
        "searched_at": datetime.now().isoformat(),
    })

    # Keep only last 20 searches
    data["search_history"] = search_history[:20]
    _save_data(data)


def get_search_history() -> list[dict]:
    """Return search history (most recent first)."""
    data = _load_data()
    return data.get("search_history", [])


def clear_search_history() -> None:
    """Clear all search history."""
    data = _load_data()
    data["search_history"] = []
    _save_data(data)


# ═══════════════════════════════════════════════════════════════════════════
#  Settings
# ═══════════════════════════════════════════════════════════════════════════

def get_setting(key: str, default=None):
    """Get a user setting."""
    data = _load_data()
    return data.get("settings", {}).get(key, default)


def set_setting(key: str, value) -> None:
    """Set a user setting."""
    data = _load_data()
    if "settings" not in data:
        data["settings"] = {}
    data["settings"][key] = value
    _save_data(data)


def get_all_settings() -> dict:
    """Get all user settings."""
    data = _load_data()
    return data.get("settings", _default_data()["settings"])


# ═══════════════════════════════════════════════════════════════════════════
#  Window State
# ═══════════════════════════════════════════════════════════════════════════

def save_window_state(width: int, height: int, x: int, y: int) -> None:
    """Save window geometry."""
    set_setting("window_width", width)
    set_setting("window_height", height)
    set_setting("window_x", x)
    set_setting("window_y", y)


def get_window_state() -> dict:
    """Get saved window geometry."""
    return {
        "width": get_setting("window_width", 1100),
        "height": get_setting("window_height", 720),
        "x": get_setting("window_x"),
        "y": get_setting("window_y"),
    }


# ═══════════════════════════════════════════════════════════════════════════
#  Export / Import
# ═══════════════════════════════════════════════════════════════════════════

def export_all_data() -> dict:
    """Export all data as a single dict."""
    data = _load_data()
    return {
        "version": get_setting("theme", "1.0"),  # Use as version marker
        "exported_at": datetime.now().isoformat(),
        "favorites": data.get("favorites", []),
        "history": data.get("history", []),
        "profiles": data.get("profiles", []),
        "search_history": data.get("search_history", []),
        "settings": data.get("settings", {}),
    }


def import_all_data(import_data: dict) -> bool:
    """Import all data from a dict. Returns True on success."""
    try:
        # Validate structure
        if not isinstance(import_data, dict):
            return False

        # Merge with existing data
        data = _load_data()

        if "favorites" in import_data:
            data["favorites"] = import_data["favorites"]
        if "history" in import_data:
            data["history"] = import_data["history"][:50]
        if "profiles" in import_data:
            data["profiles"] = import_data["profiles"]
        if "search_history" in import_data:
            data["search_history"] = import_data["search_history"][:20]
        if "settings" in import_data:
            # Merge settings (don't overwrite missing keys)
            for key, value in import_data["settings"].items():
                data["settings"][key] = value

        _save_data(data)
        return True
    except Exception:
        return False
