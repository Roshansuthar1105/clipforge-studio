"""
tests/test_core_refactoring_and_bugs.py
Unit tests covering path traversal guards, thread-safe storage, XSS escaping,
job snapshotting, subtitle/clip filtering, and performance caching.
"""

import sys
import html
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import main
import storage
from publisher import jobs as pub_jobs
from publisher.models import BatchPublishRequest, PublishTarget
from routers import accounts_router
from services import transcription_service


class TestSecurityAndBugFixes(unittest.TestCase):
    def test_find_file_in_dir_blocks_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clips_dir = root / "clips"
            clips_dir.mkdir()
            secret = root / "secret.txt"
            secret.write_text("TOP_SECRET", encoding="utf-8")

            inside = clips_dir / "clip1.mp4"
            inside.write_bytes(b"mp4")

            self.assertIsNone(main.find_file_in_dir(clips_dir, "../secret.txt"))
            self.assertIsNone(main.find_file_in_dir(clips_dir, "..\\secret.txt"))
            self.assertEqual(main.find_file_in_dir(clips_dir, "clip1.mp4").resolve(), inside.resolve())

    def test_find_clip_path_blocks_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clips_dir = root / "clips"
            clips_dir.mkdir()
            secret = root / "secret.txt"
            secret.write_text("SECRET", encoding="utf-8")

            with patch.object(transcription_service, "CLIPS_DIR", clips_dir):
                self.assertIsNone(transcription_service._find_clip_path("../secret.txt"))

    def test_popup_callback_html_escapes_xss(self):
        malicious = "<script>alert('xss')</script>"
        rendered = accounts_router._popup_callback_html("youtube", False, malicious)
        self.assertNotIn("<script>alert('xss')</script>", rendered)
        self.assertIn(html.escape(malicious), rendered)

    def test_storage_concurrent_updates_do_not_lose_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            hist_file = Path(tmp) / "history.json"
            with patch.object(storage, "HISTORY_FILE", hist_file):
                def worker(idx: int):
                    storage.append_history_record({"job_id": f"job_{idx}", "val": idx})

                threads = [threading.Thread(target=worker, args=(i,)) for i in range(25)]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()

                loaded = storage.load_history()
                loaded_ids = {r["job_id"] for r in loaded}
                self.assertEqual(len(loaded_ids), 25)

    def test_batch_publish_status_strips_internal_request_and_deep_copies(self):
        req = BatchPublishRequest(
            clip_paths=["a.mp4", "b.mp4"],
            targets=[PublishTarget(account_id="acc1", platform="youtube")],
            title_prefix="Test",
        )
        with patch.object(pub_jobs, "_run_batch_publish_job"):
            created = pub_jobs.start_batch_publish_job(req)
        self.assertNotIn("_request", created)

        status = pub_jobs.get_batch_publish_job_status(created["batch_id"])
        self.assertIsNotNone(status)
        self.assertNotIn("_request", status)

        # Mutating returned snapshot must not mutate internal store
        status["clips"][0]["targets"][0]["status"] = "mutated"
        fresh = pub_jobs.get_batch_publish_job_status(created["batch_id"])
        self.assertNotEqual(fresh["clips"][0]["targets"][0]["status"], "mutated")

    def test_list_available_clips_excludes_raw_backups(self):
        with tempfile.TemporaryDirectory() as tmp:
            clips_dir = Path(tmp) / "clips"
            folder = clips_dir / "my_clips" / "Test Show"
            folder.mkdir(parents=True)
            real_clip = folder / "Test Show Part 1.mp4"
            raw_backup = folder / "Test Show Part 1.raw.mp4"
            raw_underscore = folder / "Test Show Part 1_raw.mp4"
            temp_burn = folder / "Test Show Part 1_temp_burn.mp4"
            burn_temp = folder / "Test Show Part 1_burn_temp.mp4"
            subtitled_dup = folder / "Test Show Part 1_subtitled.mp4"
            for f in (real_clip, raw_backup, raw_underscore, temp_burn, burn_temp, subtitled_dup):
                f.write_bytes(b"123")
            (folder / "Test Show Part 1.mp4.meta.json").write_text(
                json.dumps({"duration": 30.0}), encoding="utf-8"
            )

            with patch.object(main, "CLIPS_DIR", clips_dir):
                res = main.list_available_clips()
                names = [c["name"] for c in res["clips"]]
                self.assertEqual(names, ["Test Show Part 1.mp4"])

    def test_build_ass_content_preserves_manual_highlights_and_uppercase_flag(self):
        from services.subtitle_service import build_ass_content

        cues = [
            {
                "start": 0.0,
                "end": 2.0,
                "text": "hello secret world",
                "words": [
                    {"word": "hello", "start": 0.0, "end": 0.6, "is_highlighted": False},
                    {"word": "secret", "start": 0.6, "end": 1.2, "is_highlighted": True},
                    {"word": "world", "start": 1.2, "end": 2.0, "is_highlighted": False},
                ],
            }
        ]

        # 1. Static mode should highlight manually toggled word and respect uppercase=False
        ass_static = build_ass_content(
            cues,
            style={
                "highlight_mode": "static",
                "highlight_color": "#FACC15",
                "primary_color": "#FFFFFF",
                "uppercase": False,
            },
        )
        self.assertIn("hello {\\c&H0015CCFA&}secret{\\c&H00FFFFFF&} world", ass_static)
        self.assertNotIn("SECRET", ass_static)

        # 2. Active-word mode should ALSO keep manually highlighted words lit during other words
        ass_active = build_ass_content(
            cues,
            style={
                "highlight_mode": "active_word",
                "highlight_color": "#FACC15",
                "primary_color": "#FFFFFF",
                "uppercase": False,
            },
        )
        # First event (when "hello" is spoken) must highlight BOTH "hello" (spoken) and "secret" (manual)!
        self.assertIn("{\\c&H0015CCFA&}hello{\\c&H00FFFFFF&} {\\c&H0015CCFA&}secret{\\c&H00FFFFFF&} world", ass_active)

        # 3. Disabled mode strips highlights completely
        ass_disabled = build_ass_content(
            cues,
            style={
                "highlight_mode": "disabled",
                "highlight_color": "#FACC15",
                "primary_color": "#FFFFFF",
                "uppercase": False,
            },
        )
        self.assertNotIn("&H0015CCFA&}", ass_disabled)
        self.assertIn("hello secret world", ass_disabled)

    def test_update_job_does_not_regress_or_overwrite_cancelled(self):
        job_id = "unit_test_cancel_guard"
        with main.jobs_lock:
            main.jobs[job_id] = {"id": job_id, "status": "cancelled", "progress": 50}
        try:
            main.update_job(job_id, status="completed", progress=100, message="Done")
            with main.jobs_lock:
                self.assertEqual(main.jobs[job_id]["status"], "cancelled")
        finally:
            with main.jobs_lock:
                main.jobs.pop(job_id, None)


if __name__ == "__main__":
    unittest.main()
