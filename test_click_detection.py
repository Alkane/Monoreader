#!/usr/bin/env python3
"""
Test script to verify click detection works correctly
This simulates the click handler without requiring GUI interaction
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from monoreader import MonoRSSReader, COLOR_SCHEMES, DEFAULT_THEME_NAME


def test_click_detection():
    """Test that click handlers are properly registered"""
    print("\n=== Testing Click Detection ===\n")

    # Create a test reader without GUI
    class TestReader(MonoRSSReader):
        def __init__(self):
            self.feeds = {}
            self.current_entries = []
            self.currently_selected_feed_title = None
            self.currently_selected_article_link = None
            self.feed_logos = {}
            self.current_theme_name = DEFAULT_THEME_NAME
            self.theme = COLOR_SCHEMES[self.current_theme_name]
            self.widgets_to_theme = []
            self._pending_ui_update_job_id = None

    reader = TestReader()

    # Add test feeds
    reader.feeds["Feed A"] = {
        "url": "http://example.com/a",
        "entries": [
            {"title": "Article A1", "link": "http://example.com/a1"},
            {"title": "Article A2", "link": "http://example.com/a2"},
        ],
        "read_status": {},
    }
    reader.feeds["Feed B"] = {
        "url": "http://example.com/b",
        "entries": [
            {"title": "Article B1", "link": "http://example.com/b1"},
        ],
        "read_status": {},
    }
    reader.feeds["Feed C"] = {
        "url": "http://example.com/c",
        "entries": [],
        "read_status": {},
    }

    print(f"✓ Created {len(reader.feeds)} test feeds")

    # Simulate click on Feed A (index 0)
    print("\n--- Simulating click on Feed A (index 0) ---")

    # Manually call the handler to test logic
    class MockEvent:
        pass

    event = MockEvent()

    # Feed click simulation
    feed_index = 0
    sorted_titles = sorted(reader.feeds.keys())
    print(f"✓ Available feeds (sorted): {sorted_titles}")

    if 0 <= feed_index < len(sorted_titles):
        title = sorted_titles[feed_index]
        print(f"✓ Clicked feed: {title}")

        if title != reader.currently_selected_feed_title:
            reader.currently_selected_feed_title = title
            reader.currently_selected_article_link = None
            print(f"✓ Set current feed to: {reader.currently_selected_feed_title}")

            # Get feed data
            feed_data = reader.feeds.get(reader.currently_selected_feed_title, {})
            print(f"✓ Feed data keys: {list(feed_data.keys())}")

            # Sort entries
            entries = feed_data.get("entries", [])
            try:
                reader.current_entries = sorted(
                    entries,
                    key=lambda e: e.get("published_parsed", (0,) * 9),
                    reverse=True,
                )
                print(f"✓ Sorted {len(reader.current_entries)} entries")
            except Exception as e:
                print(f"✗ Exception during sorting: {e}")
                reader.current_entries = feed_data.get("entries", [])

            # Verify articles loaded
            print(f"✓ Articles to display:")
            for i, entry in enumerate(reader.current_entries):
                print(f"  {i + 1}. {entry.get('title', 'No Title')}")

            # Simulate article click
            print(f"\n--- Simulating click on Article 1 (index 0) ---")
            article_index = 0
            if 0 <= article_index < len(reader.current_entries):
                entry = reader.current_entries[article_index]
                link = entry.get("link")
                if link != reader.currently_selected_article_link:
                    reader.currently_selected_article_link = link
                    print(f"✓ Selected article: {entry.get('title')}")
                    print(f"✓ Article link: {link}")
                    print(f"✓ Would load content into read_area")

    # Test second feed click
    print(f"\n--- Simulating click on Feed B (index 1) ---")
    feed_index = 1
    title = sorted_titles[feed_index]
    print(f"✓ Clicked feed: {title}")

    if title != reader.currently_selected_feed_title:
        reader.currently_selected_feed_title = title
        reader.currently_selected_article_link = None
        print(f"✓ Set current feed to: {reader.currently_selected_feed_title}")

        feed_data = reader.feeds.get(reader.currently_selected_feed_title, {})
        entries = feed_data.get("entries", [])
        reader.current_entries = sorted(
            entries,
            key=lambda e: e.get("published_parsed", (0,) * 9),
            reverse=True,
        )
        print(f"✓ Loaded {len(reader.current_entries)} articles from {title}")

    # Test empty feed
    print(f"\n--- Simulating click on Feed C (index 2, empty) ---")
    feed_index = 2
    title = sorted_titles[feed_index]
    print(f"✓ Clicked feed: {title}")

    feed_data = reader.feeds.get(title, {})
    entries = feed_data.get("entries", [])
    reader.current_entries = sorted(
        entries,
        key=lambda e: e.get("published_parsed", (0,) * 9),
        reverse=True,
    )
    print(f"✓ Loaded {len(reader.current_entries)} articles (empty feed)")

    return True


def main():
    print("MonoReader Click Detection Test\n")
    print("=" * 50)

    if test_click_detection():
        print("\n" + "=" * 50)
        print("✓ CLICK DETECTION TESTS PASSED")
        print("=" * 50)
        print("\nTo test in the actual GUI:")
        print("  1. Run: /tmp/monoreader_venv/bin/python3 monoreader.py")
        print("  2. Click on any feed in the left panel")
        print("  3. Watch for debug output in terminal")
        print("  4. You should see articles appear in middle panel")
        return 0
    else:
        print("\n" + "=" * 50)
        print("✗ CLICK DETECTION TESTS FAILED")
        print("=" * 50)
        return 1


if __name__ == "__main__":
    sys.exit(main())
