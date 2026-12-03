#!/usr/bin/env python3
"""mdpreview-gtk - a tiny Markdown editor with a live, CSS-styled preview.

Usage: mdpreview-gtk.py [FILE.md] [STYLE.css]

Needs GTK 3, WebKitGTK and the Python 'markdown' package. GtkSourceView 4
is optional and adds editor themes, Markdown highlighting and undo.
WeasyPrint is optional and gives PDFs with clickable links.
"""
import json
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:
    gi.require_version("WebKit2", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2

# GtkSourceView adds editor color themes, Markdown highlighting and undo.
# Without it the program still works, with a plain editor.
try:
    gi.require_version("GtkSource", "4")
    from gi.repository import GtkSource
except (ValueError, ImportError):
    GtkSource = None

# gspell adds spell checking: misspellings are underlined, and right-clicking
# one offers suggestions.
try:
    gi.require_version("Gspell", "1")
    from gi.repository import Gspell
except (ValueError, ImportError):
    Gspell = None

try:
    import markdown
except ImportError:
    markdown = None

# Remembers the last stylesheet between runs.
SETTINGS = Path(GLib.get_user_config_dir()) / "mdpreview" / "settings.json"


def load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(settings):
    try:
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    except OSError:
        pass

# The preview page is loaded once; after that only its contents are swapped
# in with JavaScript, so the scroll position stays put while you type.
EMPTY_PAGE = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
              '<style id="mdp-style"></style></head><body></body></html>')

# Swaps in the new content. When `follow` is true (the update came from
# typing), it finds the first element that changed and, if that element is
# off-screen, scrolls the preview so it's in view.
UPDATE_JS = r"""
function mdpDiffPath(a, b) {
  if (a.innerHTML === b.innerHTML) return null;
  var path = [];
  for (;;) {
    var ak = a.children, bk = b.children, i = 0;
    while (i < ak.length && i < bk.length && ak[i].outerHTML === bk[i].outerHTML) i++;
    if (i >= bk.length) {
      if (i < ak.length && bk.length) path.push(bk.length - 1);  // deleted at end
      return path;
    }
    path.push(i);
    if (i >= ak.length || ak[i].tagName !== bk[i].tagName) return path;
    a = ak[i]; b = bk[i];
  }
}
// True if el holds only elements (and whitespace), so blocks can be swapped.
function mdpBlocksOnly(el) {
  for (var n = el.firstChild; n; n = n.nextSibling)
    if (n.nodeType !== 1 && !(n.nodeType === 3 && !n.data.trim())) return false;
  return true;
}
function mdpUpdate(css, html, follow) {
  // Restyling the whole page is slow, so only do it when the CSS changed.
  var style = document.getElementById('mdp-style');
  if (style.textContent !== css) style.textContent = css;
  var fresh = document.createElement('div');
  fresh.innerHTML = html;
  var path = follow ? mdpDiffPath(document.body, fresh) : null;
  var body = document.body;
  if (mdpBlocksOnly(body) && mdpBlocksOnly(fresh)) {
    // Replace only the run of top-level blocks that differ.
    var oldK = body.children, newK = fresh.children, start = 0;
    while (start < oldK.length && start < newK.length &&
           oldK[start].outerHTML === newK[start].outerHTML) start++;
    var endOld = oldK.length, endNew = newK.length;
    while (endOld > start && endNew > start &&
           oldK[endOld - 1].outerHTML === newK[endNew - 1].outerHTML) { endOld--; endNew--; }
    var anchor = endOld < oldK.length ? oldK[endOld] : null;
    for (var k = endOld - 1; k >= start; k--) oldK[k].remove();
    var moving = Array.prototype.slice.call(newK, start, endNew);
    var frag = document.createDocumentFragment();
    moving.forEach(function (n) { frag.appendChild(n); });
    body.insertBefore(frag, anchor);
  } else {
    body.innerHTML = html;
  }
  if (!path || !path.length) return;
  var el = body;
  for (var n = 0; n < path.length && el.children[path[n]]; n++) el = el.children[path[n]];
  var r = el.getBoundingClientRect();
  if (r.bottom < 0 || r.top > window.innerHeight) el.scrollIntoView({block: 'center'});
}
"""


def md_to_html(text):
    if markdown:
        return markdown.markdown(text, extensions=["extra", "sane_lists"])
    return "<p>Install the Python <code>markdown</code> package (python3-markdown).</p>"


class Window(Gtk.Window):
    def __init__(self, md_path=None, css_path=None):
        super().__init__(default_width=1200, default_height=800)
        self.md_path = None
        self.css_path = None
        self.css_monitor = None
        self.base_uri = None
        self.page_ready = False
        self.render_id = 0
        self.pending_since = 0
        self.follow_edit = False   # next preview update came from typing

        # Header bar with buttons.
        self.header = Gtk.HeaderBar(show_close_button=True)
        self.set_titlebar(self.header)
        for icon, tip, fn in [("document-new-symbolic", "New (Ctrl+N)", self.new_file),
                              ("document-open-symbolic", "Open (Ctrl+O)", self.open_file),
                              ("document-save-symbolic", "Save (Ctrl+S)", self.save)]:
            self.header.pack_start(self._button(icon, tip, fn))
        pdf_btn = Gtk.Button(label="Export PDF", tooltip_text="Export PDF (Ctrl+E)")
        pdf_btn.connect("clicked", lambda _b: self.export_pdf())
        self.header.pack_start(pdf_btn)
        clear_btn = Gtk.Button(label="Clear", tooltip_text="Use no stylesheet")
        clear_btn.connect("clicked", lambda _b: self.set_css(None))
        self.header.pack_end(clear_btn)
        css_btn = Gtk.Button(label="Stylesheet…", tooltip_text="Choose CSS (Ctrl+Shift+Y)")
        css_btn.connect("clicked", lambda _b: self.choose_css())
        self.header.pack_end(css_btn)

        # Editor on the left, preview on the right.
        view_opts = dict(monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                         left_margin=8, right_margin=8, top_margin=8, bottom_margin=8)
        if GtkSource:
            self.buffer = GtkSource.Buffer()
            lang = GtkSource.LanguageManager.get_default().get_language("markdown")
            if lang:
                self.buffer.set_language(lang)
            editor = GtkSource.View(buffer=self.buffer, **view_opts)
            self.header.pack_end(self._theme_chooser())
        else:
            self.buffer = Gtk.TextBuffer()
            editor = Gtk.TextView(buffer=self.buffer, **view_opts)
        if Gspell:
            Gspell.TextView.get_from_gtk_text_view(editor).basic_setup()
        self.buffer.connect("changed", self._on_text_changed)
        self.buffer.connect("modified-changed", lambda _b: self._update_title())
        scroller = Gtk.ScrolledWindow()
        scroller.add(editor)

        self.view = WebKit2.WebView()
        # Scripts or event handlers inside a Markdown file won't run.
        self.view.get_settings().set_enable_javascript_markup(False)
        self.view.connect("load-changed", self._on_load_changed)
        self.view.connect("decide-policy", self._on_decide_policy)

        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, position=600)
        paned.pack1(scroller, resize=True, shrink=False)
        paned.pack2(self.view, resize=True, shrink=False)
        self.add(paned)

        # Keyboard shortcuts.
        accel = Gtk.AccelGroup()
        self.add_accel_group(accel)
        for key, fn in [("<Control>n", self.new_file), ("<Control>o", self.open_file),
                        ("<Control>s", self.save), ("<Control><Shift>s", self.save_as),
                        ("<Control>e", self.export_pdf),
                        ("<Control><Shift>y", self.choose_css), ("<Control>q", self.close)]:
            k, mod = Gtk.accelerator_parse(key)
            accel.connect(k, mod, Gtk.AccelFlags.VISIBLE, lambda *_a, f=fn: f() or True)

        self.connect("delete-event", lambda *_a: not self.maybe_save())
        self.connect("destroy", Gtk.main_quit)

        if not css_path:
            remembered = load_settings().get("stylesheet")
            if remembered and Path(remembered).is_file():
                css_path = remembered
        self.set_css(css_path)
        if md_path:
            self.load(md_path)
        else:
            self._update_title()
            self.render()
        editor.grab_focus()

    def _button(self, icon, tip, fn):
        b = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        b.set_tooltip_text(tip)
        b.connect("clicked", lambda _b: fn())
        return b

    # --- Editor theme ---------------------------------------------------
    def _theme_chooser(self):
        """A drop-down of the installed editor color themes."""
        manager = GtkSource.StyleSchemeManager.get_default()
        combo = Gtk.ComboBoxText(tooltip_text="Editor theme")
        for scheme_id in sorted(manager.get_scheme_ids()):
            combo.append(scheme_id, manager.get_scheme(scheme_id).get_name())
        saved = load_settings().get("editor_theme")
        if not (saved and combo.set_active_id(saved)):
            combo.set_active_id("classic") or combo.set_active(0)
        self._apply_theme(combo)
        combo.connect("changed", self._on_theme_changed)
        return combo

    def _apply_theme(self, combo):
        scheme_id = combo.get_active_id()
        if scheme_id:
            scheme = GtkSource.StyleSchemeManager.get_default().get_scheme(scheme_id)
            self.buffer.set_style_scheme(scheme)

    def _on_theme_changed(self, combo):
        self._apply_theme(combo)
        settings = load_settings()
        settings["editor_theme"] = combo.get_active_id()
        save_settings(settings)

    def set_content(self, content):
        """Replace the editor text without making it an undo step."""
        if GtkSource:
            self.buffer.begin_not_undoable_action()
        self.buffer.set_text(content)
        if GtkSource:
            self.buffer.end_not_undoable_action()
        self.buffer.set_modified(False)
        self.follow_edit = False

    # --- Dialogs --------------------------------------------------------
    def pick_file(self, title, action, name, patterns, suggested=None):
        dlg = Gtk.FileChooserNative.new(title, self, action, None, None)
        filt = Gtk.FileFilter()
        filt.set_name(name)
        for p in patterns:
            filt.add_pattern(p)
        dlg.add_filter(filt)
        everything = Gtk.FileFilter()
        everything.set_name("All files")
        everything.add_pattern("*")
        dlg.add_filter(everything)
        if action == Gtk.FileChooserAction.SAVE:
            dlg.set_do_overwrite_confirmation(True)
            dlg.set_current_name(suggested or "untitled.md")
        path = dlg.get_filename() if dlg.run() == Gtk.ResponseType.ACCEPT else None
        dlg.destroy()
        return path

    def error(self, title, detail):
        dlg = Gtk.MessageDialog(transient_for=self, modal=True,
                                message_type=Gtk.MessageType.ERROR,
                                buttons=Gtk.ButtonsType.OK, text=title,
                                secondary_text=detail)
        dlg.run()
        dlg.destroy()

    def maybe_save(self):
        """Ask about unsaved changes. Returns False if the user cancels."""
        if not self.buffer.get_modified():
            return True
        dlg = Gtk.MessageDialog(transient_for=self, modal=True,
                                message_type=Gtk.MessageType.QUESTION,
                                buttons=Gtk.ButtonsType.NONE,
                                text="Save your changes first?")
        dlg.add_buttons("_Discard", Gtk.ResponseType.REJECT,
                        "_Cancel", Gtk.ResponseType.CANCEL,
                        "_Save", Gtk.ResponseType.ACCEPT)
        r = dlg.run()
        dlg.destroy()
        if r == Gtk.ResponseType.ACCEPT:
            return self.save()
        return r == Gtk.ResponseType.REJECT

    # --- Files ----------------------------------------------------------
    def text(self):
        return self.buffer.get_text(self.buffer.get_start_iter(),
                                    self.buffer.get_end_iter(), True)

    def new_file(self):
        if self.maybe_save():
            self.md_path = None
            self.set_content("")
            self._update_title()
            self.render()

    def open_file(self):
        if self.maybe_save():
            path = self.pick_file("Open Markdown", Gtk.FileChooserAction.OPEN,
                                  "Markdown", ["*.md", "*.markdown", "*.txt"])
            if path:
                self.load(path)

    def load(self, path):
        path = Path(path).resolve()
        content = ""
        if path.exists():   # a new name on the command line starts empty
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                self.error("Can’t open file", str(e))
                return
        self.md_path = path
        self.set_content(content)
        self._update_title()
        self.render()

    def save(self):
        if not self.md_path:
            return self.save_as()
        try:
            # Writes to a temporary file and swaps it in only once the
            # write succeeds, so a crash can't leave a half-written file.
            Gio.File.new_for_path(str(self.md_path)).replace_contents(
                self.text().encode("utf-8"), None, False,
                Gio.FileCreateFlags.NONE, None)
        except GLib.Error as e:
            self.error("Can’t save file", e.message)
            return False
        self.buffer.set_modified(False)
        return True

    def save_as(self):
        path = self.pick_file("Save Markdown", Gtk.FileChooserAction.SAVE, "Markdown",
                              ["*.md"], self.md_path.name if self.md_path else None)
        if not path:
            return False
        old_path, self.md_path = self.md_path, Path(path).resolve()
        if not self.save():
            self.md_path = old_path
            return False
        self._update_title()
        self.render()   # relative image paths now resolve from the new folder
        return True

    # --- PDF export -----------------------------------------------------
    def export_pdf(self):
        """Export the document, styled by the active stylesheet, to a PDF."""
        stem = self.md_path.stem if self.md_path else "untitled"
        path = self.pick_file("Export PDF", Gtk.FileChooserAction.SAVE, "PDF",
                              ["*.pdf"], stem + ".pdf")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        path = Path(path).resolve()
        try:
            import weasyprint
        except ImportError:
            self._export_with_webkit(path)
        else:
            self._export_with_weasyprint(weasyprint, path)

    def _export_with_weasyprint(self, weasyprint, path):
        """WeasyPrint keeps hyperlinks and footnote links clickable."""
        self.header.set_subtitle("Exporting PDF…")
        while Gtk.events_pending():   # let the message show before we block
            Gtk.main_iteration()
        # Default page size (Letter or A4, from your locale), margins and
        # page numbers. A @page rule in your stylesheet overrides these.
        paper = Gtk.PaperSize.new(None)
        page_css = ("@page { size: %.1fmm %.1fmm; margin: 0.75in;"
                    " @bottom-center { content: counter(page); font-size: 9pt; } }" % (
                        paper.get_width(Gtk.Unit.MM), paper.get_height(Gtk.Unit.MM)))
        doc = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
               f"<style>{page_css}</style><style>{self.read_css()}</style>"
               f"</head><body>{md_to_html(self.text())}</body></html>")
        folder = self.md_path.parent if self.md_path else Path.cwd()
        try:
            weasyprint.HTML(string=doc, base_url=str(folder) + "/").write_pdf(str(path))
        except Exception as e:   # WeasyPrint can raise many kinds of error
            self._update_title()
            self.error("Can’t export PDF", str(e))
            return
        self._flash(f"Exported {path.name}")

    def _export_with_webkit(self, path):
        """Fallback when WeasyPrint isn't installed. Links won't be clickable."""
        # Make sure the preview shows the latest text before printing.
        if self.render_id:
            GLib.source_remove(self.render_id)
            self.render_id = 0
            self.render()

        settings = Gtk.PrintSettings()
        settings.set_printer("Print to File")
        settings.set("output-file-format", "pdf")
        settings.set("output-uri", path.as_uri())
        page = Gtk.PageSetup()   # paper size from your locale; margins in inches:
        for side in ("top", "bottom", "left", "right"):
            getattr(page, f"set_{side}_margin")(0.75, Gtk.Unit.INCH)

        op = WebKit2.PrintOperation.new(self.view)
        op.set_print_settings(settings)
        op.set_page_setup(page)
        failed = []   # WebKit sends "finished" even after "failed"

        def on_failed(_op, err):
            failed.append(True)
            self.error("Can’t export PDF", err.message)

        op.connect("failed", on_failed)
        op.connect("finished", lambda _op: failed or self._flash(
            f"Exported {path.name} (install weasyprint for clickable links)"))
        op.print_()

    def _flash(self, message):
        """Show a short message in the header bar for a few seconds."""
        self.header.set_subtitle(message)
        GLib.timeout_add_seconds(3, lambda: self._update_title() or False)

    # --- Stylesheet -----------------------------------------------------
    def choose_css(self):
        path = self.pick_file("Choose stylesheet", Gtk.FileChooserAction.OPEN,
                              "CSS", ["*.css"])
        if path:
            self.set_css(path)

    def set_css(self, path):
        if self.css_monitor:
            self.css_monitor.cancel()
            self.css_monitor = None
        self.css_path = Path(path).resolve() if path else None
        if self.css_path:
            # Watches the file even when an editor saves by replacing it.
            self.css_monitor = Gio.File.new_for_path(str(self.css_path)).monitor_file(
                Gio.FileMonitorFlags.NONE, None)
            self.css_monitor.connect("changed", lambda *_a: self.schedule_render())
        settings = load_settings()
        settings["stylesheet"] = str(self.css_path) if self.css_path else None
        save_settings(settings)
        self._update_title()
        self.schedule_render()

    # --- Preview --------------------------------------------------------
    def read_css(self):
        if self.css_path:
            try:
                return self.css_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                pass
        return ""

    def _on_text_changed(self, _buffer):
        self.follow_edit = True
        self.schedule_render()

    PAUSE_MS = 120      # update this long after you stop typing...
    MAX_WAIT_MS = 400   # ...but never wait longer than this while you type

    def schedule_render(self):
        now = GLib.get_monotonic_time() // 1000
        if self.render_id:
            GLib.source_remove(self.render_id)
        else:
            self.pending_since = now
        waited = now - self.pending_since
        delay = max(0, min(self.PAUSE_MS, self.MAX_WAIT_MS - waited))
        self.render_id = GLib.timeout_add(delay, self._render_timeout)

    def _render_timeout(self):
        self.render_id = 0
        self.render()
        return False

    def render(self):
        folder = self.md_path.parent if self.md_path else Path.cwd()
        base = folder.as_uri() + "/"
        if base != self.base_uri:
            # New folder: reload the empty page so relative image paths work.
            # The content is filled in when loading finishes.
            self.base_uri = base
            self.page_ready = False
            self.view.load_html(EMPTY_PAGE, base)
            return
        if not self.page_ready:
            return
        css = self.read_css()
        follow = self.follow_edit
        self.follow_edit = False
        script = UPDATE_JS + "mdpUpdate(%s, %s, %s);" % (
            json.dumps(css), json.dumps(md_to_html(self.text())),
            "true" if follow else "false")
        if hasattr(self.view, "evaluate_javascript"):   # newer WebKitGTK
            self.view.evaluate_javascript(script, -1, None, None, None, None)
        else:
            self.view.run_javascript(script, None, None)

    def _on_load_changed(self, _view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            self.page_ready = True
            self.render()

    def _on_decide_policy(self, _view, decision, dtype):
        # Open clicked links in your normal browser instead of the preview.
        if dtype != WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            return False
        action = decision.get_navigation_action()
        if action.get_navigation_type() != WebKit2.NavigationType.LINK_CLICKED:
            return False
        uri = action.get_request().get_uri()
        if uri.startswith(self.base_uri + "#"):
            return False   # jump within the page
        decision.ignore()
        try:
            Gtk.show_uri_on_window(self, uri, Gdk.CURRENT_TIME)
        except GLib.Error:
            pass
        return True

    # --- Window ---------------------------------------------------------
    def _update_title(self):
        name = self.md_path.name if self.md_path else "Untitled"
        star = "*" if self.buffer.get_modified() else ""
        self.header.set_title(f"{star}{name}")
        self.header.set_subtitle(
            f"Stylesheet: {self.css_path.name}" if self.css_path else "No stylesheet")


def main():
    args = sys.argv[1:]
    win = Window(args[0] if args else None, args[1] if len(args) > 1 else None)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
