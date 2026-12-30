# Galley: notes for Claude Code

Galley is a small Markdown editor for Linux with a live, typeset preview, written as a single Python file. It's used for real writing (a class syllabus, essays, a personal project), so it must never lose or corrupt text.

## The current work

**Porting Galley from GTK 3 to GTK 4.** The plan, stages, and decisions are in `GTK4-PORT.md` (in the top folder). Read it before starting any port work, and keep its checklists up to date as stages are finished.

## The owner, and how to work with him

Alan is a writer and teacher, not a professional programmer. He uses Galley every day.

- **Explain in plain language.** Say what changed and why, in a few sentences, before or after technical detail. Avoid jargon, or explain it when it's needed.
- **Describe interface changes before building them**, and offer a quick mockup (an HTML file he can open) when the look is the question. He likes choosing between options he can see.
- **Ask before large or risky changes**: restructuring, deleting features, changing file formats or settings, or anything that touches his documents.
- **Finish each change with**: a short summary, what was tested, what couldn't be tested, and how to try it.
- **Keep him in charge of the repository.** Don't commit, push, or rewrite git history unless asked. Suggest a commit message instead.
- **Never overwrite his own files**: the icon in `docs/`, the stylesheets in `css/`, or the editor themes in `editor-themes/`. He maintains more of these than the program knows about.

## His setup

- Pop!_OS 24.04 with the COSMIC desktop, and a tiling window manager, so windows are usually full-width. Two machines; check that both have the needed packages before relying on something new.
- GTK 3 (current Galley) and GTK 4.14.5, GtkSourceView 5.12, WebKit 6.0 (2.52), libspelling 0.2 (for the port) are installed. COSMIC's GTK theme is dark-only, so don't rely on the desktop theme having a light variant.
- Zotero 9 with Better BibTeX, used through Zotero's local API on `localhost:23119`. Zotero is often not running; Galley must say so clearly rather than fail silently.
- Galley is installed by copying the program to `~/.local/bin/galley`. Its settings are in `~/.config/galley/settings.json`.

## Repository layout

- `galley`: the program (GTK 3), one Python file with no extension.
- `galley4`: the GTK 4 port, once it exists. Leave `galley` working until the port replaces it.
- `test/test_galley.py`: automated tests of the text-handling code (no window needed).
- `README.md`: the user documentation. It lists every feature, so it's also the port's checklist.
- `css/`: preview and PDF stylesheets. `editor-themes/`: GtkSourceView editor themes.
- `docs/`: the website (`index.html`), the icon and screenshot. `GTK4-PORT.md`, the port plan, is in the top folder.
- `launcher/`: the GTK 4 version's launcher file, `io.github.stockphrase.Galley.desktop` (GTK 4 Galley's application ID is the same name, so the desktop can match the window to it). Alan installs it himself; don't touch `~/.local/share/applications`.

## Commands

```bash
./galley                                            # run the GTK 3 version
./galley4                                           # run the GTK 4 version
python3 -m unittest discover test                  # test the GTK 3 version
GALLEY_FILE=galley4 python3 -m unittest discover test   # test the GTK 4 version
python3 -W error -m py_compile galley4              # check it compiles, with warnings as errors
```

Run the tests after every change, and add tests for new text-handling code. You can launch the program to check it starts and to look for warnings in the terminal, but Alan judges how it looks and feels, so ask him to try interface changes.

## How the code is written

- **One file**, divided into numbered sections with banner comments, explained in an overview at the top. Keep that structure, and update the overview when sections change.
- **Every function has a docstring**, and tricky code has comments, written for a less experienced programmer: say what it does and why, in plain words.
- **Text handling lives in module-level functions** with no GTK in them (footnotes, tables, front matter, Markdown conversion, Zotero search parsing, bibliographies). They're tested, and should carry over to the port unchanged.
- **Galley's own CSS classes start with `galley-`**, and its icons are drawn in the program (`ICONS`), not taken from the icon theme, because COSMIC's icon theme lacks many standard icons.
- **Settings are keys in the JSON settings file.** Keep existing keys working, so an upgrade doesn't lose anyone's choices.
- **Typographic punctuation in text people read** (’ “ ” …), and straight quotes in code.
- Slow work (anything that asks Zotero) runs on a thread via `in_background`, and results come back on the main loop. Never block the window.

## Decisions to keep

These were settled with Alan; don't change them without asking.

- **Layout**: tabs span the editor and preview; the side panel runs the full height of the window, on the right by default (Settings can move it left), and its button sits on its side of the header bar. The status bar runs under the editor and preview.
- **Header bar**: File and Save on the left; theme, preview, panel, and menu icons on the right.
- **Side panel views**: Outline, Citations, Files, Notes; each can be hidden in Settings.
- **Footnotes are always numbered 1, 2, 3… in reading order.** There are no named footnotes: any other label (`[^2a]`, `[^orwell]`) is flagged and renumbered. A repeated number is always a mistake, and the fix is to make the repeat a new footnote and renumber.
- **Front matter never appears in the preview, PDF, or HTML.** It's only used for the PDF's and HTML page's title properties.
- **The preview is never zoomed** with the editor's text size (zooming smeared the text).
- **Window themes**: Al Dark, Meadow, Nord, and Follow System, each with a partner editor theme, cycled by the header button. Each theme styles its own menus and drop-downs, since GTK draws them as separate windows.
- **Messages go in the status bar** for five seconds, and say what changed and how to undo it.
