from pathlib import Path
import secrets

from flask import Flask

from app.routes.books import books
from app.routes.home import home


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=PROJECT_ROOT / "instance" / "my_desk_book.db",
        SECRET_KEY=secrets.token_hex(32),
        YEARLY_READING_GOAL=24,
    )
    if test_config is not None:
        app.config.update(test_config)

    app.register_blueprint(home)
    app.register_blueprint(books)
    return app
