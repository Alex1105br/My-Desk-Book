import hashlib
import io
import re
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from PIL import Image, UnidentifiedImageError


OPEN_LIBRARY_URL = "https://openlibrary.org"
GOOGLE_BOOKS_URL = "https://www.googleapis.com/books/v1"
SEARCH_LIMIT = 10
MAX_COVER_BYTES = 5 * 1024 * 1024
ALLOWED_COVER_HOSTS = {
    "books.google.com",
    "books.googleusercontent.com",
    "covers.openlibrary.org",
}


class CatalogApiError(RuntimeError):
    pass


class CoverCacheError(RuntimeError):
    pass


def _is_allowed_cover_host(host: str) -> bool:
    return (
        host in ALLOWED_COVER_HOSTS
        or host == "archive.org"
        or host.endswith(".googleusercontent.com")
        or re.fullmatch(r"ia\d+\.us\.archive\.org", host) is not None
    )


def _get_json(
    url: str, provider: str, params: dict | None = None
) -> dict:
    try:
        response = requests.get(
            url,
            params=params,
            timeout=(3, 12),
            headers={"User-Agent": "MyDeskBook/1.0"},
        )
    except requests.Timeout as error:
        raise CatalogApiError(f"{provider} demorou para responder.") from error
    except requests.ConnectionError as error:
        raise CatalogApiError(f"Não foi possível conectar ao {provider}.") from error

    try:
        response.raise_for_status()
    except requests.HTTPError as error:
        raise CatalogApiError(
            f"{provider} respondeu com HTTP {response.status_code}."
        ) from error
    try:
        data = response.json()
    except ValueError as error:
        raise CatalogApiError(f"{provider} retornou uma resposta inválida.") from error
    if not isinstance(data, dict):
        raise CatalogApiError(f"{provider} retornou dados em formato inválido.")
    return data


def _clean_authors(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [name.strip() for name in value if isinstance(name, str) and name.strip()]


def _isbn13(values: object) -> str:
    if not isinstance(values, list):
        return ""
    for value in values:
        if isinstance(value, str):
            normalized = re.sub(r"[\s-]", "", value)
            if normalized.isascii() and normalized.isdigit() and len(normalized) == 13:
                return normalized
    return ""


def _cover_url_from_id(value: object) -> str:
    if isinstance(value, int) and value > 0:
        return f"https://covers.openlibrary.org/b/id/{value}-L.jpg?default=false"
    return ""


def _search_open_library(query: str, search_type: str) -> list[dict]:
    data = _get_json(
        f"{OPEN_LIBRARY_URL}/search.json",
        "Open Library",
        {
            search_type: query,
            "limit": SEARCH_LIMIT,
            "fields": "key,title,author_name,first_publish_year,edition_count,cover_i",
        },
    )
    documents = data.get("docs")
    if not isinstance(documents, list):
        raise CatalogApiError("Open Library retornou resultados em formato inválido.")

    results = []
    for document in documents:
        if not isinstance(document, dict):
            continue
        key = document.get("key", "")
        identifier = key.rsplit("/", 1)[-1] if isinstance(key, str) else ""
        title = document.get("title")
        if not re.fullmatch(r"OL\d+W", identifier) or not isinstance(title, str):
            continue
        results.append(
            {
                "source": "openlibrary",
                "id": identifier,
                "title": title,
                "authors": _clean_authors(document.get("author_name")),
                "year": document.get("first_publish_year"),
                "edition_count": document.get("edition_count", 0),
                "cover_url": _cover_url_from_id(document.get("cover_i")),
            }
        )
    return results


def _search_google_books(
    query: str, search_type: str, api_key: str | None
) -> list[dict]:
    search_prefix = {
        "isbn": "isbn",
        "title": "intitle",
        "author": "inauthor",
    }[search_type]
    params = {"q": f"{search_prefix}:{query}", "maxResults": SEARCH_LIMIT}
    if api_key:
        params["key"] = api_key
    data = _get_json(f"{GOOGLE_BOOKS_URL}/volumes", "Google Books", params)
    items = data.get("items", [])
    if not isinstance(items, list):
        raise CatalogApiError("Google Books retornou resultados em formato inválido.")

    results = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        volume = item.get("volumeInfo")
        if not isinstance(volume, dict) or not isinstance(volume.get("title"), str):
            continue
        image_links = volume.get("imageLinks", {})
        cover_url = ""
        if isinstance(image_links, dict):
            for key in ("extraLarge", "large", "medium", "thumbnail", "smallThumbnail"):
                candidate_url = image_links.get(key)
                if isinstance(candidate_url, str) and candidate_url:
                    cover_url = candidate_url.replace("http://", "https://", 1)
                    break
        identifiers = volume.get("industryIdentifiers", [])
        isbn13 = ""
        if isinstance(identifiers, list):
            isbn13 = _isbn13(
                [
                    item_identifier.get("identifier")
                    for item_identifier in identifiers
                    if isinstance(item_identifier, dict)
                    and item_identifier.get("type") == "ISBN_13"
                ]
            )
        results.append(
            {
                "source": "google",
                "id": item["id"],
                "title": volume["title"],
                "authors": _clean_authors(volume.get("authors")),
                "year": volume.get("publishedDate"),
                "edition_count": 1,
                "cover_url": cover_url,
                "isbn_13": isbn13,
            }
        )
    return results


def search_books(
    query: str, search_type: str, google_api_key: str | None = None
) -> tuple[list[dict], str | None, str | None]:
    """Search Open Library first, then Google Books when needed."""
    try:
        results = _search_open_library(query, search_type)
    except CatalogApiError as open_library_error:
        try:
            results = _search_google_books(query, search_type, google_api_key)
        except CatalogApiError as google_error:
            raise CatalogApiError(
                f"Open Library e Google Books falharam: {google_error}"
            ) from google_error
        if results:
            return (
                results,
                "google",
                "Open Library indisponível; resultados do Google Books.",
            )
        return (
            [],
            "google",
            f"Open Library indisponível ({open_library_error}); "
            "Google Books não encontrou resultados.",
        )

    if results:
        return results, "openlibrary", None

    results = _search_google_books(query, search_type, google_api_key)
    if results:
        return (
            results,
            "google",
            "Open Library não encontrou resultados; exibindo Google Books.",
        )
    return [], None, "Nenhum resultado encontrado nas fontes disponíveis."


def _description(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("value"), str):
        return value["value"]
    return ""


def _edition_summary(edition: dict) -> dict | None:
    key = edition.get("key", "")
    identifier = key.rsplit("/", 1)[-1] if isinstance(key, str) else ""
    if not re.fullmatch(r"OL\d+M", identifier):
        return None

    publishers = edition.get("publishers", [])
    languages = edition.get("languages", [])
    covers = edition.get("covers", [])
    language = ""
    if isinstance(languages, list) and languages:
        first_language = languages[0]
        if isinstance(first_language, dict):
            language_key = first_language.get("key", "")
            if isinstance(language_key, str):
                language = language_key.rsplit("/", 1)[-1]

    return {
        "id": identifier,
        "title": edition.get("title") or "",
        "publisher": publishers[0] if isinstance(publishers, list) and publishers else "",
        "published_date": edition.get("publish_date") or "",
        "page_count": edition.get("number_of_pages"),
        "isbn_13": _isbn13(edition.get("isbn_13")),
        "language": language,
        "cover_url": _cover_url_from_id(covers[0] if isinstance(covers, list) and covers else None),
    }


def get_open_library_editions(work_id: str) -> tuple[dict, list[dict]]:
    work = _get_json(f"{OPEN_LIBRARY_URL}/works/{work_id}.json", "Open Library")
    edition_data = _get_json(
        f"{OPEN_LIBRARY_URL}/works/{work_id}/editions.json",
        "Open Library",
        {"limit": 20},
    )
    entries = edition_data.get("entries")
    if not isinstance(entries, list):
        raise CatalogApiError("Open Library retornou edições em formato inválido.")
    editions = [
        summary
        for entry in entries
        if isinstance(entry, dict)
        for summary in [_edition_summary(entry)]
        if summary is not None
    ]
    work_summary = {
        "title": work.get("title") if isinstance(work.get("title"), str) else "",
        "description": _description(work.get("description")),
    }
    return work_summary, editions


def get_open_library_edition(
    work_id: str, edition_id: str, authors: list[str]
) -> dict:
    edition = _get_json(
        f"{OPEN_LIBRARY_URL}/books/{edition_id}.json", "Open Library"
    )
    work_keys = [
        entry.get("key", "").rsplit("/", 1)[-1]
        for entry in edition.get("works", [])
        if isinstance(entry, dict) and isinstance(entry.get("key"), str)
    ]
    if work_keys and work_id not in work_keys:
        raise CatalogApiError("A edição escolhida não pertence a essa obra.")

    work = _get_json(f"{OPEN_LIBRARY_URL}/works/{work_id}.json", "Open Library")
    summary = _edition_summary(
        {
            **edition,
            "key": f"/books/{edition_id}",
            "title": edition.get("title") or work.get("title"),
        }
    )
    if summary is None:
        raise CatalogApiError("Open Library não retornou os dados dessa edição.")
    return {
        **summary,
        "title": summary["title"] or work.get("title", ""),
        "authors": authors,
        "subtitle": edition.get("subtitle") or "",
        "description": _description(work.get("description")),
    }


def get_google_book(volume_id: str, api_key: str | None = None) -> dict:
    params = {"key": api_key} if api_key else None
    volume = _get_json(
        f"{GOOGLE_BOOKS_URL}/volumes/{volume_id}",
        "Google Books",
        params,
    )
    info = volume.get("volumeInfo")
    if not isinstance(info, dict) or not isinstance(info.get("title"), str):
        raise CatalogApiError("Google Books não retornou os metadados da edição.")

    image_links = info.get("imageLinks", {})
    cover_url = ""
    if isinstance(image_links, dict):
        for key in ("extraLarge", "large", "medium", "thumbnail", "smallThumbnail"):
            candidate_url = image_links.get(key)
            if isinstance(candidate_url, str) and candidate_url:
                cover_url = candidate_url.replace("http://", "https://", 1)
                break

    identifiers = info.get("industryIdentifiers", [])
    isbn13 = ""
    if isinstance(identifiers, list):
        isbn13 = _isbn13(
            [
                item.get("identifier")
                for item in identifiers
                if isinstance(item, dict) and item.get("type") == "ISBN_13"
            ]
        )
    return {
        "title": info["title"],
        "subtitle": info.get("subtitle") or "",
        "authors": _clean_authors(info.get("authors")),
        "description": info.get("description") or "",
        "isbn_13": isbn13,
        "publisher": info.get("publisher") or "",
        "published_date": info.get("publishedDate") or "",
        "page_count": info.get("pageCount"),
        "language": info.get("language") or "",
        "cover_url": cover_url,
    }


def cache_cover(cover_url: str, cover_directory: Path) -> str:
    current_url = cover_url
    image_data = bytearray()
    for redirect_count in range(4):
        try:
            parsed_url = urlsplit(current_url)
            port = parsed_url.port
        except ValueError as error:
            raise CoverCacheError(
                "A URL da capa não pertence a uma fonte permitida."
            ) from error
        host = (parsed_url.hostname or "").rstrip(".").lower()
        if (
            parsed_url.scheme != "https"
            or not _is_allowed_cover_host(host)
            or port not in (None, 443)
        ):
            raise CoverCacheError(
                f"A URL da capa não pertence a uma fonte permitida ({host or 'sem host'})."
            )

        response = None
        try:
            response = requests.get(
                current_url,
                stream=True,
                timeout=(3, 12),
                headers={"User-Agent": "MyDeskBook/1.0"},
                allow_redirects=False,
            )
            if 300 <= response.status_code < 400:
                location = response.headers.get("Location")
                if not location:
                    raise CoverCacheError("A fonte redirecionou sem informar destino.")
                if redirect_count == 3:
                    raise CoverCacheError("A fonte redirecionou muitas vezes.")
                current_url = urljoin(current_url, location)
                continue

            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                image_data.extend(chunk)
                if len(image_data) > MAX_COVER_BYTES:
                    raise CoverCacheError("A imagem da capa excede o limite de 5 MB.")
            break
        except requests.RequestException as error:
            raise CoverCacheError("Não foi possível baixar a capa.") from error
        finally:
            if response is not None:
                response.close()

    if not image_data:
        raise CoverCacheError("A fonte não retornou uma imagem para a capa.")
    try:
        with Image.open(io.BytesIO(image_data)) as image:
            if image.width * image.height > 40_000_000:
                raise CoverCacheError("A imagem da capa tem dimensões muito grandes.")
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise CoverCacheError("O formato da imagem da capa não é suportado.")
            image.thumbnail((640, 960), Image.Resampling.LANCZOS)
            if image.mode != "RGB":
                image = image.convert("RGB")
            normalized = io.BytesIO()
            image.save(normalized, format="JPEG", quality=85, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise CoverCacheError("A fonte retornou uma imagem inválida.") from error

    digest = hashlib.sha256(cover_url.encode("utf-8")).hexdigest()
    filename = f"{digest}.jpg"
    target_path = cover_directory / filename
    try:
        cover_directory.mkdir(parents=True, exist_ok=True)
        if not target_path.exists():
            temporary_path = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="wb",
                    dir=cover_directory,
                    prefix=f".{digest}-",
                    suffix=".tmp",
                    delete=False,
                ) as temporary_file:
                    temporary_file.write(normalized.getvalue())
                    temporary_path = Path(temporary_file.name)
                temporary_path.replace(target_path)
            finally:
                if temporary_path is not None:
                    temporary_path.unlink(missing_ok=True)
    except OSError as error:
        raise CoverCacheError("Não foi possível salvar a capa localmente.") from error
    return f"covers/{filename}"
