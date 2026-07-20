# Orbshacker Complete GUI Rewrite Spec

## Overview

**Project**: Orbshacker - Discord Orb Quest Faker  
**Version**: 2.2.0 (target release)  
**Purpose**: Complete GUI rewrite with modern desktop app features  
**Target**: Personal use, Windows desktop application  

---

## 1. Core Architecture

### 1.1 Technology Stack
- **GUI Framework**: CustomTkinter (tkinter-based, modern look)
- **System Tray**: pystray + Pillow
- **Data Persistence**: JSON files in AppData
- **Build**: PyInstaller (console=False for standalone)
- **Installer**: Inno Setup with custom branding

### 1.2 Execution Modes
| Mode | Trigger | Behavior |
|------|---------|----------|
| **GUI** | `orbshacker.exe` (frozen) or `python orbshacker.py` | CustomTkinter app |
| **Timer** | `--timer-mode` flag | Tkinter countdown (fake game process) |
| **CLI** | `python orbshacker.py` without customtkinter | Terminal fallback |

### 1.3 Module Structure
```
orbshacker/
├── __init__.py          # Package init
├── __main__.py          # Entry for -m orbshacker
├── _entry.py            # Mode detection (frozen/GUI/timer)
├── gui.py               # Main GUI window, sidebar, system tray
├── gui_pages.py         # All page implementations
├── data.py              # Persistence (JSON storage)
├── themes.py            # Theme definitions (NEW)
├── discord_db.py        # Discord API game list
├── faker.py             # Exe copy/rename/launch
├── steam.py             # Steam manifest generation
├── timer.py             # Countdown window (fake game)
├── net.py               # HTTP helpers
├── updater.py           # GitHub auto-update
├── config.py            # Configuration management
├── errors.py            # Custom exceptions
└── ui.py                # Terminal UI (legacy fallback)
```

---

## 2. Theme System (10+ Themes)

### 2.1 Theme Requirements
- **Minimum 10 themes** with color-based names
- Each theme defines: background, foreground, accent, card, button, hover colors
- Theme grid preview in Settings page
- Instant apply on selection
- Persisted to AppData JSON

### 2.2 Theme Definitions

#### Dark Themes
1. **Midnight** - Deep dark with green accents (current default)
   - Background: #0d1117, Foreground: #c9d1d9, Accent: #4ade80
2. **Obsidian** - Pure black with blue accents
   - Background: #000000, Foreground: #e0e0e0, Accent: #60a5fa
3. **Void** - Dark gray with purple accents
   - Background: #1a1a2e, Foreground: #eaeaea, Accent: #a78bfa
4. **Carbon** - Charcoal with orange accents
   - Background: #1c1c1c, Foreground: #d4d4d4, Accent: #fb923c
5. **Deep Ocean** - Navy blue with cyan accents
   - Background: #0a1628, Foreground: #b8d4e3, Accent: #22d3ee

#### Light Themes
6. **Snow** - Clean white with green accents
   - Background: #ffffff, Foreground: #1a1a1a, Accent: #22c55e
7. **Arctic** - Light gray with blue accents
   - Background: #f5f5f5, Foreground: #333333, Accent: #3b82f6
8. **Lavender** - Soft purple tint
   - Background: #f8f5ff, Foreground: #2d2d3d, Accent: #8b5cf6
9. **Sakura** - Soft pink with red accents
   - Background: #fff5f5, Foreground: #3d2d2d, Accent: #ef4444
10. **Mint** - Light green with teal accents
    - Background: #f0fdf4, Foreground: #1a3d1a, Accent: #14b8a6

#### Accent Themes
11. **Cyberpunk** - Dark with neon magenta/cyan
    - Background: #0a0a0a, Foreground: #ffffff, Accent: #ff00ff / #00ffff
12. **Retro** - Dark with warm amber tones
    - Background: #1a1510, Foreground: #d4c5a9, Accent: #f59e0b

### 2.3 Theme Data Structure
```python
THEMES = {
    "midnight": {
        "name": "Midnight",
        "description": "Deep dark with green accents",
        "preview": {"bg": "#0d1117", "accent": "#4ade80", "fg": "#c9d1d9"},
        "colors": {
            "bg_primary": "#0d1117",
            "bg_secondary": "#161b22",
            "bg_card": "#1c2128",
            "fg_primary": "#c9d1d9",
            "fg_secondary": "#8b949e",
            "accent": "#4ade80",
            "accent_dark": "#22c55e",
            "border": "#30363d",
            "hover": "#21262d",
            "error": "#f85149",
            "warning": "#d29922",
            "success": "#3fb950",
        }
    },
    # ... more themes
}
```

### 2.4 Theme Selection UI
- **Grid layout** in Settings page showing theme previews (3-4 themes per row, scrollable vertically)
- Each theme card shows: color swatches, name, description
- Click to preview, click again to apply
- Currently active theme highlighted
- Scrollable grid for 10+ themes

---

## 3. System Tray Integration

### 3.1 Tray Behavior
- **Minimize to tray**: Click X or minimize button hides to tray
- **Tray icon**: Green circle with "O" (generated via PIL)
- **Tray menu**: Show Orbshacker, top 5 favorites sorted by most recently added (quick launch), Separator, Exit
- **When minimized**: App sits idle (no background tasks)
- **Graceful fallback**: If pystray not installed, X button shows confirm dialog

### 3.2 Tray Icon Features
- Dynamic icon generation (no external .ico required)
- Context menu: Show Orbshacker, top 5 favorites (click to launch), Separator, Exit
- Tooltip shows app name and version
- Double-click to restore window

---

## 4. Process Management

### 4.1 Global Process Bar
- **Visible on all pages** at bottom of window
- Shows: exe name, launch time, PID
- Kill button per process
- Kill All button
- Count indicator ("X running")

### 4.2 Process Manager Page
- **Dedicated page** for detailed process management
- Shows all active processes with:
  - Status indicator (🟢 running)
  - Exe name, timestamp, PID, path
  - Individual Kill buttons
  - Kill All button
  - Refresh button
- **Toast notifications** when processes start/stop:
  - In-app toast (small popup within window)
  - System tray notification (Windows toast)

### 4.3 Process Tracking
- Track: exe_name, timestamp, pid, path, source (discord/manual/steam)
- Store in memory (not persisted - processes don't survive app restart)
- **No background monitoring**: App sits idle when minimized, processes are tracked only during active session

---

## 5. Favorites System

### 5.1 Features
- **Add to favorites**: Click ⭐ on any game card
- **Remove from favorites**: Click 🗑️ on favorite card
- **Favorites page**: View all favorites
- **Quick launch**: Launch directly from favorites
- **Source tracking**: Remember if favorited from Discord DB, Manual, or Steam

### 5.2 Data Storage
```json
{
    "favorites": [
        {
            "id": "game_id",
            "name": "Game Name",
            "exe_name": "Game.exe",
            "source": "discord",
            "aliases": ["alias1", "alias2"],
            "added_at": "2025-01-15T10:30:00"
        }
    ]
}
```

---

## 6. History System

### 6.1 Features
- **Automatic tracking**: Every game launch recorded
- **History page**: View all past launches (trim to 50 most recent entries each time a new entry is added)
- **Source badges**: Discord (green), Manual (blue), Steam (yellow)
- **Timestamps**: Date and time of each launch
- **Re-launch**: Click to launch again from history
- **Clear history**: Button to clear all history


### 6.2 Data Storage
```json
{
    "history": [
        {
            "game_name": "PUBG",
            "exe_name": "TslGame.exe",
            "source": "discord",
            "launched_at": "2025-01-15T10:30:00"
        }
    ]
}
```

---

## 7. Batch Mode

### 7.1 Discord DB Batch Mode
- **Toggle switch** to enable batch mode
- **Checkboxes** on each game card
- **Batch action bar**: Shows count, Launch All, Clear Selection
- **Launch all selected**: Creates and launches all selected games

### 7.2 Manual Mode Batch Mode
- **Single text field** with comma-separated input
- **Example**: `TslGame.exe, cs2.exe, javaw.exe`
- **Batch Launch button**: Parses and launches all executables
- **Quick presets**: Click to add to input (appends with comma)

### 7.3 Batch Launch Behavior
- Launch games sequentially (not parallel) to avoid resource issues
- Log each launch success/failure
- Show summary popup: "Launched X of Y games"
- Add each to history individually

---

## 8. Settings Page

### 8.1 Settings Sections

#### Appearance
- **Theme grid**: 10+ themes with previews
- Click to apply theme instantly

#### Fake Exe Directory
- **Current path display**
- **Browse button**: Opens folder picker
- **Default**: ~/Desktop/Win64

#### Data Management
- **Export settings**: Export all data as JSON
- **Import settings**: Import data from JSON file
- **Clear history**: Remove all history entries
- **Clear favorites**: Remove all favorites
- **Re-run Welcome Wizard**: Show the first-run wizard again

#### Application Info
- Version, Developer, GitHub repo
- Request timeout, Max search results

### 8.2 Export/Import Format
```json
{
    "version": "2.2.0",
    "exported_at": "2025-01-15T10:30:00",
    "settings": {
        "theme": "midnight",
        "fake_exe_dir": "Win64",
        "minimize_to_tray": true,
        "window_width": 1100,
        "window_height": 720
    },
    "favorites": [...],
    "history": [...]
}
```

---

## 9. Welcome Wizard (First Run)

### 9.1 Wizard Steps

#### Step 1: Welcome
- App logo and name
- Brief description
- "Get Started" button

#### Step 2: Choose Theme
- Theme grid preview
- Select theme
- "Next" button

#### Step 3: Set Directory
- Default: ~/Desktop/Win64
- Browse to change
- "Next" button

#### Step 4: Quick Tutorial
- 3-4 slides explaining:
  - How to search Discord DB
  - How to use Manual Mode
  - How Steam Quest works
  - System tray behavior
- "Finish" button

### 9.2 Wizard Behavior
- Show only on first launch
- Store `first_run_complete: true` in settings
- Can re-run from Settings page via "Re-run Welcome Wizard" button
- Modal dialog (blocks main window)

---

## 10. Keyboard Shortcuts

### 10.1 Basic Shortcuts
| Shortcut | Action |
|----------|--------|
| `Escape` | Close popup/dialog |
| `Ctrl+Q` | Quit application |
| `Ctrl+F` | Focus search field (on current page) |
| `Ctrl+R` | Refresh current page |
| `F1` | Show About page |

### 10.2 Implementation
- Bind to main window
- Show shortcuts in tooltips
- Configurable in future version

---

## 11. Window Management

### 11.1 Window Behavior
- **Default size**: 1100x720
- **Minimum size**: 900x600
- **Remember size**: Save to settings on close
- **Remember position**: Save position to settings
- **Restore on launch**: Apply saved geometry

### 11.2 Settings Storage
```json
{
    "window_width": 1100,
    "window_height": 720,
    "window_x": 100,
    "window_y": 100
}
```

---

## 12. Notification System

### 12.1 Notification Types
- **Process started**: "🎮 Game.exe is now running"
- **Process stopped**: "⏹️ Game.exe has stopped"
- **Batch complete**: "✅ Launched X of Y games"
- **Update available**: "🔄 New version available"

### 12.2 Notification Delivery
- **In-app toast**: Small popup in bottom-right corner
- **System tray**: Windows toast notification (if pystray available)
- **Console log**: Always log to console

### 12.3 Toast Implementation
- Auto-dismiss after 3 seconds
- Click to dismiss
- Stack multiple toasts
- Color-coded by type (green=success, red=error, yellow=warning)

---

## 13. Installer Polish

### 13.1 Custom Branding
- **App icon**: Custom .ico file for installer
- **Installer artwork**: Optional splash screen
- **License**: Custom license text

### 13.2 Installer Features
- **Start menu entry**: "Orbshacker" folder
- **Desktop shortcut**: Optional (checkbox)
- **Uninstall cleanup**: Remove fake exe directory
- **Registry entries**: For auto-update check

### 13.3 Inno Setup Script Updates
```iss
[Setup]
AppIcon=..\icon.ico
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\orbshacker.exe

[Icons]
Name: "{group}\Orbshacker"; Filename: "{app}\orbshacker.exe"
Name: "{autodesktop}\Orbshacker"; Filename: "{app}\orbshacker.exe"; Tasks: desktopicon
```

---

## 14. Build Configuration

### 14.1 PyInstaller Spec
- **console=False**: No terminal window
- **onefile**: Single .exe distribution
- **icon**: Custom .ico if available
- **Hidden imports**: All orbshacker modules + pystray + PIL

### 14.2 Requirements
```
customtkinter>=5.2.0
requests>=2.31.0
packaging>=23.0
pystray>=0.19.5
Pillow>=10.0.0
```

---

## 15. Data Persistence

### 15.1 Storage Location
- **Windows**: `%APPDATA%/orbshacker/data.json`
- **Linux/Mac**: `~/.config/orbshacker/data.json`

### 15.2 Data Structure
```json
{
    "favorites": [...],
    "history": [...],
    "settings": {
        "theme": "midnight",
        "fake_exe_dir": "Win64",
        "minimize_to_tray": true,
        "window_width": 1100,
        "window_height": 720,
        "window_x": 100,
        "window_y": 100,
        "first_run_complete": true
    }
}
```

### 15.3 Thread Safety & Error Handling
- Use file locks for concurrent writes
- Retry on failure (3 attempts with backoff)
- Graceful degradation if file corrupted
- **Theme fallback**: If theme fails to load, fall back to "Midnight" theme
- **Export validation**: Validate JSON structure and version on import
- **History cleanup**: Auto-remove entries beyond 50 on each new entry added
- **Multi-monitor handling**: If saved position is offscreen, center on primary monitor

---

## 16. UI Components

### 16.1 Console Widget
- Read-only text area
- Color-coded by level (OK, INFO, WARN, ERROR, STEP)
- Auto-scroll to bottom
- Clear button

### 16.2 Game Cards
- Rounded corners, hover effects
- Show: name, ID, executable, source
- Action buttons: Select, Favorite, Launch
- Batch checkbox (when in batch mode)

### 16.3 Search Bar
- Placeholder text
- Enter to search
- Clear button
- Loading indicator

### 16.4 Status Section
- Database status (loaded/loading)
- Active processes count
- Favorites count
- Current directory

---

## 17. Error Handling

### 17.1 Network Errors
- Retry logic for API calls
- Fallback to GitHub backup
- User-friendly error messages

### 17.2 Process Errors
- Catch launch failures
- Log detailed errors
- Continue with next item in batch

### 17.3 Data Errors
- Graceful handling of corrupted JSON
- Reset to defaults if needed
- Backup before overwrite

---

## 18. Testing Strategy

### 18.1 Unit Tests
- `test_discord_db.py`: Search, filter, executable selection
- `test_steam.py`: Manifest generation, API calls
- `test_errors.py`: Exception hierarchy
- `test_updater.py`: Version comparison
- `test_data.py`: Persistence CRUD operations (NEW)
- `test_themes.py`: Theme loading, application, fallback on invalid data, all 12 themes load without errors (NEW)

### 18.2 Integration Tests
- GUI page navigation
- Process launch flow
- Favorites/History operations

### 18.3 Manual Testing
- Theme switching
- System tray behavior
- Batch mode flows
- Export/Import

---

## 19. Migration from Current Version

### 19.1 Backward Compatibility
- Keep existing `settings.py` support
- Migrate old data format if needed
- Preserve user preferences

### 19.2 New Features Summary
- [x] System tray icon
- [x] 10+ themes with previews
- [x] Process Manager page
- [x] Favorites system
- [x] History tracking
- [x] Batch mode (Discord + Manual)
- [x] Theme toggle (dark/light/custom)
- [x] Custom directory picker
- [x] Welcome wizard
- [x] Export/Import settings
- [x] Toast notifications
- [x] Keyboard shortcuts
- [x] Window size/position memory
- [x] Enhanced installer

---

## 20. Design Decisions (Resolved)

1. **Welcome wizard skippable**: Yes, user can skip any step and complete later from Settings
2. **Custom theme creation**: Deferred to v3.0 - only pre-defined themes in v2.2.0
3. **Recently used on Home**: Yes - show last 3 launched games on Home page status section
4. **Update check when minimized**: No - app sits idle when minimized to tray
5. **Quick launch tray menu**: Yes - show top 5 favorites in tray context menu

## 21. Edge Cases

### 21.1 Theme Edge Cases
- Corrupted theme JSON → Fall back to Midnight
- Missing color key → Use Midnight's value for that key
- Invalid hex color → Skip theme, log warning

### 21.2 Window Position Edge Cases
- Saved position offscreen → Center on primary monitor
- Saved size too small → Enforce minimum 900x600
- Multi-monitor disconnect → Detect and adjust

### 21.3 Import/Export Edge Cases
- Invalid JSON → Show error message, don't overwrite existing data
- Wrong version format → Attempt partial import, warn about skipped fields
- Missing required fields → Use defaults for missing fields
- File too large (>10MB) → Reject with warning

### 21.4 Process Edge Cases
- Process already dead when kill requested → Remove from list silently
- PID reuse (rare) → Kill by PID is best-effort, fall back to name-based kill
- Multiple processes with same name → Kill all with that name

---

## 22. Success Criteria

- [ ] App launches without terminal window
- [ ] 10+ themes available and selectable
- [ ] System tray icon works correctly
- [ ] Process Manager shows all active processes
- [ ] Favorites persist across restarts
- [ ] History tracks all launches
- [ ] Batch mode works for both Discord DB and Manual
- [ ] Export/Import preserves all data
- [ ] Welcome wizard runs on first launch
- [ ] Installer creates proper shortcuts
- [ ] All tests pass
- [ ] No console window in production build

---

*Spec Version: 1.0*  
*Last Updated: 2025-01-15*  
*Author: Buffy (AI Assistant)*
