import re
import sqlite3
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.services.books import (
    SORT_ORDERS,
    change_book_status,
    create_book,
    delete_book,
    get_book,
    get_reading_logs,
    get_status_history,
    list_books,
    record_reading_progress,
    update_book,
)
from app.services.book_catalog import (
    CatalogApiError,
    CoverCacheError,
    cache_cover,
    get_google_book,
    get_open_library_edition,
    get_open_library_editions,
    search_books,
)
from app.services.notes import list_notes


books = Blueprint("books", __name__, url_prefix="/books")

STATUS_LABELS = {
    "wishlist": "Quero ler",
    "reading": "Lendo",
    "finished": "Finalizado",
    "dnf": "Abandonado",
}
FORMAT_LABELS = {
    "physical": "Físico",
    "ebook": "E-book",
    "audiobook": "Audiolivro",
}
MAX_READING_NOTE_LENGTH = 1000

FORM_DEFAULTS = {
    "title": "",
    "subtitle": "",
    "authors": "",
    "description": "",
    "isbn_13": "",
    "publisher": "",
    "published_date": "",
    "page_count": "",
    "language": "",
    "format": "physical",
    "status": "wishlist",
    "rating": "",
    "priority": "",
    "reference_price": "",
    "current_page": "0",
    "cover_url": "",
}


def _database_path() -> Path:
    return Path(current_app.config["DATABASE"])


def _form_values() -> dict[str, str]:
    return {
        key: request.form.get(key, "").strip()
        for key in FORM_DEFAULTS
    }


def _book_form_values(book: dict) -> dict[str, str]:
    return {
        "title": book["title"] or "",
        "subtitle": book["subtitle"] or "",
        "authors": book["authors"] or "",
        "description": book["description"] or "",
        "isbn_13": book["isbn_13"] or "",
        "publisher": book["publisher"] or "",
        "published_date": book["published_date"] or "",
        "page_count": (
            "" if book["page_count"] is None else str(book["page_count"])
        ),
        "language": book["language"] or "",
        "format": book["format"],
        "status": book["status"],
        "rating": str(book["rating"] or ""),
        "priority": "" if book["priority"] is None else str(book["priority"]),
        "reference_price": (
            "" if book["reference_price"] is None else str(book["reference_price"])
        ),
        "current_page": str(book["current_page"]),
        "cover_url": "",
    }


def _optional_integer(
    raw_value: str, field_label: str, errors: list[str], minimum: int = 0
) -> int | None:
    if not raw_value:
        return None
    try:
        value = int(raw_value)
    except ValueError:
        errors.append(f"{field_label} deve ser um número inteiro.")
        return None
    if value < minimum:
        errors.append(f"{field_label} deve ser maior ou igual a {minimum}.")
        return None
    return value


def _validate_form(values: dict[str, str]) -> tuple[dict | None, list[str]]:
    errors = []
    title = values["title"]
    if not title:
        errors.append("Informe o título do livro.")

    status = values["status"]
    if status not in STATUS_LABELS:
        errors.append("Selecione um estado de leitura válido.")
    book_format = values["format"]
    if book_format not in FORMAT_LABELS:
        errors.append("Selecione um formato válido.")

    isbn = re.sub(r"[\s-]", "", values["isbn_13"])
    if isbn and (not isbn.isdigit() or len(isbn) != 13):
        errors.append("O ISBN deve conter 13 dígitos.")

    page_count = _optional_integer(
        values["page_count"], "O total de páginas", errors
    )
    current_page = _optional_integer(
        values["current_page"], "A página atual", errors
    )
    if current_page is None and not values["current_page"]:
        current_page = 0
    if page_count is not None and current_page is not None:
        if current_page > page_count:
            errors.append("A página atual não pode ultrapassar o total de páginas.")

    rating = None
    if status == "finished":
        rating = _optional_integer(values["rating"], "A avaliação", errors, minimum=1)
        if rating is not None and rating > 5:
            errors.append("A avaliação deve estar entre 1 e 5 estrelas.")

    priority = _optional_integer(values["priority"], "A prioridade", errors)
    reference_price = None
    if values["reference_price"]:
        try:
            price = Decimal(values["reference_price"].replace(",", "."))
            if not price.is_finite() or price < 0:
                raise InvalidOperation
            reference_price = float(price)
        except InvalidOperation:
            errors.append("Informe um preço de referência válido e não negativo.")

    if errors:
        return None, errors

    authors = []
    author_keys = set()
    for raw_author in values["authors"].split(","):
        name = raw_author.strip()
        key = name.casefold()
        if name and key not in author_keys:
            authors.append(name)
            author_keys.add(key)

    data = {
        "title": title,
        "subtitle": values["subtitle"] or None,
        "authors": authors,
        "description": values["description"] or None,
        "isbn_13": isbn or None,
        "publisher": values["publisher"] or None,
        "published_date": values["published_date"] or None,
        "page_count": page_count,
        "language": values["language"] or None,
        "format": book_format,
        "status": status,
        "rating": rating,
        "priority": priority if status == "wishlist" else None,
        "reference_price": reference_price,
        "current_page": current_page or 0,
    }
    return data, []


def _render_form(
    values: dict[str, str],
    errors: list[str],
    *,
    book_id: int | None = None,
    imported: bool = False,
    catalog_provider: str | None = None,
    existing_cover_path: str | None = None,
    cover_lookup_message: str | None = None,
    cover_lookup_error: bool = False,
    cover_candidate: dict | None = None,
):
    return render_template(
        "books/form.html",
        values=values,
        errors=errors,
        book_id=book_id,
        imported=imported,
        catalog_provider=catalog_provider,
        existing_cover_path=existing_cover_path,
        cover_lookup_message=cover_lookup_message,
        cover_lookup_error=cover_lookup_error,
        cover_candidate=cover_candidate,
        status_labels=STATUS_LABELS,
        format_labels=FORMAT_LABELS,
    )


def _save_form_values(
    values: dict[str, str],
    book_id: int | None = None,
    *,
    imported: bool = False,
    catalog_provider: str | None = None,
    existing_cover_path: str | None = None,
):
    data, errors = _validate_form(values)
    if errors:
        return _render_form(
            values,
            errors,
            book_id=book_id,
            imported=imported,
            catalog_provider=catalog_provider,
            existing_cover_path=existing_cover_path,
        )

    cover_error = None
    try:
        if values["cover_url"]:
            try:
                data["cover_path"] = cache_cover(
                    values["cover_url"],
                    Path(current_app.static_folder) / "covers",
                )
            except CoverCacheError as error:
                cover_error = str(error)

        if book_id is None:
            data.setdefault("cover_path", None)
            saved_id = create_book(_database_path(), data)
        else:
            if not update_book(_database_path(), book_id, data):
                abort(404)
            saved_id = book_id
    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed: editions.isbn_13" not in str(error):
            raise
        errors.append("Já existe um livro cadastrado com esse ISBN.")
        return _render_form(
            values,
            errors,
            book_id=book_id,
            imported=imported,
            catalog_provider=catalog_provider,
            existing_cover_path=existing_cover_path,
        )

    flash("Livro cadastrado com sucesso." if book_id is None else "Livro atualizado.", "success")
    if cover_error:
        fallback = (
            "A capa atual será mantida."
            if existing_cover_path
            else "A capa padrão será exibida."
        )
        flash(f"{cover_error} {fallback}", "warning")
    return redirect(url_for("books.detail", book_id=saved_id))


def _lookup_cover(
    values: dict[str, str],
    book_id: int | None = None,
    existing_cover_path: str | None = None,
):
    query = values["isbn_13"] or values["title"]
    if not query:
        return _render_form(
            values,
            ["Informe o título ou ISBN para buscar uma capa."],
            book_id=book_id,
            existing_cover_path=existing_cover_path,
        )
    search_type = "isbn" if values["isbn_13"] else "title"
    try:
        results, _, notice = search_books(
            query,
            search_type,
            current_app.config.get("GOOGLE_BOOKS_API_KEY"),
        )
    except CatalogApiError as error:
        return _render_form(
            values,
            [],
            book_id=book_id,
            existing_cover_path=existing_cover_path,
            cover_lookup_message=f"Não foi possível buscar a capa: {error}",
            cover_lookup_error=True,
        )

    candidate = next(
        (result for result in results if result.get("cover_url")),
        None,
    )
    if candidate is None:
        return _render_form(
            values,
            [],
            book_id=book_id,
            existing_cover_path=existing_cover_path,
            cover_lookup_message=(
                notice
                or "Nenhuma capa encontrada; o livro ainda pode ser cadastrado."
            ),
        )
    values["cover_url"] = candidate["cover_url"]
    authors = ", ".join(candidate.get("authors", []))
    matched_title = f'“{candidate["title"]}”'
    if authors:
        matched_title += f" — {authors}"
    return _render_form(
        values,
        [],
        book_id=book_id,
        existing_cover_path=existing_cover_path,
        cover_lookup_message=(
            f"Capa encontrada para {matched_title}. "
            "Ela será salva ao confirmar o cadastro."
        ),
        cover_candidate=candidate,
    )


@books.get("")
def index():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    sort = request.args.get("sort", "recent")
    if status and status not in STATUS_LABELS:
        abort(400, description="Estado de leitura inválido.")
    if sort not in SORT_ORDERS:
        abort(400, description="Ordenação inválida.")

    items = list_books(_database_path(), search, status, sort)
    return render_template(
        "books/index.html",
        books=items,
        search=search,
        selected_status=status,
        selected_sort=sort,
        status_labels=STATUS_LABELS,
        format_labels=FORMAT_LABELS,
    )


@books.route("/new", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        values = _form_values()
        if request.form.get("action") == "lookup_cover":
            return _lookup_cover(values)
        return _save_form_values(values)
    return _render_form(FORM_DEFAULTS, [])


@books.get("/search")
def search():
    query = request.args.get("q", "").strip()
    search_type = request.args.get("type", "title").strip()
    error = None
    notice = None
    source = None
    results = []

    if search_type not in {"isbn", "title", "author"}:
        error = "Escolha uma forma de busca válida."
    elif query and len(query) > 200:
        error = "A busca deve ter no máximo 200 caracteres."
    elif query:
        try:
            results, source, notice = search_books(
                query,
                search_type,
                current_app.config.get("GOOGLE_BOOKS_API_KEY"),
            )
        except CatalogApiError as catalog_error:
            error = str(catalog_error)

    return render_template(
        "books/search.html",
        query=query,
        search_type=search_type,
        results=results,
        source=source,
        notice=notice,
        error=error,
    )


def _validate_catalog_id(value: str, pattern: str) -> bool:
    return re.fullmatch(pattern, value) is not None


def _catalog_form_values(metadata: dict) -> dict[str, str]:
    values = FORM_DEFAULTS.copy()
    for field in (
        "title",
        "subtitle",
        "description",
        "isbn_13",
        "publisher",
        "published_date",
        "page_count",
        "language",
    ):
        value = metadata.get(field)
        values[field] = "" if value is None else str(value)
    values["authors"] = ", ".join(metadata.get("authors", []))
    values["cover_url"] = metadata.get("cover_url") or ""
    return values


@books.get("/import/openlibrary/works/<work_id>/editions")
def open_library_editions(work_id: str):
    if not _validate_catalog_id(work_id, r"OL\d+W"):
        abort(404)
    authors = [
        author.strip()
        for author in request.args.getlist("author")
        if author.strip()
    ]
    try:
        work, editions = get_open_library_editions(work_id)
    except CatalogApiError as error:
        flash(str(error), "error")
        return redirect(url_for("books.search"))
    return render_template(
        "books/editions.html",
        work=work,
        work_id=work_id,
        authors=authors,
        editions=editions,
    )


@books.route(
    "/import/openlibrary/works/<work_id>/editions/<edition_id>",
    methods=["GET", "POST"],
)
def import_open_library_edition(work_id: str, edition_id: str):
    if not _validate_catalog_id(work_id, r"OL\d+W") or not _validate_catalog_id(
        edition_id, r"OL\d+M"
    ):
        abort(404)
    if request.method == "POST":
        return _save_form_values(
            _form_values(),
            imported=True,
            catalog_provider="Open Library",
        )

    authors = [
        author.strip()
        for author in request.args.getlist("author")
        if author.strip()
    ]
    try:
        metadata = get_open_library_edition(work_id, edition_id, authors)
    except CatalogApiError as error:
        flash(str(error), "error")
        return redirect(url_for("books.search"))
    return _render_form(
        _catalog_form_values(metadata),
        [],
        imported=True,
        catalog_provider="Open Library",
    )


@books.route("/import/google/<volume_id>", methods=["GET", "POST"])
def import_google_book(volume_id: str):
    if not _validate_catalog_id(volume_id, r"[A-Za-z0-9_-]{1,128}"):
        abort(404)
    if request.method == "POST":
        return _save_form_values(
            _form_values(),
            imported=True,
            catalog_provider="Google Books",
        )

    try:
        metadata = get_google_book(
            volume_id,
            current_app.config.get("GOOGLE_BOOKS_API_KEY"),
        )
    except CatalogApiError as error:
        flash(str(error), "error")
        return redirect(url_for("books.search"))
    return _render_form(
        _catalog_form_values(metadata),
        [],
        imported=True,
        catalog_provider="Google Books",
    )


@books.get("/<int:book_id>")
def detail(book_id: int):
    book = get_book(_database_path(), book_id)
    if book is None:
        abort(404)
    return render_template(
        "books/detail.html",
        book=book,
        status_labels=STATUS_LABELS,
        format_labels=FORMAT_LABELS,
        history=get_status_history(_database_path(), book_id),
        reading_logs=get_reading_logs(_database_path(), book_id),
        notes=list_notes(_database_path(), book_id=book_id),
        note_type_labels={
            "note": "Nota",
            "quote": "Citação",
            "reflection": "Reflexão",
        },
    )


@books.post("/<int:book_id>/progress")
def update_reading_progress(book_id: int):
    book = get_book(_database_path(), book_id)
    if book is None:
        abort(404)

    raw_page = request.form.get("page", "").strip()
    try:
        page = int(raw_page)
    except ValueError:
        flash("Informe a página atual como um número inteiro.", "error")
        return redirect(
            url_for("books.detail", book_id=book_id, _anchor="reading-progress")
        )
    if page < 0:
        flash("A página atual não pode ser negativa.", "error")
        return redirect(
            url_for("books.detail", book_id=book_id, _anchor="reading-progress")
        )
    if book["page_count"] is not None and page > book["page_count"]:
        flash(
            "A página atual não pode ultrapassar o total de páginas.",
            "error",
        )
        return redirect(
            url_for("books.detail", book_id=book_id, _anchor="reading-progress")
        )

    note = request.form.get("note", "").strip()
    if len(note) > MAX_READING_NOTE_LENGTH:
        flash(
            f"A observação deve ter no máximo {MAX_READING_NOTE_LENGTH} caracteres.",
            "error",
        )
        return redirect(
            url_for("books.detail", book_id=book_id, _anchor="reading-progress")
        )

    try:
        result = record_reading_progress(
            _database_path(),
            book_id,
            page,
            note or None,
        )
    except ValueError as error:
        flash(str(error), "error")
        return redirect(
            url_for("books.detail", book_id=book_id, _anchor="reading-progress")
        )
    if result is None:
        abort(404)

    if result["completed"]:
        flash("Progresso registrado; o livro foi marcado como finalizado.", "success")
    else:
        flash("Progresso de leitura registrado.", "success")
    return redirect(
        url_for("books.detail", book_id=book_id, _anchor="reading-progress")
    )


@books.route("/<int:book_id>/edit", methods=["GET", "POST"])
def edit(book_id: int):
    book = get_book(_database_path(), book_id)
    if book is None:
        abort(404)
    if request.method == "POST":
        values = _form_values()
        if request.form.get("action") == "lookup_cover":
            return _lookup_cover(values, book_id, book["cover_path"])
        return _save_form_values(
            values,
            book_id=book_id,
            existing_cover_path=book["cover_path"],
        )
    return _render_form(
        _book_form_values(book),
        [],
        book_id=book_id,
        existing_cover_path=book["cover_path"],
    )


@books.post("/<int:book_id>/status")
def update_status(book_id: int):
    status = request.form.get("status", "")
    if status not in STATUS_LABELS:
        abort(400, description="Estado de leitura inválido.")
    if not change_book_status(_database_path(), book_id, status):
        abort(404)
    flash("Estado de leitura atualizado.", "success")
    return redirect(url_for("books.detail", book_id=book_id))


@books.post("/<int:book_id>/delete")
def delete(book_id: int):
    title = delete_book(_database_path(), book_id)
    if title is None:
        abort(404)
    flash(f"“{title}” foi removido da sua biblioteca.", "success")
    return redirect(url_for("books.index"))
