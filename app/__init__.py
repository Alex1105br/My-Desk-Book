from pathlib import Path
import os
import secrets

from flask import Flask, request

from app.routes.books import books
from app.routes.home import _get_dashboard_data, home
from app.routes.notes import notes
from app.services.preferences import get_theme_preferences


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

    @app.context_processor
    def navigation_context() -> dict:
        endpoint = request.endpoint or ""
        if not endpoint.startswith(("books.", "notes.")) and endpoint != "home.settings":
            return {}

        data = _get_dashboard_data("")
        active_nav = "notes" if endpoint.startswith("notes.") else "library"
        if endpoint == "home.settings":
            active_nav = "settings"
        status = request.args.get("status", "")
        if endpoint == "books.index" and status in data["status_counts"]:
            active_nav = status

        return {
            "active_nav": active_nav,
            "current_year": data["current_year"],
            "total_books": data["total_books"],
            "status_counts": data["status_counts"],
            "finished_this_year": data["finished_this_year"],
            "yearly_goal": data["yearly_goal"],
            "goal_progress": data["goal_progress"],
        }

    @app.context_processor
    def theme_context() -> dict:
        selected_palette, theme_mode = get_theme_preferences(
            Path(app.config["DATABASE"])
        )
        return {
            "selected_palette": selected_palette,
            "theme_mode": theme_mode,
        }

    return app
