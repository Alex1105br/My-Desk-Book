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

from app.services.books import get_book, list_books
from app.services.notes import (
    create_note,
    delete_note,
    get_note,
    list_notes,
    list_tags,
    update_note,
)


notes = Blueprint("notes", __name__, url_prefix="/notes")

NOTE_TYPE_LABELS = {
    "note": "Nota",
    "quote": "Citação",
    "reflection": "Reflexão",
}

NOTE_FORM_DEFAULTS = {
    "book_id": "",
    "title": "",
    "type": "note",
    "content": "",
    "page": "",
    "chapter": "",
    "tags": "",
}


def _database_path() -> Path:
    return Path(current_app.config["DATABASE"])


def _book_choices() -> list[dict]:
    return list_books(_database_path(), "", "", "title")


def _note_form_values(note: dict | None = None) -> dict[str, str]:
    if note is None:
        return NOTE_FORM_DEFAULTS.copy()
    return {
        "book_id": str(note["library_book_id"]),
        "title": note["title"] or "",
        "type": note["type"],
        "content": note["content"],
        "page": "" if note["page"] is None else str(note["page"]),
        "chapter": note["chapter"] or "",
        "tags": ", ".join(tag["name"] for tag in note["tags"]),
    }


def _render_form(
    values: dict[str, str],
    errors: list[str],
    *,
    note_id: int | None = None,
):
    return render_template(
        "notes/form.html",
        values=values,
        errors=errors,
        note_id=note_id,
        books=_book_choices(),
        note_type_labels=NOTE_TYPE_LABELS,
    )


def _validate_form(values: dict[str, str]) -> tuple[dict | None, list[str]]:
    errors = []
    try:
        book_id = int(values["book_id"])
    except ValueError:
        book_id = 0
    book = get_book(_database_path(), book_id) if book_id > 0 else None
    if book is None:
        errors.append("Selecione um livro da sua biblioteca.")

    note_type = values["type"]
    if note_type not in NOTE_TYPE_LABELS:
        errors.append("Selecione um tipo de anotação válido.")

    content = values["content"].strip()
    if not content:
        errors.append("O conteúdo da anotação não pode ficar vazio.")

    page = None
    if values["page"]:
        try:
            page = int(values["page"])
            if page < 0:
                raise ValueError
        except ValueError:
            errors.append("A página deve ser um número inteiro não negativo.")
            page = None
    if (
        page is not None
        and book is not None
        and book["page_count"] is not None
        and page > book["page_count"]
    ):
        errors.append("A página não pode ultrapassar o total de páginas do livro.")

    tags = []
    seen_tags = set()
    for raw_tag in values["tags"].split(","):
        tag = raw_tag.strip().lstrip("#").strip()
        if tag and tag.casefold() not in seen_tags:
            tags.append(tag)
            seen_tags.add(tag.casefold())

    if errors:
        return None, errors
    return {
        "library_book_id": book_id,
        "title": values["title"] or None,
        "type": note_type,
        "content": content,
        "page": page,
        "chapter": values["chapter"] or None,
        "tags": tags,
    }, []


@notes.get("")
def index():
    search = request.args.get("q", "").strip()
    if len(search) > 200:
        abort(400, description="A busca deve ter no máximo 200 caracteres.")

    raw_book_id = request.args.get("book_id", "").strip()
    book_id = None
    if raw_book_id:
        try:
            book_id = int(raw_book_id)
        except ValueError:
            abort(400, description="O livro selecionado é inválido.")
        if book_id <= 0:
            abort(400, description="O livro selecionado é inválido.")
        if get_book(_database_path(), book_id) is None:
            abort(404)

    selected_tag = request.args.get("tag", "").strip()
    items = list_notes(_database_path(), search, book_id, selected_tag)
    return render_template(
        "notes/index.html",
        notes=items,
        search=search,
        selected_book_id=book_id,
        selected_tag=selected_tag,
        books=_book_choices(),
        tags=list_tags(_database_path()),
        note_type_labels=NOTE_TYPE_LABELS,
    )


@notes.route("/new", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        values = {
            key: request.form.get(key, "").strip()
            for key in NOTE_FORM_DEFAULTS
        }
        data, errors = _validate_form(values)
        if errors:
            return _render_form(values, errors)
        note_id = create_note(_database_path(), data)
        flash("Anotação criada com sucesso.", "success")
        return redirect(
            url_for("notes.index", book_id=data["library_book_id"], _anchor=f"note-{note_id}")
        )

    values = NOTE_FORM_DEFAULTS.copy()
    raw_book_id = request.args.get("book_id", "").strip()
    if raw_book_id:
        try:
            book_id = int(raw_book_id)
        except ValueError:
            abort(400, description="O livro selecionado é inválido.")
        if book_id <= 0:
            abort(400, description="O livro selecionado é inválido.")
        if get_book(_database_path(), book_id) is None:
            abort(404)
        values["book_id"] = str(book_id)
    return _render_form(values, [])


@notes.route("/<int:note_id>/edit", methods=["GET", "POST"])
def edit(note_id: int):
    note = get_note(_database_path(), note_id)
    if note is None:
        abort(404)

    if request.method == "POST":
        values = {
            key: request.form.get(key, "").strip()
            for key in NOTE_FORM_DEFAULTS
        }
        data, errors = _validate_form(values)
        if errors:
            return _render_form(values, errors, note_id=note_id)
        if not update_note(_database_path(), note_id, data):
            abort(404)
        flash("Anotação atualizada.", "success")
        return redirect(
            url_for("notes.index", book_id=data["library_book_id"], _anchor=f"note-{note_id}")
        )

    return _render_form(_note_form_values(note), [], note_id=note_id)


@notes.post("/<int:note_id>/delete")
def delete(note_id: int):
    note = get_note(_database_path(), note_id)
    if note is None:
        abort(404)
    if not delete_note(_database_path(), note_id):
        abort(404)
    flash("Anotação excluída.", "success")
    return redirect(url_for("notes.index", book_id=note["library_book_id"]))
