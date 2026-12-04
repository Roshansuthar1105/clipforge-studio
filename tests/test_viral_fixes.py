"""
tests/test_viral_fixes.py
Unit tests covering viral moment heuristic bounds, AI title fallback/completion,
storage account deletion & DATA_DIR handling, and publisher clip resolution.
"""

import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import storage
from publisher import jobs as pub_jobs
from services import viral_moment_service as vms


class TestViralAndStorageFixes(unittest.TestCase):
    def test_generate_clip_title_with_ai_non_empty_context_fallback(self):
        with patch.object(vms, "get_groq_api_key", return_value=""):
            title = vms.generate_clip_title_with_ai(
                "How one habit changed my entire workflow forever",
                fallback_title="One Habit Changed My Workflow",
            )
        self.assertIsInstance(title, str)
        words = title.split()
        self.assertGreaterEqual(len(words), 4)
        self.assertLessEqual(len(words), 7)

    def test_generate_clip_title_with_ai_uses_completion(self):
        fake_resp = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='"Secret Startup Lesson Nobody Tells You Ever Again"'))]
        )
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=lambda **kwargs: fake_resp)
            )
        )
        with patch.object(vms, "get_groq_api_key", return_value="test-key"), patch.object(
            vms, "get_groq_client", return_value=fake_client
        ):
            title = vms.generate_clip_title_with_ai("Why startups fail in year one")
        self.assertEqual(title, "Secret Startup Lesson Nobody Tells You Ever")

    def test_fallback_heuristic_viral_detection_respects_min_max_duration(self):
        segments = [
            {"start": i * 10.0, "end": (i + 1) * 10.0, "text": f"Why is step {i} the secret truth?"}
            for i in range(10)
        ]
        moments = vms.fallback_heuristic_viral_detection(
            {"segments": segments},
            max_moments=3,
            min_duration=20.0,
            max_duration=35.0,
        )
        self.assertGreater(len(moments), 0)
        for m in moments:
            self.assertGreaterEqual(m["duration"], 20.0)
            self.assertLessEqual(m["duration"], 35.0)

    def test_delete_account_returns_true_when_deleted_in_db_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            accounts_path = Path(tmp) / "accounts.json"
            accounts_path.write_text('{"accounts": []}', encoding="utf-8")
            with patch.object(storage, "ACCOUNTS_FILE", accounts_path), patch(
                "db.is_db_connected", return_value=True
            ), patch("db.db_delete_account", return_value=True):
                self.assertTrue(storage.delete_account("acc-db-only", user_id="u1"))

    def test_storage_and_resolve_clip_file_respect_data_dir_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            clips_dir = Path(tmp) / "clips"
            clips_dir.mkdir(parents=True, exist_ok=True)
            clip_file = clips_dir / "custom_clip.mp4"
            clip_file.write_bytes(b"mp4data")

            with patch.dict(os.environ, {"DATA_DIR": tmp}):
                resolved = pub_jobs.resolve_clip_file("/media/clips/custom_clip.mp4")
                self.assertEqual(resolved, clip_file.resolve())

                importlib.reload(storage)
                try:
                    self.assertEqual(storage._DATA_DIR, Path(tmp).resolve())
                finally:
                    os.environ.pop("DATA_DIR", None)
                    importlib.reload(storage)


if __name__ == "__main__":
    unittest.main()
