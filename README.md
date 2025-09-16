# Librarian

**Librarian** is an e-book generator supporting formats such as EPUB, PDF, and audiobook.  
It uses the [eBiblio](https://www.ebiblio.es) platform — a free digital lending service offered by public libraries in Spain.

> ⚠️ **Disclaimer:** This tool is intended solely for **personal, non-transferable reading** of content made available through a public service. It is **not intended for redistribution** of any generated content.

---

## 📦 Components

Librarian is a Python application composed of two main parts:

- A **core module** that uses [Selenium](https://www.selenium.dev/) to simulate user navigation while reading or listening to digital content. It captures the content, adapts it, and generates e-book files.
- A **user interface**, available in two versions:
  - `qt`: a full-featured interface built with PyQt5
  - `tk`: a basic interface using Tkinter

---

## 🚀 Features

With Librarian, you can:

- Download books in the following formats:
  - `EPUB`, `FIXED_EPUB`, `FIXED_EPUB_AS_PDF`, `PDF`, `AUDIOBOOK`
- Download newspapers and magazines in PDF format
- Create PDFs from a directory of images
- Resize images in a directory to reduce e-book size
- Detect and notify about newly published documents
- Capture a user's list of favorite documents
- Retrieve a user's reading history
- Generate a `.ncx` "Table of Contents" file from an XHTML document for inclusion in EPUB files
- Switch between user accounts

> ⚠️ **Note:** Some features may not work depending on the user's **Autonomous Community** in Spain.  
> ➤ Access credentials must be set in the file: `publisher/constants.py`.

---

## 💻 Installation

### ✅ Requirements

- **Python 3.11** (recommended)
- Windows OS (required to run the `.cmd` launcher scripts)
- [`pip`](https://pip.pypa.io/en/stable/installation/)

> 🚫 Python 3.12+ is **not supported**, due to incompatibility with `pyqtdarktheme`.

---

### 📥 Setup

1. **Clone this repository**

```bash
git clone https://github.com/DiegoAlatriste/librarian.git
cd librarian
```

2. **(Optional) Create a virtual environment**

```bash
python -m venv venv
venv\Scripts\activate
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

4. **Add your eBiblio access credentials**

Open the file:

```bash
publisher/settings.py
```

and set your personal credentials. These are required to access your content.

---

### ▶️ Run the Application

Use the launcher scripts provided in the `scripts/` folder to start the application:

| Interface     | Launch Command                | Description                 |
|---------------|-------------------------------|-----------------------------|
| Qt (full) | `scripts\PublisherGui.qt.cmd` | Full-featured UI            |
| Tkinter (basic)     | `scripts\PublisherGui.tk.cmd` | Minimal UI with basic tools |

You can double-click the `.cmd` file from Windows Explorer or run it via the terminal:

```bash
scripts\PublisherGui.qt.cmd
```

---

## 📚 Notable Dependencies

| Package           | Purpose |
|-------------------|---------|
| `selenium`, `selenium-wire` | Simulate browser sessions and capture digital content |
| `pandas`          | Process reading history and lists |
| `schedule`        | Automate periodic catalog checks |
| `lxml`, `beautifulsoup4` | Generate and parse HTML/XML |
| `humanfriendly`   | Format numbers and file sizes |
| `mutagen`         | Edit audio file metadata |
| `Pillow` (PIL)    | Resize and process images |
| `pypdf`           | Merge and generate PDF files |
| `PyQt5`           | Create the Qt GUI |
| `playsound3`      | Play audio notifications |
| `tkinter`         | Create the Tkinter GUI (included with Python) |
| `pyqtdarktheme`   | Optional dark theme for PyQt5 UI (see note below) |

---

## ⚠️ Compatibility Notice

> `pyqtdarktheme` is **no longer maintained** and **incompatible with Python 3.12 and newer**.  
> To use the Qt interface with dark mode support, you must run Librarian with **Python 3.11**.

---

## 📄 License

This project is intended for educational and personal use only. Redistribution of captured content is not permitted.
