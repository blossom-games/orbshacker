# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Architecture

orbshacker is a Windows tool that spoofs Discord orb quests by creating fake game processes. Works at process-list level — no code injection, no Discord client modification.

### Execution modes

| Mode | How triggered | What runs |
|------|--------------|-----------|
| **Desktop GUI** | `orbshacker.exe` (frozen) or `python orbshacker.py` with `customtkinter` installed | CustomTkinter app via `gui.py` / `gui_pages.py` |
| **Terminal TUI** | `python orbshacker.py` without `customtkinter` (auto-fallback) | `main.py` + `ui.py` (ANSI terminal) |
| **Timer** | `--timer-mode` flag (used by renamed fake exe) | `timer.py` — Tkinter countdown window |

Entry logic: `orbshacker.py` → `_entry.py` → detects frozen/GUI/timer.

### Module dependency graph

```
_entry.py  ← dispatches to GUI, TUI, or timer
  ├── gui.py / gui_pages.py   ← CustomTkinter desktop UI (NEW default)
  │     ├── discord_db.py     ← Discord API game list + search
  │     ├── faker.py          ← exe copy/rename/launch
  │     ├── steam.py          ← Steam manifest generation + API
  │     └── config.py         ← settings.py overrides + internal constants
  ├── main.py / ui.py         ← Terminal TUI (legacy fallback)
  ├── updater.py              ← GitHub releases auto-update (frozen only)
  │     └── net.py → errors.py
  └── timer.py                ← Renamed exe countdown process
```

| Module | Role |
|--------|------|
| `gui.py` | Main CustomTkinter window — sidebar nav, console log, process bar, page routing |
| `gui_pages.py` | Individual pages: Discord DB search, Manual Mode, Steam Quest, Settings, About |
| `main.py` | Terminal TUI main loop (legacy fallback) |
| `ui.py` | Terminal ANSI rendering (legacy fallback) |
| `config.py` | Reads `settings.py` user overrides + internal-only constants |
| `discord_db.py` | `DiscordGamesDB` — loads Discord's detectable game list, search/filter |
| `faker.py` | `GameFaker` — copies exe, renames, launches detached process |
| `steam.py` | SteamCMD API fetch, `appmanifest_<id>.acf` generation, store search |
| `timer.py` | Polished Tkinter countdown with progress ring — runs as the fake game |
| `net.py` | `fetch_json()` wrapper over `requests.get` |
| `updater.py` | GitHub releases auto-update (frozen only) |
| `errors.py` | `OrbshackerError` base + `NetworkError`, `SteamNotFoundError`, `DatabaseLoadError` |
| `_entry.py` | Shared entry logic detecting frozen/GUI/timer modes |

### Data flows

**Discord DB → fake game**: User searches → picks game → `GameFaker.copy_exe_to()` creates renamed copy → `launch_executable()` spawns detached `--timer-mode` process → Discord sees process name

**Steam quest**: User searches → picks game → `fetch_steam_app_info()` gets SteamCMD metadata → `generate_appmanifest()` writes `appmanifest_<id>.acf` (StateFlags 1026) → `copy_exe_to()` places exe in `steamapps/common/<dir>/` → launch

**Auto-update (frozen)**: `auto_update()` → GitHub Release check → version compare → download → rename current exe → rename new → restart

### Dual-mode awareness

`getattr(sys, 'frozen', False)` changes behavior:
- **Frozen**: .exe copies **itself** as fake game, launched with `--timer-mode`
- **Source**: copies `pythonw.exe`, writes `_orbshacker_timer.pyw` next to it
- `orbshacker.py` handles null stdio (frozen `--noconsole` mode)

## Build & Distribute

**Build .exe (onedir, default):**
```
pyinstaller orbshacker.spec
```

**Build single-file .exe:**
```
pyinstaller --onefile orbshacker.spec
```

**Build installer** (requires Inno Setup):
```
iscc installer\installer.iss
```

**Run from source:**
```
python orbshacker.py
python -m orbshacker
```

**Run tests:**
```
python -m pytest tests/ -v
```

**CI**: `.github/workflows/release.yml` builds .exe + Inno Setup installer on tag push (`v*`).

## Settings

`settings.py` at project root — VERSION, DEVELOPER, FAKE_EXE_DIR, timings, search limits. Loaded by `config.py` via dynamic import.

Requires `exe.exe` in project root for frozen mode (the base executable copied/renamed for fake processes). See README.
