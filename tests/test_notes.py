import sqlite3

from app import create_app
from scripts.create_database import create_database


def make_client(database_path):
    create_database(database_path)
    app = create_app({"TESTING": True, "DATABASE": database_path})
    return app.test_client()


def create_book(client, title="O Hobbit", isbn="9780547928227"):
    response = client.post(
        "/books/new",
        data={
            "title": title,
            "authors": "J. R. R. Tolkien",
            "isbn_13": isbn,
            "page_count": "310",
            "format": "physical",
            "status": "wishlist",
            "current_page": "0",
        },
    )
    assert response.status_code == 302
    return int(response.headers["Location"].rsplit("/", 1)[1])


def create_note(client, book_id, **overrides):
    values = {
        "book_id": str(book_id),
        "title": "A jornada de Bilbo",
        "type": "reflection",
        "content": "Bilbo desenvolve coragem durante a jornada.",
        "page": "45",
        "chapter": "Um grupo inesperado",
        "tags": "#personagens, desenvolvimento, Personagens",
    }
    values.update(overrides)
    return client.post("/notes/new", data=values)


def test_note_creation_shows_on_book_and_saves_multiple_deduplicated_tags(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    book_id = create_book(client)

    response = create_note(client, book_id)
    assert response.status_code == 302
    assert f"book_id={book_id}" in response.headers["Location"]

    detail = client.get(f"/books/{book_id}")
    assert detail.status_code == 200
    assert b"A jornada de Bilbo" in detail.data
    assert b"Bilbo desenvolve coragem" in detail.data
    assert b"#personagens" in detail.data
    assert b"#desenvolvimento" in detail.data

    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 1
    assert connection.execute("SELECT COUNT(*) FROM tags").fetchone()[0] == 2
    assert connection.execute("SELECT COUNT(*) FROM note_tags").fetchone()[0] == 2
    connection.close()


def test_notes_can_be_searched_and_filtered_by_book_or_tag(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")
    hobbit_id = create_book(client)
    second_book_id = create_book(
        client,
        title="A biblioteca da meia-noite",
        isbn="9780000000001",
    )
    create_note(
        client,
        hobbit_id,
        title="Coragem",
        content="Bilbo encara o dragão.",
        tags="aventura",
    )
    create_note(
        client,
        second_book_id,
        title="Escolhas",
        content="Nora reflete sobre suas possibilidades.",
        tags="reflexão",
    )

    searched = client.get("/notes?q=drag%C3%A3o")
    assert b'id="global-search"' not in searched.data
    assert (
        b'placeholder="T\xc3\xadtulo, conte\xc3\xbado, cap\xc3\xadtulo, livro ou tag"'
        in searched.data
    )
    assert b"Coragem" in searched.data
    assert b"Escolhas" not in searched.data

    by_book = client.get(f"/notes?book_id={second_book_id}")
    assert b"Escolhas" in by_book.data
    assert b"Coragem" not in by_book.data

    by_tag = client.get("/notes?tag=aventura")
    assert b"Coragem" in by_tag.data
    assert b"Escolhas" not in by_tag.data


def test_note_can_be_edited_reassigned_and_deleted(tmp_path):
    database_path = tmp_path / "my_desk_book.db"
    client = make_client(database_path)
    original_book_id = create_book(client)
    new_book_id = create_book(
        client,
        title="A biblioteca da meia-noite",
        isbn="9780000000001",
    )
    create_note(client, original_book_id)
    note_id = 1

    updated = client.post(
        f"/notes/{note_id}/edit",
        data={
            "book_id": str(new_book_id),
            "title": "Uma nova reflexão",
            "type": "note",
            "content": "Conteúdo atualizado.",
            "page": "",
            "chapter": "",
            "tags": "novas ideias",
        },
    )
    assert updated.status_code == 302
    assert f"book_id={new_book_id}" in updated.headers["Location"]
    assert (
        "Uma nova reflexão".encode()
        in client.get(f"/books/{new_book_id}").data
    )

    deleted = client.post(f"/notes/{note_id}/delete")
    assert deleted.status_code == 302
    connection = sqlite3.connect(database_path)
    assert connection.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 0
    assert connection.execute("SELECT COUNT(*) FROM note_tags").fetchone()[0] == 0
    connection.close()


def test_note_validation_rejects_pages_beyond_the_books_page_count(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")
    book_id = create_book(client)

    response = create_note(client, book_id, page="311")

    assert response.status_code == 200
    assert (
        "A página não pode ultrapassar o total de páginas do livro.".encode()
        in response.data
    )


def test_note_form_explains_that_a_book_is_required(tmp_path):
    client = make_client(tmp_path / "my_desk_book.db")

    response = client.get("/notes/new")

    assert response.status_code == 200
    assert b"Adicione um livro primeiro" in response.data
    assert b"disabled" in response.data
