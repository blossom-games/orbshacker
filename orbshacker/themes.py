"""
themes.py – Theme definitions for orbshacker GUI.

12 color-based themes with full color palettes for dark and light modes.
Each theme defines: background, foreground, accent, card, button, hover colors.
"""

from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class Theme:
    """A complete theme definition."""
    name: str
    description: str
    preview: Dict[str, str]  # bg, accent, fg for preview swatches
    colors: Dict[str, str]   # Full color palette


# ═══════════════════════════════════════════════════════════════════════════
#  Dark Themes
# ═══════════════════════════════════════════════════════════════════════════

MIDNIGHT = Theme(
    name="Midnight",
    description="Deep dark with green accents — the classic look",
    preview={"bg": "#0d1117", "accent": "#4ade80", "fg": "#c9d1d9"},
    colors={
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
)

OBSIDIAN = Theme(
    name="Obsidian",
    description="Pure black with cool blue accents",
    preview={"bg": "#000000", "accent": "#60a5fa", "fg": "#e0e0e0"},
    colors={
        "bg_primary": "#000000",
        "bg_secondary": "#0a0a0a",
        "bg_card": "#111111",
        "fg_primary": "#e0e0e0",
        "fg_secondary": "#999999",
        "accent": "#60a5fa",
        "accent_dark": "#3b82f6",
        "border": "#222222",
        "hover": "#1a1a1a",
        "error": "#ef4444",
        "warning": "#f59e0b",
        "success": "#22c55e",
    }
)

VOID = Theme(
    name="Void",
    description="Dark gray with royal purple accents",
    preview={"bg": "#1a1a2e", "accent": "#a78bfa", "fg": "#eaeaea"},
    colors={
        "bg_primary": "#1a1a2e",
        "bg_secondary": "#16213e",
        "bg_card": "#1f2940",
        "fg_primary": "#eaeaea",
        "fg_secondary": "#a0a0b0",
        "accent": "#a78bfa",
        "accent_dark": "#8b5cf6",
        "border": "#2d3a50",
        "hover": "#252f45",
        "error": "#fb7185",
        "warning": "#fbbf24",
        "success": "#34d399",
    }
)

CARBON = Theme(
    name="Carbon",
    description="Charcoal with warm orange accents",
    preview={"bg": "#1c1c1c", "accent": "#fb923c", "fg": "#d4d4d4"},
    colors={
        "bg_primary": "#1c1c1c",
        "bg_secondary": "#242424",
        "bg_card": "#2a2a2a",
        "fg_primary": "#d4d4d4",
        "fg_secondary": "#888888",
        "accent": "#fb923c",
        "accent_dark": "#f97316",
        "border": "#333333",
        "hover": "#303030",
        "error": "#f87171",
        "warning": "#facc15",
        "success": "#4ade80",
    }
)

DEEP_OCEAN = Theme(
    name="Deep Ocean",
    description="Navy blue with bright cyan accents",
    preview={"bg": "#0a1628", "accent": "#22d3ee", "fg": "#b8d4e3"},
    colors={
        "bg_primary": "#0a1628",
        "bg_secondary": "#0f1f35",
        "bg_card": "#132740",
        "fg_primary": "#b8d4e3",
        "fg_secondary": "#7a9bb5",
        "accent": "#22d3ee",
        "accent_dark": "#06b6d4",
        "border": "#1e3a5f",
        "hover": "#162d4a",
        "error": "#fb7185",
        "warning": "#fcd34d",
        "success": "#34d399",
    }
)

SHADOW = Theme(
    name="Shadow",
    description="Near-black with red accents — aggressive look",
    preview={"bg": "#0f0f0f", "accent": "#ef4444", "fg": "#d4d4d4"},
    colors={
        "bg_primary": "#0f0f0f",
        "bg_secondary": "#1a1a1a",
        "bg_card": "#222222",
        "fg_primary": "#d4d4d4",
        "fg_secondary": "#888888",
        "accent": "#ef4444",
        "accent_dark": "#dc2626",
        "border": "#2a2a2a",
        "hover": "#252525",
        "error": "#f87171",
        "warning": "#facc15",
        "success": "#4ade80",
    }
)


# ═══════════════════════════════════════════════════════════════════════════
#  Light Themes
# ═══════════════════════════════════════════════════════════════════════════

SNOW = Theme(
    name="Snow",
    description="Clean white with vibrant green accents",
    preview={"bg": "#ffffff", "accent": "#22c55e", "fg": "#1a1a1a"},
    colors={
        "bg_primary": "#ffffff",
        "bg_secondary": "#f8f9fa",
        "bg_card": "#f1f3f5",
        "fg_primary": "#1a1a1a",
        "fg_secondary": "#555555",
        "accent": "#22c55e",
        "accent_dark": "#16a34a",
        "border": "#dee2e6",
        "hover": "#e9ecef",
        "error": "#dc2626",
        "warning": "#d97706",
        "success": "#16a34a",
    }
)

ARCTIC = Theme(
    name="Arctic",
    description="Light gray with crisp blue accents",
    preview={"bg": "#f5f5f5", "accent": "#3b82f6", "fg": "#333333"},
    colors={
        "bg_primary": "#f5f5f5",
        "bg_secondary": "#eeeeee",
        "bg_card": "#e8e8e8",
        "fg_primary": "#333333",
        "fg_secondary": "#666666",
        "accent": "#3b82f6",
        "accent_dark": "#2563eb",
        "border": "#d1d5db",
        "hover": "#e5e7eb",
        "error": "#dc2626",
        "warning": "#d97706",
        "success": "#16a34a",
    }
)

LAVENDER = Theme(
    name="Lavender",
    description="Soft purple tint with violet accents",
    preview={"bg": "#f8f5ff", "accent": "#8b5cf6", "fg": "#2d2d3d"},
    colors={
        "bg_primary": "#f8f5ff",
        "bg_secondary": "#f0ecf9",
        "bg_card": "#e8e3f5",
        "fg_primary": "#2d2d3d",
        "fg_secondary": "#6b6b80",
        "accent": "#8b5cf6",
        "accent_dark": "#7c3aed",
        "border": "#d4cde8",
        "hover": "#ede9f6",
        "error": "#dc2626",
        "warning": "#d97706",
        "success": "#16a34a",
    }
)

SAKURA = Theme(
    name="Sakura",
    description="Soft pink with delicate red accents",
    preview={"bg": "#fff5f5", "accent": "#ef4444", "fg": "#3d2d2d"},
    colors={
        "bg_primary": "#fff5f5",
        "bg_secondary": "#ffeaea",
        "bg_card": "#ffe0e0",
        "fg_primary": "#3d2d2d",
        "fg_secondary": "#8a6b6b",
        "accent": "#ef4444",
        "accent_dark": "#dc2626",
        "border": "#f0c4c4",
        "hover": "#ffe8e8",
        "error": "#b91c1c",
        "warning": "#d97706",
        "success": "#16a34a",
    }
)

MINT = Theme(
    name="Mint",
    description="Light green with refreshing teal accents",
    preview={"bg": "#f0fdf4", "accent": "#14b8a6", "fg": "#1a3d1a"},
    colors={
        "bg_primary": "#f0fdf4",
        "bg_secondary": "#e6f9ec",
        "bg_card": "#dcf5e4",
        "fg_primary": "#1a3d1a",
        "fg_secondary": "#5a7a5a",
        "accent": "#14b8a6",
        "accent_dark": "#0d9488",
        "border": "#b8e6c8",
        "hover": "#e0f5e8",
        "error": "#dc2626",
        "warning": "#d97706",
        "success": "#16a34a",
    }
)


# ═══════════════════════════════════════════════════════════════════════════
#  Accent Themes
# ═══════════════════════════════════════════════════════════════════════════

CYBERPUNK = Theme(
    name="Cyberpunk",
    description="Dark with neon magenta and cyan — futuristic",
    preview={"bg": "#0a0a0a", "accent": "#ff00ff", "fg": "#ffffff"},
    colors={
        "bg_primary": "#0a0a0a",
        "bg_secondary": "#111118",
        "bg_card": "#16161e",
        "fg_primary": "#ffffff",
        "fg_secondary": "#b0b0c0",
        "accent": "#ff00ff",
        "accent_dark": "#cc00cc",
        "border": "#2a2a3a",
        "hover": "#1e1e2e",
        "error": "#ff4444",
        "warning": "#ffaa00",
        "success": "#00ff88",
    }
)

RETRO = Theme(
    name="Retro",
    description="Dark with warm amber tones — vintage feel",
    preview={"bg": "#1a1510", "accent": "#f59e0b", "fg": "#d4c5a9"},
    colors={
        "bg_primary": "#1a1510",
        "bg_secondary": "#221c14",
        "bg_card": "#2a2218",
        "fg_primary": "#d4c5a9",
        "fg_secondary": "#9a8b6f",
        "accent": "#f59e0b",
        "accent_dark": "#d97706",
        "border": "#3a3020",
        "hover": "#2e261a",
        "error": "#ef4444",
        "warning": "#fbbf24",
        "success": "#22c55e",
    }
)


# ═══════════════════════════════════════════════════════════════════════════
#  Theme Registry
# ═══════════════════════════════════════════════════════════════════════════

THEMES: Dict[str, Theme] = {
    # Dark themes
    "midnight": MIDNIGHT,
    "obsidian": OBSIDIAN,
    "void": VOID,
    "carbon": CARBON,
    "deep_ocean": DEEP_OCEAN,
    "shadow": SHADOW,
    # Light themes
    "snow": SNOW,
    "arctic": ARCTIC,
    "lavender": LAVENDER,
    "sakura": SAKURA,
    "mint": MINT,
    # Accent themes
    "cyberpunk": CYBERPUNK,
    "retro": RETRO,
}

# Default theme
DEFAULT_THEME = "midnight"


def get_theme(theme_id: str) -> Theme:
    """Get a theme by ID, falling back to default if not found."""
    return THEMES.get(theme_id, THEMES[DEFAULT_THEME])


def get_all_themes() -> Dict[str, Theme]:
    """Get all available themes."""
    return THEMES.copy()


def get_theme_ids() -> list:
    """Get ordered list of theme IDs."""
    return list(THEMES.keys())


def get_theme_names() -> Dict[str, str]:
    """Get mapping of theme ID to display name."""
    return {tid: theme.name for tid, theme in THEMES.items()}
