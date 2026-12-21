<p align="center">
  <img src="docs/galley.svg" width="96" height="96" alt="">
</p>

<h1 align="center">Galley</h1>

<p align="center">
  A small Markdown editor for Linux with a live, typeset preview.<br>
  <a href="https://YOUR-USERNAME.github.io/YOUR-REPO/">Website</a>
</p>

---

Galley puts your Markdown on the left and a styled preview on the right. The preview updates as you type, uses any CSS stylesheet you choose, and exports to PDF with working links, footnotes and page numbers. It's a single Python file built on GTK and WebKit, which most Linux desktops already have.

<!-- Add a screenshot: save one as docs/screenshot.png and uncomment this line.
![Galley with a syllabus open: Markdown on the left, typeset preview on the right](docs/screenshot.png)
-->

## Features

- **Live preview** in the stylesheet of your choice, which follows your typing and scrolls to the part you're editing.
- **Tabs** for working on several files at once; the preview shows the current one and remembers where you were in each.
- **PDF export** in the same style, with clickable links and footnotes, page numbers and sensible page breaks.
- **Formatting shortcuts** for bold, italics, code, links, headings, lists and quotes.
- **Find** with highlighted matches and a match counter.
- **Spell checking**, Markdown syntax highlighting, undo, and editor themes in light and dark.
- **YAML front matter** is recognized: `title`, `subtitle`, `author` and `date` appear as a title block, and set the PDF's title and author.
- **Remembers your setup**: the stylesheet and editor theme are kept between sessions, and recent files are a click away.

## Requirements

Galley is tested on Pop!_OS and should work on any recent Debian or Ubuntu system. It needs:

- Python 3 with GTK 3 and WebKitGTK (4.1 or 4.0)
- [Python-Markdown](https://python-markdown.github.io/)
- [WeasyPrint](https://weasyprint.org/), for PDF export
- Optional: GtkSourceView 4 (highlighting, themes, undo, find highlighting), gspell (spell checking) and PyYAML (front matter; a simple fallback is built in)

## Installation

**1. Install the dependencies**

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
  gir1.2-gtksource-4 gir1.2-gspell-1 hunspell-en-us \
  python3-markdown python3-yaml weasyprint fonts-ebgaramond
```

**2. Install Galley and its icon**

```bash
mkdir -p ~/.local/bin ~/.local/share/icons/hicolor/scalable/apps
curl -L -o ~/.local/bin/galley https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-REPO/main/galley
chmod +x ~/.local/bin/galley
curl -L -o ~/.local/share/icons/hicolor/scalable/apps/galley.svg \
  https://raw.githubusercontent.com/YOUR-USERNAME/YOUR-REPO/main/docs/galley.svg
```

If `~/.local/bin` isn't on your `PATH`, add it:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
```

**3. Add Galley to your app menu**

```bash
mkdir -p ~/.local/share/applications
cat > ~/.local/share/applications/galley.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Galley
Comment=Write Markdown with a live, typeset preview
Exec=$HOME/.local/bin/galley %F
Icon=galley
Terminal=false
Categories=Utility;TextEditor;
MimeType=text/markdown;text/x-markdown;
StartupWMClass=galley
EOF
update-desktop-database ~/.local/share/applications
```

**4. Open Markdown files with Galley (optional)**

```bash
xdg-mime default galley.desktop text/markdown
```

## Usage

Start Galley from your app menu, double-click a `.md` file, or run it from a terminal:

```bash
galley                          # an empty tab
galley notes.md                 # open a file
galley week1.md week2.md        # several files, each in its own tab
galley syllabus.md folio.css    # with a particular stylesheet
```

Choose a preview stylesheet with **Stylesheet…** and an editor theme from the drop-down in the header bar. Both are remembered.

### Keyboard shortcuts

| Action | Shortcut |
|---|---|
| New tab, open, save, save as | Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Shift+S |
| Recent files | Ctrl+R |
| Close tab, next tab, previous tab | Ctrl+W, Ctrl+Tab, Ctrl+Shift+Tab |
| Bold, italic, inline code | Ctrl+B, Ctrl+I, Ctrl+` |
| Insert a link | Ctrl+K |
| Heading level 1 to 6, normal text | Ctrl+1 to Ctrl+6, Ctrl+0 |
| Bulleted list, numbered list, quote | Ctrl+Shift+L, Ctrl+Shift+O, Ctrl+Shift+Q |
| Find, next match, previous match | Ctrl+F, F3, Shift+F3 |
| Export PDF | Ctrl+E |
| Choose stylesheet | Ctrl+Shift+Y |
| Quit | Ctrl+Q |

Formatting shortcuts toggle: press Ctrl+B again to remove bold. With nothing selected they apply to the word at the cursor.

### Front matter

A YAML block at the top of a file is hidden from the preview and used for the title block and the PDF's properties:

```yaml
---
title: "Writing 3: Technical Writing"
subtitle: Fall 2026
author: Your Name
date: September 1, 2026
---
```

## Stylesheets and themes

**Preview stylesheets** are ordinary CSS files and can live anywhere; `~/.local/share/galley/` is a tidy place for them. The repository includes:

| Stylesheet | Style |
|---|---|
| `folio.css` | Book typography in EB Garamond, with indented paragraphs and small-capital headings |
| `flexoki-book-light.css`, `flexoki-book-dark.css` | The book style in [Flexoki](https://stephango.com/flexoki) colors |
| `flexoki-notes-light.css`, `flexoki-notes-dark.css` | A clean notes style in Fira Sans, with spaced paragraphs |

The preview and the PDF use your stylesheet's screen and print rules respectively, so `@media print` and `@page` rules control the PDF: paper size, margins, page numbers and page breaks.

**Editor themes** are GtkSourceView 4 style schemes. Copy them into `~/.local/share/gtksourceview-4/styles/` and restart Galley. Most gedit themes work too.

## Known limitations

- Opening a file from the Files app while Galley is running starts a second window rather than a new tab.
- Galley doesn't notice if another program changes an open file; saving in Galley overwrites those changes.
- The editor's Markdown highlighting colors YAML front matter as ordinary Markdown.
- `~~strikethrough~~` isn't supported by the Markdown converter.

## License

Galley is released under the [LICENSE-NAME](LICENSE) license.

The Flexoki stylesheets and themes use colors from [Flexoki](https://stephango.com/flexoki) by Steph Ango, used under the MIT license.
