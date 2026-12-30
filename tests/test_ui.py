import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workstation"))
import setup as s  # noqa: E402


class InterfaceTests(unittest.TestCase):
    def test_bookmark_order_and_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bookmarks.json"
            path.write_text(
                '{"Z":[{"name":"</script>@ICON@", "url":"https://example.org"}],"A":[]}'
            )
            groups = s.homepage.load(path)
        self.assertEqual([name for name, _ in groups], ["Z", "A"])
        page = s.homepage.render(groups, s.page(), "Test")
        self.assertIn(r"\u003c/script>@ICON@", page)
        self.assertEqual(page.count("data:font/woff2;base64,d09G"), 3)
        self.assertIn("srcdoc=", page)
        self.assertNotIn("@BOOKMARKS@", page)

    def test_invalid_bookmarks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bookmarks.json"
            for bad in [
                '{"D":[],"D":[]}',
                '{"D":[{}]}',
                '{"D":[{"name":"a","url":"javascript:test"}]}',
                '{"D":[{"name":"a","url":"https://user:password@example.org"}]}',
            ]:
                path.write_text(bad)
                with self.assertRaisesRegex(SystemExit, "bookmarks.json"):
                    s.homepage.load(path)

    def test_keyboard_selection(self):
        with patch.object(s.display, "Screen") as screen:
            tty = screen.return_value.__enter__.return_value
            tty.size.return_value = (64, 20)
            tty.key.side_effect = [
                "down",
                "enter",
                "a",
                "a",
                "space",
                "up",
                "space",
                "enter",
            ]
            result = s.display.choose(
                "Test", "server", True, s.CATALOG, s.defaults, "kali", False
            )
            self.assertEqual(result, ("desktop", ["Terminal", "MCP"]))
            for call in tty.draw.call_args_list:
                rows = call.args[0]
                self.assertLessEqual(len(rows), 20)
                self.assertTrue(all(s.display.width(row) <= 64 for row in rows))
