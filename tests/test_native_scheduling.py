import asyncio
import datetime
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
from publisher.jobs import compute_native_schedule_times, validate_native_schedule_targets
from publisher.models import BatchPublishRequest, PublishTarget
from publisher.youtube_publisher import normalize_youtube_publish_at, upload_to_youtube
from services.facebook_publisher import (
    FacebookPublishError,
    publish_facebook_reel,
    publish_facebook_video,
    validate_facebook_schedule_timestamp,
)
from services.models import PublishStatus


class NativeSchedulingTests(unittest.TestCase):
    def test_normalize_youtube_publish_at_converts_offset_to_utc_z(self):
        future = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))) + datetime.timedelta(hours=3)
        normalized = normalize_youtube_publish_at(future.isoformat())
        self.assertTrue(normalized.endswith("Z"))
        parsed = datetime.datetime.fromisoformat(normalized.replace("Z", "+00:00"))
        self.assertLess(abs((parsed - future.astimezone(datetime.timezone.utc)).total_seconds()), 2)

    def test_normalize_youtube_publish_at_rejects_past(self):
        past = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)).isoformat()
        with self.assertRaisesRegex(ValueError, "future"):
            normalize_youtube_publish_at(past)

    def test_upload_to_youtube_sets_private_and_publish_at(self):
        with tempfile.TemporaryDirectory() as td:
            dummy_video = Path(td) / "clip.mp4"
            dummy_video.write_bytes(b"fake-mp4-bytes")
            future_iso = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

            mock_request = MagicMock()
            mock_request.next_chunk.return_value = (None, {"id": "yt_vid_123"})
            mock_videos = MagicMock()
            mock_videos.insert.return_value = mock_request
            mock_yt = MagicMock()
            mock_yt.videos.return_value = mock_videos

            with (
                patch("publisher.youtube_publisher.get_youtube_service", return_value=(mock_yt, {"id": "yt1"})),
                patch("publisher.youtube_publisher.upsert_account"),
            ):
                res = upload_to_youtube(
                    account={"id": "yt1", "platform": "youtube"},
                    video_path=dummy_video,
                    title="Test Scheduled Short",
                    description="Desc",
                    privacy_status="public",
                    publish_at=future_iso,
                )

            self.assertEqual(res["video_id"], "yt_vid_123")
            self.assertEqual(res["scheduled_publish_at"], future_iso)
            insert_kwargs = mock_videos.insert.call_args.kwargs
            self.assertEqual(insert_kwargs["body"]["status"]["privacyStatus"], "private")
            self.assertEqual(insert_kwargs["body"]["status"]["publishAt"], future_iso)

    def test_validate_facebook_schedule_timestamp_bounds(self):
        now_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
        with self.assertRaisesRegex(FacebookPublishError, "10 minutes"):
            validate_facebook_schedule_timestamp(now_ts + 300, as_reel=True)

        with self.assertRaisesRegex(FacebookPublishError, "29 days"):
            validate_facebook_schedule_timestamp(now_ts + 35 * 86400, as_reel=True)

        valid_ts = validate_facebook_schedule_timestamp(now_ts + 3600, as_reel=True)
        self.assertEqual(valid_ts, now_ts + 3600)

    def test_publish_facebook_reel_sends_scheduled_state(self):
        with tempfile.TemporaryDirectory() as td:
            dummy_video = Path(td) / "reel.mp4"
            dummy_video.write_bytes(b"fake-mp4-bytes")
            future_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp()) + 3600
            captured_finish = {}

            class FakeResp:
                def __init__(self, payload, status_code=200):
                    self._payload = payload
                    self.status_code = status_code

                def raise_for_status(self):
                    return None

                def json(self):
                    return self._payload

            class FakeAsyncClient:
                def __init__(self, *args, **kwargs):
                    pass

                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                async def post(self, url, data=None, content=None, headers=None):
                    if data and data.get("upload_phase") == "start":
                        return FakeResp({"video_id": "fb_vid_1", "upload_url": "https://rupload.facebook.com/test"})
                    if "rupload.facebook.com" in url:
                        return FakeResp({"success": True})
                    if data and data.get("upload_phase") == "finish":
                        captured_finish.update(data)
                        return FakeResp({"success": True})
                    return FakeResp({})

                async def get(self, url, params=None, timeout=10):
                    return FakeResp({"permalink_url": "/reel/fb_vid_1/"})

            with patch("services.facebook_publisher.httpx.AsyncClient", FakeAsyncClient):
                res = asyncio.run(
                    publish_facebook_reel(
                        video_path=dummy_video,
                        caption="FB Reel Caption",
                        title="FB Reel Title",
                        page_id="page_1",
                        page_access_token="tok_1",
                        scheduled_publish_time=future_ts,
                    )
                )

            self.assertEqual(res.status, PublishStatus.published)
            self.assertEqual(captured_finish["video_state"], "SCHEDULED")
            self.assertEqual(captured_finish["scheduled_publish_time"], str(future_ts))
            self.assertEqual(res.details["scheduled_publish_time"], future_ts)

    def test_publish_facebook_video_sends_published_false(self):
        with tempfile.TemporaryDirectory() as td:
            dummy_video = Path(td) / "feed.mp4"
            dummy_video.write_bytes(b"fake-mp4-bytes")
            future_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp()) + 7200
            captured_finish = {}

            class FakeResp:
                def __init__(self, payload):
                    self._payload = payload

                def raise_for_status(self):
                    return None

                def json(self):
                    return self._payload

            class FakeAsyncClient:
                def __init__(self, *args, **kwargs):
                    pass

                async def __aenter__(self):
                    return self

                async def __aexit__(self, *args):
                    return False

                async def post(self, url, data=None, files=None):
                    phase = (data or {}).get("upload_phase")
                    if phase == "start":
                        return FakeResp({"upload_session_id": "sess_1", "video_id": "vid_9", "start_offset": 0, "end_offset": 14})
                    if phase == "transfer":
                        return FakeResp({"start_offset": 14, "end_offset": 14})
                    if phase == "finish":
                        captured_finish.update(data)
                        return FakeResp({"success": True})
                    return FakeResp({})

            with patch("services.facebook_publisher.httpx.AsyncClient", FakeAsyncClient):
                res = asyncio.run(
                    publish_facebook_video(
                        video_path=dummy_video,
                        caption="Feed Video",
                        title="Feed Title",
                        page_id="page_1",
                        page_access_token="tok_1",
                        scheduled_publish_time=future_ts,
                    )
                )

            self.assertEqual(res.status, PublishStatus.published)
            self.assertEqual(captured_finish["published"], "false")
            self.assertEqual(captured_finish["scheduled_publish_time"], str(future_ts))

    def test_compute_native_schedule_times_same_time_and_interval(self):
        start = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).replace(microsecond=0)
        start_iso = start.strftime("%Y-%m-%dT%H:%M:%SZ")

        req_same = BatchPublishRequest(
            clip_paths=["a_part_1.mp4", "a_part_2.mp4", "a_part_3.mp4"],
            targets=[PublishTarget(account_id="yt1", platform="youtube")],
            schedule_mode="same_time",
            scheduled_publish_at=start_iso,
        )
        res_same = compute_native_schedule_times(req_same)
        self.assertEqual([r["scheduled_publish_at"] for r in res_same], [start_iso, start_iso, start_iso])

        req_interval = BatchPublishRequest(
            clip_paths=["a_part_1.mp4", "a_part_2.mp4", "a_part_3.mp4"],
            targets=[PublishTarget(account_id="yt1", platform="youtube")],
            schedule_mode="interval",
            scheduled_publish_at=start_iso,
            interval_value=2,
            interval_unit="hours",
        )
        res_interval = compute_native_schedule_times(req_interval)
        expected = [
            (start + datetime.timedelta(hours=2 * i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for i in range(3)
        ]
        self.assertEqual([r["scheduled_publish_at"] for r in res_interval], expected)

    def test_compute_native_schedule_times_daily_slots(self):
        req = BatchPublishRequest(
            clip_paths=["c1.mp4", "c2.mp4", "c3.mp4"],
            targets=[PublishTarget(account_id="yt1", platform="youtube")],
            schedule_mode="daily_slots",
            scheduled_publish_at="2026-12-10T08:30:00Z",
            daily_slots=["10:00", "18:00"],
            utc_offset_minutes=330,
        )
        res = compute_native_schedule_times(req)
        self.assertEqual(
            [r["scheduled_publish_at"] for r in res],
            [
                "2026-12-10T12:30:00Z",
                "2026-12-11T04:30:00Z",
                "2026-12-11T12:30:00Z",
            ],
        )

    def test_validate_native_schedule_targets_rejects_instagram(self):
        future_iso = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.assertRaisesRegex(ValueError, "Instagram"):
            validate_native_schedule_targets(
                [PublishTarget(account_id="ig1", platform="instagram")],
                [future_iso],
            )

    def test_publish_endpoints_validate_and_dispatch_native_batch(self):
        with tempfile.TemporaryDirectory() as td:
            clip1 = Path(td) / "test_part_1.mp4"
            clip2 = Path(td) / "test_part_2.mp4"
            clip1.write_bytes(b"1234")
            clip2.write_bytes(b"5678")

            future_too_soon = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            future_ok = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

            with (
                patch("publisher.jobs.resolve_clip_file", side_effect=lambda p: clip1 if "1" in p else clip2),
                patch(
                    "publisher.jobs.find_account",
                    side_effect=lambda aid: {
                        "id": aid,
                        "alias": aid.upper(),
                        "platform": "facebook" if "fb" in aid else "youtube",
                    },
                ),
                patch("publisher.jobs.threading.Thread") as mock_thread,
                TestClient(main.app) as client,
            ):
                r_bad = client.post(
                    "/publish/batch",
                    json={
                        "clip_paths": ["test_part_1.mp4", "test_part_2.mp4"],
                        "targets": [
                            {"account_id": "fb_1", "platform": "facebook", "facebook_config": {"as_reel": True}},
                        ],
                        "schedule_mode": "same_time",
                        "scheduled_publish_at": future_too_soon,
                    },
                )
                self.assertEqual(r_bad.status_code, 400)
                self.assertIn("10 minutes", r_bad.json()["detail"])

                r_ok = client.post(
                    "/publish/batch",
                    json={
                        "clip_paths": ["test_part_1.mp4", "test_part_2.mp4"],
                        "targets": [
                            {"account_id": "yt_1", "platform": "youtube"},
                            {"account_id": "fb_1", "platform": "facebook"},
                        ],
                        "schedule_mode": "interval",
                        "scheduled_publish_at": future_ok,
                        "interval_value": 3,
                        "interval_unit": "hours",
                        "platform_offsets_minutes": {"facebook": 30},
                    },
                )
                self.assertEqual(r_ok.status_code, 200)
                body = r_ok.json()
                self.assertEqual(body["total_clips"], 2)
                self.assertEqual(len(body["clips"]), 2)
                self.assertEqual(body["clips"][0]["scheduled_for"], future_ok)
                self.assertEqual(body["clips"][0]["targets"][0]["scheduled_for"], future_ok)
                self.assertNotEqual(body["clips"][0]["targets"][1]["scheduled_for"], future_ok)
                self.assertTrue(mock_thread.called)


if __name__ == "__main__":
    unittest.main()
