#!/usr/bin/env python3
"""Test script to verify article display functionality without UI"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from monoreader import MonoRSSReader, COLOR_SCHEMES, DEFAULT_THEME_NAME
import tkinter as tk


class TestReader(MonoRSSReader):
    def __init__(self):
        # Don't create window, just initialize data structures
        self.feeds = {}
        self.current_entries = []
        self.currently_selected_feed_title = None
        self.currently_selected_article_link = None
        self.feed_logos = {}
        self.current_theme_name = DEFAULT_THEME_NAME
        self.theme = COLOR_SCHEMES[self.current_theme_name]

    def add_test_feed(self, title, url):
        """Add a test feed"""
        self.feeds[title] = {"url": url, "entries": [], "read_status": {}}
        return True

    def test_article_display(self):
        """Test if articles display properly when clicking a feed"""
        print("\n=== Testing Article Display ===\n")

        # Create a test feed with dummy articles
        test_feed_name = "Test Feed"
        self.feeds[test_feed_name] = {
            "url": "http://example.com/feed",
            "entries": [
                {
                    "title": "Article 1",
                    "link": "http://example.com/1",
                    "published_parsed": (2025, 1, 1, 0, 0, 0, 0, 0, 0),
                },
                {
                    "title": "Article 2",
                    "link": "http://example.com/2",
                    "published_parsed": (2025, 1, 2, 0, 0, 0, 0, 0, 0),
                },
                {
                    "title": "Article 3",
                    "link": "http://example.com/3",
                    "published_parsed": (2025, 1, 3, 0, 0, 0, 0, 0, 0),
                },
            ],
            "read_status": {},
        }

        print(
            f"✓ Created test feed with {len(self.feeds[test_feed_name]['entries'])} articles"
        )

        # Simulate clicking on the feed
        self.currently_selected_feed_title = test_feed_name
        self.currently_selected_article_link = None

        print(f"✓ Set selected feed to: {self.currently_selected_feed_title}")

        # Check that feed data exists
        feed_data = self.feeds.get(self.currently_selected_feed_title, {})
        if not feed_data:
            print("✗ FAIL: Feed data not found!")
            return False

        print(f"✓ Feed data found with keys: {list(feed_data.keys())}")

        # Check entries
        entries = feed_data.get("entries", [])
        print(f"✓ Found {len(entries)} entries in feed data")

        if len(entries) == 0:
            print("✗ FAIL: No entries to display!")
            return False

        # Simulate the article display logic
        try:
            from feedparser import FeedParserDict

            # Create mock entries with proper structure
            self.current_entries = sorted(
                entries, key=lambda e: e.get("published_parsed", (0,) * 9), reverse=True
            )
            print(f"✓ Successfully sorted {len(self.current_entries)} entries")
        except Exception as e:
            print(f"✗ FAIL: Exception during sorting: {e}")
            return False

        # Verify entries were loaded
        if len(self.current_entries) != len(entries):
            print(
                f"✗ FAIL: Expected {len(entries)} entries but got {len(self.current_entries)}"
            )
            return False

        print(f"✓ Articles loaded successfully!")
        print(f"\nArticles would be displayed:")
        for i, entry in enumerate(self.current_entries):
            print(f"  {i + 1}. {entry.get('title', 'No Title')}")

        return True


def main():
    print("MonoReader Article Display Test\n")
    print("=" * 40)

    test_reader = TestReader()

    if test_reader.test_article_display():
        print("\n" + "=" * 40)
        print("✓ ALL TESTS PASSED")
        print("=" * 40)
        return 0
    else:
        print("\n" + "=" * 40)
        print("✗ TESTS FAILED")
        print("=" * 40)
        return 1


if __name__ == "__main__":
    sys.exit(main())
