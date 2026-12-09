"""Object-oriented library management with JSON persistence."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any


class LibraryError(ValueError):
    """An operation could not be completed because of library rules."""


@dataclass
class Book:
    title: str
    author: str
    isbn: str
    checkout_date: date | None = None
    due_date: date | None = None
    checkout_member_id: str | None = None

    @property
    def status(self) -> str:
        if self.due_date is None:
            return "Available"
        return "Late" if date.today() > self.due_date else "Checked Out"


@dataclass
class Member:
    first_name: str
    last_name: str
    member_id: str
    middle_initial: str | None = None
    borrowed_isbns: list[str] = field(default_factory=list)

    @property
    def full_name(self) -> str:
        parts = [self.first_name]
        if self.middle_initial:
            parts.append(self.middle_initial.rstrip("." ) + ".")
        parts.append(self.last_name)
        return " ".join(parts)


class Library:
    """Manage books, members, borrowing rules, and persistent JSON state."""

    def __init__(self, data_path: str | Path = "library_data.json") -> None:
        self.data_path = Path(data_path)
        self.books: dict[str, Book] = {}
        self.members: dict[str, Member] = {}
        self._load()

    def _load(self) -> None:
        if not self.data_path.exists() or self.data_path.stat().st_size == 0:
            return
        try:
            data = json.loads(self.data_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("the top-level JSON value must be an object")
            books = data.get("books", [])
            members = data.get("members", [])
            if not isinstance(books, list) or not isinstance(members, list):
                raise ValueError("books and members must be arrays")
            for row in books:
                book = Book(
                    title=row["title"], author=row["author"], isbn=row["isbn"],
                    checkout_date=date.fromisoformat(row["checkout_date"]) if row.get("checkout_date") else None,
                    due_date=date.fromisoformat(row["due_date"]) if row.get("due_date") else None,
                    checkout_member_id=row.get("checkout_member_id"),
                )
                if book.isbn in self.books:
                    raise ValueError(f"duplicate ISBN in saved data: {book.isbn}")
                self.books[book.isbn] = book
            for row in members:
                member = Member(
                    first_name=row["first_name"], last_name=row["last_name"],
                    member_id=row["member_id"], middle_initial=row.get("middle_initial"),
                    borrowed_isbns=list(row.get("borrowed_isbns", [])),
                )
                if member.member_id in self.members:
                    raise ValueError(f"duplicate member ID in saved data: {member.member_id}")
                self.members[member.member_id] = member
            self._validate_relationships()
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Could not load {self.data_path}: {exc}. The file was left unchanged.") from exc

    def _validate_relationships(self) -> None:
        for member in self.members.values():
            if len(member.borrowed_isbns) > 3 or len(set(member.borrowed_isbns)) != len(member.borrowed_isbns):
                raise ValueError(f"invalid borrowed-book list for member {member.member_id}")
            for isbn in member.borrowed_isbns:
                book = self.books.get(isbn)
                if book is None or book.checkout_member_id != member.member_id:
                    raise ValueError(f"inconsistent checkout relationship for ISBN {isbn}")
        for book in self.books.values():
            active = book.checkout_date is not None and book.due_date is not None
            if active != (book.checkout_member_id is not None):
                raise ValueError(f"incomplete checkout information for ISBN {book.isbn}")
            if active:
                member = self.members.get(book.checkout_member_id or "")
                if member is None or book.isbn not in member.borrowed_isbns:
                    raise ValueError(f"missing member relationship for ISBN {book.isbn}")

    def _save(self) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "books": [
                {"title": b.title, "author": b.author, "isbn": b.isbn,
                 "checkout_date": b.checkout_date.isoformat() if b.checkout_date else None,
                 "due_date": b.due_date.isoformat() if b.due_date else None,
                 "checkout_member_id": b.checkout_member_id}
                for b in self.books.values()
            ],
            "members": [
                {"first_name": m.first_name, "middle_initial": m.middle_initial,
                 "last_name": m.last_name, "member_id": m.member_id,
                 "borrowed_isbns": m.borrowed_isbns}
                for m in self.members.values()
            ],
        }
        fd, temp_name = tempfile.mkstemp(prefix=f".{self.data_path.name}.", dir=self.data_path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
            os.replace(temp_name, self.data_path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def add_book(self, title: str, author: str, isbn: str) -> Book:
        title, author, isbn = title.strip(), author.strip(), isbn.strip()
        if not title or not author or not isbn:
            raise LibraryError("Title, author, and ISBN are required.")
        if isbn in self.books:
            raise LibraryError("A book with that ISBN already exists.")
        book = Book(title, author, isbn)
        self.books[isbn] = book
        self._save()
        return book

    def add_member(self, first_name: str, last_name: str, middle_initial: str = "") -> Member:
        first_name, last_name = first_name.strip(), last_name.strip()
        middle_initial = middle_initial.strip().rstrip(".")
        if not first_name or not last_name:
            raise LibraryError("First and last name are required.")
        if len(middle_initial) > 1:
            raise LibraryError("Middle initial must be one character or blank.")
        member_id = self._next_member_id()
        member = Member(first_name, last_name, member_id, middle_initial or None)
        self.members[member_id] = member
        self._save()
        return member

    def _next_member_id(self) -> str:
        number = 1
        while f"M{number:04d}" in self.members:
            number += 1
        return f"M{number:04d}"

    def search_books(self, query: str) -> list[Book]:
        query = query.strip().casefold()
        return [book for book in self.books.values()
                if query in book.isbn.casefold() or query in book.title.casefold()]

    def search_member(self, member_id: str) -> Member | None:
        return self.members.get(member_id.strip())

    def checkout(self, member_id: str, isbn: str, checkout_date: date | None = None) -> Book:
        member = self.members.get(member_id.strip())
        book = self.books.get(isbn.strip())
        if member is None:
            raise LibraryError("Member ID was not found.")
        if book is None:
            raise LibraryError("ISBN was not found.")
        if book.due_date is not None:
            raise LibraryError("That book is already checked out.")
        if len(member.borrowed_isbns) >= 3:
            raise LibraryError("A member may borrow no more than three books at a time.")
        selected_date = checkout_date or date.today()
        if selected_date > date.today():
            raise LibraryError("Checkout date cannot be in the future.")
        book.checkout_date, book.due_date = selected_date, selected_date + timedelta(days=14)
        book.checkout_member_id = member.member_id
        member.borrowed_isbns.append(book.isbn)
        self._save()
        return book

    def return_book(self, member_id: str, isbn: str) -> Book:
        member = self.members.get(member_id.strip())
        book = self.books.get(isbn.strip())
        if member is None:
            raise LibraryError("Member ID was not found.")
        if book is None:
            raise LibraryError("ISBN was not found.")
        if book.checkout_member_id != member.member_id:
            raise LibraryError("That book is not checked out to this member.")
        member.borrowed_isbns.remove(book.isbn)
        book.checkout_date = book.due_date = None
        book.checkout_member_id = None
        self._save()
        return book


def library_from_data(data: dict[str, Any], data_path: str | Path) -> Library:
    """Build an isolated demonstration library without touching saved data."""
    path = Path(data_path)
    library = Library(path)
    library.books.clear()
    library.members.clear()
    for row in data.get("books", []):
        book = Book(**row)
        library.books[book.isbn] = book
    for row in data.get("members", []):
        member = Member(**row)
        library.members[member.member_id] = member
    return library
