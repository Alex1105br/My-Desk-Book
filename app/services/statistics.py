import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path


STATUS_COLORS = {
    "finished": "#1e6f43",
    "wishlist": "#9a5b00",
    "reading": "#1d5e6b",
    "dnf": "#ba1a1a",
}

MONTH_LABELS = (
    "Jan",
    "Fev",
    "Mar",
    "Abr",
    "Mai",
    "Jun",
    "Jul",
    "Ago",
    "Set",
    "Out",
    "Nov",
    "Dez",
)


def _connect(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _yearly_goal(connection: sqlite3.Connection, default_goal: int) -> int:
    setting = connection.execute(
        "SELECT value FROM settings WHERE key = 'yearly_reading_goal'"
    ).fetchone()
    try:
        goal = int(setting["value"]) if setting is not None else int(default_goal)
    except (TypeError, ValueError):
        goal = int(default_goal)
    return max(goal, 1)


def _status_gradient(status_counts: dict[str, int], total_books: int) -> str:
    if not total_books:
        return "conic-gradient(#e2e3e0 0% 100%)"

    stops = []
    offset = 0.0
    for status, color in STATUS_COLORS.items():
        next_offset = offset + status_counts[status] / total_books * 100
        stops.append(f"{color} {offset:.2f}% {next_offset:.2f}%")
        offset = next_offset
    return f"conic-gradient({', '.join(stops)})"


def _pages_chart(
    connection: sqlite3.Connection, today: date
) -> dict:
    start_date = today - timedelta(days=29)
    rows = connection.execute(
        """
        SELECT
            date(logged_at) AS reading_day,
            SUM(
                CASE
                    WHEN page > COALESCE(previous_page, 0)
                    THEN page - COALESCE(previous_page, 0)
                    ELSE 0
                END
            ) AS pages_advanced
        FROM (
            SELECT
                library_book_id,
                page,
                logged_at,
                LAG(page) OVER (
                    PARTITION BY library_book_id ORDER BY logged_at, id
                ) AS previous_page
            FROM reading_logs
        )
        WHERE date(logged_at) BETWEEN ? AND ?
        GROUP BY date(logged_at)
        ORDER BY reading_day
        """,
        (start_date.isoformat(), today.isoformat()),
    ).fetchall()
    pages_by_day = {row["reading_day"]: row["pages_advanced"] for row in rows}

    days = [
        {
            "date": (start_date + timedelta(days=offset)).isoformat(),
            "label": (start_date + timedelta(days=offset)).strftime("%d/%m"),
            "pages": pages_by_day.get(
                (start_date + timedelta(days=offset)).isoformat(), 0
            ),
        }
        for offset in range(30)
    ]
    maximum = max((day["pages"] for day in days), default=0) or 1
    chart_top = 18
    chart_bottom = 190
    chart_left = 54
    chart_right = 626
    chart_height = chart_bottom - chart_top
    chart_width = chart_right - chart_left

    points = []
    for index, day in enumerate(days):
        x = chart_left + index * chart_width / (len(days) - 1)
        y = chart_bottom - day["pages"] / maximum * chart_height
        points.append({**day, "x": round(x, 1), "y": round(y, 1)})

    tick_values = sorted({0, maximum // 2, maximum})
    ticks = [
        {
            "value": value,
            "y": round(chart_bottom - value / maximum * chart_height, 1),
        }
        for value in tick_values
    ]
    return {
        "points": points,
        "polyline": " ".join(f'{point["x"]},{point["y"]}' for point in points),
        "ticks": ticks,
        "labels": [points[index] for index in (0, 14, 29)],
    }


def get_statistics_data(database_path: Path, default_goal: int) -> dict:
    connection = _connect(Path(database_path))
    try:
        today = date.today()
        current_year = today.year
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
            status: counts[status] or 0
            for status in ("finished", "wishlist", "reading", "dnf")
        }
        total_books = counts["total"] or 0

        pages_read = connection.execute(
            """
            SELECT COALESCE(SUM(
                CASE
                    WHEN page > COALESCE(previous_page, 0)
                    THEN page - COALESCE(previous_page, 0)
                    ELSE 0
                END
            ), 0)
            FROM (
                SELECT
                    page,
                    LAG(page) OVER (
                        PARTITION BY library_book_id ORDER BY logged_at, id
                    ) AS previous_page
                FROM reading_logs
            )
            """
        ).fetchone()[0]

        finished_this_year = connection.execute(
            """
            SELECT COUNT(*)
            FROM library_books
            WHERE status = 'finished'
                AND strftime('%Y', finished_at) = ?
            """,
            (str(current_year),),
        ).fetchone()[0]
        yearly_goal = _yearly_goal(connection, default_goal)

        monthly_counts = connection.execute(
            """
            SELECT CAST(strftime('%m', finished_at) AS INTEGER) AS month, COUNT(*) AS total
            FROM library_books
            WHERE status = 'finished'
                AND strftime('%Y', finished_at) = ?
            GROUP BY strftime('%m', finished_at)
            """,
            (str(current_year),),
        ).fetchall()
        monthly_by_number = {row["month"]: row["total"] for row in monthly_counts}
        monthly_finished = [
            {
                "label": label,
                "count": monthly_by_number.get(month, 0),
            }
            for month, label in enumerate(MONTH_LABELS, start=1)
        ]
        maximum_monthly = max(
            (month["count"] for month in monthly_finished), default=0
        )
        for month in monthly_finished:
            month["height"] = (
                round(month["count"] / maximum_monthly * 100)
                if maximum_monthly
                else 0
            )

        author_rows = connection.execute(
            """
            SELECT authors.name, COUNT(DISTINCT library_books.id) AS book_count
            FROM authors
            JOIN work_authors ON work_authors.author_id = authors.id
            JOIN works ON works.id = work_authors.work_id
            JOIN editions ON editions.work_id = works.id
            JOIN library_books ON library_books.edition_id = editions.id
            GROUP BY authors.id, authors.name
            ORDER BY book_count DESC, authors.name COLLATE NOCASE
            LIMIT 8
            """
        ).fetchall()
        authors = [dict(row) for row in author_rows]
        maximum_author = max(
            (author["book_count"] for author in authors), default=0
        )
        for author in authors:
            author["width"] = round(author["book_count"] / maximum_author * 100)

        return {
            "current_year": current_year,
            "total_books": total_books,
            "status_counts": status_counts,
            "pages_read": pages_read,
            "yearly_goal": yearly_goal,
            "finished_this_year": finished_this_year,
            "goal_progress": min(
                round(finished_this_year / yearly_goal * 100), 100
            ),
            "monthly_finished": monthly_finished,
            "authors": authors,
            "pages_chart": _pages_chart(connection, today),
            "chart_gradient": _status_gradient(status_counts, total_books),
        }
    finally:
        connection.close()


def save_yearly_goal(database_path: Path, goal: int) -> None:
    connection = _connect(Path(database_path))
    try:
        with connection:
            connection.execute(
                """
                INSERT INTO settings (key, value)
                VALUES ('yearly_reading_goal', ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (str(goal),),
            )
    finally:
        connection.close()
