from pathlib import Path
import os
import secrets

from flask import Flask

from app.routes.books import books
from app.routes.home import home
from app.routes.notes import notes


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=PROJECT_ROOT / "instance" / "my_desk_book.db",
        GOOGLE_BOOKS_API_KEY=os.environ.get("GOOGLE_BOOKS_API_KEY"),
        SECRET_KEY=secrets.token_hex(32),
        YEARLY_READING_GOAL=24,
    )
    if test_config is not None:
        app.config.update(test_config)

    app.register_blueprint(home)
    app.register_blueprint(books)
    app.register_blueprint(notes)
    return app
