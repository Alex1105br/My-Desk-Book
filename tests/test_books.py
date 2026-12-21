import sqlite3

from app import create_app
from scripts.create_database import create_database


def make_client(database_path):
    create_database(database_path)
    app = create_app({"TESTING": True, "DATABASE": database_path})
    return app.test_client()


def book_form(**overrides):
    values = {
        "title": "O Hobbit",
        "subtitle": "",
        "authors": "J. R. R. Tolkien",
        "description": "Uma aventura pela Terra-média.",
        "isbn_13": "978-0547928227",
        "publisher": "HarperCollins",
        "published_date": "2012",
        "page_count": "310",
        "language": "Português",
        "format": "physical",
        "status": "wishlist",
        "rating": "",
        "priority": "1",
        "reference_price": "39,90",
        "current_page": "0",
    }
    values.update(overrides)
    return values


def create_book(client, **overrides):
    response = client.post("/books/new", data=book_form(**overrides))
    assert response.status_code == 302
    return int(response.headers["Location"].rsplit("/", 1)[1])


def test_book_can_be_created_and_viewed(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)

    assert client.get("/books/new").status_code == 200
    book_id = create_book(client)
    detail = client.get(f"/books/{book_id}")
    assert detail.status_code == 200
    assert b"O Hobbit" in detail.data
    assert b"J. R. R. Tolkien" in detail.data
    assert b"9780547928227" in detail.data
    assert client.get(f"/books/{book_id}/edit").status_code == 200


def test_shelf_filters_and_sorts_books(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")
    create_book(client)
    create_book(
        client,
        title="A biblioteca da meia-noite",
        authors="Matt Haig",
        isbn_13="9780000000001",
    )
    create_book(
        client,
        title="Livro em andamento",
        authors="Outra pessoa",
        isbn_13="9780000000002",
        status="reading",
    )

    filtered = client.get("/books?status=wishlist&q=Tolkien&sort=title")
    assert filtered.status_code == 200
    assert b"O Hobbit" in filtered.data
    assert b"A biblioteca da meia-noite" not in filtered.data
    assert client.get("/books?status=invalid").status_code == 400

    sorted_books = client.get("/books?status=wishlist&sort=title")
    assert sorted_books.data.index(b'href="/books/2"') < sorted_books.data.index(
        b'href="/books/1"'
    )


def test_book_metadata_and_rating_can_be_updated(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client)

    updated = client.post(
        f"/books/{book_id}/edit",
        data=book_form(
            title="O Hobbit — edição revisada",
            authors="J. R. R. Tolkien, Christopher Tolkien",
            status="finished",
            rating="5",
            priority="",
            current_page="310",
        ),
    )
    assert updated.status_code == 302
    detail = client.get(f"/books/{book_id}")
    assert b"edi\xc3\xa7\xc3\xa3o revisada" in detail.data
    assert b"Christopher Tolkien" in detail.data
    assert b"5 de 5 estrelas" in detail.data

    connection = sqlite3.connect(database_path)
    status_history = connection.execute(
        """
        SELECT previous_status, new_status
        FROM book_status_history
        WHERE library_book_id = ?
        ORDER BY id
        """,
        (book_id,),
    ).fetchall()
    assert status_history == [(None, "wishlist"), ("wishlist", "finished")]
    connection.close()


def test_book_deletion_removes_dependent_records(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client)
    connection = sqlite3.connect(database_path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(
        "INSERT INTO reading_logs (library_book_id, page) VALUES (?, 10)",
        (book_id,),
    )
    connection.execute(
        "INSERT INTO notes (library_book_id, content, type) VALUES (?, ?, 'note')",
        (book_id, "Anotação de teste"),
    )
    connection.commit()
    connection.close()

    deleted = client.post(f"/books/{book_id}/delete")
    assert deleted.status_code == 302
    assert client.get(f"/books/{book_id}").status_code == 404
    connection = sqlite3.connect(database_path)
    for table in ("library_books", "reading_logs", "notes", "book_status_history"):
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    for table in ("works", "editions", "authors"):
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    connection.close()


def test_invalid_progress_is_rejected_without_saving(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)

    invalid = client.post(
        "/books/new",
        data=book_form(page_count="100", current_page="120"),
    )
    assert invalid.status_code == 200
    assert b"A p\xc3\xa1gina atual n\xc3\xa3o pode ultrapassar" in invalid.data
    shelf = client.get("/books")
    assert shelf.status_code == 200
    assert b"Sua estante est\xc3\xa1 vazia" in shelf.data
    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT COUNT(*) FROM works").fetchone()[0] == 0
    connection.close()


def test_status_change_updates_history_and_start_date(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client)

    changed = client.post(f"/books/{book_id}/status", data={"status": "reading"})
    assert changed.status_code == 302
    detail = client.get(f"/books/{book_id}")
    assert b"status-reading" in detail.data
    assert b"P\xc3\xa1gina 0 de 310" in detail.data

    connection = sqlite3.connect(database_path)
    status_history = connection.execute(
        """
        SELECT previous_status, new_status
        FROM book_status_history
        WHERE library_book_id = ?
        ORDER BY id
        """,
        (book_id,),
    ).fetchall()
    assert status_history == [(None, "wishlist"), ("wishlist", "reading")]
    started_at = connection.execute(
        "SELECT started_at FROM library_books WHERE id = ?",
        (book_id,),
    ).fetchone()[0]
    assert started_at
    connection.close()


def test_duplicate_isbn_is_reported_without_partial_save(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)

    create_book(client)
    response = client.post(
        "/books/new",
        data=book_form(title="Outro livro"),
    )

    assert response.status_code == 200
    assert b"J\xc3\xa1 existe um livro cadastrado com esse ISBN" in response.data
    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT COUNT(*) FROM works").fetchone()[0] == 1
    connection.close()


def test_changing_finished_book_status_clears_its_rating(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(
        client,
        status="finished",
        rating="4",
        priority="",
        current_page="310",
    )

    response = client.post(
        f"/books/{book_id}/edit",
        data=book_form(
            rating="4",
            status="reading",
            priority="",
            current_page="100",
        ),
    )

    assert response.status_code == 302
    connection = sqlite3.connect(database_path)
    status, rating = connection.execute(
        "SELECT status, rating FROM library_books WHERE id = ?",
        (book_id,),
    ).fetchone()
    assert (status, rating) == ("reading", None)
    connection.close()
