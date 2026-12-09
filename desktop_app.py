"""Standalone Tkinter interface for the JSON-backed library system."""

from __future__ import annotations

import calendar
import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable

from library import Library, LibraryError


def data_file_path() -> Path:
    """Return the writable JSON path beside the script or frozen executable."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "library_data.json"
    return Path(__file__).resolve().parent / "library_data.json"


class CalendarPicker(ttk.Frame):
    """A standard-library date picker with a calendar popup."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.value = tk.StringVar(value=date.today().isoformat())
        self.entry = ttk.Entry(self, textvariable=self.value, width=12, state="readonly")
        self.entry.pack(side="left", fill="x", expand=True)
        ttk.Button(self, text="Calendar", command=self._open_calendar).pack(side="left", padx=(5, 0))

    def get_date(self) -> date:
        """Return the selected date or raise a clear validation error."""
        try:
            selected = date.fromisoformat(self.value.get())
        except ValueError as exc:
            raise LibraryError("Choose a valid checkout date.") from exc
        if selected > date.today():
            raise LibraryError("Checkout date cannot be in the future.")
        return selected

    def _open_calendar(self) -> None:
        selected = self.get_date()
        year, month = selected.year, selected.month
        popup = tk.Toplevel(self)
        popup.title("Choose checkout date")
        popup.transient(self.winfo_toplevel())
        popup.grab_set()
        header = ttk.Frame(popup, padding=8)
        header.pack(fill="x")
        title = ttk.Label(header, anchor="center")
        title.pack(side="left", fill="x", expand=True)
        calendar_frame = ttk.Frame(popup, padding=(8, 0, 8, 8))
        calendar_frame.pack()

        def render_month(target_year: int, target_month: int) -> None:
            for child in calendar_frame.winfo_children():
                child.destroy()
            title.configure(text=f"{calendar.month_name[target_month]} {target_year}")
            for column, weekday in enumerate(("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")):
                ttk.Label(calendar_frame, text=weekday, width=4, anchor="center").grid(row=0, column=column)
            for row_number, week in enumerate(calendar.monthcalendar(target_year, target_month), start=1):
                for column, day_number in enumerate(week):
                    if day_number == 0:
                        ttk.Label(calendar_frame, text="", width=4).grid(row=row_number, column=column)
                        continue
                    chosen = date(target_year, target_month, day_number)
                    button = ttk.Button(
                        calendar_frame,
                        text=str(day_number),
                        width=3,
                        command=lambda value=chosen: self._select_date(value, popup),
                    )
                    if chosen > date.today():
                        button.state(["disabled"])
                    button.grid(row=row_number, column=column, padx=1, pady=1)

        def change_month(delta: int) -> None:
            nonlocal year, month
            month += delta
            if month < 1:
                year, month = year - 1, 12
            elif month > 12:
                year, month = year + 1, 1
            render_month(year, month)

        ttk.Button(header, text="‹", width=3, command=lambda: change_month(-1)).pack(side="left")
        # Repack title between the navigation controls.
        title.pack_forget()
        title.pack(side="left", fill="x", expand=True)
        ttk.Button(header, text="›", width=3, command=lambda: change_month(1)).pack(side="right")
        render_month(year, month)

    def _select_date(self, selected: date, popup: tk.Toplevel) -> None:
        self.value.set(selected.isoformat())
        popup.destroy()


class TablePanel(ttk.LabelFrame):
    """A searchable, collapsible table with previous/next match navigation."""

    def __init__(self, master: tk.Misc, title: str, columns: list[tuple[str, str]]) -> None:
        super().__init__(master, text=title, padding=8)
        self.title = title
        self.columns = columns
        self.rows: list[tuple[str, tuple[str, ...]]] = []
        self.matches: list[str] = []
        self.match_index = -1
        self.search_value = tk.StringVar()
        heading = ttk.Frame(self)
        heading.pack(fill="x", pady=(0, 7))
        ttk.Label(heading, text=f"Search {title.lower()}:").pack(side="left", padx=(0, 6))
        search = ttk.Entry(heading, textvariable=self.search_value, width=26)
        search.pack(side="left", fill="x", expand=True)
        search.bind("<KeyRelease>", self._apply_search)
        ttk.Button(heading, text="↑", width=3, command=lambda: self._move_match(-1)).pack(side="left", padx=(5, 2))
        ttk.Button(heading, text="↓", width=3, command=lambda: self._move_match(1)).pack(side="left", padx=2)
        self.count_label = ttk.Label(heading, text="", width=19, anchor="center")
        self.count_label.pack(side="left", padx=4)
        self.toggle_button = ttk.Button(heading, text="Hide", command=self._toggle)
        self.toggle_button.pack(side="right", padx=(6, 0))

        self.table_frame = ttk.Frame(self)
        self.table_frame.pack(fill="both", expand=True)
        identifiers = [column[0] for column in columns]
        self.tree = ttk.Treeview(self.table_frame, columns=identifiers, show="headings", height=9)
        for identifier, label in columns:
            self.tree.heading(identifier, text=label)
            self.tree.column(identifier, width=150, minwidth=80, stretch=True)
        vertical = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(self.table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.table_frame.rowconfigure(0, weight=1)
        self.table_frame.columnconfigure(0, weight=1)
        self.tree.tag_configure("current", background="#fff0b3")

    def set_rows(self, rows: list[tuple[str, tuple[str, ...]]]) -> None:
        self.rows = rows
        self._apply_search()

    def _apply_search(self, _event: tk.Event | None = None) -> None:
        query = self.search_value.get().strip().casefold()
        filtered = [
            row for row in self.rows
            if not query or any(query in value.casefold() for value in row[1])
        ]
        self.tree.delete(*self.tree.get_children())
        self.matches = []
        for item_id, values in filtered:
            self.tree.insert("", "end", iid=item_id, values=values)
            self.matches.append(item_id)
        self.match_index = -1
        self.count_label.configure(text=f"{len(filtered)} matches" if query else "")
        if query and self.matches:
            self._move_match(1)

    def _move_match(self, direction: int) -> None:
        if not self.matches:
            return
        if self.match_index >= 0:
            self.tree.item(self.matches[self.match_index], tags=())
        self.match_index = (self.match_index + direction) % len(self.matches)
        item_id = self.matches[self.match_index]
        self.tree.item(item_id, tags=("current",))
        self.tree.selection_set(item_id)
        self.tree.focus(item_id)
        self.tree.see(item_id)
        if self.search_value.get().strip():
            self.count_label.configure(text=f"{len(self.matches)} matches · {self.match_index + 1} of {len(self.matches)}")

    def _toggle(self) -> None:
        if self.table_frame.winfo_manager():
            self.table_frame.pack_forget()
            self.toggle_button.configure(text="Show")
        else:
            self.table_frame.pack(fill="both", expand=True)
            self.toggle_button.configure(text="Hide")


class LibraryDesktop:
    """Build and coordinate the standalone library management window."""

    def __init__(self, root: tk.Tk, library: Library) -> None:
        self.root = root
        self.library = library
        root.title("Library Management System")
        root.geometry("1180x860")
        root.minsize(900, 680)

        outer = ttk.Frame(root, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Library Management System", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(outer, text=f"Local data file: {library.data_path}").pack(anchor="w", pady=(2, 10))
        self.status = tk.StringVar(value="Ready")
        self.status_label = ttk.Label(outer, textvariable=self.status, padding=(8, 6), relief="groove")
        self.status_label.pack(fill="x", pady=(0, 10))

        operations = ttk.Frame(outer)
        operations.pack(fill="x", pady=(0, 10))
        for column in range(2):
            operations.columnconfigure(column, weight=1)
        self._build_add_book(operations).grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=4)
        self._build_add_member(operations).grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=4)
        self._build_checkout(operations).grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=4)
        self._build_return(operations).grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=4)

        self.books_panel = TablePanel(outer, "Books", [
            ("title", "Title"), ("author", "Author"), ("isbn", "ISBN"),
            ("status", "Status"), ("checkout", "Checked out"), ("due", "Due"),
        ])
        self.books_panel.pack(fill="both", expand=True, pady=(0, 8))
        self.members_panel = TablePanel(outer, "Members", [
            ("name", "Name"), ("member_id", "Member ID"),
            ("borrowed_count", "Borrowed"), ("borrowed", "Current books"),
        ])
        self.members_panel.pack(fill="both", expand=True)
        self.refresh()

    @staticmethod
    def _labeled_entry(parent: ttk.Frame, label: str, width: int = 24) -> ttk.Entry:
        field = ttk.Frame(parent)
        field.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Label(field, text=label).pack(anchor="w")
        entry = ttk.Entry(field, width=width)
        entry.pack(fill="x", pady=(3, 0))
        return entry

    def _build_add_book(self, parent: ttk.Frame) -> ttk.LabelFrame:
        panel = ttk.LabelFrame(parent, text="Add a book", padding=9)
        row = ttk.Frame(panel)
        row.pack(fill="x")
        title = self._labeled_entry(row, "Title")
        author = self._labeled_entry(row, "Author")
        isbn = self._labeled_entry(row, "ISBN")
        ttk.Button(panel, text="Add book", command=lambda: self._run(
            lambda: self.library.add_book(title.get(), author.get(), isbn.get()), "Book added."
        )).pack(anchor="e", pady=(7, 0))
        return panel

    def _build_add_member(self, parent: ttk.Frame) -> ttk.LabelFrame:
        panel = ttk.LabelFrame(parent, text="Add a member", padding=9)
        row = ttk.Frame(panel)
        row.pack(fill="x")
        first = self._labeled_entry(row, "First name")
        middle = self._labeled_entry(row, "Middle initial (optional)", width=6)
        last = self._labeled_entry(row, "Last name")
        ttk.Button(panel, text="Add member", command=lambda: self._run(
            lambda: self.library.add_member(first.get(), last.get(), middle.get()), "Member added."
        )).pack(anchor="e", pady=(7, 0))
        return panel

    def _build_checkout(self, parent: ttk.Frame) -> ttk.LabelFrame:
        panel = ttk.LabelFrame(parent, text="Check out a book", padding=9)
        row = ttk.Frame(panel)
        row.pack(fill="x")
        member_id = self._labeled_entry(row, "Member ID")
        isbn = self._labeled_entry(row, "Book ISBN")
        date_field = ttk.Frame(row)
        date_field.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Label(date_field, text="Checkout date").pack(anchor="w")
        picker = CalendarPicker(date_field)
        picker.pack(fill="x", pady=(3, 0))
        def checkout() -> None:
            selected_date = picker.get_date()
            book = self.library.checkout(member_id.get(), isbn.get(), selected_date)
            return None
        ttk.Button(panel, text="Check out", command=lambda: self._run(checkout, "Book checked out.")).pack(anchor="e", pady=(7, 0))
        return panel

    def _build_return(self, parent: ttk.Frame) -> ttk.LabelFrame:
        panel = ttk.LabelFrame(parent, text="Return a book", padding=9)
        row = ttk.Frame(panel)
        row.pack(fill="x")
        member_id = self._labeled_entry(row, "Member ID")
        isbn = self._labeled_entry(row, "Book ISBN")
        ttk.Button(panel, text="Return book", command=lambda: self._run(
            lambda: self.library.return_book(member_id.get(), isbn.get()), "Book returned."
        )).pack(anchor="e", pady=(7, 0))
        return panel

    def _run(self, operation: Callable[[], object], success_message: str) -> None:
        try:
            operation()
            self.status.set(success_message)
            self.status_label.configure(foreground="#176b3a")
            self.refresh()
        except (LibraryError, ValueError, OSError) as exc:
            self.status.set(str(exc))
            self.status_label.configure(foreground="#a11d1a")
            messagebox.showerror("Could not complete operation", str(exc), parent=self.root)

    def refresh(self) -> None:
        book_rows = [
            (f"book-{index}", (
                book.title, book.author, book.isbn, book.status,
                book.checkout_date.isoformat() if book.checkout_date else "—",
                book.due_date.isoformat() if book.due_date else "—",
            ))
            for index, book in enumerate(sorted(self.library.books.values(), key=lambda item: item.title.casefold()))
        ]
        member_rows = [
            (f"member-{index}", (
                member.full_name, member.member_id, f"{len(member.borrowed_isbns)} of 3",
                ", ".join(self.library.books[isbn].title for isbn in member.borrowed_isbns) or "—",
            ))
            for index, member in enumerate(sorted(self.library.members.values(), key=lambda item: item.full_name.casefold()))
        ]
        self.books_panel.set_rows(book_rows)
        self.members_panel.set_rows(member_rows)


def main() -> None:
    """Start the desktop application without launching a web server."""
    root = tk.Tk()
    try:
        library = Library(data_file_path())
    except (OSError, ValueError) as exc:
        messagebox.showerror("Library data could not be opened", str(exc), parent=root)
        root.destroy()
        return
    LibraryDesktop(root, library)
    root.mainloop()


if __name__ == "__main__":
    main()
