import sqlite3
from datetime import date
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.services.books import progress_percent
from app.services.preferences import (
    PALETTE_SWATCHES,
    THEME_PALETTES,
    THEME_MODES,
    get_theme_preferences,
    save_theme_preferences,
)
from app.services.statistics import get_statistics_data, save_yearly_goal


home = Blueprint("home", __name__)

STATUS_LABELS = {
    "finished": ("Finalizados", "#1e6f43"),
    "wishlist": ("Quero ler", "#9a5b00"),
    "reading": ("Lendo", "#1d5e6b"),
    "dnf": ("Abandonados", "#ba1a1a"),
}


def _get_dashboard_data(search: str) -> dict:
    connection = sqlite3.connect(current_app.config["DATABASE"])
    connection.row_factory = sqlite3.Row

    try:
        current_year = date.today().year
        counts = connection.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(status = 'reading') AS reading,
                SUM(status = 'finished') AS finished,
                SUM(status = 'wishlist') AS wishlist,
                SUM(status = 'dnf') AS dnf
            FROM library_books
            """
        ).fetchone()
        status_counts = {
            status: counts[status] or 0 for status in STATUS_LABELS
        }
        total_books = counts["total"] or 0

        pages_this_year = connection.execute(
            """
            SELECT COALESCE(SUM(
                CASE
                    WHEN previous_page IS NULL THEN page
                    WHEN page > previous_page THEN page - previous_page
                    ELSE 0
                END
            ), 0)
            FROM (
                SELECT
                    page,
                    LAG(page) OVER (
                        PARTITION BY library_book_id ORDER BY logged_at, id
                    ) AS previous_page,
                    logged_at
                FROM reading_logs
            )
            WHERE strftime('%Y', logged_at) = ?
            """,
            (str(current_year),),
        ).fetchone()[0]

        goal_setting = connection.execute(
            "SELECT value FROM settings WHERE key = 'yearly_reading_goal'"
        ).fetchone()
        try:
            yearly_goal = int(
                goal_setting["value"]
                if goal_setting is not None
                else current_app.config["YEARLY_READING_GOAL"]
            )
        except (TypeError, ValueError):
            yearly_goal = current_app.config["YEARLY_READING_GOAL"]
        yearly_goal = max(yearly_goal, 1)

        finished_this_year = connection.execute(
            """
            SELECT COUNT(*)
            FROM library_books
            WHERE status = 'finished'
                AND strftime('%Y', finished_at) = ?
            """,
            (str(current_year),),
        ).fetchone()[0]

        search_pattern = f"%{search}%"
        reading_books = connection.execute(
            """
            SELECT
                library_books.id,
                works.title,
                editions.page_count,
                library_books.current_page,
                library_books.format,
                editions.cover_path,
                GROUP_CONCAT(DISTINCT authors.name) AS authors,
                (
                    SELECT logged_at
                    FROM reading_logs
                    WHERE reading_logs.library_book_id = library_books.id
                    ORDER BY logged_at DESC, id DESC
                    LIMIT 1
                ) AS last_logged_at
            FROM library_books
            JOIN editions ON editions.id = library_books.edition_id
            JOIN works ON works.id = editions.work_id
            LEFT JOIN work_authors ON work_authors.work_id = works.id
            LEFT JOIN authors ON authors.id = work_authors.author_id
            WHERE library_books.status = 'reading'
                AND (
                    ? = ''
                    OR works.title LIKE ?
                    OR EXISTS (
                        SELECT 1
                        FROM work_authors AS search_work_authors
                        JOIN authors AS search_authors
                            ON search_authors.id = search_work_authors.author_id
                        WHERE search_work_authors.work_id = works.id
                            AND search_authors.name LIKE ?
                    )
                )
            GROUP BY library_books.id
            ORDER BY library_books.updated_at DESC, library_books.id DESC
            LIMIT 5
            """,
            (search, search_pattern, search_pattern),
        ).fetchall()
        reading_books = [
            {
                **dict(book),
                "progress": progress_percent(
                    book["current_page"], book["page_count"]
                ),
            }
            for book in reading_books
        ]

        recent_activity = connection.execute(
            """
            SELECT works.title, reading_logs.page, reading_logs.logged_at
            FROM reading_logs
            JOIN library_books
                ON library_books.id = reading_logs.library_book_id
            JOIN editions ON editions.id = library_books.edition_id
            JOIN works ON works.id = editions.work_id
            ORDER BY reading_logs.logged_at DESC, reading_logs.id DESC
            LIMIT 3
            """
        ).fetchall()

        chart_stops = []
        offset = 0.0
        if total_books:
            for status, (_, color) in STATUS_LABELS.items():
                next_offset = offset + status_counts[status] / total_books * 100
                chart_stops.append(
                    f"{color} {offset:.2f}% {next_offset:.2f}%"
                )
                offset = next_offset
        chart_gradient = (
            f"conic-gradient({', '.join(chart_stops)})"
            if chart_stops
            else "conic-gradient(#e2e3e0 0% 100%)"
        )

        return {
            "current_year": current_year,
            "total_books": total_books,
            "status_counts": status_counts,
            "status_labels": STATUS_LABELS,
            "pages_this_year": pages_this_year,
            "yearly_goal": yearly_goal,
            "finished_this_year": finished_this_year,
            "goal_progress": min(round(finished_this_year / yearly_goal * 100), 100),
            "reading_books": reading_books,
            "recent_activity": recent_activity,
            "chart_gradient": chart_gradient,
            "search": search,
        }
    finally:
        connection.close()


@home.get("/")
def dashboard():
    search = request.args.get("q", "").strip()
    return render_template(
        "home.html",
        **_get_dashboard_data(search),
        active_nav="home",
    )


@home.get("/statistics")
def statistics():
    data = get_statistics_data(
        Path(current_app.config["DATABASE"]),
        current_app.config["YEARLY_READING_GOAL"],
    )
    return render_template(
        "statistics.html",
        **data,
        active_nav="statistics",
        status_labels=STATUS_LABELS,
    )


@home.route("/settings", methods=["GET", "POST"])
def settings():
    database_path = Path(current_app.config["DATABASE"])
    selected_palette, theme_mode = get_theme_preferences(database_path)
    if request.method == "POST":
        palette = request.form.get("palette", "")
        mode = request.form.get("theme_mode", theme_mode)
        if palette not in THEME_PALETTES or mode not in THEME_MODES:
            flash("Selecione um modo e uma paleta válidos.", "error")
            return redirect(url_for("home.settings"))

        save_theme_preferences(database_path, palette, mode)
        flash("Tema atualizado.", "success")
        return redirect(url_for("home.settings"))

    return render_template(
        "settings.html",
        palettes=THEME_PALETTES,
        theme_modes=THEME_MODES,
        selected_palette=selected_palette,
        theme_mode=theme_mode,
        palette_swatches=PALETTE_SWATCHES,
        active_nav="settings",
    )


@home.post("/statistics/goal")
def update_yearly_goal():
    raw_goal = request.form.get("yearly_goal", "").strip()
    try:
        goal = int(raw_goal)
    except ValueError:
        goal = 0
    if goal < 1:
        flash("A meta anual deve ser um número inteiro maior que zero.", "error")
        return redirect(url_for("home.statistics", _anchor="yearly-goal"))

    save_yearly_goal(Path(current_app.config["DATABASE"]), goal)
    flash("Meta anual atualizada.", "success")
    return redirect(url_for("home.statistics", _anchor="yearly-goal"))
