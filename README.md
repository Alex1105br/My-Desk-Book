# My-Desk-Book
It is a personal web-based system for managing your reading, organizing books into shelves (wishlist, reading, finished, and DNF), maintaining a wishlist, and creating book notes with tags.

## Database setup

Create the SQLite database and all 11 tables with:

```bash
make create-db
```

The database is created at `instance/my_desk_book.db`. Running the command again
is safe and does not remove existing data.

## Run the application

Install the dependencies from `requirements.txt`, then start the development
server with:

```bash
make run
```

The home page is available at `http://127.0.0.1:5000/`. The command creates any
missing database tables before starting the server.

## Home dashboard

The home page highlights books in progress, recent activity, reading progress,
the annual goal, and the distribution of books by status. It no longer has a
global search bar, summary cards at the top, or an add-book button; use
**Adicionar livro** in the navigation to open the book catalog workflow.

## Manage your bookshelf

Open `http://127.0.0.1:5000/books` to browse, search, filter, sort, edit, and
remove books. To add a book, select **Adicionar livro** in the navigation. Book
details include bibliographic information, reading status, progress, status
history, and ratings for finished books. Authors can be entered as a
comma-separated list.

## Track reading progress

On a book's detail page, record the current page and an optional note. Each
update creates a reading checkpoint and appears in the reading history with
the pages advanced since the previous checkpoint. Reaching the edition's
total page count automatically marks the book as finished.

## Keep reading notes

Open **Anotações** in the navigation to create, edit, search, and filter notes,
quotes, and reflections by book or tag. Each note can include a page, chapter,
and comma-separated tags. A book's detail page also shows its notes and links
to create another one.

## View reading statistics

Open **Estatísticas** in the dashboard sidebar to see library status totals,
pages advanced, reading activity over the last 30 days, monthly completions,
and the most represented authors. The annual reading goal can be changed on
that page and is saved in the database.

## Customize the interface

Open **Configurações** in the sidebar to preview and apply one of eleven color
palettes in light or night mode. The selected mode and palette are saved in
the database and applied throughout the interface.

## Search and import books

The **Adicionar livro** workflow searches by title, author, or ISBN. Open
Library is searched first and Google Books is used when Open Library has no
results or is unavailable. Choose an available edition, review and edit its
metadata, then confirm to add it to your library. The catalog screen also links
to the manual book form. Covers are downloaded to local storage; books without
an available cover use the default image.
When adding or editing a book manually, the form can also search for a cover by
ISBN or title before saving.

An optional Google Books API key can be provided through the
`GOOGLE_BOOKS_API_KEY` environment variable.

## Automated regression checklist

With the project dependencies installed (and its virtual environment activated,
if one is used), run the complete suite before and after each new feature:

```bash
make test
```

Pytest prints each functionality as `PASSED` or `FAILED`; on failure it shows
the failing test, source line, and error, and `make test` exits with a non-zero
status. The suite covers book creation/details, shelf search/filter/sort,
metadata and rating edits, status history, reading progress and checkpoints,
completion at the total page count, deletion and dependent records, validation,
duplicate ISBNs, catalog imports, annotations and tags, and dashboard behavior.
It also checks reading statistics and the annual goal. Add a focused test for
each new behavior, then run `make test` to check new and existing functionality
together.
