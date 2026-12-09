# Library Management System

A local library desk built with Python's standard library. It uses an object-oriented model and stores its catalog and active checkouts in JSON.

## Classes and data flow

- `Book` stores book details and active checkout dates. Its `status` property derives Available, Checked Out, or Late from the current date.
- `Member` stores a generated member ID, name, and borrowed ISBNs.
- `Library` enforces catalog, member, checkout, and return rules and keeps member/book checkout relationships consistent.
- `LibraryHandler` renders the web page and handles form submissions. It calls `Library` operations, which save successful changes to JSON.

`library_data.json` is created in the current directory after the first change. The app reads it at startup. Missing or empty files start with an empty collection; malformed or inconsistent files produce a clear startup error and remain unchanged. Writes use a temporary file followed by an atomic replacement. Checkout dates are ISO dates, and due dates are 14 days after checkout.

## Run

Python 3.10 or newer is recommended. No third-party dependencies are required.

```powershell
python web_app.py
```

Open <http://127.0.0.1:8080/>. To choose a different JSON path or port:

The checkout form includes a date picker (future dates are rejected). The Books and Members tables can be collapsed, and each table has a search box that scans all displayed columns with previous/next match buttons.

```powershell
python web_app.py --data path\to\library.json --port 8080
```

The server binds to localhost by default. Stop it with Ctrl+C.

## Desktop window

Run the native Tkinter interface without starting a web server:

```powershell
python desktop_app.py
```

It uses the same `Library` model and JSON format. The desktop app reads and updates `library_data.json` beside the script; when packaged as an executable, it reads and updates the JSON file beside the executable.

To build a Windows executable, install PyInstaller on Windows and run:

```powershell
python -m pip install pyinstaller
pyinstaller --onefile --windowed --name LibraryManagementSystem desktop_app.py
```

Copy `library_data.json` beside `dist\LibraryManagementSystem.exe` before launching if you want to start with the current catalog. If no data file is present, it is created after the first successful change.

## Demonstration and verification

Run the required operation walkthrough using temporary data, which is removed when the demonstration finishes:

```powershell
python demo.py
```

Run automated checks, including checkout limits, invalid inputs, late status, return behavior, JSON restart persistence, and malformed/empty files:

```powershell
python -m unittest -v
```
