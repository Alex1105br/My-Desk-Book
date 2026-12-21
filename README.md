# My-Desk-Book
It is a personal web-based system for managing your reading, organizing books into shelves (wishlist, reading, finished, and DNF), maintaining a wishlist, and creating book notes with tags.

## Database setup

Create the SQLite database and all 11 tables with:

```bash
make create-db
```

The database is created at `instance/my_desk_book.db`. Running the command again
is safe and does not remove existing data.
