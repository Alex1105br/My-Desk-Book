import io

import pytest
from PIL import Image

from app.services import book_catalog


@pytest.mark.parametrize(
    ("open_library_result", "expected_notice"),
    [
        ([], "Open Library não encontrou resultados"),
        (book_catalog.CatalogApiError("indisponível"), "Open Library indisponível"),
    ],
)
def test_search_uses_google_books_as_fallback(
    monkeypatch, open_library_result, expected_notice
):
    google_result = [{"source": "google", "id": "volume-1", "title": "O Hobbit"}]

    def search_open_library(*_args):
        if isinstance(open_library_result, Exception):
            raise open_library_result
        return open_library_result

    monkeypatch.setattr(book_catalog, "_search_open_library", search_open_library)
    monkeypatch.setattr(
        book_catalog, "_search_google_books", lambda *_args: google_result
    )

    results, source, notice = book_catalog.search_books("O Hobbit", "title")

    assert results == google_result
    assert source == "google"
    assert expected_notice in notice


@pytest.mark.parametrize(
    "cover_url",
    [
        "https://covers.openlibrary.org/b/id/123-L.jpg",
        "https://lh3.googleusercontent.com/books/content?id=volume-1",
    ],
)
def test_cover_is_downloaded_and_normalized_locally(
    tmp_path, monkeypatch, cover_url
):
    source = io.BytesIO()
    Image.new("RGB", (10, 20), color="green").save(source, format="PNG")
    response = type(
        "Response",
        (),
        {
            "status_code": 200,
            "headers": {},
            "raise_for_status": lambda self: None,
            "iter_content": lambda self, chunk_size: iter([source.getvalue()]),
            "close": lambda self: None,
        },
    )()
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return response

    monkeypatch.setattr(book_catalog.requests, "get", fake_get)

    relative_path = book_catalog.cache_cover(cover_url, tmp_path / "covers")

    cached_path = tmp_path / relative_path
    assert cached_path.is_file()
    with Image.open(cached_path) as cached_image:
        assert cached_image.format == "JPEG"
    assert calls[0][1]["allow_redirects"] is False


def test_cover_cache_reports_local_storage_errors(tmp_path, monkeypatch):
    source = io.BytesIO()
    Image.new("RGB", (10, 20), color="green").save(source, format="PNG")
    response = type(
        "Response",
        (),
        {
            "status_code": 200,
            "headers": {},
            "raise_for_status": lambda self: None,
            "iter_content": lambda self, chunk_size: iter([source.getvalue()]),
            "close": lambda self: None,
        },
    )()
    monkeypatch.setattr(book_catalog.requests, "get", lambda *_args, **_kwargs: response)
    blocked_directory = tmp_path / "not-a-directory"
    blocked_directory.write_text("file blocks directory creation")

    with pytest.raises(book_catalog.CoverCacheError, match="salvar a capa"):
        book_catalog.cache_cover(
            "https://covers.openlibrary.org/b/id/123-L.jpg",
            blocked_directory / "covers",
        )


def test_cover_cache_rejects_malformed_port_and_untrusted_redirect(
    tmp_path, monkeypatch
):
    with pytest.raises(book_catalog.CoverCacheError, match="fonte permitida"):
        book_catalog.cache_cover(
            "https://covers.openlibrary.org:invalid/image.jpg", tmp_path
        )

    response = type(
        "Response",
        (),
        {
            "status_code": 302,
            "headers": {"Location": "http://127.0.0.1/private"},
            "close": lambda self: None,
        },
    )()
    calls = []
    monkeypatch.setattr(
        book_catalog.requests,
        "get",
        lambda url, **kwargs: calls.append(url) or response,
    )

    with pytest.raises(book_catalog.CoverCacheError, match="fonte permitida"):
        book_catalog.cache_cover(
            "https://covers.openlibrary.org/b/id/123-L.jpg", tmp_path
        )
    assert calls == ["https://covers.openlibrary.org/b/id/123-L.jpg"]


def test_cover_cache_follows_open_library_archive_redirect(
    tmp_path, monkeypatch
):
    source = io.BytesIO()
    Image.new("RGB", (10, 20), color="green").save(source, format="PNG")
    responses = [
        type(
            "ArchiveRedirectResponse",
            (),
            {
                "status_code": 302,
                "headers": {
                    "Location": (
                        "https://archive.org/download/l_covers_0015/cover.jpg"
                    )
                },
                "close": lambda self: None,
            },
        )(),
        type(
            "ImageServerRedirectResponse",
            (),
            {
                "status_code": 302,
                "headers": {
                    "Location": (
                        "https://ia800603.us.archive.org/view_archive.php"
                        "?file=cover.jpg"
                    )
                },
                "close": lambda self: None,
            },
        )(),
        type(
            "ImageResponse",
            (),
            {
                "status_code": 200,
                "headers": {},
                "raise_for_status": lambda self: None,
                "iter_content": lambda self, chunk_size: iter([source.getvalue()]),
                "close": lambda self: None,
            },
        )(),
    ]
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return responses.pop(0)

    monkeypatch.setattr(book_catalog.requests, "get", fake_get)

    path = book_catalog.cache_cover(
        "https://covers.openlibrary.org/b/id/123-L.jpg?default=false",
        tmp_path / "covers",
    )

    assert path.startswith("covers/")
    assert calls == [
        "https://covers.openlibrary.org/b/id/123-L.jpg?default=false",
        "https://archive.org/download/l_covers_0015/cover.jpg",
        "https://ia800603.us.archive.org/view_archive.php?file=cover.jpg",
    ]
