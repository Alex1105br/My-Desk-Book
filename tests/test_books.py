import sqlite3

from app import create_app
from app.routes import books as books_routes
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
    assert b"+ Nova anota\xc3\xa7\xc3\xa3o" in detail.data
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


def test_reading_shelf_has_quick_progress_form_and_active_navigation(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")
    book_id = create_book(client, status="reading")

    response = client.get("/books?status=reading")

    assert response.status_code == 200
    assert (
        b'class="nav-link active" href="/books?status=reading" aria-current="page"'
        in response.data
    )
    assert b'id="global-search"' not in response.data
    assert b'placeholder="Ex.: O Hobbit"' in response.data
    assert (
        b'class="button primary-button" href="/books/search">+ Adicionar livro</a>'
        in response.data
    )
    assert f'action="/books/{book_id}/progress"'.encode() in response.data
    assert b'name="page"' in response.data
    assert b"Atualizar p\xc3\xa1gina" in response.data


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


def test_progress_updates_current_page_and_records_checkpoint_history(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client)

    first = client.post(
        f"/books/{book_id}/progress",
        data={"page": "120", "note": "Terminei o capítulo 5"},
        follow_redirects=True,
    )
    assert first.status_code == 200
    assert b"120 de 310" in first.data
    assert b"38.7%" in first.data
    assert b'data-progress="38.7" style="width: 38.7%"' in first.data
    assert b">Registrar progresso</button>" in first.data
    assert b"Terminei o cap\xc3\xadtulo 5" in first.data

    second = client.post(
        f"/books/{book_id}/progress",
        data={"page": "170", "note": "Comecei o capítulo 6"},
        follow_redirects=True,
    )
    assert second.status_code == 200
    assert b"+50 p\xc3\xa1g." in second.data
    assert b"+120 p\xc3\xa1g." in second.data
    assert b"Comecei o cap\xc3\xadtulo 6" in second.data

    connection = sqlite3.connect(database_path)
    current_page, status = connection.execute(
        "SELECT current_page, status FROM library_books WHERE id = ?",
        (book_id,),
    ).fetchone()
    logs = connection.execute(
        """
        SELECT page, note FROM reading_logs
        WHERE library_book_id = ?
        ORDER BY id
        """,
        (book_id,),
    ).fetchall()
    assert (current_page, status) == (170, "reading")
    assert logs == [
        (120, "Terminei o capítulo 5"),
        (170, "Comecei o capítulo 6"),
    ]
    connection.close()


def test_book_without_page_count_hides_unavailable_percentage(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")
    book_id = create_book(
        client,
        status="reading",
        page_count="",
        current_page="64",
        priority="",
    )

    detail = client.get(f"/books/{book_id}")

    assert detail.status_code == 200
    assert b"P\xc3\xa1gina 64" in detail.data
    assert b"Total de p\xc3\xa1ginas n\xc3\xa3o informado" in detail.data
    assert b"0.0%" not in detail.data
    assert b'role="progressbar"' not in detail.data


def test_progress_validation_rejects_pages_outside_the_book(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client)

    for page, expected_error in (
        ("311", b"A p\xc3\xa1gina atual n\xc3\xa3o pode ultrapassar"),
        ("-1", b"A p\xc3\xa1gina atual n\xc3\xa3o pode ser negativa"),
        ("invalid", b"Informe a p\xc3\xa1gina atual como um n\xc3\xbamero inteiro"),
    ):
        response = client.post(
            f"/books/{book_id}/progress",
            data={"page": page},
            follow_redirects=True,
        )
        assert response.status_code == 200
        assert expected_error in response.data

    connection = sqlite3.connect(database_path)
    assert connection.execute(
        "SELECT current_page FROM library_books WHERE id = ?",
        (book_id,),
    ).fetchone()[0] == 0
    assert connection.execute(
        "SELECT COUNT(*) FROM reading_logs WHERE library_book_id = ?",
        (book_id,),
    ).fetchone()[0] == 0
    connection.close()


def test_reaching_total_pages_finishes_book_and_records_status_history(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client, status="reading", priority="", current_page="0")

    response = client.post(
        f"/books/{book_id}/progress",
        data={"page": "310", "note": "Fim"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"marcado como finalizado" in response.data
    assert b"status-finished" in response.data
    connection = sqlite3.connect(database_path)
    status, current_page, finished_at = connection.execute(
        "SELECT status, current_page, finished_at FROM library_books WHERE id = ?",
        (book_id,),
    ).fetchone()
    history = connection.execute(
        """
        SELECT previous_status, new_status
        FROM book_status_history
        WHERE library_book_id = ?
        ORDER BY id
        """,
        (book_id,),
    ).fetchall()
    assert (status, current_page) == ("finished", 310)
    assert finished_at
    assert history == [(None, "reading"), ("reading", "finished")]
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


def test_catalog_result_requires_confirmation_before_import(tmp_path, monkeypatch):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    search_result = {
        "source": "google",
        "id": "volume-123",
        "title": "O Hobbit",
        "authors": ["J. R. R. Tolkien"],
        "year": "2012",
        "cover_url": "https://books.google.com/cover.jpg",
    }
    metadata = {
        "title": "O Hobbit",
        "authors": ["J. R. R. Tolkien"],
        "isbn_13": "9780547928227",
        "publisher": "HarperCollins",
        "published_date": "2012",
        "page_count": 310,
        "cover_url": "https://books.google.com/cover.jpg",
    }
    monkeypatch.setattr(
        books_routes,
        "search_books",
        lambda *_args: ([search_result], "google", "Open Library sem resultados."),
    )
    monkeypatch.setattr(
        books_routes, "get_google_book", lambda *_args: metadata
    )
    cached_cover = {}

    def cache_cover(cover_url, cover_directory):
        cached_cover["url"] = cover_url
        return "covers/imported-cover.jpg"

    monkeypatch.setattr(books_routes, "cache_cover", cache_cover)

    results = client.get("/books/search?q=O+Hobbit")
    assert results.status_code == 200
    assert b'id="global-search"' not in results.data
    assert b'placeholder="Ex.: O Hobbit"' in results.data
    assert b"Open Library sem resultados." in results.data
    assert b"/books/import/google/volume-123" in results.data
    assert b"https://books.google.com/cover.jpg" in results.data

    preview = client.get("/books/import/google/volume-123")
    assert preview.status_code == 200
    assert b"Confirmar edi\xc3\xa7\xc3\xa3o" in preview.data
    assert b"9780547928227" in preview.data
    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT COUNT(*) FROM library_books").fetchone()[0] == 0
    connection.close()

    response = client.post(
        "/books/import/google/volume-123",
        data=book_form(
            isbn_13="9780547928227",
            cover_url=metadata["cover_url"],
        ),
    )
    assert response.status_code == 302
    assert cached_cover["url"] == metadata["cover_url"]

    connection = sqlite3.connect(database_path)
    stored_cover = connection.execute(
        "SELECT cover_path FROM editions"
    ).fetchone()[0]
    assert stored_cover == "covers/imported-cover.jpg"
    assert connection.execute("SELECT COUNT(*) FROM library_books").fetchone()[0] == 1
    connection.close()


def test_open_library_import_selects_edition_and_uses_default_on_cover_error(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    authors = ["J. R. R. Tolkien"]
    edition = {
        "id": "OL123M",
        "title": "O Hobbit",
        "publisher": "HarperCollins",
        "published_date": "2012",
        "page_count": 310,
        "isbn_13": "9780547928227",
        "language": "por",
        "cover_url": "https://covers.openlibrary.org/b/id/123-L.jpg",
    }
    metadata = {
        **edition,
        "authors": authors,
        "subtitle": "",
        "description": "Uma aventura.",
    }
    selected_edition = {}
    monkeypatch.setattr(
        books_routes,
        "search_books",
        lambda *_args: (
            [
                {
                    "id": "OL456W",
                    "title": "O Hobbit",
                    "authors": authors,
                    "edition_count": 1,
                }
            ],
            "openlibrary",
            None,
        ),
    )
    monkeypatch.setattr(
        books_routes,
        "get_open_library_editions",
        lambda work_id: (
            {"title": "O Hobbit", "description": "Uma aventura."},
            [edition],
        ),
    )

    def get_edition(work_id, edition_id, selected_authors):
        selected_edition.update(
            work_id=work_id, edition_id=edition_id, authors=selected_authors
        )
        return metadata

    monkeypatch.setattr(books_routes, "get_open_library_edition", get_edition)

    def failed_cover_download(*_args):
        raise books_routes.CoverCacheError("Não foi possível baixar a capa.")

    monkeypatch.setattr(books_routes, "cache_cover", failed_cover_download)

    results = client.get("/books/search?q=O+Hobbit")
    assert b"/books/import/openlibrary/works/OL456W/editions" in results.data

    editions = client.get(
        "/books/import/openlibrary/works/OL456W/editions?author=J.+R.+R.+Tolkien"
    )
    assert editions.status_code == 200
    assert b"OL123M" in editions.data

    preview = client.get(
        "/books/import/openlibrary/works/OL456W/editions/OL123M"
        "?author=J.+R.+R.+Tolkien"
    )
    assert preview.status_code == 200
    assert b"Confirmar edi\xc3\xa7\xc3\xa3o" in preview.data
    assert selected_edition == {
        "work_id": "OL456W",
        "edition_id": "OL123M",
        "authors": authors,
    }

    response = client.post(
        "/books/import/openlibrary/works/OL456W/editions/OL123M",
        data=book_form(
            isbn_13="9780547928227",
            description="Uma aventura.",
            cover_url=edition["cover_url"],
        ),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"A capa padr\xc3\xa3o ser\xc3\xa1 exibida" in response.data
    assert b"covers/no-cover.svg" in response.data
    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT cover_path FROM editions").fetchone()[0] is None
    assert connection.execute("SELECT COUNT(*) FROM library_books").fetchone()[0] == 1
    connection.close()


def test_manual_book_can_find_and_save_a_cover(tmp_path, monkeypatch):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    cover_url = "https://covers.openlibrary.org/b/id/123-L.jpg"
    search_calls = []
    monkeypatch.setattr(
        books_routes,
        "search_books",
        lambda query, search_type, api_key: (
            search_calls.append((query, search_type, api_key))
            or (
                [
                    {
                        "title": "O Hobbit",
                        "authors": ["J. R. R. Tolkien"],
                        "cover_url": cover_url,
                    }
                ],
                "openlibrary",
                None,
            )
        ),
    )
    cached_covers = []
    monkeypatch.setattr(
        books_routes,
        "cache_cover",
        lambda url, directory: (
            cached_covers.append(url) or "covers/manual-cover.jpg"
        ),
    )

    lookup = client.post(
        "/books/new",
        data=book_form(title="O Hobbit", isbn_13="", action="lookup_cover"),
    )
    assert lookup.status_code == 200
    assert b"Capa encontrada para" in lookup.data
    assert cover_url.encode() in lookup.data
    assert search_calls == [("O Hobbit", "title", None)]
    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT COUNT(*) FROM library_books").fetchone()[0] == 0
    connection.close()

    response = client.post(
        "/books/new",
        data=book_form(
            title="O Hobbit",
            isbn_13="",
            cover_url=cover_url,
        ),
    )
    assert response.status_code == 302
    assert cached_covers == [cover_url]
    connection = sqlite3.connect(database_path)
    assert (
        connection.execute("SELECT cover_path FROM editions").fetchone()[0]
        == "covers/manual-cover.jpg"
    )
    connection.close()


def test_existing_book_can_update_its_cover_without_losing_it_on_edit(
    tmp_path, monkeypatch
):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client, isbn_13="9780547928227")
    cover_url = "https://books.googleusercontent.com/books/content?id=volume-1"
    monkeypatch.setattr(
        books_routes,
        "search_books",
        lambda *_args: (
            [
                {
                    "title": "O Hobbit",
                    "authors": ["J. R. R. Tolkien"],
                    "cover_url": cover_url,
                }
            ],
            "google",
            None,
        ),
    )
    monkeypatch.setattr(
        books_routes,
        "cache_cover",
        lambda *_args: "covers/existing-book.jpg",
    )

    lookup = client.post(
        f"/books/{book_id}/edit",
        data=book_form(action="lookup_cover"),
    )
    assert lookup.status_code == 200
    assert cover_url.encode() in lookup.data
    connection = sqlite3.connect(database_path)
    assert connection.execute(
        "SELECT cover_path FROM editions"
    ).fetchone()[0] is None
    connection.close()

    updated = client.post(
        f"/books/{book_id}/edit",
        data=book_form(cover_url=cover_url),
    )
    assert updated.status_code == 302
    connection = sqlite3.connect(database_path)
    assert connection.execute(
        "SELECT cover_path FROM editions"
    ).fetchone()[0] == "covers/existing-book.jpg"
    connection.close()

    client.post(
        f"/books/{book_id}/edit",
        data=book_form(title="O Hobbit — edição atualizada"),
    )
    connection = sqlite3.connect(database_path)
    assert connection.execute(
        "SELECT cover_path FROM editions"
    ).fetchone()[0] == "covers/existing-book.jpg"
    connection.close()
