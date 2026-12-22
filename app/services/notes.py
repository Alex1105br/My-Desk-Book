import sqlite3
from contextlib import closing
from pathlib import Path


NOTE_QUERY = """
    SELECT
        notes.id,
        notes.library_book_id,
        notes.title,
        notes.content,
        notes.page,
        notes.chapter,
        notes.type,
        notes.created_at,
        notes.updated_at,
        works.title AS book_title,
        editions.page_count
    FROM notes
    JOIN library_books ON library_books.id = notes.library_book_id
    JOIN editions ON editions.id = library_books.edition_id
    JOIN works ON works.id = editions.work_id
"""


def _connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _attach_tags(
    connection: sqlite3.Connection, items: list[dict]
) -> list[dict]:
    if not items:
        return items

    placeholders = ",".join("?" for _ in items)
    rows = connection.execute(
        f"""
        SELECT note_tags.note_id, tags.id, tags.name
        FROM note_tags
        JOIN tags ON tags.id = note_tags.tag_id
        WHERE note_tags.note_id IN ({placeholders})
        ORDER BY tags.name COLLATE NOCASE
        """,
        [item["id"] for item in items],
    ).fetchall()
    tags_by_note: dict[int, list[dict]] = {item["id"]: [] for item in items}
    for row in rows:
        tags_by_note[row["note_id"]].append(
            {"id": row["id"], "name": row["name"]}
        )
    for item in items:
        item["tags"] = tags_by_note[item["id"]]
    return items


def _sync_tags(
    connection: sqlite3.Connection, note_id: int, names: list[str]
) -> None:
    connection.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
    seen: set[str] = set()
    for raw_name in names:
        name = raw_name.strip().lstrip("#").strip()
        key = name.casefold()
        if not name or key in seen:
            continue
        seen.add(key)
        row = connection.execute(
            "SELECT id FROM tags WHERE name = ? COLLATE NOCASE LIMIT 1",
            (name,),
        ).fetchone()
        if row is None:
            cursor = connection.execute(
                "INSERT INTO tags (name) VALUES (?)", (name,)
            )
            tag_id = cursor.lastrowid
        else:
            tag_id = row["id"]
        connection.execute(
            "INSERT INTO note_tags (note_id, tag_id) VALUES (?, ?)",
            (note_id, tag_id),
        )


def list_notes(
    database_path: Path,
    search: str = "",
    book_id: int | None = None,
    tag: str = "",
) -> list[dict]:
    pattern = f"%{search}%"
    query = (
        NOTE_QUERY
        + """
        WHERE (
            ? = ''
            OR COALESCE(notes.title, '') LIKE ?
            OR notes.content LIKE ?
            OR COALESCE(notes.chapter, '') LIKE ?
            OR works.title LIKE ?
            OR EXISTS (
                SELECT 1
                FROM note_tags AS search_note_tags
                JOIN tags AS search_tags
                    ON search_tags.id = search_note_tags.tag_id
                WHERE search_note_tags.note_id = notes.id
                    AND search_tags.name LIKE ?
            )
        )
        AND (? IS NULL OR library_books.id = ?)
        AND (
            ? = ''
            OR EXISTS (
                SELECT 1
                FROM note_tags AS filter_note_tags
                JOIN tags AS filter_tags
                    ON filter_tags.id = filter_note_tags.tag_id
                WHERE filter_note_tags.note_id = notes.id
                    AND filter_tags.name = ? COLLATE NOCASE
            )
        )
        ORDER BY notes.updated_at DESC, notes.id DESC
        """
    )
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            query,
            (
                search,
                pattern,
                pattern,
                pattern,
                pattern,
                pattern,
                book_id,
                book_id,
                tag,
                tag,
            ),
        ).fetchall()
        return _attach_tags(connection, [dict(row) for row in rows])


def get_note(database_path: Path, note_id: int) -> dict | None:
    with closing(_connect(database_path)) as connection:
        row = connection.execute(
            NOTE_QUERY + " WHERE notes.id = ?",
            (note_id,),
        ).fetchone()
        if row is None:
            return None
        items = _attach_tags(connection, [dict(row)])
    return items[0]


def list_tags(database_path: Path) -> list[dict]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT tags.id, tags.name
            FROM tags
            WHERE EXISTS (
                SELECT 1
                FROM note_tags
                WHERE note_tags.tag_id = tags.id
            )
            ORDER BY tags.name COLLATE NOCASE
            """
        ).fetchall()
    return [dict(row) for row in rows]


def create_note(database_path: Path, data: dict) -> int:
    connection = _connect(database_path)
    try:
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO notes (
                    library_book_id, title, content, page, chapter, type
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    data["library_book_id"],
                    data["title"],
                    data["content"],
                    data["page"],
                    data["chapter"],
                    data["type"],
                ),
            )
            note_id = cursor.lastrowid
            _sync_tags(connection, note_id, data["tags"])
        return note_id
    finally:
        connection.close()


def update_note(database_path: Path, note_id: int, data: dict) -> bool:
    connection = _connect(database_path)
    try:
        with connection:
            existing = connection.execute(
                "SELECT id FROM notes WHERE id = ?", (note_id,)
            ).fetchone()
            if existing is None:
                return False
            connection.execute(
                """
                UPDATE notes
                SET library_book_id = ?, title = ?, content = ?, page = ?,
                    chapter = ?, type = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    data["library_book_id"],
                    data["title"],
                    data["content"],
                    data["page"],
                    data["chapter"],
                    data["type"],
                    note_id,
                ),
            )
            _sync_tags(connection, note_id, data["tags"])
        return True
    finally:
        connection.close()


def delete_note(database_path: Path, note_id: int) -> bool:
    connection = _connect(database_path)
    try:
        with connection:
            cursor = connection.execute(
                "DELETE FROM notes WHERE id = ?", (note_id,)
            )
        return cursor.rowcount > 0
    finally:
        connection.close()
