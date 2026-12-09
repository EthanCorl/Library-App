"""Run the required library demonstration using temporary JSON storage."""

from datetime import date, timedelta
from tempfile import TemporaryDirectory

from library import Library, LibraryError


def show(label: str, operation) -> None:
    try:
        result = operation()
        print(f"SUCCESS: {label}: {result}")
    except LibraryError as exc:
        print(f"ERROR: {label}: {exc}")


def main() -> None:
    with TemporaryDirectory(prefix="library-demo-") as directory:
        library = Library(f"{directory}/demo.json")
        print("Creating demonstration library in temporary storage.")
        for title, author, isbn in [
            ("The Left Hand of Darkness", "Ursula K. Le Guin", "DEMO-001"),
            ("Kindred", "Octavia E. Butler", "DEMO-002"),
            ("The Hobbit", "J. R. R. Tolkien", "DEMO-003"),
            ("Piranesi", "Susanna Clarke", "DEMO-004"),
            ("Beloved", "Toni Morrison", "DEMO-005"),
        ]:
            show(f"add {title}", lambda t=title, a=author, i=isbn: library.add_book(t, a, i).title)
        alice = library.add_member("Alice", "Reader")
        bob = library.add_member("Bob", "Borrower", "Q")
        show("add Alice", lambda: f"{alice.full_name} ({alice.member_id})")
        show("add Bob", lambda: f"{bob.full_name} ({bob.member_id})")

        for isbn in ("DEMO-001", "DEMO-002", "DEMO-003"):
            show(f"checkout {isbn} to Alice", lambda i=isbn: library.checkout(alice.member_id, i).title)
        show("checkout an already checked-out book", lambda: library.checkout(bob.member_id, "DEMO-001").title)
        show("checkout with invalid member ID", lambda: library.checkout("M9999", "DEMO-004").title)
        show("Alice attempts to borrow a fourth book", lambda: library.checkout(alice.member_id, "DEMO-004").title)
        show("return DEMO-002", lambda: library.return_book(alice.member_id, "DEMO-002").title)
        show("checkout DEMO-004 to Bob", lambda: library.checkout(bob.member_id, "DEMO-004").title)
        late_book = library.books["DEMO-004"]
        late_book.checkout_date = date.today() - timedelta(days=16)
        late_book.due_date = date.today() - timedelta(days=2)
        library._save()
        print(f"LATE STATUS: {late_book.title} due {late_book.due_date} is {late_book.status}.")
        print("Demonstration finished; temporary data will be removed automatically.")


if __name__ == "__main__":
    main()
