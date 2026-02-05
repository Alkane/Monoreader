# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MonoReader is a desktop RSS feed reader built with Python and PySide6. It provides a three-pane interface for managing feeds, browsing articles, and reading content with intelligent full-text fetching capabilities. Uses a warm sepia-tinted dark theme.

## Running the Application

```bash
python3 monoreader.py
```

## Dependencies

Install required packages:

```bash
pip install PySide6 feedparser requests beautifulsoup4
```

Standard library modules (json, os, webbrowser, xml.etree.ElementTree, time, sys, warnings) are included with Python.

## Architecture

### Single file: `monoreader.py`

```
monoreader.py
  ├── Constants: DATA_FILE, COLORS palette, SEPIA_STYLESHEET, CONTENT_HTML_TEMPLATE
  ├── class FeedWorker(QThread)       — parse single feed URL
  ├── class BulkRefreshWorker(QThread) — refresh all feeds sequentially
  ├── class ContentWorker(QThread)     — fetch + scrape article content
  ├── class MonoReader(QMainWindow)    — main app window
  └── if __name__ == "__main__": entry point
```

### Widget Hierarchy

```
MonoReader (QMainWindow)
  ├── QToolBar
  │   ├── QPushButton "+ Add Feed"
  │   ├── QPushButton "Import OPML"
  │   ├── QPushButton "Refresh All"
  │   ├── QPushButton "Open in Browser"
  │   ├── (spacer)
  │   ├── QLabel "Next: MM:SS"
  │   └── QLabel "Unread: N"
  ├── QSplitter (central widget, horizontal)
  │   ├── QListWidget (feed_list)      — 20% width
  │   ├── QListWidget (article_list)   — 30% width
  │   └── QTextBrowser (content_view)  — 50% width
  └── QStatusBar
```

### Key Widget Choices

- **QListWidget** for feed/article lists — supports bold/normal font for read/unread, stores feed title or article link in `Qt.UserRole`
- **QTextBrowser** for content — renders HTML subset with inline CSS for sepia theme, read-only by default, no Chromium dependency
- **QSplitter** with `setStretchFactor(0,2), (1,3), (2,5)` for proportional 20/30/50 resize

### Data Persistence

Feeds are saved to `~/mono_feeds.json` with structure:
```json
{
  "feeds": {
    "Feed Title": {
      "url": "https://...",
      "entries": [...],
      "read_status": {"article_link": true/false}
    }
  },
  "theme": "Sepia Dark"
}
```

Saves use atomic write (`os.replace()` with `.tmp` file) to prevent corruption.

### Threading Model (QThread + Signals)

All network I/O runs on QThreads. Signals auto-dispatch to main thread — no manual scheduling needed.

```
FeedWorker.feed_updated(str, list, object) → MonoReader._on_new_feed_added()
BulkRefreshWorker.feed_updated(str, list)  → MonoReader._on_feed_updated()
BulkRefreshWorker.finished_all()           → MonoReader._on_refresh_complete()
ContentWorker.content_ready(str, str)      → MonoReader._on_content_ready()
QTimer(300_000ms)                          → MonoReader.refresh_all()
```

`BulkRefreshWorker` uses `concurrent.futures.ThreadPoolExecutor(max_workers=8)` internally to fetch feeds in parallel. The single QThread manages the pool and emits signals incrementally via `as_completed()`. The `with` block ensures all pool threads are joined before `finished_all` emits.

Worker instances stored as `self._refresh_worker`, `self._content_worker`, `self._feed_worker` to prevent GC. Double-refresh guarded by checking `_refresh_worker.isRunning()`. Stale content guarded by comparing link in `_on_content_ready()`.

### Theme System

Single warm sepia dark theme applied via `app.setStyleSheet(SEPIA_STYLESHEET)` at app level. Color palette defined in `COLORS` dict. Article content uses inline CSS via `CONTENT_HTML_TEMPLATE`.

Color palette keys: `bg_darkest`, `bg_dark`, `bg_mid`, `bg_highlight`, `border`, `fg_dim`, `fg_muted`, `fg_normal`, `fg_bright`, `fg_white`, `scrollbar_bg`, `scrollbar_fg`.

### Content Fetching Strategy

When displaying an article:
1. Use RSS feed content/summary first
2. If content < 500 chars or empty, fetch from original URL
3. BeautifulSoup extracts `<article>`, `<main>`, or `<body>`
4. Remove script/style/nav/header/footer/aside elements
5. Extract paragraph text for clean reading
6. Build styled HTML with inline CSS matching sepia theme

### UI Update Pattern

- `blockSignals(True/False)` used when rebuilding lists to prevent cascading signal handlers
- Feed list and article list preserve selection across rebuilds via `Qt.UserRole` data
- Save debounced with 500ms `QTimer.singleShot` via `_schedule_save()`

## Key Implementation Details

- **OPML Import**: Parses XML to extract `xmlUrl`/`url` attributes from `<outline>` elements
- **Read Status**: Tracked per-article by link URL; marked read on first click, font changed to normal weight
- **Auto Refresh**: 5-minute QTimer with countdown display in toolbar
- **Unread Indicators**: Bold font + bullet character (•) for unread, normal font for read
- **Font**: Courier New throughout (11px lists, 12px content, 10px toolbar labels)
