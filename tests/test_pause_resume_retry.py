"""
tests/test_pause_resume_retry.py
Tests for pause, resume, and stage-aware retry across:
  1. Video processing jobs (/api/jobs/{id}/pause|resume|retry)
  2. Subtitle mounting jobs (/api/subtitles/subtitle-jobs/{id}/pause|resume|retry)
  3. Single & batch publish jobs (/publish/{id}/pause|resume|retry, /publish/batch/{id}/pause|resume|retry)
  4. Scheduled posts & auto-scheduler (/api/schedule/scheduler/*, /api/schedule/{id}/pause|resume|retry)
"""

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import main
from publisher import jobs as pub_jobs
from publisher import scheduler as pub_scheduler
from publisher.models import BatchPublishRequest, PublishRequest, PublishTarget
from routers import subtitles_router


class TestPauseResumeRetry(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_video_job_pause_resume_and_retry_from_checkpoint(self):
        job_id = "vid_pause_retry_1"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dl_dir = root / "downloads"
            clips_dir = root / "clips"
            dl_dir.mkdir()
            clips_dir.mkdir()
            src = dl_dir / "source_video.mp4"
            src.write_bytes(b"source")

            out_folder = clips_dir / "my_clips" / "Test Show"
            out_folder.mkdir(parents=True)
            clip1 = out_folder / "Test Show Part 1.mp4"
            clip1.write_bytes(b"clip1_done")

            pause_ev = threading.Event()
            cancel_ev = threading.Event()

            with (
                patch.object(main, "DOWNLOAD_DIR", dl_dir),
                patch.object(main, "CLIPS_DIR", clips_dir),
                patch.dict(
                    main.jobs,
                    {
                        job_id: {
                            "id": job_id,
                            "job_id": job_id,
                            "status": "processing",
                            "stage": "clipping",
                            "last_stage": "clipping",
                            "failed_stage": None,
                            "progress": 60,
                            "files": [
                                {"name": clip1.name, "relative_path": f"my_clips/Test Show/{clip1.name}", "slot_index": 0}
                            ],
                            "checkpoint": {
                                "source_path": str(src),
                                "video_id": None,
                                "output_folder": str(out_folder),
                                "downloaded_by_job": False,
                                "active_moments": None,
                                "completed_indices": [0],
                            },
                            "full_request": {
                                "url": "",
                                "source_file": src.name,
                                "title": "Test Show",
                                "clip_length": 30,
                                "max_clips": 2,
                            },
                            "created_at": "2026-12-03T10:00:00+00:00",
                        }
                    },
                    clear=True,
                ),
                patch.dict(main.job_pause_events, {job_id: pause_ev}, clear=True),
                patch.dict(main.job_cancel_events, {job_id: cancel_ev}, clear=True),
            ):
                # 1. Pause active video job
                r_pause = self.client.post(f"/api/jobs/{job_id}/pause")
                self.assertEqual(r_pause.status_code, 200)
                self.assertTrue(pause_ev.is_set())
                self.assertEqual(r_pause.json()["job"]["status"], "paused")
                self.assertEqual(r_pause.json()["job"]["last_stage"], "clipping")

                # Stale background progress update must not overwrite 'paused'
                main.update_job(job_id, status="processing", progress=65, message="stale")
                self.assertEqual(main.jobs[job_id]["status"], "paused")

                # 2. Resume paused job -> calls process_job with checkpoint
                captured_args = {}

                def fake_process_job(jid, req, cev=None, pev=None, resume_checkpoint=None):
                    captured_args["jid"] = jid
                    captured_args["resume_checkpoint"] = resume_checkpoint

                with patch.object(main, "process_job", side_effect=fake_process_job):
                    r_resume = self.client.post(f"/api/jobs/{job_id}/resume")
                    self.assertEqual(r_resume.status_code, 200)
                    self.assertEqual(r_resume.json()["job"]["status"], "processing")

                # Wait briefly for daemon thread
                threading.Event().wait(0.05)
                self.assertEqual(captured_args.get("jid"), job_id)
                self.assertEqual(captured_args["resume_checkpoint"]["completed_indices"], [0])
                self.assertEqual(captured_args["resume_checkpoint"]["source_path"], str(src))

                # 3. Simulate failure at clipping stage and verify retry from failed stage
                main.update_job(
                    job_id,
                    _force_transition=True,
                    status="failed",
                    stage="clipping",
                    last_stage="clipping",
                    failed_stage="clipping",
                    error="FFmpeg exited with code 1",
                )
                captured_args.clear()
                with patch.object(main, "process_job", side_effect=fake_process_job):
                    r_retry = self.client.post(f"/api/jobs/{job_id}/retry")
                    self.assertEqual(r_retry.status_code, 200)
                    self.assertEqual(r_retry.json()["job"]["status"], "processing")
                    self.assertIsNone(r_retry.json()["job"]["failed_stage"])
                threading.Event().wait(0.05)
                self.assertEqual(captured_args["resume_checkpoint"]["completed_indices"], [0])

    def test_subtitle_group_job_pause_resume_and_retry_skips_succeeded(self):
        job_id = "sub_pause_retry_1"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            jobs_file = root / "subtitle_jobs.json"
            folder = root / "clips" / "Show"
            folder.mkdir(parents=True)
            c1 = folder / "Part 1.mp4"
            c2 = folder / "Part 2.mp4"
            c1.write_bytes(b"1")
            c2.write_bytes(b"2")

            pause_ev = threading.Event()
            cancel_ev = threading.Event()

            with (
                patch.object(subtitles_router, "SUBTITLE_JOBS_FILE", jobs_file),
                patch.dict(
                    subtitles_router._subtitle_jobs,
                    {
                        job_id: {
                            "job_id": job_id,
                            "folder_name": "Show",
                            "status": "processing",
                            "stage": "burning",
                            "last_stage": "burning",
                            "progress": 50,
                            "total_clips": 2,
                            "processed_clips": 1,
                            "results": [
                                {"clip": "Part 1.mp4", "status": "success"},
                                {"clip": "Part 2.mp4", "status": "error", "error": "FFmpeg error"},
                            ],
                            "_config": {
                                "mode": "group",
                                "folder_path": "Show",
                                "target_folder": str(folder),
                                "clips": [str(c1), str(c2)],
                                "styles": {},
                                "replace_original": True,
                                "english_only": False,
                                "hinglish": True,
                                "overlays": [],
                            },
                            "created_at": "2026-12-03T10:00:00+00:00",
                        }
                    },
                    clear=True,
                ),
                patch.dict(subtitles_router._subtitle_pause_events, {job_id: pause_ev}, clear=True),
                patch.dict(subtitles_router._subtitle_cancel_events, {job_id: cancel_ev}, clear=True),
            ):
                # Pause
                r_pause = self.client.post(f"/api/subtitles/subtitle-jobs/{job_id}/pause")
                self.assertEqual(r_pause.status_code, 200)
                self.assertTrue(pause_ev.is_set())
                self.assertEqual(r_pause.json()["job"]["status"], "paused")
                self.assertNotIn("_config", r_pause.json()["job"])

                # Resume passes prior results so Part 1 is skipped
                captured = {}

                def fake_group_worker(jid, tf, clips, styles, rep, en, hi, ov, resume_results=None):
                    captured["resume_results"] = resume_results

                with patch.object(subtitles_router, "_process_group_subtitle_job", side_effect=fake_group_worker):
                    r_resume = self.client.post(f"/api/subtitles/subtitle-jobs/{job_id}/resume")
                    self.assertEqual(r_resume.status_code, 200)
                    self.assertEqual(r_resume.json()["job"]["status"], "processing")
                threading.Event().wait(0.05)
                self.assertEqual(captured["resume_results"][0]["status"], "success")

                # Fail then Retry
                subtitles_router._update_subtitle_job(
                    job_id, _force_transition=True, status="partial", failed_stage="burning", error="Part 2 failed"
                )
                captured.clear()
                with patch.object(subtitles_router, "_process_group_subtitle_job", side_effect=fake_group_worker):
                    r_retry = self.client.post(f"/api/subtitles/subtitle-jobs/{job_id}/retry")
                    self.assertEqual(r_retry.status_code, 200)
                threading.Event().wait(0.05)
                self.assertEqual(captured["resume_results"][0]["status"], "success")

    def test_publish_single_and_batch_pause_resume_retry_preserves_succeeded_targets(self):
        single_id = "pub_single_pr"
        batch_id = "pub_batch_pr"

        single_req = PublishRequest(
            clip_path="clip.mp4",
            targets=[
                PublishTarget(account_id="acc1", platform="youtube"),
                PublishTarget(account_id="acc2", platform="instagram"),
            ],
        )
        batch_req = BatchPublishRequest(
            clip_paths=["p1.mp4", "p2.mp4"],
            targets=[
                PublishTarget(account_id="acc1", platform="youtube"),
                PublishTarget(account_id="acc2", platform="instagram"),
            ],
        )

        with (
            patch.dict(
                pub_jobs._publish_jobs,
                {
                    single_id: {
                        "job_id": single_id,
                        "clip_path": "clip.mp4",
                        "clip_name": "clip.mp4",
                        "title": "Clip",
                        "started_at": "2026-12-03T10:00:00+00:00",
                        "status": "uploading",
                        "last_stage": "target_1_instagram",
                        "all_done": False,
                        "_request": single_req,
                        "targets": [
                            {"account_id": "acc1", "platform": "youtube", "status": "success", "progress": 100},
                            {"account_id": "acc2", "platform": "instagram", "status": "queued", "progress": 0},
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
                        "current_clip_index": 1,
                        "current_clip_number": 2,
                        "current_clip_name": "p2.mp4",
                        "status": "paused_on_failure",
                        "failed_clip_index": 1,
                        "all_done": False,
                        "_request": batch_req,
                        "clips": [
                            {"job_id": "j1", "clip_name": "p1.mp4", "targets": [{"status": "success"}, {"status": "success"}]},
                            {
                                "job_id": "j2",
                                "clip_name": "p2.mp4",
                                "targets": [
                                    {"account_id": "acc1", "platform": "youtube", "status": "success", "progress": 100},
                                    {"account_id": "acc2", "platform": "instagram", "status": "failed", "progress": 0, "error": "timeout"},
                                ],
                            },
                        ],
                    }
                },
                clear=True,
            ),
            patch.dict(pub_jobs._publish_cancel_events, {}, clear=True),
            patch.dict(pub_jobs._publish_pause_events, {}, clear=True),
        ):
            # 1. Pause single publish
            r_pause = self.client.post(f"/publish/{single_id}/pause")
            self.assertEqual(r_pause.status_code, 200)
            self.assertEqual(pub_jobs._publish_jobs[single_id]["status"], "paused")
            self.assertEqual(pub_jobs._publish_jobs[single_id]["targets"][0]["status"], "success")
            self.assertEqual(pub_jobs._publish_jobs[single_id]["targets"][1]["status"], "paused")

            # 2. Resume single publish preserves YT success
            with patch.object(pub_jobs, "_run_publish_job"):
                r_res = self.client.post(f"/publish/{single_id}/resume")
                self.assertEqual(r_res.status_code, 200)
                self.assertEqual(pub_jobs._publish_jobs[single_id]["targets"][0]["status"], "success")
                self.assertEqual(pub_jobs._publish_jobs[single_id]["targets"][1]["status"], "queued")

            # 3. Retry single publish on failure preserves YT success
            pub_jobs._publish_jobs[single_id]["status"] = "partial"
            pub_jobs._publish_jobs[single_id]["targets"][1]["status"] = "failed"
            with patch.object(pub_jobs, "_run_publish_job"):
                r_ret = self.client.post(f"/publish/{single_id}/retry")
                self.assertEqual(r_ret.status_code, 200)
                self.assertEqual(pub_jobs._publish_jobs[single_id]["targets"][0]["status"], "success")
                self.assertEqual(pub_jobs._publish_jobs[single_id]["targets"][1]["status"], "queued")

            # 4. Retry batch publish preserves Part 2 YT success and retries only IG
            with patch.object(pub_jobs, "_run_batch_publish_job") as mock_batch_run:
                r_batch_ret = self.client.post(f"/publish/batch/{batch_id}/retry")
                self.assertEqual(r_batch_ret.status_code, 200)
                self.assertEqual(pub_jobs._batch_publish_jobs[batch_id]["clips"][1]["targets"][0]["status"], "success")
                self.assertEqual(pub_jobs._batch_publish_jobs[batch_id]["clips"][1]["targets"][1]["status"], "queued")
                mock_batch_run.assert_called_once()

            # 5. Pause & resume batch publish
            r_bp = self.client.post(f"/publish/batch/{batch_id}/pause")
            self.assertEqual(r_bp.status_code, 200)
            self.assertEqual(pub_jobs._batch_publish_jobs[batch_id]["status"], "paused")
            with patch.object(pub_jobs, "_run_batch_publish_job"):
                r_br = self.client.post(f"/publish/batch/{batch_id}/resume")
                self.assertEqual(r_br.status_code, 200)
                self.assertEqual(pub_jobs._batch_publish_jobs[batch_id]["status"], "running")

    def test_schedule_pause_resume_retry_and_global_scheduler_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            sched_file = Path(tmp) / "scheduled_posts.json"
            post_id = "sched_pr_1"
            initial_posts = [
                {
                    "id": post_id,
                    "clip_path": "clip1.mp4",
                    "clip_name": "clip1.mp4",
                    "targets": [
                        {"account_id": "acc1", "platform": "youtube"},
                        {"account_id": "acc2", "platform": "instagram"},
                    ],
                    "title": "Scheduled Test",
                    "caption": "Hello",
                    "privacy": "public",
                    "scheduled_time": "2026-12-05T12:00:00+00:00",
                    "status": "scheduled",
                    "created_at": "2026-12-03T10:00:00+00:00",
                    "updated_at": "2026-12-03T10:00:00+00:00",
                }
            ]
            sched_file.write_text(json.dumps(initial_posts), encoding="utf-8")

            with (
                patch.object(pub_scheduler, "SCHEDULED_POSTS_FILE", sched_file),
                patch.object(pub_scheduler.db, "get_db", return_value=None),
            ):
                # 1. Global scheduler pause/resume
                r_sp = self.client.post("/api/schedule/scheduler/pause")
                self.assertEqual(r_sp.status_code, 200)
                self.assertTrue(r_sp.json()["paused"])

                r_ss = self.client.get("/api/schedule/scheduler/status")
                self.assertEqual(r_ss.status_code, 200)
                self.assertTrue(r_ss.json()["paused"])

                r_sr = self.client.post("/api/schedule/scheduler/resume")
                self.assertEqual(r_sr.status_code, 200)
                self.assertFalse(r_sr.json()["paused"])

                # 2. Pause & resume individual scheduled post
                r_p = self.client.post(f"/api/schedule/{post_id}/pause")
                self.assertEqual(r_p.status_code, 200)
                self.assertEqual(r_p.json()["post"]["status"], "paused")

                r_r = self.client.post(f"/api/schedule/{post_id}/resume")
                self.assertEqual(r_r.status_code, 200)
                self.assertEqual(r_r.json()["post"]["status"], "scheduled")

                # 3. Failed scheduled post retries ONLY failed targets
                pub_scheduler._update_post_status(
                    post_id,
                    "failed",
                    {
                        "failed_stage": "publishing",
                        "error_message": "Instagram failed",
                        "targets_result": [
                            {"account_id": "acc1", "platform": "youtube", "status": "success", "url": "https://yt.short/1"},
                            {"account_id": "acc2", "platform": "instagram", "status": "failed", "error": "IG error"},
                        ],
                    },
                )
                captured_req = {}

                def fake_start_publish(req):
                    captured_req["targets"] = req.targets
                    return {"job_id": "retry_pub_1"}

                with (
                    patch.object(pub_scheduler, "start_publish_job", side_effect=fake_start_publish),
                    patch.object(pub_scheduler, "_watch_publish_job"),
                ):
                    r_retry = self.client.post(f"/api/schedule/{post_id}/retry")
                    self.assertEqual(r_retry.status_code, 200)
                    self.assertEqual(r_retry.json()["retried_targets"], 1)
                    self.assertEqual(len(captured_req["targets"]), 1)
                    self.assertEqual(captured_req["targets"][0].platform, "instagram")


if __name__ == "__main__":
    unittest.main()
