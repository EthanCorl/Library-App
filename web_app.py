"""Local web interface for the JSON-backed library system."""

from __future__ import annotations

import argparse
from datetime import date
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from library import Library, LibraryError


def e(value: object) -> str:
    return escape(str(value), quote=True)


class LibraryHandler(BaseHTTPRequestHandler):
    library: Library

    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        notice = query.get("message", [""])[0]
        kind = query.get("kind", ["success"])[0]
        content = self.render_page(notice, kind)
        body = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 16_384:
                raise LibraryError("The submitted form is empty or too large.")
            fields = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            value = lambda key: fields.get(key, [""])[0].strip()
            action = urlparse(self.path).path
            if action == "/books/add":
                book = self.library.add_book(value("title"), value("author"), value("isbn"))
                message = f"Added “{book.title}”."
            elif action == "/members/add":
                member = self.library.add_member(value("first_name"), value("last_name"), value("middle_initial"))
                message = f"Added {member.full_name} with member ID {member.member_id}."
            elif action == "/checkout":
                try:
                    checkout_date = date.fromisoformat(value("checkout_date"))
                except ValueError as exc:
                    raise LibraryError("Choose a valid checkout date.") from exc
                book = self.library.checkout(value("member_id"), value("isbn"), checkout_date)
                message = f"Checked out “{book.title}”; due {book.due_date:%b %d, %Y}."
            elif action == "/return":
                book = self.library.return_book(value("member_id"), value("isbn"))
                message = f"Returned “{book.title}”."
            else:
                raise LibraryError("Unknown operation.")
            self._redirect(message, "success")
        except (LibraryError, UnicodeDecodeError, ValueError, OSError) as exc:
            self._redirect(str(exc), "error")

    def _redirect(self, message: str, kind: str) -> None:
        self.send_response(303)
        self.send_header("Location", f"/?kind={kind}&message={quote(message)}")
        self.end_headers()

    def render_page(self, notice: str, kind: str) -> str:
        books = sorted(self.library.books.values(), key=lambda book: book.title.casefold())
        members = sorted(self.library.members.values(), key=lambda member: member.full_name.casefold())
        book_rows = "".join(
            "<tr><td>" + e(book.title) + "</td><td>" + e(book.author) + "</td><td>" + e(book.isbn)
            + f"</td><td><span class='status {e(book.status.casefold().replace(' ', '-'))}'>" + e(book.status)
            + "</span></td><td>" + (e(book.checkout_date) if book.checkout_date else "—")
            + "</td><td>" + (e(book.due_date) if book.due_date else "—") + "</td></tr>"
            for book in books
        ) or "<tr><td colspan='6' class='empty'>No books registered yet.</td></tr>"
        member_rows = "".join(
            "<tr><td>" + e(member.full_name) + "</td><td><code>" + e(member.member_id) + "</code></td><td>"
            + str(len(member.borrowed_isbns)) + " of 3</td><td>"
            + (", ".join(e(self.library.books[isbn].title) for isbn in member.borrowed_isbns) or "—")
            + "</td></tr>"
            for member in members
        ) or "<tr><td colspan='4' class='empty'>No members registered yet.</td></tr>"
        notice_html = f"<div class='notice {e(kind)}' role='status'>{e(notice)}</div>" if notice else ""
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Library desk</title><style>
:root{{font-family:system-ui,sans-serif;color:#202a35;background:#f3f6f8}}body{{max-width:1100px;margin:32px auto;padding:0 20px}}h1{{margin-bottom:4px}}.sub{{color:#536273;margin-top:0}}section,.panel{{background:white;border:1px solid #dce3e8;border-radius:12px;padding:20px;margin:18px 0}}h2{{margin-top:0}}.forms{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}}form{{border:1px solid #e2e7eb;border-radius:9px;padding:15px}}label{{display:block;font-weight:600;margin:9px 0 4px}}input{{box-sizing:border-box;width:100%;padding:9px;border:1px solid #aebbc5;border-radius:6px}}button{{margin-top:12px;padding:9px 14px;border:0;border-radius:6px;background:#155e75;color:white;font-weight:650;cursor:pointer}}table{{width:100%;border-collapse:collapse}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #e5eaee}}th{{background:#f6f8fa}}.table-wrap{{overflow-x:auto}}.status{{font-weight:700}}.available{{color:#187044}}.checked-out{{color:#9a5c00}}.late{{color:#b42318}}.notice{{padding:12px;border-radius:7px;margin:16px 0}}.success{{background:#e5f6eb;color:#14532d}}.error{{background:#fde8e7;color:#8d1d17}}.empty{{color:#687784}}code{{background:#eef2f5;padding:2px 5px;border-radius:4px}}footer{{color:#667582;font-size:.9em;margin:22px 0}}@media(max-width:600px){{th,td{{padding:7px;font-size:.9em}}}}
</style><style>.section-heading{{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}}.section-heading h2{{margin:0}}.section-tools{{display:flex;align-items:center;gap:7px;flex-wrap:wrap}}.section-tools label{{margin:0}}.section-tools input{{width:190px}}.section-tools button{{margin:0;padding:8px 11px}}.row-count{{font-size:.9em;color:#596876;min-width:88px}}tr.current-result{{outline:3px solid #e5a900;outline-offset:-3px}}.collapse-toggle{{background:#526575}}[hidden]{{display:none!important}}</style></head><body><h1>Library desk</h1><p class="sub">Manage the catalog, members, checkouts, and returns.</p>{notice_html}
<section><h2>Library operations</h2><div class="forms">
<form method="post" action="/books/add"><h3>Add a book</h3><label for="title">Title</label><input id="title" name="title" required maxlength="200"><label for="author">Author</label><input id="author" name="author" required maxlength="200"><label for="isbn">ISBN</label><input id="isbn" name="isbn" required maxlength="32"><button>Add book</button></form>
<form method="post" action="/members/add"><h3>Add a member</h3><label for="first_name">First name</label><input id="first_name" name="first_name" required maxlength="100"><label for="middle_initial">Middle initial (optional)</label><input id="middle_initial" name="middle_initial" maxlength="1"><label for="last_name">Last name</label><input id="last_name" name="last_name" required maxlength="100"><button>Add member</button></form>
<form method="post" action="/checkout"><h3>Check out a book</h3><label for="checkout_member">Member ID</label><input id="checkout_member" name="member_id" required maxlength="32" placeholder="M0001"><label for="checkout_isbn">Book ISBN</label><input id="checkout_isbn" name="isbn" required maxlength="32"><label for="checkout_date">Checkout date</label><input id="checkout_date" name="checkout_date" type="date" value="{date.today().isoformat()}" max="{date.today().isoformat()}" required><button>Check out</button></form>
<form method="post" action="/return"><h3>Return a book</h3><label for="return_member">Member ID</label><input id="return_member" name="member_id" required maxlength="32" placeholder="M0001"><label for="return_isbn">Book ISBN</label><input id="return_isbn" name="isbn" required maxlength="32"><button>Return book</button></form>
</div></section><section><div class="section-heading"><h2>Books</h2><div class="section-tools"><label for="books-search">Search books</label><input id="books-search" type="search" placeholder="Any book column" aria-label="Search all book columns"><button type="button" id="books-prev" aria-label="Previous matching book">↑</button><button type="button" id="books-next" aria-label="Next matching book">↓</button><span id="books-count" class="row-count" aria-live="polite"></span><button type="button" class="collapse-toggle" id="books-toggle" aria-expanded="true">Hide</button></div></div><div id="books-content" class="table-wrap"><table id="books-table"><thead><tr><th>Title</th><th>Author</th><th>ISBN</th><th>Status</th><th>Checked out</th><th>Due</th></tr></thead><tbody>{book_rows}</tbody></table></div></section>
<section><div class="section-heading"><h2>Members</h2><div class="section-tools"><label for="members-search">Search members</label><input id="members-search" type="search" placeholder="Any member column" aria-label="Search all member columns"><button type="button" id="members-prev" aria-label="Previous matching member">↑</button><button type="button" id="members-next" aria-label="Next matching member">↓</button><span id="members-count" class="row-count" aria-live="polite"></span><button type="button" class="collapse-toggle" id="members-toggle" aria-expanded="true">Hide</button></div></div><div id="members-content" class="table-wrap"><table id="members-table"><thead><tr><th>Name</th><th>Member ID</th><th>Borrowed</th><th>Current books</th></tr></thead><tbody>{member_rows}</tbody></table></div></section><footer>Data is saved locally to the configured JSON file. Late status updates automatically by date.</footer><script>
function setupTableSearch(prefix){{const input=document.getElementById(prefix+'-search'),table=document.getElementById(prefix+'-table'),count=document.getElementById(prefix+'-count');const rows=[...table.tBodies[0].rows].filter(row=>!row.classList.contains('empty'));let matches=rows,index=-1;function update(){{const query=input.value.trim().toLocaleLowerCase();matches=rows.filter(row=>!query||row.textContent.toLocaleLowerCase().includes(query));rows.forEach(row=>{{row.hidden=!matches.includes(row);row.classList.remove('current-result')}});index=-1;count.textContent=query?`${{matches.length}} matches`:``;if(query&&matches.length)jump(1)}}function jump(direction){{if(!matches.length)return;if(index>=0)matches[index].classList.remove('current-result');index=(index+direction+matches.length)%matches.length;const row=matches[index];row.classList.add('current-result');row.scrollIntoView({{behavior:'smooth',block:'center'}});count.textContent=`${{matches.length}} matches · ${{index+1}} of ${{matches.length}}`}}input.addEventListener('input',update);document.getElementById(prefix+'-prev').addEventListener('click',()=>jump(-1));document.getElementById(prefix+'-next').addEventListener('click',()=>jump(1));document.getElementById(prefix+'-toggle').addEventListener('click',event=>{{const content=document.getElementById(prefix+'-content'),expanded=event.currentTarget.getAttribute('aria-expanded')==='true';content.hidden=expanded;event.currentTarget.setAttribute('aria-expanded',String(!expanded));event.currentTarget.textContent=expanded?'Show':'Hide'}})}}setupTableSearch('books');setupTableSearch('members');
</script></body></html>"""

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[library-web] {self.address_string()} - {fmt % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local library management web app.")
    parser.add_argument("--data", default="library_data.json", help="JSON data file (default: library_data.json)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: localhost)")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    library = Library(args.data)
    handler = type("ConfiguredLibraryHandler", (LibraryHandler,), {"library": library})
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Library desk running at http://{args.host}:{args.port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping library desk.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
