import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


BOOK_QUERY = """
    SELECT
        library_books.id,
        library_books.edition_id,
        library_books.format,
        library_books.status,
        library_books.rating,
        library_books.priority,
        library_books.reference_price,
        library_books.current_page,
        library_books.started_at,
        library_books.finished_at,
        library_books.created_at,
        library_books.updated_at,
        works.id AS work_id,
        works.title,
        works.subtitle,
        works.description,
        editions.isbn_13,
        editions.publisher,
        editions.published_date,
        editions.page_count,
        editions.language,
        editions.cover_path,
        GROUP_CONCAT(DISTINCT authors.name) AS authors
    FROM library_books
    JOIN editions ON editions.id = library_books.edition_id
    JOIN works ON works.id = editions.work_id
    LEFT JOIN work_authors ON work_authors.work_id = works.id
    LEFT JOIN authors ON authors.id = work_authors.author_id
"""

SORT_ORDERS = {
    "recent": "library_books.created_at DESC, library_books.id DESC",
    "title": "works.title COLLATE NOCASE ASC, library_books.id ASC",
    "rating": "library_books.rating DESC, works.title COLLATE NOCASE ASC",
}


def progress_percent(current_page: int, page_count: int | None) -> float:
    if not page_count:
        return 0.0
    return round(min(current_page * 100 / page_count, 100), 1)


def _connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _status_timestamps(
    status: str, previous: sqlite3.Row | None = None
) -> tuple[str | None, str | None]:
    started_at = previous["started_at"] if previous else None
    finished_at = previous["finished_at"] if previous else None
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    if status == "wishlist":
        return None, None
    if status == "reading":
        return started_at or now, None
    if status == "finished":
        return started_at or now, finished_at or now
    return started_at, None


def _replace_authors(
    connection: sqlite3.Connection, work_id: int, authors: list[str]
) -> None:
    connection.execute("DELETE FROM work_authors WHERE work_id = ?", (work_id,))
    for name in authors:
        author = connection.execute(
            "SELECT id FROM authors WHERE name = ? COLLATE NOCASE LIMIT 1",
            (name,),
        ).fetchone()
        if author is None:
            cursor = connection.execute(
                "INSERT INTO authors (name) VALUES (?)", (name,)
            )
            author_id = cursor.lastrowid
        else:
            author_id = author["id"]
        connection.execute(
            "INSERT INTO work_authors (work_id, author_id) VALUES (?, ?)",
            (work_id, author_id),
        )
    _delete_unused_authors(connection)


def _delete_unused_authors(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        DELETE FROM authors
        WHERE NOT EXISTS (
            SELECT 1 FROM work_authors
            WHERE work_authors.author_id = authors.id
        )
        """
    )


def list_books(
    database_path: Path, search: str, status: str, sort: str
) -> list[dict]:
    search_pattern = f"%{search}%"
    query = (
        BOOK_QUERY
        + """
        WHERE (? = '' OR works.title LIKE ? OR EXISTS (
            SELECT 1
            FROM work_authors AS search_work_authors
            JOIN authors AS search_authors
                ON search_authors.id = search_work_authors.author_id
            WHERE search_work_authors.work_id = works.id
                AND search_authors.name LIKE ?
        ))
        AND (? = '' OR library_books.status = ?)
        GROUP BY library_books.id
        ORDER BY """
        + SORT_ORDERS[sort]
    )
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            query,
            (search, search_pattern, search_pattern, status, status),
        ).fetchall()

    books = []
    for row in rows:
        book = dict(row)
        book["progress"] = progress_percent(
            book["current_page"], book["page_count"]
        )
        books.append(book)
    return books


def get_book(database_path: Path, book_id: int) -> dict | None:
    with closing(_connect(database_path)) as connection:
        row = connection.execute(
            BOOK_QUERY + " WHERE library_books.id = ? GROUP BY library_books.id",
            (book_id,),
        ).fetchone()
    if row is None:
        return None
    book = dict(row)
    book["progress"] = progress_percent(book["current_page"], book["page_count"])
    return book


def get_status_history(database_path: Path, book_id: int) -> list[dict]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT previous_status, new_status, changed_at
            FROM book_status_history
            WHERE library_book_id = ?
            ORDER BY changed_at DESC, id DESC
            """,
            (book_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_reading_logs(database_path: Path, book_id: int) -> list[dict]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                page,
                note,
                logged_at,
                strftime('%d/%m/%Y', logged_at) AS logged_date,
                CASE
                    WHEN page > COALESCE(previous_page, 0)
                    THEN page - COALESCE(previous_page, 0)
                    ELSE 0
                END AS pages_advanced
            FROM (
                SELECT
                    id,
                    page,
                    note,
                    logged_at,
                    LAG(page) OVER (ORDER BY logged_at, id) AS previous_page
                FROM reading_logs
                WHERE library_book_id = ?
            )
            ORDER BY logged_at DESC, id DESC
            """,
            (book_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def create_book(database_path: Path, data: dict) -> int:
    connection = _connect(database_path)
    try:
        with connection:
            work_cursor = connection.execute(
                """
                INSERT INTO works (title, subtitle, description)
                VALUES (?, ?, ?)
                """,
                (data["title"], data["subtitle"], data["description"]),
            )
            work_id = work_cursor.lastrowid
            edition_cursor = connection.execute(
                """
                INSERT INTO editions (
                    work_id, isbn_13, publisher, published_date,
                    page_count, language, cover_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    work_id,
                    data["isbn_13"],
                    data["publisher"],
                    data["published_date"],
                    data["page_count"],
                    data["language"],
                    data.get("cover_path"),
                ),
            )
            edition_id = edition_cursor.lastrowid
            _replace_authors(connection, work_id, data["authors"])

            started_at, finished_at = _status_timestamps(data["status"])
            book_cursor = connection.execute(
                """
                INSERT INTO library_books (
                    edition_id, format, status, rating, priority,
                    reference_price, current_page, started_at, finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    edition_id,
                    data["format"],
                    data["status"],
                    data["rating"],
                    data["priority"],
                    data["reference_price"],
                    data["current_page"],
                    started_at,
                    finished_at,
                ),
            )
            book_id = book_cursor.lastrowid
            connection.execute(
                """
                INSERT INTO book_status_history (
                    library_book_id, previous_status, new_status
                ) VALUES (?, NULL, ?)
                """,
                (book_id, data["status"]),
            )
            if data["current_page"] > 0:
                connection.execute(
                    """
                    INSERT INTO reading_logs (library_book_id, page)
                    VALUES (?, ?)
                    """,
                    (book_id, data["current_page"]),
                )
        return book_id
    finally:
        connection.close()


def update_book(database_path: Path, book_id: int, data: dict) -> bool:
    connection = _connect(database_path)
    try:
        with connection:
            existing = connection.execute(
                """
                SELECT
                    library_books.status,
                    library_books.started_at,
                    library_books.finished_at,
                    library_books.current_page,
                    library_books.edition_id,
                    editions.work_id
                FROM library_books
                JOIN editions ON editions.id = library_books.edition_id
                WHERE library_books.id = ?
                """,
                (book_id,),
            ).fetchone()
            if existing is None:
                return False

            work_id = existing["work_id"]
            connection.execute(
                """
                UPDATE works
                SET title = ?, subtitle = ?, description = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (data["title"], data["subtitle"], data["description"], work_id),
            )
            connection.execute(
                """
                UPDATE editions
                SET isbn_13 = ?, publisher = ?, published_date = ?,
                    page_count = ?, language = ?,
                    cover_path = COALESCE(?, cover_path)
                WHERE id = ?
                """,
                (
                    data["isbn_13"],
                    data["publisher"],
                    data["published_date"],
                    data["page_count"],
                    data["language"],
                    data.get("cover_path"),
                    existing["edition_id"],
                ),
            )
            _replace_authors(connection, work_id, data["authors"])

            started_at, finished_at = _status_timestamps(data["status"], existing)
            connection.execute(
                """
                UPDATE library_books
                SET format = ?, status = ?, rating = ?, priority = ?,
                    reference_price = ?, current_page = ?, started_at = ?,
                    finished_at = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    data["format"],
                    data["status"],
                    data["rating"],
                    data["priority"],
                    data["reference_price"],
                    data["current_page"],
                    started_at,
                    finished_at,
                    book_id,
                ),
            )
            if existing["status"] != data["status"]:
                connection.execute(
                    """
                    INSERT INTO book_status_history (
                        library_book_id, previous_status, new_status
                    ) VALUES (?, ?, ?)
                    """,
                    (book_id, existing["status"], data["status"]),
                )
            if existing["current_page"] != data["current_page"]:
                connection.execute(
                    """
                    INSERT INTO reading_logs (library_book_id, page)
                    VALUES (?, ?)
                    """,
                    (book_id, data["current_page"]),
                )
        return True
    finally:
        connection.close()


def record_reading_progress(
    database_path: Path,
    book_id: int,
    page: int,
    note: str | None = None,
) -> dict | None:
    if page < 0:
        raise ValueError("A página atual não pode ser negativa.")

    connection = _connect(database_path)
    try:
        with connection:
            existing = connection.execute(
                """
                SELECT
                    library_books.status,
                    library_books.rating,
                    library_books.started_at,
                    library_books.finished_at,
                    editions.page_count
                FROM library_books
                JOIN editions ON editions.id = library_books.edition_id
                WHERE library_books.id = ?
                """,
                (book_id,),
            ).fetchone()
            if existing is None:
                return None

            page_count = existing["page_count"]
            if page_count is not None and page > page_count:
                raise ValueError(
                    "A página informada não pode ultrapassar o total de páginas."
                )

            previous_status = existing["status"]
            if page_count and page >= page_count:
                status = "finished"
            elif previous_status in {"wishlist", "dnf"} or (
                previous_status == "finished"
                and page_count is not None
                and page < page_count
            ):
                status = "reading"
            else:
                status = previous_status

            started_at, finished_at = _status_timestamps(status, existing)
            rating = (
                existing["rating"]
                if status == "finished" and previous_status == "finished"
                else None
            )
            connection.execute(
                """
                UPDATE library_books
                SET current_page = ?, status = ?, rating = ?,
                    started_at = ?, finished_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (page, status, rating, started_at, finished_at, book_id),
            )
            connection.execute(
                """
                INSERT INTO reading_logs (library_book_id, page, note)
                VALUES (?, ?, ?)
                """,
                (book_id, page, note),
            )
            if status != previous_status:
                connection.execute(
                    """
                    INSERT INTO book_status_history (
                        library_book_id, previous_status, new_status
                    ) VALUES (?, ?, ?)
                    """,
                    (book_id, previous_status, status),
                )
        return {
            "status": status,
            "completed": status == "finished" and previous_status != "finished",
        }
    finally:
        connection.close()


def change_book_status(
    database_path: Path, book_id: int, status: str
) -> bool:
    connection = _connect(database_path)
    try:
        with connection:
            existing = connection.execute(
                """
                SELECT status, rating, started_at, finished_at
                FROM library_books
                WHERE id = ?
                """,
                (book_id,),
            ).fetchone()
            if existing is None:
                return False
            if existing["status"] == status:
                return True

            started_at, finished_at = _status_timestamps(status, existing)
            connection.execute(
                """
                UPDATE library_books
                SET status = ?, rating = ?, started_at = ?, finished_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    status,
                    existing["rating"] if status == "finished" else None,
                    started_at,
                    finished_at,
                    book_id,
                ),
            )
            connection.execute(
                """
                INSERT INTO book_status_history (
                    library_book_id, previous_status, new_status
                ) VALUES (?, ?, ?)
                """,
                (book_id, existing["status"], status),
            )
        return True
    finally:
        connection.close()


def delete_book(database_path: Path, book_id: int) -> str | None:
    connection = _connect(database_path)
    try:
        with connection:
            book = connection.execute(
                """
                SELECT works.title, editions.id AS edition_id, editions.work_id
                FROM library_books
                JOIN editions ON editions.id = library_books.edition_id
                JOIN works ON works.id = editions.work_id
                WHERE library_books.id = ?
                """,
                (book_id,),
            ).fetchone()
            if book is None:
                return None

            connection.execute("DELETE FROM library_books WHERE id = ?", (book_id,))
            if connection.execute(
                "SELECT 1 FROM library_books WHERE edition_id = ?",
                (book["edition_id"],),
            ).fetchone() is None:
                connection.execute(
                    "DELETE FROM editions WHERE id = ?", (book["edition_id"],)
                )
                if connection.execute(
                    "SELECT 1 FROM editions WHERE work_id = ?",
                    (book["work_id"],),
                ).fetchone() is None:
                    connection.execute(
                        "DELETE FROM works WHERE id = ?", (book["work_id"],)
                    )
                    _delete_unused_authors(connection)
        return book["title"]
    finally:
        connection.close()
