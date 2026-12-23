import sqlite3
from datetime import date, timedelta

from app import create_app
from app.services.statistics import get_statistics_data
from scripts.create_database import create_database


def make_client(database_path):
    create_database(database_path)
    app = create_app({"TESTING": True, "DATABASE": database_path})
    return app.test_client()


def add_statistics_fixtures(database_path):
    today = date.today()
    yesterday = today - timedelta(days=1)
    connection = sqlite3.connect(database_path)
    connection.executescript(
        f"""
        INSERT INTO works (id, title) VALUES
            (1, 'O Hobbit'),
            (2, 'A jornada'),
            (3, 'Livro desejado');
        INSERT INTO editions (id, work_id, page_count) VALUES
            (1, 1, 100),
            (2, 2, 200),
            (3, 3, 150);
        INSERT INTO authors (id, name) VALUES
            (1, 'Autora Principal'),
            (2, 'Coautor');
        INSERT INTO work_authors (work_id, author_id) VALUES
            (1, 1),
            (1, 2),
            (2, 1);
        INSERT INTO library_books (
            id, edition_id, format, status, current_page, started_at, finished_at
        ) VALUES
            (1, 1, 'physical', 'finished', 100, '{today.isoformat()}', '{today.isoformat()}'),
            (2, 2, 'ebook', 'reading', 35, '{yesterday.isoformat()}', NULL),
            (3, 3, 'physical', 'wishlist', 0, NULL, NULL);
        INSERT INTO reading_logs (library_book_id, page, logged_at) VALUES
            (1, 100, '{today.isoformat()} 12:00:00'),
            (2, 20, '{yesterday.isoformat()} 12:00:00'),
            (2, 35, '{today.isoformat()} 12:00:00');
        """
    )
    connection.commit()
    connection.close()


def test_statistics_page_shows_empty_charts_and_sidebar_link(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")

    response = client.get("/statistics")

    assert response.status_code == 200
    assert b"Estat\xc3\xadsticas" in response.data
    assert b'href="/statistics"' in response.data
    assert b"Distribui\xc3\xa7\xc3\xa3o da estante" in response.data
    assert b"Evolu\xc3\xa7\xc3\xa3o de leitura" in response.data
    assert b"Livros finalizados por m\xc3\xaas" in response.data
    assert b"Autores na biblioteca" in response.data
    assert b"aria-label=\"Distribui\xc3\xa7\xc3\xa3o dos 0 livros" in response.data


def test_statistics_aggregate_pages_statuses_months_and_authors(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    add_statistics_fixtures(database_path)

    statistics = get_statistics_data(database_path, 24)
    response = client.get("/statistics")

    assert statistics["total_books"] == 3
    assert statistics["status_counts"] == {
        "finished": 1,
        "wishlist": 1,
        "reading": 1,
        "dnf": 0,
    }
    assert statistics["pages_read"] == 135
    assert statistics["pages_chart"]["points"][-2]["pages"] == 20
    assert statistics["pages_chart"]["points"][-1]["pages"] == 115
    assert statistics["finished_this_year"] == 1
    assert statistics["monthly_finished"][date.today().month - 1]["count"] == 1
    assert statistics["authors"][0] == {
        "name": "Autora Principal",
        "book_count": 2,
        "width": 100,
    }
    assert response.status_code == 200
    assert b"Total de livros" in response.data
    assert b"P\xc3\xa1ginas lidas" in response.data
    assert b"135" in response.data
    assert b"Autora Principal" in response.data
    assert b"Coautor" in response.data
    assert b"35" in response.data
    assert b"aria-valuenow=\"4\"" in response.data


def test_yearly_goal_can_be_updated_and_invalid_values_are_rejected(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)

    response = client.post("/statistics/goal", data={"yearly_goal": "12"})

    assert response.status_code == 302
    page = client.get("/statistics")
    assert b'value="12"' in page.data
    assert b"Meta anual atualizada." in page.data

    invalid = client.post("/statistics/goal", data={"yearly_goal": "0"})
    assert invalid.status_code == 302
    page = client.get("/statistics")
    assert b"A meta anual deve ser um n\xc3\xbamero inteiro maior que zero." in page.data
    assert b'value="12"' in page.data

    connection = sqlite3.connect(database_path)
    goal = connection.execute(
        "SELECT value FROM settings WHERE key = 'yearly_reading_goal'"
    ).fetchone()[0]
    connection.close()
    assert goal == "12"
