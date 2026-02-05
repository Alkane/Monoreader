# AGENTS.md

This file provides guidance for agentic coding assistants working on the MonoReader codebase.

## Running the Application

```bash
# Install dependencies
pip install feedparser requests beautifulsoup4 pillow

# Run the application
python3 monoreader.py
```

## Testing

No test framework is currently configured. When adding tests, use pytest:
```bash
# Install pytest
pip install pytest

# Run all tests
pytest

# Run single test
pytest tests/test_module.py::test_function
```

## Linting and Type Checking

Optional - add when implementing new features:
```bash
# Install linting tools
pip install flake8 mypy black

# Lint code
flake8 monoreader.py

# Type check (add type hints first)
mypy monoreader.py

# Format code
black monoreader.py
```

## Code Style Guidelines

### Imports

Import order: standard library → third-party libraries. Group alphabetically within each section.

```python
# Standard library
import tkinter as tk
from tkinter import simpledialog, filedialog
import json
import os
import threading
import webbrowser

# Third-party libraries
import feedparser
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageTk
```

### Naming Conventions

- **Classes**: CapWords (e.g., `MonoRSSReader`)
- **Methods/Functions**: snake_case (e.g., `_setup_ui()`, `add_url()`)
- **Variables**: snake_case (e.g., `feed_text`, `current_entries`)
- **Constants**: UPPER_SNAKE_CASE (e.g., `DEFAULT_THEME_NAME`, `COLOR_SCHEMES`)
- **Private methods**: Prefix with underscore (e.g., `_perform_feed_update()`)
- **Instance variables**: Use `self.` prefix throughout methods

### Threading Patterns

All network operations and background tasks must run on daemon threads:

```python
# Start background operation
Thread(target=self._perform_feed_update, args=(title, url), daemon=True).start()

# Update UI from background thread - always use root.after()
self.root.after(0, self._schedule_ui_update)
```

Never block the main Tkinter thread. Use `root.after()` for all UI updates from background threads.

### Error Handling

Use broad exception handling for network operations and external data parsing:

```python
try:
    # Network or external operation
    response = requests.get(url, timeout=5)
    # Process response
except Exception:
    pass  # Silently ignore or log minimal error
```

For user-facing operations, show message boxes:
```python
except Exception as e:
    messagebox.showerror("Error", f"Failed to parse OPML: {e}")
```

### Tkinter UI Patterns

- **Read-only Text widgets**: Bind `<Key>` to return `"break"`
- **Tag-based click handling**: Use dynamic tags like `feed_clickable_{i}` with lambda closures
- **Widget theming**: Track all themed widgets in `self.widgets_to_theme` list as tuples `(widget, *options)`
- **State management**: Use `config(state=tk.NORMAL/DISABLED)` for text widgets
- **Deferred UI updates**: Debounce with `_schedule_ui_update()` using 200ms delay

### Data Persistence

- Store feeds in `~/mono_feeds.json`
- Use `copy.deepcopy()` when saving to avoid thread safety issues
- Exclude non-serializable data (like PIL images) before JSON serialization
- Structure: `{"feeds": {...}, "theme": "..."}`

### Code Organization

- **Configuration constants**: Define at module level (lines 20-29)
- **Class structure**: `__init__` → `_setup_ui` → background load → event handlers
- **Private methods**: Prefix with underscore, organize by functionality
- **Event handlers**: Keep UI updates minimal, defer heavy work to threads

### Boolean Logic

Use walrus operator for conditional assignment when appropriate:
```python
if (link := entry.get('link')):
    # Use link variable
```

### Widget Configuration

Track widgets that need theming immediately after creation:
```python
self.widgets_to_theme.append((widget, "bg", "fg", "activebackground"))
```

Use tuple unpacking in theme application loop for flexibility.

### String Formatting

Use f-strings for string formatting:
```python
self.total_unread_var.set(f"Unread: {total_unread}")
```

### Lambda Closures

Use default arguments to capture loop variables in lambdas:
```python
lambda e, idx=i: self._on_feed_click_handler(e, idx)
```

### Code Comments

Minimal comments - code should be self-documenting. Only comment complex logic or workarounds.
