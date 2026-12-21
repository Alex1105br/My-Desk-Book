import argparse
import sqlite3
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "instance" / "my_desk_book.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS works (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    subtitle TEXT,
    description TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS editions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    work_id INTEGER NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    isbn_13 TEXT UNIQUE,
    publisher TEXT,
    published_date TEXT,
    page_count INTEGER CHECK (page_count >= 0),
    language TEXT,
    cover_path TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS authors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS work_authors (
    work_id INTEGER NOT NULL REFERENCES works(id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES authors(id) ON DELETE CASCADE,
    PRIMARY KEY (work_id, author_id)
);

CREATE TABLE IF NOT EXISTS library_books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    edition_id INTEGER NOT NULL REFERENCES editions(id) ON DELETE CASCADE,
    format TEXT NOT NULL CHECK (format IN ('physical', 'ebook', 'audiobook')),
    status TEXT NOT NULL CHECK (status IN ('wishlist', 'reading', 'finished', 'dnf')),
    rating INTEGER CHECK (rating BETWEEN 1 AND 5),
    priority INTEGER,
    reference_price REAL,
    current_page INTEGER NOT NULL DEFAULT 0 CHECK (current_page >= 0),
    started_at DATETIME,
    finished_at DATETIME,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (status != 'reading' OR started_at IS NOT NULL),
    CHECK (status != 'finished' OR finished_at IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS reading_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    library_book_id INTEGER NOT NULL
        REFERENCES library_books(id) ON DELETE CASCADE,
    page INTEGER NOT NULL CHECK (page >= 0),
    logged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT
);

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    library_book_id INTEGER NOT NULL
        REFERENCES library_books(id) ON DELETE CASCADE,
    title TEXT,
    content TEXT NOT NULL,
    page INTEGER CHECK (page >= 0),
    chapter TEXT,
    type TEXT NOT NULL CHECK (type IN ('note', 'quote', 'reflection')),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT
);

CREATE TABLE IF NOT EXISTS note_tags (
    note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (note_id, tag_id)
);

CREATE TABLE IF NOT EXISTS book_status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    library_book_id INTEGER NOT NULL
        REFERENCES library_books(id) ON DELETE CASCADE,
    previous_status TEXT
        CHECK (previous_status IS NULL OR previous_status IN
            ('wishlist', 'reading', 'finished', 'dnf')),
    new_status TEXT NOT NULL CHECK (new_status IN
        ('wishlist', 'reading', 'finished', 'dnf')),
    changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    value TEXT NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_editions_work ON editions(work_id);
CREATE INDEX IF NOT EXISTS idx_editions_isbn ON editions(isbn_13);
CREATE INDEX IF NOT EXISTS idx_books_status ON library_books(status);
CREATE INDEX IF NOT EXISTS idx_books_edition ON library_books(edition_id);
CREATE INDEX IF NOT EXISTS idx_books_format ON library_books(format);
CREATE INDEX IF NOT EXISTS idx_reading_logs_book_date
    ON reading_logs(library_book_id, logged_at);
CREATE INDEX IF NOT EXISTS idx_notes_book ON notes(library_book_id);
CREATE INDEX IF NOT EXISTS idx_notes_type ON notes(type);
CREATE INDEX IF NOT EXISTS idx_note_tags_tag ON note_tags(tag_id);
CREATE INDEX IF NOT EXISTS idx_status_history_book
    ON book_status_history(library_book_id, changed_at);

CREATE TRIGGER IF NOT EXISTS check_library_book_page_on_insert
BEFORE INSERT ON library_books
WHEN (
    SELECT page_count FROM editions WHERE id = NEW.edition_id
) IS NOT NULL
AND NEW.current_page > (
    SELECT page_count FROM editions WHERE id = NEW.edition_id
)
BEGIN
    SELECT RAISE(ABORT, 'current_page exceeds edition page_count');
END;

CREATE TRIGGER IF NOT EXISTS check_library_book_page_on_update
BEFORE UPDATE OF edition_id, current_page ON library_books
WHEN (
    SELECT page_count FROM editions WHERE id = NEW.edition_id
) IS NOT NULL
AND NEW.current_page > (
    SELECT page_count FROM editions WHERE id = NEW.edition_id
)
BEGIN
    SELECT RAISE(ABORT, 'current_page exceeds edition page_count');
END;

CREATE TRIGGER IF NOT EXISTS check_reading_log_page_on_insert
BEFORE INSERT ON reading_logs
WHEN (
    SELECT editions.page_count
    FROM library_books
    JOIN editions ON editions.id = library_books.edition_id
    WHERE library_books.id = NEW.library_book_id
) IS NOT NULL
AND NEW.page > (
    SELECT editions.page_count
    FROM library_books
    JOIN editions ON editions.id = library_books.edition_id
    WHERE library_books.id = NEW.library_book_id
)
BEGIN
    SELECT RAISE(ABORT, 'reading log page exceeds edition page_count');
END;

CREATE TRIGGER IF NOT EXISTS check_reading_log_page_on_update
BEFORE UPDATE OF library_book_id, page ON reading_logs
WHEN (
    SELECT editions.page_count
    FROM library_books
    JOIN editions ON editions.id = library_books.edition_id
    WHERE library_books.id = NEW.library_book_id
) IS NOT NULL
AND NEW.page > (
    SELECT editions.page_count
    FROM library_books
    JOIN editions ON editions.id = library_books.edition_id
    WHERE library_books.id = NEW.library_book_id
)
BEGIN
    SELECT RAISE(ABORT, 'reading log page exceeds edition page_count');
END;
"""


def create_database(database_path: Path = DEFAULT_DATABASE_PATH) -> Path:
    """Create the database and all tables without deleting existing data."""
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(f"BEGIN;\n{SCHEMA}\nCOMMIT;")
    finally:
        connection.close()

    return database_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cria o banco SQLite do My Desk Book."
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=DEFAULT_DATABASE_PATH,
        help=f"Caminho do arquivo SQLite (padrão: {DEFAULT_DATABASE_PATH})",
    )
    args = parser.parse_args()

    database_path = create_database(args.database)
    print(f"Banco de dados criado em: {database_path}")


if __name__ == "__main__":
    main()
