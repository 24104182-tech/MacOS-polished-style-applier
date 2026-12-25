"""Tests for KaliOS Task View modules."""

from __future__ import annotations

import unittest

from task_view.window_preview import PreviewCache


class TestTaskView(unittest.TestCase):
    def test_preview_cache_cleanup(self) -> None:
        pc = PreviewCache(ttl_s=5.0)
        self.assertIsNone(pc.get_preview(99999999, minimized=True))
        pc.cleanup_stale(set())

    def test_preview_cache_non_blocking_helpers(self) -> None:
        pc = PreviewCache(ttl_s=4.0)
        self.assertIsNone(pc.get_cached(0xDEADBEEF))
        self.assertFalse(pc.is_stale(0xDEADBEEF, minimized=True))
        if pc._has_import:
            self.assertTrue(pc.is_stale(0xDEADBEEF, minimized=False))

    def test_imports(self) -> None:
        import task_view.desktop_manager
        import task_view.window_manager
        import task_view.overview
        self.assertTrue(callable(task_view.desktop_manager.list_desktops))
        self.assertTrue(callable(task_view.window_manager.list_windows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
