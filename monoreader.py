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
QListWidget {{
    background-color: {COLORS['bg_dark']};
    color: {COLORS['fg_bright']};
    border: none;
    font-family: "Courier New";
    font-size: 11px;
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
"""

# HTML template for article content
CONTENT_HTML_TEMPLATE = """
<html><head><style>
body {{
    background-color: {bg};
    color: {fg};
    font-family: "Courier New", monospace;
    font-size: 13px;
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


# --- Main Window ---

class MonoReader(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MonoReader")
        self.resize(1200, 800)

        self.feeds = {}
        self.current_entries = []
        self.currently_selected_feed_title = None
        self.currently_selected_article_link = None
        self._icon_cache = {}  # feed title -> QIcon

        # Worker references (prevent GC)
        self._refresh_worker = None
        self._content_worker = None
        self._feed_worker = None

        # All workers tracked for cleanup on close
        self._workers = []

        self._setup_ui()
        self._load_data()
        self._update_feed_list()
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

        btn_add = QPushButton("+ Add Feed")
        btn_add.clicked.connect(self.add_feed_url)
        toolbar.addWidget(btn_add)

        btn_opml = QPushButton("Import OPML")
        btn_opml.clicked.connect(self.import_opml)
        toolbar.addWidget(btn_opml)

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

        self.feed_list = QListWidget()
        self.feed_list.setIconSize(QSize(16, 16))
        self.feed_list.currentItemChanged.connect(self._on_feed_selected)
        splitter.addWidget(self.feed_list)

        self.article_list = QListWidget()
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

    # --- Data I/O ---

    def _load_data(self):
        if not os.path.exists(DATA_FILE):
            return
        try:
            with open(DATA_FILE, "r") as f:
                data = json.load(f)
            loaded_feeds = data.get("feeds", {})
            for title, feed_data in loaded_feeds.items():
                if isinstance(feed_data, str):
                    self.feeds[title] = {
                        "url": feed_data,
                        "entries": [],
                        "read_status": {},
                    }
                elif isinstance(feed_data, dict):
                    # Handle legacy "articles" key migration
                    if "articles" in feed_data:
                        read_status = {
                            k: v.get("read", False)
                            for k, v in feed_data["articles"].items()
                        }
                    else:
                        read_status = feed_data.get("read_status", {})
                    self.feeds[title] = {
                        "url": feed_data.get("url", ""),
                        "entries": feed_data.get("entries", []),
                        "read_status": read_status,
                        "icon": feed_data.get("icon", ""),
                    }
        except Exception as e:
            print(f"Error loading data: {e}")

    def _save_data(self):
        try:
            feeds_to_save = {}
            for title, data in self.feeds.items():
                feeds_to_save[title] = {
                    k: v for k, v in data.items() if k != "logo_photo"
                }
            tmp_path = DATA_FILE + ".tmp"
            with open(tmp_path, "w") as f:
                json.dump({"feeds": feeds_to_save, "theme": "Sepia Dark"}, f)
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
            self._feed_worker = FeedWorker(url)
            self._feed_worker.feed_updated.connect(self._on_new_feed_added)
            self._start_worker(self._feed_worker)

    def _on_new_feed_added(self, title, entries, url, icon_data):
        if title in self.feeds:
            self.statusBar().showMessage(f"Feed already exists: {title}")
            return
        icon_b64 = base64.b64encode(icon_data).decode("ascii") if icon_data else ""
        self.feeds[title] = {
            "url": url,
            "entries": entries,
            "read_status": {e.get("link"): False for e in entries if e.get("link")},
            "icon": icon_b64,
        }
        self._update_feed_list()
        self._update_unread_label()
        self._schedule_save()
        self.statusBar().showMessage(f"Added: {title}")

    def import_opml(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import OPML", "", "OPML Files (*.opml *.xml)"
        )
        if not path:
            return
        try:
            tree = ET.parse(path)
            count = 0
            for outline in tree.findall(".//outline"):
                url = outline.get("xmlUrl") or outline.get("url")
                if url:
                    title = outline.get("title") or outline.get("text") or url
                    if title not in self.feeds:
                        self.feeds[title] = {
                            "url": url,
                            "entries": [],
                            "read_status": {},
                        }
                        count += 1
            self._update_feed_list()
            self._schedule_save()
            self.statusBar().showMessage(f"Imported {count} feeds from OPML")
            self.refresh_all()
        except Exception as e:
            QMessageBox.warning(self, "Import Error", f"Failed to parse OPML:\n{e}")

    def refresh_all(self):
        if self._refresh_worker and self._refresh_worker.isRunning():
            return
        self.statusBar().showMessage("Refreshing all feeds...")
        self._refresh_worker = BulkRefreshWorker(self.feeds)
        self._refresh_worker.feed_updated.connect(self._on_feed_updated)
        self._refresh_worker.progress.connect(self._on_refresh_progress)
        self._refresh_worker.finished_all.connect(self._on_refresh_complete)
        self._start_worker(self._refresh_worker)
        self._next_refresh_time = time.time() + 300

    def _on_feed_updated(self, title, entries, icon_data):
        if title not in self.feeds or not entries:
            return
        if icon_data:
            self.feeds[title]["icon"] = base64.b64encode(icon_data).decode("ascii")
            self._icon_cache.pop(title, None)
        existing_links = set(self.feeds[title].get("read_status", {}).keys())
        self.feeds[title]["entries"] = entries
        for entry in entries:
            link = entry.get("link")
            if link and link not in existing_links:
                self.feeds[title]["read_status"][link] = False
        self._update_feed_list()
        self._update_unread_label()
        # If this feed is currently selected, refresh the article list
        if title == self.currently_selected_feed_title:
            self._display_articles()

    def _on_refresh_progress(self, done, total):
        self.statusBar().showMessage(f"Refreshing feeds... ({done}/{total})")

    def _on_refresh_complete(self):
        self._schedule_save()
        self.statusBar().showMessage("All feeds refreshed.")

    # --- UI Update Methods ---

    def _update_feed_list(self):
        current_title = self.currently_selected_feed_title
        self.feed_list.blockSignals(True)
        self.feed_list.clear()
        select_item = None
        for title in sorted(self.feeds.keys()):
            unread = sum(
                1 for v in self.feeds[title].get("read_status", {}).values() if not v
            )
            display = f"{title} ({unread})" if unread > 0 else title
            item = QListWidgetItem(display)
            item.setData(Qt.UserRole, title)
            if unread > 0:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            # Set feed icon
            if title not in self._icon_cache:
                icon_b64 = self.feeds[title].get("icon", "")
                if icon_b64:
                    pixmap = QPixmap()
                    pixmap.loadFromData(base64.b64decode(icon_b64))
                    self._icon_cache[title] = QIcon(pixmap.scaled(16, 16, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                else:
                    pixmap = QPixmap(16, 16)
                    pixmap.fill(QColor(COLORS["fg_dim"]))
                    self._icon_cache[title] = QIcon(pixmap)
            item.setIcon(self._icon_cache[title])
            self.feed_list.addItem(item)
            if title == current_title:
                select_item = item
        self.feed_list.blockSignals(False)
        if select_item:
            self.feed_list.setCurrentItem(select_item)

    def _update_unread_label(self):
        total = sum(
            1
            for data in self.feeds.values()
            for v in data.get("read_status", {}).values()
            if not v
        )
        self._unread_label.setText(f"Unread: {total}")

    def _display_articles(self):
        self.article_list.blockSignals(True)
        self.article_list.clear()
        self.current_entries = []

        if not self.currently_selected_feed_title:
            self.article_list.blockSignals(False)
            return

        feed_data = self.feeds.get(self.currently_selected_feed_title, {})
        entries = feed_data.get("entries", [])

        # Sort by date descending
        try:
            entries = sorted(
                entries,
                key=lambda e: e.get("published_parsed", (0,) * 9),
                reverse=True,
            )
        except Exception:
            pass
        self.current_entries = entries

        read_status = feed_data.get("read_status", {})
        select_item = None
        for entry in entries:
            link = entry.get("link", "")
            title = entry.get("title", "No Title")
            is_read = read_status.get(link, False)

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
            if link == self.currently_selected_article_link:
                select_item = item

        self.article_list.blockSignals(False)
        if select_item:
            self.article_list.setCurrentItem(select_item)

    # --- Event Handlers ---

    def _on_feed_selected(self, current, previous):
        if not current:
            return
        title = current.data(Qt.UserRole)
        if title == self.currently_selected_feed_title:
            return
        self.currently_selected_feed_title = title
        self.currently_selected_article_link = None
        self.content_view.clear()
        self._display_articles()

    def _on_article_selected(self, current, previous):
        if not current:
            return
        link = current.data(Qt.UserRole)
        self.currently_selected_article_link = link

        # Mark as read
        feed_title = self.currently_selected_feed_title
        if feed_title and link:
            rs = self.feeds[feed_title].get("read_status", {})
            if link in rs and not rs[link]:
                rs[link] = True
                # Update item appearance
                current.setForeground(QColor(COLORS["fg_normal"]))
                font = current.font()
                font.setBold(False)
                current.setFont(font)
                # Remove unread indicator
                text = current.text()
                if text.startswith("\u2022 "):
                    current.setText("  " + text[2:])
                self._update_feed_list()
                self._update_unread_label()
                self._schedule_save()

        # Find the entry and load content
        entry = None
        for e in self.current_entries:
            if e.get("link") == link:
                entry = e
                break
        if not entry:
            return

        self.content_view.setHtml(
            f"<html><body style='background:{COLORS['bg_dark']};color:{COLORS['fg_dim']};font-family:Courier New;padding:16px;'>"
            f"<p>Loading...</p></body></html>"
        )

        self._content_worker = ContentWorker(entry)
        self._content_worker.content_ready.connect(self._on_content_ready)
        self._start_worker(self._content_worker)

    def _on_content_ready(self, link, html):
        # Discard stale content
        if link != self.currently_selected_article_link:
            return
        self.content_view.setHtml(html)

    def open_in_browser(self):
        if self.currently_selected_article_link:
            webbrowser.open(self.currently_selected_article_link)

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
