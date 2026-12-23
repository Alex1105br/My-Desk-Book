import sqlite3

from app import create_app
from scripts.create_database import create_database


def make_client(database_path):
    create_database(database_path)
    app = create_app({"TESTING": True, "DATABASE": database_path})
    return app.test_client()


def test_settings_page_renders_palette_previews_and_current_selection(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")

    response = client.get("/settings")

    assert response.status_code == 200
    assert b'data-palette="salvia"' in response.data
    assert b'data-palette="oceano"' in response.data
    assert b'data-theme-mode="light"' in response.data
    assert b'value="light"' in response.data
    assert b'value="dark"' in response.data
    assert b'value="biblioteca"' in response.data
    assert b'value="sepia"' in response.data
    assert response.data.count(b'class="palette-option"') == 11
    assert b'name="palette"' in response.data


def test_selected_palette_persists_and_applies_across_pages(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")

    response = client.post("/settings", data={"palette": "ameixa"})

    assert response.status_code == 302
    assert b'data-palette="ameixa"' in client.get("/settings").data
    assert b'data-theme-mode="light"' in client.get("/settings").data
    assert b'data-palette="ameixa"' in client.get("/").data
    assert b'data-palette="ameixa"' in client.get("/books").data


def test_dark_mode_and_palette_are_saved_together(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")

    response = client.post(
        "/settings",
        data={"theme_mode": "dark", "palette": "biblioteca"},
    )

    assert response.status_code == 302
    settings = client.get("/settings").data
    dashboard = client.get("/").data
    assert b'data-palette="biblioteca" data-theme-mode="dark"' in settings
    assert b'value="dark"' in settings
    assert b'data-theme-mode="dark"' in dashboard


def test_invalid_palette_does_not_replace_saved_theme(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")
    client.post("/settings", data={"palette": "oceano"})

    response = client.post("/settings", data={"palette": "unknown"})

    assert response.status_code == 302
    assert b'data-palette="oceano"' in client.get("/settings").data


def test_legacy_night_palette_migrates_to_dark_salvia(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO settings (key, value) VALUES ('theme_palette', 'noturno')"
        )

    response = client.get("/settings")

    assert b'data-palette="salvia" data-theme-mode="dark"' in response.data
