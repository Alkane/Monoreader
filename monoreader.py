import sys
import os
import json
import base64

import time
import webbrowser
import warnings
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from concurrent.futures import ThreadPoolExecutor, as_completed

import feedparser
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QSize
from PySide6.QtGui import QFont, QPixmap, QIcon, QColor
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QListWidget,
    QListWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QAbstractItemView,
    QTextBrowser,
    QToolBar,
    QPushButton,
    QLabel,
    QStatusBar,
    QInputDialog,
    QFileDialog,
    QMessageBox,
    QWidget,
    QSizePolicy,
    QMenu,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
)

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

DATA_FILE = os.path.join(os.path.expanduser("~"), "mono_feeds.json")

# Warm sepia dark palette
COLORS = {
    "bg_darkest": "#12100e",
    "bg_dark": "#1a1714",
    "bg_mid": "#231f1b",
    "bg_highlight": "#2e2822",
    "border": "#2e2822",
    "fg_dim": "#6b5d4f",
    "fg_muted": "#8a7a6a",
    "fg_normal": "#b5a594",
    "fg_bright": "#ddd0c0",
    "fg_white": "#efe6d8",
    "scrollbar_bg": "#1a1714",
    "scrollbar_fg": "#3a3228",
}

SEPIA_STYLESHEET = f"""
QMainWindow {{
    background-color: {COLORS['bg_darkest']};
}}
QToolBar {{
    background-color: {COLORS['bg_dark']};
    border-bottom: 1px solid {COLORS['border']};
    spacing: 6px;
    padding: 4px;
}}
QPushButton {{
    background-color: {COLORS['bg_mid']};
    color: {COLORS['fg_bright']};
    border: 1px solid {COLORS['border']};
    padding: 5px 12px;
    font-family: "Courier New";
    font-size: 11px;
}}
QPushButton:hover {{
    background-color: {COLORS['bg_highlight']};
}}
QPushButton:pressed {{
    background-color: {COLORS['bg_dark']};
}}
QPushButton::menu-indicator {{
    width: 0px;
}}
QTreeWidget {{
    background-color: {COLORS['bg_dark']};
    color: {COLORS['fg_bright']};
    border: none;
    font-family: "Courier New";
    font-size: 15px;
    outline: none;
}}
QTreeWidget::item {{
    padding: 4px 4px;
    border-bottom: 1px solid {COLORS['border']};
}}
QTreeWidget::item:selected {{
    background-color: {COLORS['bg_highlight']};
    color: {COLORS['fg_white']};
}}
QTreeWidget::item:hover {{
    background-color: {COLORS['bg_mid']};
}}
QTreeWidget::branch {{
    background-color: {COLORS['bg_dark']};
}}
QTreeWidget::branch:has-children:!has-siblings:closed,
QTreeWidget::branch:closed:has-children:has-siblings {{
    image: none;
    border-image: none;
}}
QTreeWidget::branch:open:has-children:!has-siblings,
QTreeWidget::branch:open:has-children:has-siblings {{
    image: none;
    border-image: none;
}}
QListWidget {{
    background-color: {COLORS['bg_dark']};
    color: {COLORS['fg_bright']};
    border: none;
    font-family: "Courier New";
    font-size: 15px;
    outline: none;
}}
QListWidget::item {{
    padding: 5px 8px;
    border-bottom: 1px solid {COLORS['border']};
}}
QListWidget::item:selected {{
    background-color: {COLORS['bg_highlight']};
    color: {COLORS['fg_white']};
}}
QListWidget::item:hover {{
    background-color: {COLORS['bg_mid']};
}}
QTextBrowser {{
    background-color: {COLORS['bg_dark']};
    color: {COLORS['fg_bright']};
    border: none;
    font-family: "Courier New";
    font-size: 12px;
    padding: 16px;
}}
QSplitter {{
    background-color: {COLORS['bg_darkest']};
}}
QSplitter::handle {{
    background-color: {COLORS['border']};
    width: 2px;
}}
QStatusBar {{
    background-color: {COLORS['bg_dark']};
    color: {COLORS['fg_muted']};
    font-family: "Courier New";
    font-size: 10px;
    border-top: 1px solid {COLORS['border']};
}}
QLabel {{
    color: {COLORS['fg_muted']};
    font-family: "Courier New";
    font-size: 10px;
}}
QScrollBar:vertical {{
    background: {COLORS['scrollbar_bg']};
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {COLORS['scrollbar_fg']};
    min-height: 30px;
    border-radius: 4px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
}}
QScrollBar:horizontal {{
    height: 0;
}}
QMenu {{
    background-color: {COLORS['bg_mid']};
    color: {COLORS['fg_bright']};
    border: 1px solid {COLORS['border']};
    font-family: "Courier New";
    font-size: 11px;
    padding: 4px 0;
}}
QMenu::item {{
    padding: 5px 20px;
}}
QMenu::item:selected {{
    background-color: {COLORS['bg_highlight']};
}}
QDialog {{
    background-color: {COLORS['bg_dark']};
    color: {COLORS['fg_bright']};
}}
QLineEdit {{
    background-color: {COLORS['bg_mid']};
    color: {COLORS['fg_bright']};
    border: 1px solid {COLORS['border']};
    padding: 5px 8px;
    font-family: "Courier New";
    font-size: 11px;
}}
"""

# HTML template for article content
CONTENT_HTML_TEMPLATE = """
<html><head><style>
body {{
    background-color: {bg};
    color: {fg};
    font-family: "Courier New", monospace;
    font-size: 16px;
    line-height: 1.7;
    padding: 8px;
}}
h1 {{
    color: {fg_white};
    font-size: 16px;
    margin-bottom: 4px;
}}
.meta {{
    color: {fg_muted};
    font-size: 11px;
    margin-bottom: 16px;
}}
a {{
    color: {fg_muted};
    text-decoration: underline;
}}
h1 a {{
    color: {fg_white};
    text-decoration: none;
}}
h1 a:hover {{
    text-decoration: underline;
}}
hr {{
    border: none;
    border-top: 1px solid {border};
    margin: 12px 0;
}}
p {{
    margin: 8px 0;
}}
</style></head><body>
<h1><a href="{link}">{title}</a></h1>
<div class="meta">{date}</div>
<hr>
{body}
</body></html>
"""


# --- Worker Threads ---

_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}
_FETCH_TIMEOUT = 15  # seconds


def _fetch_and_parse(url):
    """Fetch feed XML via requests (with timeout), parse with feedparser."""
    resp = requests.get(url, headers=_HTTP_HEADERS, timeout=_FETCH_TIMEOUT)
    resp.raise_for_status()
    return feedparser.parse(resp.content)


def _entries_to_dicts(entries):
    """Convert feedparser entries to plain dicts so they survive signal marshaling."""
    result = []
    for e in entries:
        d = {}
        for key in ("title", "link", "summary", "published", "published_parsed",
                     "updated_parsed", "author", "content", "id"):
            if key in e:
                val = e[key]
                if key == "content":
                    val = [{"value": c.get("value", ""), "type": c.get("type", "")}
                           for c in val]
                elif key in ("published_parsed", "updated_parsed") and val:
                    val = tuple(val)
                d[key] = val
        result.append(d)
    return result


def _fetch_favicon(feed_url):
    """Fetch favicon for a feed's domain. Returns raw bytes or None."""
    try:
        parsed = urlparse(feed_url)
        base = f"{parsed.scheme}://{parsed.netloc}"

        # Try /favicon.ico first
        try:
            resp = requests.get(
                f"{base}/favicon.ico", headers=_HTTP_HEADERS, timeout=5
            )
            ct = resp.headers.get("Content-Type", "")
            if resp.status_code == 200 and ("image" in ct or "icon" in ct) and len(resp.content) > 0:
                return resp.content
        except Exception:
            pass

        # Fallback: parse homepage for <link rel="icon"> tags
        try:
            resp = requests.get(base, headers=_HTTP_HEADERS, timeout=5)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.content, "html.parser")
                for link in soup.find_all("link", rel=lambda v: v and "icon" in " ".join(v).lower()):
                    href = link.get("href")
                    if not href:
                        continue
                    if href.startswith("//"):
                        href = f"{parsed.scheme}:{href}"
                    elif href.startswith("/"):
                        href = f"{base}{href}"
                    elif not href.startswith("http"):
                        href = f"{base}/{href}"
                    icon_resp = requests.get(href, headers=_HTTP_HEADERS, timeout=5)
                    ct = icon_resp.headers.get("Content-Type", "")
                    if icon_resp.status_code == 200 and "image" in ct and len(icon_resp.content) > 0:
                        return icon_resp.content
        except Exception:
            pass
    except Exception:
        pass
    return None


class FeedWorker(QThread):
    """Parse a single feed URL on a background thread."""
    feed_updated = Signal(str, list, str, object)  # title, entries, url, icon_bytes_or_None

    def __init__(self, url, title=None):
        super().__init__()
        self.url = url
        self.title = title

    def run(self):
        try:
            feed = _fetch_and_parse(self.url)
            title = self.title or feed.feed.get("title", self.url)
            entries = _entries_to_dicts(feed.entries)
            icon_data = _fetch_favicon(self.url)
            self.feed_updated.emit(title, entries, self.url, icon_data)
        except Exception:
            pass


class BulkRefreshWorker(QThread):
    """Refresh all feeds in parallel on a background thread."""
    feed_updated = Signal(str, list, object)  # title, entries, icon_bytes_or_None
    progress = Signal(int, int)               # done, total
    finished_all = Signal()

    def __init__(self, feeds_dict):
        super().__init__()
        self.feeds_dict = feeds_dict

    def run(self):
        feed_list = list(self.feeds_dict.items())

        def fetch_one(title, url, has_icon):
            feed = _fetch_and_parse(url)
            entries = _entries_to_dicts(feed.entries)
            icon_data = None if has_icon else _fetch_favicon(url)
            return title, entries, icon_data

        with ThreadPoolExecutor(max_workers=20) as pool:
            futures = {}
            for title, data in feed_list:
                url = data.get("url")
                if url:
                    has_icon = bool(data.get("icon"))
                    futures[pool.submit(fetch_one, title, url, has_icon)] = title

            total = len(futures)
            done = 0
            for future in as_completed(futures):
                done += 1
                self.progress.emit(done, total)
                try:
                    title, entries, icon_data = future.result()
                    if entries:
                        self.feed_updated.emit(title, entries, icon_data)
                except Exception:
                    continue

        self.finished_all.emit()


class ContentWorker(QThread):
    """Fetch article content, scraping from web if RSS content is short."""
    content_ready = Signal(str, str)  # link, html_content

    def __init__(self, entry):
        super().__init__()
        self.entry = entry

    def run(self):
        entry = self.entry
        link = entry.get("link", "")

        # Get RSS content first
        content = ""
        for c in entry.get("content", []):
            if isinstance(c, dict) and c.get("value"):
                content = c["value"]
                break
        if not content:
            content = entry.get("summary", "")

        # Scrape from web if content is short
        try:
            if link and len(content) < 500:
                resp = requests.get(
                    link, headers={"User-Agent": "Mozilla/5.0"}, timeout=10
                )
                soup = BeautifulSoup(resp.content, "html.parser")
                body = soup.find("article") or soup.find("main") or soup.find("body")
                if body:
                    for tag in body(["script", "style", "header", "footer", "nav", "aside", "img"]):
                        tag.decompose()
                    paragraphs = [
                        p.get_text(strip=True)
                        for p in body.find_all("p")
                        if p.get_text(strip=True)
                    ]
                    if paragraphs:
                        content = "\n\n".join(paragraphs)
        except Exception:
            pass

        # Clean HTML to plain text, then wrap in paragraphs
        text = BeautifulSoup(content, "html.parser").get_text(separator="\n\n", strip=True)
        if not text:
            text = "No content available."

        # Build HTML body from paragraphs
        paragraphs = text.split("\n\n")
        body_html = "".join(f"<p>{p}</p>" for p in paragraphs if p.strip())

        # Format date
        date_str = ""
        pp = entry.get("published_parsed")
        if pp:
            try:
                date_str = time.strftime("%B %d, %Y", pp)
            except Exception:
                pass
        if not date_str:
            date_str = entry.get("published", "")

        title = entry.get("title", "No Title")
        html = CONTENT_HTML_TEMPLATE.format(
            bg=COLORS["bg_dark"],
            fg=COLORS["fg_bright"],
            fg_white=COLORS["fg_white"],
            fg_muted=COLORS["fg_muted"],
            border=COLORS["border"],
            link=link,
            title=title,
            date=date_str,
            body=body_html,
        )
        self.content_ready.emit(link, html)


class FeedTreeWidget(QTreeWidget):
    """QTreeWidget subclass with drag-and-drop support for rearranging feeds/folders."""
    item_moved = Signal()  # emitted after a successful move

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setExpandsOnDoubleClick(False)
        self.itemClicked.connect(self._toggle_folder_on_click)
        self._drag_start_pos = None
        self._drag_start_item = None

    def _toggle_folder_on_click(self, item, column):
        if item.data(0, Qt.UserRole + 1) == "folder":
            item.setExpanded(not item.isExpanded())

    def _get_item_path(self, item):
        path = []
        while item:
            path.insert(0, item.data(0, Qt.UserRole))
            item = item.parent()
        return path

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            item = self.itemAt(event.position().toPoint())
            mods = event.modifiers()
            if item and item.isSelected() and not (mods & (Qt.ControlModifier | Qt.ShiftModifier)):
                # Clicking an already-selected item without modifiers:
                # defer selection change so drag can initiate first
                self._drag_start_pos = event.position().toPoint()
                self._drag_start_item = item
                return
        self._drag_start_pos = None
        self._drag_start_item = None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_start_pos is not None and (event.buttons() & Qt.LeftButton):
            dist = (event.position().toPoint() - self._drag_start_pos).manhattanLength()
            if dist >= QApplication.startDragDistance():
                self._drag_start_pos = None
                self.startDrag(Qt.MoveAction)
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_start_pos is not None:
            # No drag happened — do a normal click (select only this item)
            item = self._drag_start_item
            self._drag_start_pos = None
            self._drag_start_item = None
            if item:
                self.clearSelection()
                item.setSelected(True)
                self.setCurrentItem(item)
                if item.data(0, Qt.UserRole + 1) == "folder":
                    item.setExpanded(not item.isExpanded())
            return
        super().mouseReleaseEvent(event)

    def dropEvent(self, event):
        self._drag_start_item = None
        self._drag_start_pos = None

        # Collect all selected items' paths
        selected = self.selectedItems()
        if not selected:
            event.ignore()
            return

        source_paths = [self._get_item_path(item) for item in selected]

        target_item = self.itemAt(event.position().toPoint())

        if target_item:
            target_path = self._get_item_path(target_item)
            target_type = target_item.data(0, Qt.UserRole + 1)

            # If dropping onto a feed, use its parent folder as destination
            if target_type == "feed":
                target_path = target_path[:-1]

            # Validate: no dragged item should be an ancestor of the target
            for sp in source_paths:
                if target_path[:len(sp)] == sp:
                    event.ignore()
                    return

            # Filter out items already in the target folder
            source_paths = [sp for sp in source_paths if sp[:-1] != target_path]
        else:
            # Dropped on empty area — move to root level
            target_path = []
            source_paths = [sp for sp in source_paths if len(sp) > 1]

        if not source_paths:
            event.ignore()
            return

        # Signal the main window to handle the data model move
        self._pending_move = (source_paths, target_path)
        event.setDropAction(Qt.IgnoreAction)
        event.ignore()
        self.item_moved.emit()


class AddFolderDialog(QDialog):
    """Simple modal dialog for creating a new folder."""

    def __init__(self, parent=None, existing_names=None):
        super().__init__(parent)
        self.setWindowTitle("Add Folder")
        self.setMinimumWidth(300)
        self.existing_names = existing_names or []

        layout = QVBoxLayout(self)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Folder name")
        layout.addWidget(self.name_input)

        btn_layout = QHBoxLayout()
        btn_create = QPushButton("Create")
        btn_create.clicked.connect(self._validate_and_accept)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_create)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        self.name_input.returnPressed.connect(self._validate_and_accept)

    def _validate_and_accept(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Invalid Name", "Folder name cannot be empty.")
            return
        if name in self.existing_names:
            QMessageBox.warning(self, "Duplicate Name", f'"{name}" already exists at this level.')
            return
        self.accept()

    def get_name(self):
        return self.name_input.text().strip()


class RenameDialog(QDialog):
    """Simple modal dialog for renaming a folder or feed."""

    def __init__(self, parent=None, current_name="", existing_names=None):
        super().__init__(parent)
        self.setWindowTitle("Rename")
        self.setMinimumWidth(300)
        self.existing_names = existing_names or []

        layout = QVBoxLayout(self)

        self.name_input = QLineEdit()
        self.name_input.setText(current_name)
        self.name_input.selectAll()
        layout.addWidget(self.name_input)

        btn_layout = QHBoxLayout()
        btn_ok = QPushButton("Rename")
        btn_ok.clicked.connect(self._validate_and_accept)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_ok)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        self.name_input.returnPressed.connect(self._validate_and_accept)

    def _validate_and_accept(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Invalid Name", "Name cannot be empty.")
            return
        if name in self.existing_names:
            QMessageBox.warning(self, "Duplicate Name", f'"{name}" already exists at this level.')
            return
        self.accept()

    def get_name(self):
        return self.name_input.text().strip()


# --- Main Window ---

class MonoReader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MonoReader")
        self.resize(1200, 800)

        self.feeds = {}  # Hierarchical folder structure
        self.current_entries = []
        self._selected_items = []  # list of (path_list, is_folder) tuples
        self.currently_selected_article_link = None
        self._icon_cache = {}  # feed title -> QIcon

        # Worker references (prevent GC)
        self._refresh_worker = None
        self._content_worker = None
        self._feed_worker = None

        # All workers tracked for cleanup on close
        self._workers = []

        # Target folder path for new feeds being added
        self._pending_feed_folder_path = None

        self._setup_ui()
        self._load_data()
        self._update_feed_tree()
        self._update_unread_label()

        # Auto-refresh timer (5 minutes)
        self._next_refresh_time = time.time() + 300
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.refresh_all)
        self._refresh_timer.start(300_000)

        # Countdown display timer (every second)
        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._update_countdown)
        self._countdown_timer.start(1000)

        # Debounce timer for save
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_data)

        # Initial refresh
        self.statusBar().showMessage("Refreshing feeds...")
        QTimer.singleShot(100, self.refresh_all)

    def _setup_ui(self):
        # Toolbar
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(16, 16))
        self.addToolBar(toolbar)

        btn_add = QPushButton("+")
        btn_add.setFixedWidth(36)
        btn_add.clicked.connect(self._show_add_menu)
        toolbar.addWidget(btn_add)
        self._btn_add = btn_add

        btn_refresh = QPushButton("Refresh All")
        btn_refresh.clicked.connect(self.refresh_all)
        toolbar.addWidget(btn_refresh)

        btn_browser = QPushButton("Open in Browser")
        btn_browser.clicked.connect(self.open_in_browser)
        toolbar.addWidget(btn_browser)

        # Spacer
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        toolbar.addWidget(spacer)

        self._timer_label = QLabel("Next: --:--")
        toolbar.addWidget(self._timer_label)

        self._unread_label = QLabel("Unread: 0")
        toolbar.addWidget(self._unread_label)

        # Central splitter with 3 panes
        splitter = QSplitter(Qt.Horizontal)
        self.setCentralWidget(splitter)

        self.feed_tree = FeedTreeWidget()
        self.feed_tree.setHeaderHidden(True)
        self.feed_tree.setIconSize(QSize(22, 22))
        self.feed_tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.feed_tree.itemSelectionChanged.connect(self._on_tree_selection_changed)
        self.feed_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.feed_tree.customContextMenuRequested.connect(self._show_context_menu)
        self.feed_tree.itemExpanded.connect(self._on_folder_expanded)
        self.feed_tree.itemCollapsed.connect(self._on_folder_collapsed)
        self.feed_tree.item_moved.connect(self._on_item_moved)
        splitter.addWidget(self.feed_tree)

        self.article_list = QListWidget()
        self.article_list.setWordWrap(True)
        self.article_list.currentItemChanged.connect(self._on_article_selected)
        splitter.addWidget(self.article_list)

        self.content_view = QTextBrowser()
        self.content_view.setOpenExternalLinks(True)
        splitter.addWidget(self.content_view)

        # Proportional sizes: 20/30/50
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 5)
        QTimer.singleShot(0, lambda: splitter.setSizes([240, 360, 600]))

        # Status bar
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready.")

    def _show_add_menu(self):
        menu = QMenu(self)
        menu.addAction("Add Feed", self.add_feed_url)
        menu.addAction("Add Folder", self.add_folder)
        menu.addAction("Import OPML", self.import_opml)
        menu.exec(self._btn_add.mapToGlobal(self._btn_add.rect().bottomLeft()))

    # --- Thread Management ---

    def _start_worker(self, worker):
        """Track a worker and start it. Prunes finished workers."""
        self._workers = [w for w in self._workers if w.isRunning()]
        self._workers.append(worker)
        worker.start()

    def closeEvent(self, event):
        """Wait for all background threads before closing."""
        for w in self._workers:
            if w.isRunning():
                w.quit()
                w.wait(3000)
        event.accept()

    # --- Hierarchical Data Helpers ---

    def _iter_all_feeds(self, node=None, path=None):
        """Yield (path_list, feed_data) for every feed recursively."""
        if node is None:
            node = self.feeds
        if path is None:
            path = []
        for name, data in node.items():
            current_path = path + [name]
            if data.get("type") == "folder":
                yield from self._iter_all_feeds(data.get("children", {}), current_path)
            else:
                yield current_path, data

    def _iter_all_folders(self, node=None, path=None):
        """Yield (path_list, folder_data) for every folder recursively."""
        if node is None:
            node = self.feeds
        if path is None:
            path = []
        for name, data in node.items():
            if data.get("type") == "folder":
                current_path = path + [name]
                yield current_path, data
                yield from self._iter_all_folders(data.get("children", {}), current_path)

    def _find_feed_by_title(self, title):
        """Return (path_list, feed_data) for the first feed matching title, or None."""
        for path, data in self._iter_all_feeds():
            if path[-1] == title:
                return path, data
        return None

    def _get_node(self, path_list):
        """Navigate to a folder/feed by path list. Returns the dict or None."""
        node = self.feeds
        for i, name in enumerate(path_list):
            if name not in node:
                return None
            if i < len(path_list) - 1:
                entry = node[name]
                if entry.get("type") == "folder":
                    node = entry.get("children", {})
                else:
                    return None
            else:
                return node[name]
        return None

    def _get_parent_node(self, path_list):
        """Return the parent dict (children dict of parent folder, or self.feeds for root)."""
        if not path_list:
            return self.feeds
        parent_path = path_list[:-1]
        if not parent_path:
            return self.feeds
        parent = self._get_node(parent_path)
        if parent and parent.get("type") == "folder":
            return parent.get("children", {})
        return self.feeds

    def _get_selected_folder_path(self):
        """Return path list of currently selected folder, or parent folder if feed is selected."""
        if not self._selected_items:
            return []
        # Use the first selected item
        path, is_folder = self._selected_items[0]
        if is_folder:
            return path
        return path[:-1]

    def _count_unread(self, node=None):
        """Count total unread articles in a node (folder or feed)."""
        if node is None:
            node = self.feeds
        if node.get("type") == "folder":
            total = 0
            for child in node.get("children", {}).values():
                total += self._count_unread(child)
            return total
        # It's a feed
        return sum(1 for v in node.get("read_status", {}).values() if not v)

    # --- Data I/O ---

    def _load_data(self):
        if not os.path.exists(DATA_FILE):
            self._ensure_uncategorized()
            return
        try:
            with open(DATA_FILE, "r") as f:
                data = json.load(f)
            loaded_feeds = data.get("feeds", {})

            # Detect if this is the new hierarchical format or old flat format
            is_hierarchical = any(
                isinstance(v, dict) and v.get("type") in ("folder", "feed")
                for v in loaded_feeds.values()
            )

            if is_hierarchical:
                self.feeds = loaded_feeds
            else:
                # Migrate flat format: wrap all feeds in "Uncategorized" folder
                children = {}
                for title, feed_data in loaded_feeds.items():
                    if isinstance(feed_data, str):
                        children[title] = {
                            "type": "feed",
                            "url": feed_data,
                            "entries": [],
                            "read_status": {},
                        }
                    elif isinstance(feed_data, dict):
                        if "articles" in feed_data:
                            read_status = {
                                k: v.get("read", False)
                                for k, v in feed_data["articles"].items()
                            }
                        else:
                            read_status = feed_data.get("read_status", {})
                        children[title] = {
                            "type": "feed",
                            "url": feed_data.get("url", ""),
                            "entries": feed_data.get("entries", []),
                            "read_status": read_status,
                            "icon": feed_data.get("icon", ""),
                        }
                self.feeds = {
                    "Uncategorized": {
                        "type": "folder",
                        "expanded": True,
                        "children": children,
                    }
                }
        except Exception as e:
            print(f"Error loading data: {e}")

        self._ensure_uncategorized()

    def _ensure_uncategorized(self):
        """Ensure an 'Uncategorized' folder exists at the root."""
        if "Uncategorized" not in self.feeds:
            self.feeds["Uncategorized"] = {
                "type": "folder",
                "expanded": True,
                "children": {},
            }

    def _save_data(self):
        try:
            # Strip temporary _source_path keys from entries before saving
            for _, feed_data in self._iter_all_feeds():
                for entry in feed_data.get("entries", []):
                    entry.pop("_source_path", None)
            tmp_path = DATA_FILE + ".tmp"
            with open(tmp_path, "w") as f:
                json.dump({"feeds": self.feeds, "theme": "Sepia Dark"}, f)
            os.replace(tmp_path, DATA_FILE)
        except Exception as e:
            print(f"Error saving data: {e}")

    def _schedule_save(self):
        self._save_timer.start(500)

    # --- Feed Operations ---

    def add_feed_url(self):
        url, ok = QInputDialog.getText(self, "Add Feed", "Enter RSS feed URL:")
        if ok and url.strip():
            url = url.strip()
            self.statusBar().showMessage(f"Adding feed: {url}")
            self._pending_feed_folder_path = self._get_selected_folder_path()
            self._feed_worker = FeedWorker(url)
            self._feed_worker.feed_updated.connect(self._on_new_feed_added)
            self._start_worker(self._feed_worker)

    def _on_new_feed_added(self, title, entries, url, icon_data):
        # Check if feed already exists anywhere
        if self._find_feed_by_title(title):
            self.statusBar().showMessage(f"Feed already exists: {title}")
            return

        icon_b64 = base64.b64encode(icon_data).decode("ascii") if icon_data else ""
        feed_dict = {
            "type": "feed",
            "url": url,
            "entries": entries,
            "read_status": {e.get("link"): False for e in entries if e.get("link")},
            "icon": icon_b64,
        }

        # Insert into selected folder (or Uncategorized)
        folder_path = self._pending_feed_folder_path or []
        self._insert_into_folder(folder_path, title, feed_dict)
        self._pending_feed_folder_path = None

        self._update_feed_tree()
        self._update_unread_label()
        self._schedule_save()
        self.statusBar().showMessage(f"Added: {title}")

    def _insert_into_folder(self, folder_path, name, node_dict):
        """Insert a feed or folder dict at the given folder path."""
        if not folder_path:
            # Insert into Uncategorized
            self.feeds["Uncategorized"]["children"][name] = node_dict
            return
        target = self._get_node(folder_path)
        if target and target.get("type") == "folder":
            target.setdefault("children", {})[name] = node_dict
        else:
            # Fallback to Uncategorized
            self.feeds["Uncategorized"]["children"][name] = node_dict

    def add_folder(self):
        """Show dialog to create a new folder at the selected location."""
        folder_path = self._get_selected_folder_path()
        if folder_path:
            parent = self._get_node(folder_path)
            if parent and parent.get("type") == "folder":
                existing = list(parent.get("children", {}).keys())
            else:
                existing = list(self.feeds.keys())
                folder_path = []
        else:
            existing = list(self.feeds.keys())

        dialog = AddFolderDialog(self, existing)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.get_name()
            folder_dict = {
                "type": "folder",
                "expanded": True,
                "children": {},
            }
            if folder_path:
                target = self._get_node(folder_path)
                if target and target.get("type") == "folder":
                    target.setdefault("children", {})[name] = folder_dict
                else:
                    self.feeds[name] = folder_dict
            else:
                self.feeds[name] = folder_dict

            self._update_feed_tree()
            self._schedule_save()
            self.statusBar().showMessage(f"Created folder: {name}")

    def import_opml(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import OPML", "", "OPML Files (*.opml *.xml)"
        )
        if not path:
            return
        try:
            tree = ET.parse(path)
            count = self._import_opml_outlines(
                tree.findall(".//body/outline") or tree.findall(".//outline"),
                self.feeds,
            )
            self._ensure_uncategorized()
            self._update_feed_tree()
            self._schedule_save()
            self.statusBar().showMessage(f"Imported {count} feeds from OPML")
            self.refresh_all()
        except Exception as e:
            QMessageBox.warning(self, "Import Error", f"Failed to parse OPML:\n{e}")

    def _import_opml_outlines(self, outlines, target_dict):
        """Recursively import OPML outlines into target_dict. Returns count of feeds added."""
        count = 0
        for outline in outlines:
            url = outline.get("xmlUrl") or outline.get("url")
            title = outline.get("title") or outline.get("text") or url

            children = outline.findall("outline")
            if url:
                # It's a feed
                if not self._find_feed_by_title(title):
                    target_dict[title] = {
                        "type": "feed",
                        "url": url,
                        "entries": [],
                        "read_status": {},
                    }
                    count += 1
            elif children:
                # It's a folder
                if title not in target_dict:
                    target_dict[title] = {
                        "type": "folder",
                        "expanded": True,
                        "children": {},
                    }
                folder_node = target_dict[title]
                if folder_node.get("type") == "folder":
                    count += self._import_opml_outlines(
                        children, folder_node.setdefault("children", {})
                    )
        return count

    def refresh_all(self):
        if self._refresh_worker and self._refresh_worker.isRunning():
            return
        self.statusBar().showMessage("Refreshing all feeds...")

        # Flatten all feeds for BulkRefreshWorker
        flat_feeds = {}
        self._refresh_title_to_path = {}
        for feed_path, feed_data in self._iter_all_feeds():
            title = feed_path[-1]
            flat_feeds[title] = feed_data
            self._refresh_title_to_path[title] = feed_path

        self._refresh_worker = BulkRefreshWorker(flat_feeds)
        self._refresh_worker.feed_updated.connect(self._on_feed_updated)
        self._refresh_worker.progress.connect(self._on_refresh_progress)
        self._refresh_worker.finished_all.connect(self._on_refresh_complete)
        self._start_worker(self._refresh_worker)
        self._next_refresh_time = time.time() + 300

    def _on_feed_updated(self, title, entries, icon_data):
        if not entries:
            return
        # Find the feed by title in the hierarchy
        feed_path = self._refresh_title_to_path.get(title)
        if not feed_path:
            result = self._find_feed_by_title(title)
            if not result:
                return
            feed_path = result[0]

        feed_data = self._get_node(feed_path)
        if not feed_data or feed_data.get("type") == "folder":
            return

        if icon_data:
            feed_data["icon"] = base64.b64encode(icon_data).decode("ascii")
            self._icon_cache.pop(title, None)

        existing_links = set(feed_data.get("read_status", {}).keys())
        feed_data["entries"] = entries
        for entry in entries:
            link = entry.get("link")
            if link and link not in existing_links:
                feed_data["read_status"][link] = False

        self._update_feed_tree()
        self._update_unread_label()

        # If this feed (or a parent folder) is currently selected, refresh articles
        for sel_path, sel_is_folder in self._selected_items:
            if feed_path == sel_path:
                self._display_articles()
                break
            if sel_is_folder and feed_path[:len(sel_path)] == sel_path:
                self._display_articles()
                break

    def _on_refresh_progress(self, done, total):
        self.statusBar().showMessage(f"Refreshing feeds... ({done}/{total})")

    def _on_refresh_complete(self):
        self._schedule_save()
        self.statusBar().showMessage("All feeds refreshed.")

    # --- UI Update Methods ---

    def _update_feed_tree(self):
        """Rebuild the QTreeWidget from self.feeds hierarchy."""
        saved_selections = list(self._selected_items)

        self.feed_tree.blockSignals(True)
        self.feed_tree.clear()
        self._build_tree_items(self.feeds, self.feed_tree)

        # Restore selection
        for sel_path, _ in saved_selections:
            item = self._find_tree_item(sel_path)
            if item:
                item.setSelected(True)
        self.feed_tree.blockSignals(False)

    def _build_tree_items(self, node, parent):
        """Recursively build QTreeWidgetItems."""
        for name in sorted(node.keys()):
            data = node[name]
            if data.get("type") == "folder":
                expanded = data.get("expanded", True)
                arrow = "\u25bc" if expanded else "\u25b6"
                unread = self._count_unread(data)
                display = f"{arrow} {name} ({unread})" if unread > 0 else f"{arrow} {name}"
                item = QTreeWidgetItem(parent, [display])
                item.setData(0, Qt.UserRole, name)
                item.setData(0, Qt.UserRole + 1, "folder")
                if unread > 0:
                    font = item.font(0)
                    font.setBold(True)
                    item.setFont(0, font)

                # Build children
                self._build_tree_items(data.get("children", {}), item)

                # Expand/collapse based on saved state
                item.setExpanded(expanded)
            else:
                # It's a feed
                unread = sum(1 for v in data.get("read_status", {}).values() if not v)
                display = f"{name} ({unread})" if unread > 0 else name
                item = QTreeWidgetItem(parent, [display])
                item.setData(0, Qt.UserRole, name)
                item.setData(0, Qt.UserRole + 1, "feed")
                if unread > 0:
                    font = item.font(0)
                    font.setBold(True)
                    item.setFont(0, font)
                # Set feed icon
                if name not in self._icon_cache:
                    icon_b64 = data.get("icon", "")
                    if icon_b64:
                        pixmap = QPixmap()
                        pixmap.loadFromData(base64.b64decode(icon_b64))
                        self._icon_cache[name] = QIcon(pixmap.scaled(22, 22, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    else:
                        pixmap = QPixmap(22, 22)
                        pixmap.fill(QColor(COLORS["fg_dim"]))
                        self._icon_cache[name] = QIcon(pixmap)
                item.setIcon(0, self._icon_cache[name])

    def _find_tree_item(self, path_list):
        """Find a QTreeWidgetItem by path list."""
        if not path_list:
            return None
        parent = self.feed_tree.invisibleRootItem()
        for name in path_list:
            found = None
            for i in range(parent.childCount()):
                child = parent.child(i)
                if child.data(0, Qt.UserRole) == name:
                    found = child
                    break
            if found is None:
                return None
            parent = found
        return parent

    def _get_item_path(self, item):
        """Get the path list for a QTreeWidgetItem."""
        path = []
        while item:
            path.insert(0, item.data(0, Qt.UserRole))
            item = item.parent()
        return path

    def _update_unread_label(self):
        total = sum(
            1
            for _, data in self._iter_all_feeds()
            for v in data.get("read_status", {}).values()
            if not v
        )
        self._unread_label.setText(f"Unread: {total}")

    def _display_articles(self):
        self.article_list.blockSignals(True)
        self.article_list.clear()
        self.current_entries = []

        if not self._selected_items:
            self.article_list.blockSignals(False)
            return

        # Collect entries from all selected items, deduplicating by feed path
        entries_with_source = []
        seen_feed_paths = set()
        for sel_path, sel_is_folder in self._selected_items:
            node = self._get_node(sel_path)
            if not node:
                continue
            if sel_is_folder:
                for feed_path, feed_data in self._iter_all_feeds(
                    node.get("children", {}), sel_path
                ):
                    fp_key = tuple(feed_path)
                    if fp_key not in seen_feed_paths:
                        seen_feed_paths.add(fp_key)
                        for entry in feed_data.get("entries", []):
                            entries_with_source.append((entry, feed_path, feed_data))
            else:
                fp_key = tuple(sel_path)
                if fp_key not in seen_feed_paths:
                    seen_feed_paths.add(fp_key)
                    for entry in node.get("entries", []):
                        entries_with_source.append((entry, sel_path, node))

        # Sort by date descending
        try:
            entries_with_source.sort(
                key=lambda x: x[0].get("published_parsed", (0,) * 9),
                reverse=True,
            )
        except Exception:
            pass

        self.current_entries = []
        select_item = None
        for entry, feed_path, feed_data in entries_with_source:
            link = entry.get("link", "")
            title = entry.get("title", "No Title")
            read_status = feed_data.get("read_status", {})
            is_read = read_status.get(link, False)

            # Attach source path to entry for read-status updates
            entry["_source_path"] = feed_path

            indicator = "  " if is_read else "\u2022 "
            item = QListWidgetItem(f"{indicator}{title}")
            item.setData(Qt.UserRole, link)
            if not is_read:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            else:
                item.setForeground(QColor(COLORS["fg_normal"]))
            self.article_list.addItem(item)
            self.current_entries.append(entry)
            if link == self.currently_selected_article_link:
                select_item = item

        self.article_list.blockSignals(False)
        if select_item:
            self.article_list.setCurrentItem(select_item)

    # --- Event Handlers ---

    def _on_tree_selection_changed(self):
        selected = self.feed_tree.selectedItems()
        new_items = []
        for item in selected:
            path = self._get_item_path(item)
            is_folder = (item.data(0, Qt.UserRole + 1) == "folder")
            new_items.append((path, is_folder))

        if new_items == self._selected_items:
            return

        self._selected_items = new_items
        self.currently_selected_article_link = None
        self.content_view.clear()
        self._display_articles()

    def _on_article_selected(self, current, previous):
        if not current:
            return
        link = current.data(Qt.UserRole)
        self.currently_selected_article_link = link

        # Find the entry
        entry = None
        for e in self.current_entries:
            if e.get("link") == link:
                entry = e
                break
        if not entry:
            return

        # Mark as read using source path
        source_path = entry.get("_source_path")
        if source_path and link:
            feed_data = self._get_node(source_path)
            if feed_data and feed_data.get("type") != "folder":
                rs = feed_data.get("read_status", {})
                if link in rs and not rs[link]:
                    rs[link] = True
                    # Update item appearance
                    current.setForeground(QColor(COLORS["fg_normal"]))
                    font = current.font()
                    font.setBold(False)
                    current.setFont(font)
                    text = current.text()
                    if text.startswith("\u2022 "):
                        current.setText("  " + text[2:])
                    self._update_feed_tree()
                    self._update_unread_label()
                    self._schedule_save()

        # Load content
        self.content_view.setHtml(
            f"<html><body style='background:{COLORS['bg_dark']};color:{COLORS['fg_dim']};font-family:Courier New;padding:16px;'>"
            f"<p>Loading...</p></body></html>"
        )

        self._content_worker = ContentWorker(entry)
        self._content_worker.content_ready.connect(self._on_content_ready)
        self._start_worker(self._content_worker)

    def _on_content_ready(self, link, html):
        if link != self.currently_selected_article_link:
            return
        self.content_view.setHtml(html)

    def open_in_browser(self):
        if self.currently_selected_article_link:
            webbrowser.open(self.currently_selected_article_link)

    # --- Context Menu ---

    def _show_context_menu(self, pos):
        item = self.feed_tree.itemAt(pos)
        if not item:
            return
        path = self._get_item_path(item)
        node_type = item.data(0, Qt.UserRole + 1)
        name = item.data(0, Qt.UserRole)

        menu = QMenu(self)

        if node_type == "folder":
            menu.addAction("Rename Folder", lambda: self._rename_node(path, name))
            if name != "Uncategorized":
                menu.addAction("Delete Folder", lambda: self._delete_folder(path, name))
        else:
            menu.addAction("Rename Feed", lambda: self._rename_node(path, name))
            menu.addAction("Delete Feed", lambda: self._delete_feed(path, name))

        menu.exec(self.feed_tree.viewport().mapToGlobal(pos))

    def _rename_node(self, path, old_name):
        parent_dict = self._get_parent_node(path)
        existing = [k for k in parent_dict.keys() if k != old_name]

        dialog = RenameDialog(self, old_name, existing)
        if dialog.exec() == QDialog.Accepted:
            new_name = dialog.get_name()
            if new_name == old_name:
                return
            # Reinsert with new key, preserving order
            node_data = parent_dict.pop(old_name)
            parent_dict[new_name] = node_data
            # Update icon cache if it's a feed
            if old_name in self._icon_cache:
                self._icon_cache[new_name] = self._icon_cache.pop(old_name)
            # Update selections if the renamed node is in any selected path
            for i, (sel_path, sel_is_folder) in enumerate(self._selected_items):
                if len(sel_path) >= len(path) and sel_path[:len(path)] == path:
                    sel_path[len(path) - 1] = new_name
            self._update_feed_tree()
            self._schedule_save()

    def _delete_folder(self, path, name):
        reply = QMessageBox.question(
            self, "Delete Folder",
            f'Delete folder "{name}"?\nFeeds inside will be moved to Uncategorized.',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        parent_dict = self._get_parent_node(path)
        folder_data = parent_dict.get(name)
        if not folder_data or folder_data.get("type") != "folder":
            return

        # Move all children (feeds and subfolders) to Uncategorized
        children = folder_data.get("children", {})
        uncat = self.feeds["Uncategorized"]["children"]
        for child_name, child_data in children.items():
            if child_name not in uncat:
                uncat[child_name] = child_data
            else:
                # Rename to avoid collision
                suffix = 2
                new_name = f"{child_name} ({suffix})"
                while new_name in uncat:
                    suffix += 1
                    new_name = f"{child_name} ({suffix})"
                uncat[new_name] = child_data

        del parent_dict[name]
        self._selected_items = []
        self._update_feed_tree()
        self._update_unread_label()
        self._schedule_save()

    def _delete_feed(self, path, name):
        reply = QMessageBox.question(
            self, "Delete Feed",
            f'Delete feed "{name}"?',
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        parent_dict = self._get_parent_node(path)
        if name in parent_dict:
            del parent_dict[name]
            self._icon_cache.pop(name, None)
            self._selected_items = []
            self.article_list.clear()
            self.content_view.clear()
            self._update_feed_tree()
            self._update_unread_label()
            self._schedule_save()

    # --- Folder Expansion Tracking ---

    def _on_folder_expanded(self, item):
        path = self._get_item_path(item)
        node = self._get_node(path)
        if node and node.get("type") == "folder":
            node["expanded"] = True
            # Update display text to use down arrow
            name = item.data(0, Qt.UserRole)
            unread = self._count_unread(node)
            display = f"\u25bc {name} ({unread})" if unread > 0 else f"\u25bc {name}"
            item.setText(0, display)
            self._schedule_save()

    def _on_folder_collapsed(self, item):
        path = self._get_item_path(item)
        node = self._get_node(path)
        if node and node.get("type") == "folder":
            node["expanded"] = False
            # Update display text to use right arrow
            name = item.data(0, Qt.UserRole)
            unread = self._count_unread(node)
            display = f"\u25b6 {name} ({unread})" if unread > 0 else f"\u25b6 {name}"
            item.setText(0, display)
            self._schedule_save()

    # --- Drag and Drop ---

    def _on_item_moved(self):
        """Handle a drag-and-drop move from FeedTreeWidget."""
        if not hasattr(self.feed_tree, '_pending_move'):
            return
        source_paths, dest_folder_path = self.feed_tree._pending_move
        del self.feed_tree._pending_move

        # Resolve destination container
        if dest_folder_path:
            dest_node = self._get_node(dest_folder_path)
            if not dest_node or dest_node.get("type") != "folder":
                return
            dest_children = dest_node.setdefault("children", {})
        else:
            dest_children = self.feeds

        new_selected = []
        for source_path in source_paths:
            name = source_path[-1]

            source_parent = self._get_parent_node(source_path)
            if name not in source_parent:
                continue
            node_data = source_parent.pop(name)

            # Handle name collision at destination
            final_name = name
            if final_name in dest_children:
                suffix = 2
                while f"{name} ({suffix})" in dest_children:
                    suffix += 1
                final_name = f"{name} ({suffix})"
            dest_children[final_name] = node_data

            new_path = dest_folder_path + [final_name]
            is_folder = (node_data.get("type") == "folder")
            new_selected.append((new_path, is_folder))

        self._selected_items = new_selected
        self._update_feed_tree()
        self._update_unread_label()
        self._schedule_save()

    # --- Timer Methods ---

    def _update_countdown(self):
        remaining = max(0, int(self._next_refresh_time - time.time()))
        mins = remaining // 60
        secs = remaining % 60
        self._timer_label.setText(f"Next: {mins:02d}:{secs:02d}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(SEPIA_STYLESHEET)
    window = MonoReader()
    window.show()
    sys.exit(app.exec())
