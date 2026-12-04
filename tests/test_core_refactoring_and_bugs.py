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
                "highlight_style": "color",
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

    def test_ass_active_word_non_overlapping_events_exact_pos_and_pop(self):
        from services.subtitle_service import build_ass_content

        # Overlapping / out-of-order Whisper words + multiple cues
        cues = [
            {
                "start": 1.0,
                "end": 2.0,
                "text": "fast punch line",
                "words": [
                    {"word": "fast", "start": 1.00, "end": 1.45},
                    {"word": "punch", "start": 1.35, "end": 1.75},
                    {"word": "line", "start": 1.70, "end": 2.05},
                ],
            },
            {
                "start": 1.98,
                "end": 3.0,
                "text": "next cue",
                "words": [
                    {"word": "next", "start": 1.98, "end": 2.40},
                    {"word": "cue", "start": 2.40, "end": 3.00},
                ],
            },
        ]

        ass = build_ass_content(
            cues,
            style={
                "highlight_mode": "active_word",
                "highlight_style": "pop",
                "position_percent": 50,
                "uppercase": False,
            },
        )
        # Exact pixel anchor at 50% of 1920 = 960
        self.assertIn("\\an5\\pos(540,960)", ass)
        # Pop animation tag present on active word
        self.assertIn("\\fscx108\\fscy108", ass)

        # Parse all Layer-0 Dialogue start/end timestamps and verify zero overlap
        def _to_sec(ts: str) -> float:
            h, m, s = ts.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)

        intervals = []
        for line in ass.splitlines():
            if line.startswith("Dialogue: 0,"):
                parts = line.split(",", 3)
                intervals.append((_to_sec(parts[1]), _to_sec(parts[2])))

        self.assertGreaterEqual(len(intervals), 4)
        for idx in range(len(intervals) - 1):
            self.assertLess(intervals[idx][0], intervals[idx][1])
            self.assertLessEqual(intervals[idx][1], intervals[idx + 1][0])

    def test_convert_cues_to_hinglish_preserves_acoustic_word_timings(self):
        from services import transcription_service as ts

        cues = [
            {
                "start": 0.0,
                "end": 4.0,
                "text": "भाई ये देखो",
                "words": [
                    {"word": "भाई", "start": 1.50, "end": 1.80, "is_highlighted": True},
                    {"word": "ये", "start": 1.80, "end": 2.00, "is_highlighted": False},
                    {"word": "देखो", "start": 2.00, "end": 3.80, "is_highlighted": False},
                ],
            }
        ]
        with patch.object(ts, "convert_text_to_hinglish_batch", return_value=["bhai ye dekho"]):
            res = ts.convert_cues_to_hinglish(cues)

        self.assertEqual(len(res), 1)
        words = res[0]["words"]
        self.assertEqual([w["word"] for w in words], ["bhai", "ye", "dekho"])
        # Must preserve Whisper's real onset at 1.50s (not 0.0s linear stretch!) & manual highlight
        self.assertAlmostEqual(words[0]["start"], 1.50, places=2)
        self.assertAlmostEqual(words[0]["end"], 1.80, places=2)
        self.assertTrue(words[0].get("is_highlighted"))
        self.assertAlmostEqual(words[2]["end"], 3.80, places=2)

    def test_voice_synced_chunks_preserve_highlights_and_avoid_single_word_orphan(self):
        from services.transcription_service import create_voice_synced_word_chunks

        words = [
            {"word": "one", "start": 0.0, "end": 0.3, "is_highlighted": False},
            {"word": "two", "start": 0.3, "end": 0.6, "is_highlighted": True},
            {"word": "three", "start": 0.6, "end": 0.9, "is_highlighted": False},
            {"word": "four", "start": 0.9, "end": 1.2, "is_highlighted": False},
        ]
        chunks = create_voice_synced_word_chunks(words, max_words=3)
        # 4 words with max_words=3 and no pause should balance (2+2) instead of (3+1 orphan flash)
        self.assertEqual([len(c["words"]) for c in chunks], [2, 2])
        self.assertTrue(chunks[0]["words"][1]["is_highlighted"])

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

    def test_oauth_redirect_defaults_use_port_10000(self):
        import os
        from accounts import instagram_oauth, youtube_oauth

        with patch("accounts.youtube_oauth.load_dotenv"), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                youtube_oauth.get_google_redirect_uri(),
                "http://localhost:10000/accounts/youtube/callback",
            )

        with patch("accounts.instagram_oauth.load_dotenv"), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                instagram_oauth.get_meta_redirect_uri(),
                "http://localhost:10000/accounts/instagram/callback",
            )

    def test_group_subtitle_burn_accepts_encoded_nested_folder_path(self):
        from fastapi.testclient import TestClient
        from routers import subtitles_router

        with tempfile.TemporaryDirectory() as tmp:
            clips_dir = Path(tmp) / "clips"
            folder = clips_dir / "my clips" / "Test Show"
            folder.mkdir(parents=True)
            clip_file = folder / "Test Show Part 1.mp4"
            clip_file.write_bytes(b"0")

            client = TestClient(main.app)
            with (
                patch.object(subtitles_router, "CLIPS_DIR", clips_dir),
                patch.object(subtitles_router, "_process_group_subtitle_job"),
            ):
                resp = client.post(
                    "/api/subtitles/groups/my%20clips%2FTest%20Show/subtitles/burn",
                    json={"overlays": [{"text": "PART 1"}], "replace_original": True},
                )
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertTrue(data["success"])
                self.assertEqual(data["folder_name"], "Test Show")

    def test_subtitle_jobs_list_cancel_and_delete_endpoints(self):
        from fastapi.testclient import TestClient
        from routers import subtitles_router

        with tempfile.TemporaryDirectory() as tmp:
            jobs_file = Path(tmp) / "subtitle_jobs.json"
            running_id = "sub_job_running_1"
            done_id = "sub_job_done_2"
            cancel_ev = __import__("threading").Event()

            client = TestClient(main.app)
            with (
                patch.object(subtitles_router, "SUBTITLE_JOBS_FILE", jobs_file),
                patch.dict(
                    subtitles_router._subtitle_jobs,
                    {
                        running_id: {
                            "job_id": running_id,
                            "status": "processing",
                            "progress": 42,
                            "current_clip": "Reel 1.mp4",
                            "created_at": "2026-12-03T10:00:00+00:00",
                        },
                        done_id: {
                            "job_id": done_id,
                            "status": "completed",
                            "progress": 100,
                            "folder_name": "Show",
                            "created_at": "2026-12-03T11:00:00+00:00",
                        },
                    },
                    clear=True,
                ),
                patch.dict(subtitles_router._subtitle_cancel_events, {running_id: cancel_ev}, clear=True),
            ):
                # 1. List should return newest first
                list_resp = client.get("/api/subtitles/subtitle-jobs")
                self.assertEqual(list_resp.status_code, 200)
                jobs = list_resp.json()["jobs"]
                self.assertEqual([j["job_id"] for j in jobs], [done_id, running_id])

                # 2. Cancel sets cancel_event, marks cancelled, and blocks later overwrites
                cancel_resp = client.post(f"/api/subtitles/subtitle-jobs/{running_id}/cancel")
                self.assertEqual(cancel_resp.status_code, 200)
                self.assertTrue(cancel_ev.is_set())
                subtitles_router._update_subtitle_job(running_id, status="completed", progress=100)
                self.assertEqual(subtitles_router._get_subtitle_job(running_id)["status"], "cancelled")

                # 3. Delete completed / specific job
                del_resp = client.delete(f"/api/subtitles/subtitle-jobs/{done_id}")
                self.assertEqual(del_resp.status_code, 200)
                self.assertIsNone(subtitles_router._get_subtitle_job(done_id))

    def test_default_subtitle_and_overlay_styles(self):
        from routers.subtitles_router import _normalize_subtitle_styles
        from services.subtitle_service import build_ass_content, build_overlay_styles_and_events
        from services.transcription_service import _apply_default_subtitle_styles

        normalized = _normalize_subtitle_styles({})
        self.assertEqual(normalized["preset_name"], "hormozi")
        self.assertEqual(normalized["font_family"], "Verdana")
        self.assertEqual(normalized["font_name"], "Verdana")
        self.assertEqual(normalized["font_size"], 64)
        self.assertEqual(normalized["primary_color"], "#FFFFFF")
        self.assertEqual(normalized["highlight_color"], "#4B9FF5")
        self.assertEqual(normalized["highlight_mode"], "active_word")
        self.assertEqual(normalized["highlight_style"], "pop")
        self.assertEqual(normalized["outline_width"], 0.0)
        self.assertEqual(normalized["position_percent"], 79)
        self.assertEqual(normalized["margin_v"], 403)
        self.assertEqual(normalized["words_per_screen"], 3)
        self.assertTrue(normalized["uppercase"])

        tr_defaults = _apply_default_subtitle_styles({})
        self.assertEqual(tr_defaults["font_family"], "Verdana")
        self.assertEqual(tr_defaults["font_size"], 64)
        self.assertEqual(tr_defaults["highlight_color"], "#4B9FF5")
        self.assertEqual(tr_defaults["outline_width"], 0)
        self.assertEqual(tr_defaults["position_percent"], 79)

        ass = build_ass_content([{"start": 0.0, "end": 1.0, "text": "hello world", "words": []}], style={})
        self.assertIn("Style: Default,Verdana,64,", ass)
        self.assertIn(",100,100,1,0,1,0.0,1.5,", ass)
        self.assertIn("&H00F59F4B&", ass)
        self.assertIn("\\pos(540,1517)", ass)

        ov_styles, ov_events = build_overlay_styles_and_events(
            [{"text": "Headline", "apply_to_whole": True}],
            video_width=1080,
            video_height=1920,
        )
        self.assertEqual(len(ov_styles), 1)
        self.assertIn("Style: TextOverlay_1,Outfit,64,", ov_styles[0])
        self.assertIn(",1,0.0,0,8,60,60,307,1", ov_styles[0])
        self.assertEqual(len(ov_events), 1)

    def test_publish_jobs_list_and_cooperative_cancel(self):
        from fastapi.testclient import TestClient
        from publisher import jobs as pub_jobs

        single_id = "pub_single_1"
        batch_id = "pub_batch_2"
        ev_single = __import__("threading").Event()
        ev_batch = __import__("threading").Event()

        client = TestClient(main.app)
        with (
            patch.dict(
                pub_jobs._publish_jobs,
                {
                    single_id: {
                        "job_id": single_id,
                        "clip_name": "Part 1.mp4",
                        "title": "Single Post",
                        "started_at": "2026-12-03T10:00:00+00:00",
                        "status": "uploading",
                        "all_done": False,
                        "targets": [
                            {"account_id": "acc1", "account_alias": "YT", "platform": "youtube", "status": "uploading", "progress": 40},
                            {"account_id": "acc2", "account_alias": "IG", "platform": "instagram", "status": "queued", "progress": 0},
                        ],
                    }
                },
                clear=True,
            ),
            patch.dict(
                pub_jobs._batch_publish_jobs,
                {
                    batch_id: {
                        "batch_id": batch_id,
                        "started_at": "2026-12-03T11:00:00+00:00",
                        "total_clips": 2,
                        "current_clip_index": 0,
                        "current_clip_number": 1,
                        "current_clip_name": "Part 1.mp4",
                        "current_clip_progress": 50,
                        "progress": 25,
                        "message": "Posting files 1/2",
                        "stage_msg": "Posting files 1/2",
                        "status": "running",
                        "all_done": False,
                        "_request": object(),
                        "clips": [
                            {"job_id": "c1", "clip_name": "Part 1.mp4", "targets": [{"status": "uploading", "progress": 50}]},
                            {"job_id": "c2", "clip_name": "Part 2.mp4", "targets": [{"status": "queued", "progress": 0}]},
                        ],
                    }
                },
                clear=True,
            ),
            patch.dict(pub_jobs._publish_cancel_events, {single_id: ev_single, batch_id: ev_batch}, clear=True),
        ):
            # 1. GET /publish/jobs returns newest-first and strips _request
            list_resp = client.get("/publish/jobs")
            self.assertEqual(list_resp.status_code, 200)
            jobs = list_resp.json()["jobs"]
            self.assertEqual([j["id"] for j in jobs], [batch_id, single_id])
            self.assertNotIn("_request", jobs[0])
            self.assertTrue(all(j["kind"] == "publish" for j in jobs))

            # 2. Cancel single publish job
            cancel_single = client.post(f"/publish/{single_id}/cancel")
            self.assertEqual(cancel_single.status_code, 200)
            self.assertTrue(ev_single.is_set())
            self.assertEqual(pub_jobs._publish_jobs[single_id]["status"], "cancelled")
            self.assertTrue(all(t["status"] == "cancelled" for t in pub_jobs._publish_jobs[single_id]["targets"]))

            # 3. Cancel batch publish job
            cancel_batch = client.post(f"/publish/batch/{batch_id}/cancel")
            self.assertEqual(cancel_batch.status_code, 200)
            self.assertTrue(ev_batch.is_set())
            self.assertEqual(pub_jobs._batch_publish_jobs[batch_id]["status"], "cancelled")
            for clip_entry in pub_jobs._batch_publish_jobs[batch_id]["clips"]:
                self.assertTrue(all(t["status"] == "cancelled" for t in clip_entry["targets"]))

            # 4. Delete single entry cleanly
            del_resp = client.delete(f"/publish/jobs/{single_id}")
            self.assertEqual(del_resp.status_code, 200)
            self.assertNotIn(single_id, pub_jobs._publish_jobs)


if __name__ == "__main__":
    unittest.main()
