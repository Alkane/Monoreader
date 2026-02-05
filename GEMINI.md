# Project Overview

MonoReader is a desktop RSS feed reader application built using Python and the Tkinter GUI library. It provides a user-friendly interface for managing RSS feeds, viewing headlines, and reading article content directly within the application. A notable feature is its ability to attempt to fetch the full content of an article, even if the RSS feed only provides a summary, by scraping the article's original web page.

## Technologies Used

*   **Python:** The core programming language.
*   **Tkinter:** Used for creating the graphical user interface.
*   **`feedparser`:** A library for parsing RSS and Atom feeds.
*   **`requests`:** Used for making HTTP requests, primarily for web scraping.
*   **`BeautifulSoup4` (bs4):** Employed for parsing HTML content retrieved during web scraping.
*   **`json`:** For saving and loading the user's feed configurations.
*   **`os`:** For interacting with the operating system, such as managing file paths.
*   **`webbrowser`:** To open article links in the default web browser.
*   **`xml.etree.ElementTree`:** Used for parsing OPML files, enabling bulk import of feeds.
*   **`threading`:** Utilized to perform network-intensive operations (like fetching feeds and articles) in the background, ensuring the GUI remains responsive.

## Building and Running

This project is a standalone Python script and does not require a traditional build process.

### Key Commands

To run the MonoReader application, execute the `monoreader.py` file using a Python interpreter:

```bash
python monoreader.py
```

### Dependencies

Ensure you have Python installed. The required Python packages can typically be installed using pip:

```bash
pip install feedparser requests beautifulsoup4
```

*(Note: `tkinter`, `json`, `os`, `webbrowser`, `xml.etree.ElementTree`, and `threading` are standard Python libraries and usually come pre-installed with Python or are available without additional `pip` installation.)*

## Development Conventions

*   **Theming:** UI colors and fonts are centralized in a `THEME` dictionary at the top of `monoreader.py`, facilitating consistent styling.
*   **Data Storage:** User feed subscriptions and configurations are persisted in a JSON file named `mono_feeds.json`, located in the user's home directory.
*   **Concurrency for Responsiveness:** Network operations, such as fetching RSS feeds and scraping article content, are executed in separate threads. This prevents the graphical user interface from freezing and ensures a smoother user experience.
*   **Basic Error Handling:** The application includes basic `try-except` blocks for handling potential issues during file operations and network requests. Errors are generally reported via console output or simple message dialogs.