# Porting Galley to GTK 4

## Why

GTK 3 is in maintenance mode. Galley works well on it, but GTK 4 brings sharper text at fractional scaling, text boxes that size themselves correctly, modern spell checking (libspelling). It also lets several of Galley's GTK 3 workarounds be deleted.

## Ground rules

- **Build the port as a new file, `galley4`.** Leave `galley` (GTK 3) untouched and working until `galley4` does everything it does. Alan keeps using `galley` meanwhile.
- **Copy the text-handling functions across unchanged.** These are the module-level functions with no GTK in them: front matter, Markdown conversion, word counts, tables, lists, headings, footnotes (renumbering, problems, notes), Zotero search parsing, and bibliographies. `python3 -m unittest discover test` must pass at every stage.
- **Keep the settings file**, `~/.config/galley/settings.json`, and its keys, so switching versions keeps every choice.
- **Match the README.** Every feature it describes is on the checklists below. If a feature has to change, ask Alan first.
- **End each stage with something Alan can run**, and list what he should try.
- **No libadwaita.** Galley styles its own window (window themes), and libadwaita would impose its own look. Plain GTK 4 only.
- **Check the GTK 4.14 documentation** before relying on any function: the notes below are a guide, and some functions are deprecated in later releases. Prefer what's current in 4.14 and not deprecated.

## What's installed

GTK 4.14.5, GtkSourceView 5.12, WebKit 6.0 (2.52), and libspelling 0.2, through these packages: `gir1.2-gtk-4.0`, `gir1.2-gtksource-5`, `gir1.2-webkit-6.0`, `gir1.2-spelling-1`. GTK 4.14 has everything the plan needs (the newer file, message, and font dialogs, list views, and event controllers all date from 4.10 or earlier).

## How Galley's GTK 3 code maps to GTK 4

| GTK 3, in Galley today | GTK 4 |
| --- | --- |
| `gi.require_version("Gtk", "3.0")`, `WebKit2` 4.1, `GtkSource` 4 | `"Gtk", "4.0"`, `WebKit` 6.0, `GtkSource` 5 |
| `Gtk.Window` + `Gtk.main()` | `Gtk.Application` + `Gtk.ApplicationWindow` (see single instance, below) |
| `pack_start` / `pack_end` / `add` / `show_all` | `append` / `prepend` / `set_child`; widgets are visible by default, so no `show_all` and no `set_no_show_all` |
| `Gtk.Paned.pack1/pack2` | `set_start_child` / `set_end_child`, with `set_resize_*_child` and `set_shrink_*_child` |
| `Gtk.Menu`, `Gtk.MenuItem`, `CheckMenuItem`, radio items, `MenuBar` | `Gio.Menu` models with `Gio.SimpleAction` (stateful actions for ticks and radio choices), shown by `Gtk.PopoverMenuBar` / `Gtk.MenuButton` |
| Accelerators on an accel group | `application.set_accels_for_action()` |
| The editor's `populate-popup` (right-click menu) | `GtkSource.View.set_extra_menu()` with a menu model |
| `key-press-event`, `focus-in/out-event`, `button-press-event` | `Gtk.EventControllerKey`, `Gtk.EventControllerFocus`, `Gtk.GestureClick` |
| `size-allocate` signal | `notify::width` / `notify::height`, or a resize-aware layout |
| `Gtk.FileChooserNative`, `MessageDialog`, `FontChooserDialog` | `Gtk.FileDialog`, `Gtk.AlertDialog`, `Gtk.FontDialog` (asynchronous: they call back with the result) |
| `Gtk.TreeView` + `TreeStore` (the Files view) | `Gtk.ListView` + `Gtk.TreeListModel` (TreeView is deprecated in GTK 4) |
| `Gtk.StyleContext.add_provider_for_screen` | the display-based equivalent (check which is current in 4.14) |
| `Gtk.Popover(relative_to=…)` (citation suggestions) | `popover.set_parent(widget)`; turn off autohide so typing continues in the search box |
| `GtkSource` buffer `begin/end_not_undoable_action` | `begin/end_irreversible_action` |
| gspell (`Gspell.TextView…basic_setup`) | libspelling: a `Spelling.TextBufferAdapter` on each buffer, its menu model added to the editor's extra menu, and its action group added to the editor |
| WebKit `run_javascript` / `evaluate_javascript` | `evaluate_javascript` (WebKit 6) |
| Editor themes from `~/.local/share/gtksourceview-4/styles` | GtkSourceView 5 looks in `gtksourceview-5/styles`: add the `-4` folder and `editor-themes/` to the search path, so Alan's themes still appear. The theme file format is the same. |

## Workarounds to remove or rethink

- **Note box sizing** (`_fit_note`, `_fit_note_later`): Galley measures each note's text with Pango because a GTK 3 text box can't size itself. In GTK 4 it can: delete the workaround and let the box size itself, then check long notes show in full.
- **`PANEL_SCROLL = EXTERNAL`**: stops panel contents from setting the panel's width. Check whether GTK 4 still needs it; keep it if the panel won't shrink without it.
- **The shrinking-button and panel-width workarounds** (`shrinking_button`, non-homogeneous stack): re-test, and keep only what's still needed.
- **Single instance**: GTK 3 Galley uses a private socket so a second launch sends its files to the running window. `Gtk.Application` does this itself, but it needs an application ID, and on Wayland the window is matched to its launcher by that ID. Using `io.github.stockphrase.Galley` means renaming the launcher to `io.github.stockphrase.Galley.desktop`. Discuss with Alan before changing the launcher.
- **Menus styled separately by each window theme**: GTK 4's menus are popovers, so the theme rules for `menu`/`menuitem` become rules for `popover.menu` and its items. Recheck every theme.
- **The tab row** (a `Gtk.Notebook` holding empty placeholder pages, with the editors in a `Gtk.Stack`): this still works in GTK 4. Keep it unless there's a clear gain.

## Stages

Each stage ends with `galley4` running and the tests passing. Tick items off here as they're done.

### Stage 1: the core

*Status: `galley4` is written and starts cleanly. A scripted check of the real window passed for: loading a file, typing, the live preview, saving, find and Replace, new/switch/close tabs, preview on/off, text size, line length, focus mode, editor themes, outside-change detection, HTML and PDF export, the recent-files list, and saving the session. Alan has not tried it yet, so nothing below is ticked. Not yet checked at all: Replace All as one undo step, autosave, session restore, Ctrl+Tab and the other keyboard shortcuts, the unsaved-changes prompts, links to other Markdown files, the editor font dialog, and how it looks.*

- [ ] Application and window; header bar with File and Save on the left; preview and panel buttons on the right (menus can be placeholders until stage 2)
- [ ] Tabs across the editor and preview; new, open, close, reorder, Ctrl+Tab; one tab per file; open in a new tab or the current one (setting)
- [ ] The editor: GtkSourceView 5, Markdown highlighting, editor themes (including Alan's), line length and centering, focus mode dimming, text size, editor font
- [ ] The preview: WebKit 6, the same page and `UPDATE_JS`, relative images and links, follow-the-edit scrolling, links to other Markdown files opening as tabs, never zoomed
- [ ] Opening, saving (atomic), Save As, recent files, unsaved-changes prompts, closing
- [ ] Outside-change detection with the reload notice; autosave; session restore
- [ ] Find and replace (Ctrl+F, Ctrl+H, F3, Replace All as one undo step)
- [ ] Status bar: word count, selection counts, stylesheet name, messages
- [ ] Stylesheets for the preview, and PDF and HTML export (WeasyPrint)

### Stage 2: menus, shortcuts, and editing commands

*Status: written, and the editing commands (bold, headings, lists, quotes, links, smart Enter and Tab, tables, footnotes) are covered by new window-free tests in `test/test_editing.py`. Not yet tried in the real window by Alan, so nothing below is ticked. Left for Stage 3 because they need the side panel: the Zotero items in the right-click menu (the menu has the entry, which says so for now), Open Folder, and the Bibliography Style setting.*

- [ ] File and Settings menus as actions and menu models, with every current item, tick, and radio choice
- [ ] All keyboard shortcuts (see the README table and the Shortcuts window)
- [ ] The right-click menu: formatting, Paragraph, Table, Footnotes, and Zotero submenus
- [ ] Formatting commands, smart lists, tables (insert, tidy this, tidy all, Tab between cells, no wrapping)
- [ ] Footnotes: insert (keeping order), renumber, renumber on save, the status bar's footnote issues menu, including making a repeat a new footnote
- [ ] Copy as formatted text; the keyboard shortcuts window

### Stage 3: the side panel

*Status: written; nothing in it has been tried in a window yet, so nothing below is ticked. The Files tree's logic (reading folders only when opened, refreshing while keeping open folders open, finding and selecting the current file) is covered by window-free tests in `test/test_panel.py`. Not checked at all: how any of the four views look, the Zotero searches against a running Zotero, the search drop-down, and the Notes boxes showing whole notes. Left for Stage 4: window-theme colours for the panel and the accents per theme, and spell checking in the note boxes. Typing a name to jump to it in the Files tree is gone (GTK 4's list has no such search).*

- [ ] The panel on either side, full height, remembered width, views chosen in Settings, the view switcher
- [ ] Outline: headings, click to jump in editor and preview
- [ ] Citations: search, the suggestions drop-down (options, tags, collections, types, hints, "Zotero isn't open" messages), linking, bibliography
- [ ] Files: project folder or the current file's folder, a tree with live updates, highlighting the current file (`Gtk.ListView` + `Gtk.TreeListModel`)
- [ ] Notes: stacked note buttons, one open at a time, editing that writes into the document without moving the editor, Show in text, Insert and Renumber, accents per theme

### Stage 4: finishing

*Status: spell checking (editor and note boxes), the window themes with their theme button and Settings choices, and the drawn icons are written; none has been tried in a window, so nothing below is ticked. Window-theme style rules are rewritten for GTK 4 and checked by `test/test_themes.py` (GTK reads them without complaint; how they look is Alan's call). Spell checking: libspelling is now installed here and the checker loads (Enchant 2); Galley still goes without it quietly if it's missing on the other machine. One-window handling now uses `Gtk.Application` (application ID `io.github.stockphrase.Galley`); the matching launcher file is in `launcher/` for Alan to install himself (not tried: it needs a window and the desktop's session bus). The README and website are updated for GTK 4 (they describe the program installed as `galley`, which is accurate once `galley4` replaces it). Flatpak is dropped from the plan. Waiting on Alan: replacing `galley` (he chose to wait until he's tried `galley4`).*

- [ ] Spell checking with libspelling, in the editor and the note boxes
- [ ] Window themes (Al Dark, Meadow, Nord, Follow System), their partner editor themes, the cycle button, menus and popovers styled in each
- [ ] Galley's own icons
- [ ] One window for all files (single instance)
- [x] Update the README and website (Flatpak dropped from the plan)
- [x] With Alan's agreement, replace `galley` with `galley4` (done: `galley4` is now `galley`; the last GTK 3 version is `galley-gtk3`)

## Testing

- `python3 -m unittest discover test` after every change. Add tests for any new text-handling code.
- `python3 -W error -m py_compile galley` to catch syntax errors and warnings.
- Launch `./galley` to check it starts without errors or GTK warnings in the terminal.
- At the end of each stage, give Alan a short list of things to try, in plain language.
