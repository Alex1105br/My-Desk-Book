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
    get_status_history,
    list_books,
    update_book,
)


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
    values: dict[str, str], errors: list[str], *, book_id: int | None = None
):
    return render_template(
        "books/form.html",
        values=values,
        errors=errors,
        book_id=book_id,
        status_labels=STATUS_LABELS,
        format_labels=FORMAT_LABELS,
    )


def _save_form_values(values: dict[str, str], book_id: int | None = None):
    data, errors = _validate_form(values)
    if errors:
        return _render_form(values, errors, book_id=book_id)

    try:
        if book_id is None:
            saved_id = create_book(_database_path(), data)
        else:
            if not update_book(_database_path(), book_id, data):
                abort(404)
            saved_id = book_id
    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed: editions.isbn_13" not in str(error):
            raise
        errors.append("Já existe um livro cadastrado com esse ISBN.")
        return _render_form(values, errors, book_id=book_id)

    flash("Livro cadastrado com sucesso." if book_id is None else "Livro atualizado.", "success")
    return redirect(url_for("books.detail", book_id=saved_id))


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
        return _save_form_values(_form_values())
    return _render_form(FORM_DEFAULTS, [])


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
    )


@books.route("/<int:book_id>/edit", methods=["GET", "POST"])
def edit(book_id: int):
    book = get_book(_database_path(), book_id)
    if book is None:
        abort(404)
    if request.method == "POST":
        return _save_form_values(_form_values(), book_id=book_id)
    return _render_form(_book_form_values(book), [], book_id=book_id)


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
