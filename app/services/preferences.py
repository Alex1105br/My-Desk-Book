import sqlite3
from contextlib import closing
from pathlib import Path


THEME_PALETTES = {
    "salvia": {
        "label": "Sálvia",
        "light": {
            "primary": "#315A46",
            "secondary": "#8FB09E",
            "background": "#F7F8F5",
            "surface": "#FFFFFF",
            "text": "#191C1B",
            "on-primary": "#FFFFFF",
            "muted": "#59615D",
            "outline": "#E0E4DF",
            "primary-soft": "#E8EEE9",
        },
        "dark": {
            "primary": "#8FCBA8",
            "secondary": "#4B7A62",
            "background": "#121715",
            "surface": "#1C2320",
            "text": "#E8EEEA",
            "on-primary": "#10231A",
            "muted": "#A5B3AC",
            "outline": "#2F3A35",
            "primary-soft": "#263A30",
        },
    },
    "oceano": {
        "label": "Oceano",
        "light": {
            "primary": "#1F5673",
            "secondary": "#7FB2C9",
            "background": "#F3F7F9",
            "surface": "#FFFFFF",
            "text": "#16232B",
            "on-primary": "#FFFFFF",
            "muted": "#53646E",
            "outline": "#DCE6EB",
            "primary-soft": "#E3EFF4",
        },
        "dark": {
            "primary": "#86BDD5",
            "secondary": "#3F758D",
            "background": "#111A1F",
            "surface": "#1B282E",
            "text": "#E5EFF3",
            "on-primary": "#12252D",
            "muted": "#A9BBC3",
            "outline": "#30434B",
            "primary-soft": "#233942",
        },
    },
    "ameixa": {
        "label": "Ameixa",
        "light": {
            "primary": "#63395F",
            "secondary": "#C29ABD",
            "background": "#F9F5F8",
            "surface": "#FFFFFF",
            "text": "#251B24",
            "on-primary": "#FFFFFF",
            "muted": "#685A66",
            "outline": "#EADFE8",
            "primary-soft": "#F2E8F1",
        },
        "dark": {
            "primary": "#D7A7D1",
            "secondary": "#805A7B",
            "background": "#1B151B",
            "surface": "#281F28",
            "text": "#F0E7EF",
            "on-primary": "#2B1729",
            "muted": "#BBA8B8",
            "outline": "#443544",
            "primary-soft": "#38283A",
        },
    },
    "terracota": {
        "label": "Terracota",
        "light": {
            "primary": "#9C4A2F",
            "secondary": "#E0A58A",
            "background": "#FAF5F2",
            "surface": "#FFFFFF",
            "text": "#2A1D18",
            "on-primary": "#FFFFFF",
            "muted": "#6E5C55",
            "outline": "#EDE0DA",
            "primary-soft": "#F6E6DF",
        },
        "dark": {
            "primary": "#E8A68B",
            "secondary": "#8F533E",
            "background": "#1C1512",
            "surface": "#2A211D",
            "text": "#F2E6E0",
            "on-primary": "#30170F",
            "muted": "#C3AAA0",
            "outline": "#48362F",
            "primary-soft": "#3B2A23",
        },
    },
    "grafite": {
        "label": "Grafite",
        "light": {
            "primary": "#2F343A",
            "secondary": "#A4ADB7",
            "background": "#F4F5F6",
            "surface": "#FFFFFF",
            "text": "#1B1E22",
            "on-primary": "#FFFFFF",
            "muted": "#5A616A",
            "outline": "#E0E3E6",
            "primary-soft": "#E9EBEE",
        },
        "dark": {
            "primary": "#B6C0CB",
            "secondary": "#66717D",
            "background": "#17191C",
            "surface": "#22262A",
            "text": "#EDF0F3",
            "on-primary": "#171A1E",
            "muted": "#AAB2BB",
            "outline": "#3A4047",
            "primary-soft": "#2E343A",
        },
    },
    "biblioteca": {
        "label": "Biblioteca",
        "light": {
            "primary": "#6E1F2B",
            "secondary": "#B8975A",
            "background": "#F8F5EE",
            "surface": "#FFFDF8",
            "text": "#231A17",
            "on-primary": "#FFFFFF",
            "muted": "#6B5D57",
            "outline": "#E8E0D2",
            "primary-soft": "#F1E6E2",
        },
        "dark": {
            "primary": "#D99A9C",
            "secondary": "#8C6F3C",
            "background": "#191213",
            "surface": "#261D1B",
            "text": "#F1E5DD",
            "on-primary": "#2B1116",
            "muted": "#B9A6A0",
            "outline": "#463535",
            "primary-soft": "#3B282A",
        },
    },
    "lavanda": {
        "label": "Lavanda",
        "light": {
            "primary": "#5B4B9A",
            "secondary": "#B5A8E0",
            "background": "#F6F5FB",
            "surface": "#FFFFFF",
            "text": "#211E30",
            "on-primary": "#FFFFFF",
            "muted": "#605C73",
            "outline": "#E4E1F0",
            "primary-soft": "#ECE9F7",
        },
        "dark": {
            "primary": "#B5A7F2",
            "secondary": "#786DAE",
            "background": "#171620",
            "surface": "#232131",
            "text": "#EFECFA",
            "on-primary": "#211B3E",
            "muted": "#B2AEC6",
            "outline": "#3F3C54",
            "primary-soft": "#302D48",
        },
    },
    "cafe": {
        "label": "Café",
        "light": {
            "primary": "#6B4A32",
            "secondary": "#C7A27C",
            "background": "#F6F1EA",
            "surface": "#FFFCF8",
            "text": "#2B211A",
            "on-primary": "#FFFFFF",
            "muted": "#6C5D51",
            "outline": "#E7DDD1",
            "primary-soft": "#F0E6DA",
        },
        "dark": {
            "primary": "#D6B08D",
            "secondary": "#89694C",
            "background": "#1B1713",
            "surface": "#28211A",
            "text": "#F1E9DD",
            "on-primary": "#2A1D0C",
            "muted": "#BCAE9B",
            "outline": "#40362B",
            "primary-soft": "#3A2F22",
        },
    },
    "indigo": {
        "label": "Índigo",
        "light": {
            "primary": "#27346B",
            "secondary": "#D99A2B",
            "background": "#F4F5F9",
            "surface": "#FFFFFF",
            "text": "#171B2E",
            "on-primary": "#FFFFFF",
            "muted": "#585D72",
            "outline": "#DFE1EB",
            "primary-soft": "#E6E8F3",
        },
        "dark": {
            "primary": "#A9B6FF",
            "secondary": "#C69238",
            "background": "#151821",
            "surface": "#222735",
            "text": "#E9ECF7",
            "on-primary": "#161B36",
            "muted": "#A9B1C6",
            "outline": "#394054",
            "primary-soft": "#2C334A",
        },
    },
    "rose": {
        "label": "Rosé",
        "light": {
            "primary": "#A23E62",
            "secondary": "#E7A9BD",
            "background": "#FCF5F7",
            "surface": "#FFFFFF",
            "text": "#2D1B22",
            "on-primary": "#FFFFFF",
            "muted": "#715A62",
            "outline": "#F0DDE3",
            "primary-soft": "#F9E6EC",
        },
        "dark": {
            "primary": "#F0A5BF",
            "secondary": "#9B536C",
            "background": "#1D1418",
            "surface": "#2A1F24",
            "text": "#F4E7EC",
            "on-primary": "#32151F",
            "muted": "#C4A9B2",
            "outline": "#47343C",
            "primary-soft": "#3A2831",
        },
    },
    "sepia": {
        "label": "Sépia",
        "light": {
            "primary": "#73552F",
            "secondary": "#B68D58",
            "background": "#F7F1E6",
            "surface": "#FFFDF8",
            "text": "#291E12",
            "on-primary": "#FFFFFF",
            "muted": "#6E5B45",
            "outline": "#E7DCC8",
            "primary-soft": "#F0E6D6",
        },
        "dark": {
            "primary": "#E0B774",
            "secondary": "#8A6B45",
            "background": "#1A1612",
            "surface": "#26201A",
            "text": "#F0E6D8",
            "on-primary": "#2A1D0C",
            "muted": "#BCAE9B",
            "outline": "#40362B",
            "primary-soft": "#3A2F22",
        },
    },
}

THEME_MODES = {
    "light": "Claro",
    "dark": "Noturno",
}
DEFAULT_THEME_PALETTE = "salvia"
DEFAULT_THEME_MODE = "light"
THEME_PALETTE_SETTING = "theme_palette"
THEME_MODE_SETTING = "theme_mode"
PALETTE_SWATCHES = ("primary", "secondary", "background", "text")


def get_theme_preferences(database_path: Path) -> tuple[str, str]:
    with closing(sqlite3.connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT key, value FROM settings WHERE key IN (?, ?)",
            (THEME_PALETTE_SETTING, THEME_MODE_SETTING),
        ).fetchall()

    settings = dict(rows)
    palette = settings.get(THEME_PALETTE_SETTING, DEFAULT_THEME_PALETTE)
    mode = settings.get(THEME_MODE_SETTING)

    if palette == "noturno":
        palette = DEFAULT_THEME_PALETTE
        mode = mode or "dark"
    if palette not in THEME_PALETTES:
        palette = DEFAULT_THEME_PALETTE
    if mode not in THEME_MODES:
        mode = DEFAULT_THEME_MODE

    return palette, mode


def save_theme_preferences(
    database_path: Path, palette: str, mode: str
) -> None:
    if palette not in THEME_PALETTES:
        raise ValueError("Paleta de tema inválida.")
    if mode not in THEME_MODES:
        raise ValueError("Modo de tema inválido.")

    with closing(sqlite3.connect(database_path)) as connection:
        with connection:
            connection.executemany(
                """
                INSERT INTO settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    (THEME_PALETTE_SETTING, palette),
                    (THEME_MODE_SETTING, mode),
                ),
            )
