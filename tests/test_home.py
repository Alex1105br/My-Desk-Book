import sqlite3

from app import create_app
from scripts.create_database import create_database


def make_app(database_path):
    create_database(database_path)
    return create_app({"TESTING": True, "DATABASE": database_path})


def test_dashboard_shows_empty_library(tmp_path):
    app = make_app(tmp_path / "my_desk_book.db")

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"Sua pr\xc3\xb3xima leitura come\xc3\xa7a aqui" in response.data
    assert b"Livros por status" in response.data
    assert b'class="stats-grid"' not in response.data
    assert b"aria-valuenow=\"0\"" in response.data
    assert b'placeholder="Pesquisar"' not in response.data
    assert b'aria-label="Adicionar livro"' not in response.data


def test_dashboard_uses_the_static_brand_logo(tmp_path):
    app = make_app(tmp_path / "my_desk_book.db")
    client = app.test_client()

    response = client.get("/")
    logo = client.get("/static/images/MyDeskBook_logo.png")

    assert b'src="/static/images/MyDeskBook_logo.png"' in response.data
    assert logo.status_code == 200
    assert logo.mimetype == "image/png"


def test_dashboard_displays_current_reading_from_database(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    app = make_app(database_path)
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        INSERT INTO works (id, title) VALUES (1, 'Livro de teste');
        INSERT INTO editions (id, work_id, page_count) VALUES (1, 1, 200);
        INSERT INTO library_books (
            id, edition_id, format, status, current_page, started_at
        ) VALUES (1, 1, 'physical', 'reading', 50, '2026-01-01');
        """
    )
    connection.commit()
    connection.close()

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"Livro de teste" in response.data
    assert b"25.0%" in response.data
    assert b"aria-valuenow=\"25.0\"" in response.data
