# Galley

![](docs/galley.svg)

A small Markdown editor for Linux with a live, typeset preview. [Website](https://stockphrase.github.io/galley/)

---

Galley puts your Markdown on the left and a styled preview on the right. The preview updates as you type, uses any CSS stylesheet you choose, and exports to PDF with working links, footnotes and page numbers. A side panel shows an outline of your document or searches your Zotero library, so you can link what you write to your sources and build a bibliography from those links. Galley is a single Python file built on GTK and WebKit, which most Linux desktops already have.

## Features

**Writing**

- **Live preview** in the stylesheet of your choice. It follows your typing, scrolls to the part you're editing, and can be hidden with one click when you just want to write.
- **Tabs** for several files at once. The preview shows the current one and remembers where you were in each.
- **Formatting shortcuts** and a right-click menu for bold, italics, code, links, headings, lists and quotes.
- **Smart lists**: Enter continues a list, numbered list or quote, and ends it on an empty item. Tab and Shift+Tab indent and outdent.
- **Tables**: insert a new table, tidy one or every table so the columns line up, and move between cells with Tab. Table rows never wrap in the editor, so tidied tables stay neat.
- **Find and replace** with highlighted matches, a match counter, and Replace All as a single undo step.
- **Footnotes** with one shortcut: Galley numbers the note, adds it where your notes are kept, and takes you there to write it. Press it again to go back.
- **Footnotes kept in order**: a footnote inserted between others gets the right number, and the ones after it are renumbered to match (Settings → Keep Footnotes in Order). Footnotes are always numbered 1, 2, 3… in reading order: Renumber Footnotes tidies ones typed by hand, turning in-between labels like 2a, or names, into the right numbers, and can run every time you save. If you type a reference such as `[^3]` by hand, Galley adds an empty note for it with the others a moment after you type the closing bracket (Ctrl+Z undoes it), and Renumber does the same for any reference still missing its note. The status bar warns about a note with no reference, a reference left with no note, two notes with the same number, numbers out of order, or a footnote number used twice; for a repeat, one click inserts a new footnote in its place, with its own note, and renumbers.
- **Spell checking**, Markdown highlighting, undo, and editor themes in light and dark.
- **A comfortable column**: set a maximum line length, so text stays readable in a full-screen or tiled window.
- **Focus mode**: full screen, editor only, the current line kept mid-screen and other paragraphs dimmed.
- **Word count**, characters and reading time, or the counts for the selected text.

**Organizing**

- **Outline** of the document's headings in the side panel. Click one to jump there in the editor and preview.
- **Notes**: every footnote in the side panel, in reading order, each in its own small box you can edit without leaving your place in the text. Insert and Renumber buttons sit at the top.
- **Files**: open a project folder and browse its Markdown files in the side panel. It updates by itself as files are added or renamed, and highlights the file you're working on.
- **YAML front matter** is recognized and left out of the preview and PDF entirely.
- **Smart punctuation** in the preview and PDF: curly quotes, en and em dashes, and ellipses. Your source stays as you typed it.

**Zotero**

- **Link text to your sources**: select some words, search your Zotero library in the side panel, and turn them into a link to the item. Links use Better BibTeX citation keys, so they stay readable.
- **Build a bibliography** from every item linked in the document, formatted by Zotero in Chicago, MLA or APA style. Run it again to update it.
- **Search with options** such as `tag:`, `collection:`, `author:` and `type:`, offered in a drop-down as you type.

**Getting documents out**

- **PDF export** in the same style, with clickable links and footnotes, page numbers and sensible page breaks.
- **HTML export**: a standalone web page with your stylesheet built in.
- **Copy as formatted text**, to paste into email, Google Docs or a learning system with the formatting intact.

**Not losing work**

- **Session restore**: Galley reopens the tabs you had last time, with the cursor where you left it.
- **Autosave**, if you turn it on: named files are saved 30 seconds after you stop typing.
- **Changes from other programs** are noticed. If you have no unsaved edits the file reloads; if you do, Galley asks whether to reload or keep your version.
- **Crash-safe saving**: a file is only replaced once the new version is completely written.

## Requirements

Galley is tested on Pop!_OS and should work on any recent Debian or Ubuntu system. It needs:

- Python 3 with GTK 4 (4.14 or newer), GtkSourceView 5 and WebKitGTK 6.0
- [Python-Markdown](https://python-markdown.github.io/)
- [WeasyPrint](https://weasyprint.org/), for PDF export
- Optional: libspelling (spell checking) and PyYAML (front matter; a simple fallback is built in)
- Optional, for the Zotero features: [Zotero](https://www.zotero.org/) with the [Better BibTeX](https://retorque.re/zotero-better-bibtex/) plugin

## Installation

**1. Install the dependencies**

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-webkit-6.0 \
  gir1.2-gtksource-5 gir1.2-spelling-1 libspelling-1-1 hunspell-en-us \
  python3-markdown python3-yaml weasyprint fonts-ebgaramond
```

**2. Install Galley and its icon**

```bash
mkdir -p ~/.local/bin ~/.local/share/icons/hicolor/scalable/apps
curl -L -o ~/.local/bin/galley https://raw.githubusercontent.com/stockphrase/galley/main/galley
chmod +x ~/.local/bin/galley
curl -L -o ~/.local/share/icons/hicolor/scalable/apps/galley.svg \
  https://raw.githubusercontent.com/stockphrase/galley/main/docs/galley.svg
```

If `~/.local/bin` isn't on your `PATH`, add it:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
```

**3. Add Galley to your app menu**

The launcher file is named after Galley's application ID, `io.github.stockphrase.Galley`, which is how the desktop matches Galley's window to its icon and keeps to a single running copy.

```bash
mkdir -p ~/.local/share/applications
cat > ~/.local/share/applications/io.github.stockphrase.Galley.desktop <<END
[Desktop Entry]
Type=Application
Name=Galley
Comment=Write Markdown with a live, typeset preview
Exec=$HOME/.local/bin/galley %F
Icon=galley
Terminal=false
Categories=Utility;TextEditor;
MimeType=text/markdown;text/x-markdown;
StartupWMClass=io.github.stockphrase.Galley
END
update-desktop-database ~/.local/share/applications
```

**4. Open Markdown files with Galley (optional)**

```bash
xdg-mime default io.github.stockphrase.Galley.desktop text/markdown
```

On COSMIC this isn't always enough, because COSMIC keeps its own list of default applications. If Markdown files still open in another program, set Galley in COSMIC Settings → Default Applications, or right-click a file and choose Open With.

### Upgrading from the GTK 3 version

Your settings (`~/.config/galley/settings.json`) and documents are not touched, and the new version reads the same settings file.

1. Install the packages in step 1 above (the GTK 4 ones are installed alongside the GTK 3 ones, so nothing is removed).
2. Update the code (`git pull`), keep a copy of the old program in case you want to go back, and install the new one:

   ```bash
   cp ~/.local/bin/galley ~/.local/bin/galley-gtk3
   install -m 755 galley ~/.local/bin/galley
   ```

   To go back to the old version, run `galley-gtk3`.
3. Replace the launcher. The new one has a different name, so remove the old file if there is one (the old name was `galley.desktop`; `ls ~/.local/share/applications | grep -i galley` shows what you have), then create the new one as in step 3 above.
4. If Galley was pinned to your dock, unpin it and pin it again from the running window, since the pin remembers the old launcher's name.
5. Check the default application for Markdown files, as described above.

## Using Galley

Start Galley from your app menu, double-click a `.md` file, or run it from a terminal:

```bash
galley                          # reopens the tabs you had last time
galley notes.md                 # open a file
galley week1.md week2.md        # several files, each in its own tab
galley essay.md folio.css       # with a particular stylesheet
galley --new-window notes.md    # a separate window, even if Galley is already open
```

If Galley is already open, files you open from a terminal or the Files app join the existing window as new tabs.

The header bar keeps to the essentials, leaving room to drag the window:

- **File** and **Save** on the left. File has new tab, open, open folder, open recent, save, export PDF or HTML, copy as formatted text, close tab and quit. Save is grayed out when there's nothing to save.
- Icons on the right, in the same order as the panes they control: the **eye** shows or hides the preview, the **panel icon** shows or hides the side panel (Outline, Citations, Files and Notes), the **half-filled circle** changes the window theme, and the **three bars** open Settings (focus mode, autosave, whether files open in new tabs, text size, editor font, line length, bibliography style, the side panel's position and views, editor theme, window theme, stylesheet, and a list of keyboard shortcuts).

The tabs run across the top of the window, above the editor and preview, and a status bar along the bottom shows the word count and the preview's stylesheet. Drag the side panel's edge to resize it. Under Settings → Side Panel you can put the panel on the left instead (its button moves with it), and choose which of its four views it offers.

Right-click in the editor for formatting, tables and Zotero commands.

### Keyboard shortcuts

Settings → Keyboard Shortcuts (or F1) lists them all inside Galley.

| Action | Shortcut |
|---|---|
| New tab, open, save, save as | Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Shift+S |
| Open recent | Ctrl+R |
| Close tab, next tab, previous tab | Ctrl+W, Ctrl+Tab, Ctrl+Shift+Tab |
| Show or hide the preview | Ctrl+Shift+P |
| Show or hide the side panel | F9 |
| Show your project's files | F8 |
| Show and edit the footnotes | F7 |
| Focus mode (Esc to leave) | F11 |
| Larger and smaller text | Ctrl+plus, Ctrl+minus |
| Find, next match, previous match | Ctrl+F, F3, Shift+F3 |
| Find and replace | Ctrl+H |
| Bold, italic, inline code | Ctrl+B, Ctrl+I, Ctrl+` |
| Insert a link | Ctrl+K |
| Insert a footnote, or jump between a footnote and its note | Ctrl+Alt+F |
| Renumber footnotes in reading order | Ctrl+Alt+Shift+F |
| Heading level 1 to 6, normal text | Ctrl+1 to Ctrl+6, Ctrl+0 |
| Bulleted list, numbered list, quote | Ctrl+Shift+L, Ctrl+Shift+O, Ctrl+Shift+Q |
| Insert table, tidy table | Ctrl+Alt+T, Ctrl+Shift+T |
| Link the selection to a Zotero item | Ctrl+Shift+K |
| Export PDF | Ctrl+E |
| Copy as formatted text | Ctrl+Shift+C |
| Choose stylesheet | Ctrl+Shift+Y |
| Keyboard shortcuts | Ctrl+? or F1 |
| Quit | Ctrl+Q |

Formatting shortcuts toggle: press Ctrl+B again to remove bold. With nothing selected they apply to the word at the cursor. In a list or table, Enter, Tab and Shift+Tab continue the list, indent it, or move between cells.

### Front matter

A YAML block at the top of a file is recognized and left out of the preview, the PDF and the HTML export, so nothing in it appears on the page. It's still used for two things you can't see: the PDF's title and author properties, and the HTML export's page title.

```yaml
---
title: "Writing 3: Technical Writing"
subtitle: Fall 2026
author: Your Name
date: September 1, 2026
---
```

## Zotero

Galley works with the Zotero desktop app while it's running. It only reads your library; it never changes it.

**Setup**

1. Install the [Better BibTeX](https://retorque.re/zotero-better-bibtex/) plugin in Zotero.
2. In Zotero's Settings → Advanced, tick **Allow other applications on this computer to communicate with Zotero**.

**Linking text to a source**

Select some text and press **Ctrl+Shift+K**. The side panel opens to **Citations**, already searching for what you selected. Double-click a result, press Enter, or click **Link Selected Text**, and your text becomes a link to the item:

```markdown
As [Strunk and White](zotero://select/items/@strunk1999) argue, …
```

Click the link in the preview to open the item in Zotero.

**Searching**

Plain words search titles and authors. Click into the search box for a drop-down of options, which combine with each other and with plain words:

| Option | Finds |
|---|---|
| `tag:style` | Items with that tag (`#style` works too) |
| `collection:"Plain style essay"` | Items in that collection |
| `author:Williams` | Items by that author |
| `title:clarity` | Items with that word in the title |
| `type:book` | Books; also `chapter`, `article`, `thesis`, `webpage` and more |
| `anywhere:"needless words"` | Everything, including abstracts, notes and PDF text |

After `tag:`, `collection:` or `type:`, the drop-down suggests names from your library.

**The bibliography**

Click **Update Bibliography** in the Citations panel (or right-click → Zotero → Insert or Update Bibliography). Galley collects every Zotero item linked in the document, asks Zotero to format them, and inserts them as an ordinary Markdown section. Run it again after adding links and it replaces the old section in place. Choose the style under Settings → Bibliography Style: Chicago (notes and bibliography or author-date), MLA, or APA.

## Window themes

Galley has three window themes of its own, which color its header bar, tabs, side panel, status bar and buttons:

- **Al Dark**: warm charcoal with Pop orange and cyan.
- **Meadow**: pale sage paper with forest greens and orange.
- **Nord**: the Nord palette's layered Polar Night with frost blue.

The half-filled circle in the header bar cycles through them, and **Settings → Window Theme** picks one directly, or **Follow System** to use your desktop's look. Each has a partner editor theme that's switched on with it (turn off **Change the Editor Theme Too** to keep your own). The preview always follows your stylesheet.

## Stylesheets and themes

**Preview stylesheets** are ordinary CSS files and can live anywhere; `~/.local/share/galley/` is a tidy place for them. The repository includes:

| Stylesheet | Style |
|---|---|
| `folio.css` | Book typography in EB Garamond, with indented paragraphs and small-capital headings |
| `flexoki-book-light.css`, `flexoki-book-dark.css` | The book style in [Flexoki](https://stephango.com/flexoki) colors |
| `flexoki-notes-light.css`, `flexoki-notes-dark.css` | A clean notes style in Fira Sans, with spaced paragraphs |

The preview uses your stylesheet's screen rules and the PDF its print rules, so `@media print` and `@page` rules control the PDF: paper size, margins, page numbers and page breaks.

**Editor themes** are GtkSourceView style schemes. Copy them into `~/.local/share/gtksourceview-5/styles/` (the older `gtksourceview-4/styles/` folder is read too) and restart Galley; they appear under Settings → Editor Theme. Most gedit themes work too. The repository includes Ember Light and Dark (Markdown structure in orange), Galley Braun Light and Galley Leaf.

## Testing

Galley comes with automated tests for its text handling: front matter, Markdown conversion, word counts, tables, lists, headings, footnotes, Zotero searches and bibliography entries. Run them after changing Galley:

```bash
python3 -m unittest discover test
```

## Known limitations

- `~~strikethrough~~` isn't supported by the Markdown converter.
- The editor's highlighting colors YAML front matter as ordinary Markdown.
- `zotero:` links only work on a computer with your Zotero library, and `collection:` searches don't include subcollections.
- Menu items don't show hover hints, and you can't type a name to jump to it in the Files view; GTK 4 offers neither.

## License

Galley is released under the [LICENSE-NAME](LICENSE) license.

The Flexoki stylesheets and themes use colors from [Flexoki](https://stephango.com/flexoki) by Steph Ango, used under the MIT license.
