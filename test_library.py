"""Automated checks for library rules and JSON persistence."""

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from library import Library, LibraryError


class LibraryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "library.json"
        self.library = Library(self.path)
        self.member = self.library.add_member("Ada", "Lovelace")
        for n in range(1, 5):
            self.library.add_book(f"Book {n}", "Author", f"ISBN-{n}")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_checkout_due_date_and_status(self) -> None:
        book = self.library.checkout(self.member.member_id, "ISBN-1")
        self.assertEqual(book.due_date, date.today() + timedelta(days=14))
        self.assertEqual(book.status, "Checked Out")
        book.due_date = date.today()
        self.assertEqual(book.status, "Checked Out")
        book.due_date = date.today() - timedelta(days=1)
        self.assertEqual(book.status, "Late")

    def test_borrowing_limit_and_return(self) -> None:
        for n in range(1, 4):
            self.library.checkout(self.member.member_id, f"ISBN-{n}")
        with self.assertRaisesRegex(LibraryError, "no more than three"):
            self.library.checkout(self.member.member_id, "ISBN-4")
        self.library.return_book(self.member.member_id, "ISBN-2")
        self.assertEqual(len(self.member.borrowed_isbns), 2)
        self.assertEqual(self.library.books["ISBN-2"].status, "Available")
        self.assertIsNone(self.library.books["ISBN-2"].due_date)

    def test_duplicate_isbn_and_invalid_member(self) -> None:
        with self.assertRaisesRegex(LibraryError, "already exists"):
            self.library.add_book("Duplicate", "Author", "ISBN-1")
        with self.assertRaisesRegex(LibraryError, "not found"):
            self.library.checkout("missing", "ISBN-1")

    def test_saved_data_loads_after_restart(self) -> None:
        self.library.checkout(self.member.member_id, "ISBN-1")
        reopened = Library(self.path)
        self.assertEqual(reopened.books["ISBN-1"].checkout_member_id, self.member.member_id)
        self.assertEqual(reopened.members[self.member.member_id].borrowed_isbns, ["ISBN-1"])
        reopened.return_book(self.member.member_id, "ISBN-1")
        restarted_again = Library(self.path)
        self.assertEqual(restarted_again.books["ISBN-1"].status, "Available")
        self.assertEqual(restarted_again.members[self.member.member_id].borrowed_isbns, [])

    def test_empty_and_invalid_json(self) -> None:
        empty_path = Path(self.temp_dir.name) / "empty.json"
        empty_path.write_text("", encoding="utf-8")
        self.assertEqual(Library(empty_path).books, {})
        bad_path = Path(self.temp_dir.name) / "bad.json"
        bad_path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "left unchanged"):
            Library(bad_path)
        self.assertEqual(bad_path.read_text(encoding="utf-8"), "{broken")


if __name__ == "__main__":
    unittest.main()
