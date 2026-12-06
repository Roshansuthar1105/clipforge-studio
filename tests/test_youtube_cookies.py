"""
tests/test_youtube_cookies.py
Unit and API integration tests for encrypted per-user YouTube cookies management.
Uses synthetic placeholder cookies and isolated temp storage.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import main
from services import ytdlp_utils


SYNTHETIC_NETSCAPE_COOKIES = (
    "# Netscape HTTP Cookie File\n"
    "# https://curl.haxx.se/rfc/cookie_spec.html\n\n"
    ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tLOGIN_INFO\tSYNTHETIC_LOGIN_TOKEN_VALUE\n"
    ".youtube.com\tTRUE\t/\tFALSE\t1900000100\tSID\tSYNTHETIC_SID_VALUE\n"
    ".youtube.com\tTRUE\t/\tTRUE\t1900000200\t__Secure-1PSID\tSYNTHETIC_1PSID_VALUE\n"
    ".youtube.com\tTRUE\t/\tTRUE\t0\tYSC\tSYNTHETIC_SESSION_COOKIE\n"
)


class TestYouTubeCookiesManagement(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.base_dir = Path(self.tmp_dir.name)
        self.user_cookies_dir = self.base_dir / "user_cookies"
        self.default_cookies = self.base_dir / "cookies.txt"
        self.key_file = self.base_dir / ".cookie_key"

        self.patches = [
            patch.object(ytdlp_utils, "APP_DIR", self.base_dir),
            patch.object(ytdlp_utils, "BASE_DIR", self.base_dir),
            patch.object(ytdlp_utils, "USER_COOKIES_DIR", self.user_cookies_dir),
            patch.object(ytdlp_utils, "DEFAULT_COOKIES_FILE", self.default_cookies),
            patch.object(ytdlp_utils, "KEY_FILE_PATH", self.key_file),
            patch.object(ytdlp_utils.db, "is_db_connected", return_value=False),
            patch.object(ytdlp_utils, "find_cookies_file", side_effect=self._isolated_find_cookies_file),
            patch.dict(
                os.environ,
                {
                    "COOKIE_ENCRYPTION_KEY": "unit-test-cookie-encryption-secret",
                    "YOUTUBE_COOKIES": "",
                    "COOKIES_CONTENT": "",
                    "COOKIES_TEXT": "",
                    "YTDLP_COOKIES_TEXT": "",
                    "COOKIES_BASE64": "",
                    "COOKIES_FILE": "",
                    "YTDLP_COOKIES": "",
                    "YOUTUBE_COOKIES_FILE": "",
                    "COOKIES_FROM_BROWSER": "",
                },
                clear=False,
            ),
        ]
        for p in self.patches:
            p.start()

    def _isolated_find_cookies_file(self):
        env_file = ytdlp_utils.init_cookies_from_env()
        if env_file and ytdlp_utils.is_valid_cookie_file(env_file, auto_repair=True):
            return env_file
        return None

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp_dir.cleanup()

    def test_normalize_and_validate_repairs_space_separated_copy_paste(self):
        space_pasted = (
            ".youtube.com TRUE / TRUE 1900000000 LOGIN_INFO SYNTHETIC_LOGIN_TOKEN_VALUE\r\n"
            ".youtube.com TRUE / FALSE 1900000100 SID SYNTHETIC_SID_VALUE\r\n"
            ".youtube.com TRUE / TRUE 0 YSC SYNTHETIC_YSC\r\n"
        )
        parsed = ytdlp_utils.parse_and_validate_cookies(space_pasted)

        self.assertTrue(parsed["normalized"].startswith("# Netscape HTTP Cookie File"))
        self.assertEqual(parsed["cookie_count"], 3)
        self.assertTrue(parsed["has_youtube_auth"])
        self.assertEqual(parsed["auth_cookie_names"], ["LOGIN_INFO", "SID"])
        self.assertIsNotNone(parsed["earliest_expiry"])

    def test_validate_rejects_empty_or_non_youtube_cookies(self):
        with self.assertRaises(ValueError):
            ytdlp_utils.parse_and_validate_cookies("   ")

        other_domain = (
            "# Netscape HTTP Cookie File\n"
            ".example.com\tTRUE\t/\tTRUE\t1900000000\tSESSION\tabc123\n"
        )
        with self.assertRaises(ValueError):
            ytdlp_utils.parse_and_validate_cookies(other_domain)

    def test_encrypt_decrypt_roundtrip_hides_plaintext(self):
        ciphertext = ytdlp_utils.encrypt_cookies_text(SYNTHETIC_NETSCAPE_COOKIES)
        self.assertNotIn("SYNTHETIC_LOGIN_TOKEN_VALUE", ciphertext)
        self.assertNotIn("SYNTHETIC_SID_VALUE", ciphertext)
        decrypted = ytdlp_utils.decrypt_cookies_text(ciphertext)
        self.assertIn("SYNTHETIC_LOGIN_TOKEN_VALUE", decrypted)

    def test_per_user_isolation_and_ephemeral_cookiefile_cleanup(self):
        ytdlp_utils.save_user_cookies("user_alpha", SYNTHETIC_NETSCAPE_COOKIES)

        status_alpha = ytdlp_utils.get_user_cookies_status("user_alpha")
        status_beta = ytdlp_utils.get_user_cookies_status("user_beta")

        self.assertTrue(status_alpha["configured"])
        self.assertEqual(status_alpha["source"], "user_db")
        self.assertFalse(status_beta["configured"])
        self.assertEqual(status_beta["source"], "none")

        captured_cookie_path = None
        with self.assertRaises(RuntimeError):
            with ytdlp_utils.yt_dlp_options_context(user_id="user_alpha") as opts:
                captured_cookie_path = Path(opts["cookiefile"])
                self.assertTrue(captured_cookie_path.exists())
                self.assertIn("SYNTHETIC_LOGIN_TOKEN_VALUE", captured_cookie_path.read_text(encoding="utf-8"))
                raise RuntimeError("Simulated yt-dlp error")

        self.assertIsNotNone(captured_cookie_path)
        self.assertFalse(captured_cookie_path.exists())

    def test_user_without_personal_cookies_falls_back_to_env(self):
        with patch.dict(os.environ, {"YOUTUBE_COOKIES": SYNTHETIC_NETSCAPE_COOKIES}):
            status_beta = ytdlp_utils.get_user_cookies_status("user_beta")
            self.assertTrue(status_beta["configured"])
            self.assertEqual(status_beta["source"], "server_env")
            self.assertTrue(status_beta["fallback_available"])

            with ytdlp_utils.yt_dlp_options_context(user_id="user_beta") as opts:
                self.assertIn("cookiefile", opts)
                self.assertTrue(Path(opts["cookiefile"]).exists())

    def test_api_cookies_endpoints_require_auth_and_redact_secrets(self):
        client = TestClient(main.app)

        # Unauthenticated mutations must fail with 401
        resp_post_unauth = client.post("/api/youtube/cookies", json={"cookies": SYNTHETIC_NETSCAPE_COOKIES})
        self.assertEqual(resp_post_unauth.status_code, 401)

        resp_test_unauth = client.post("/api/youtube/cookies/test", json={})
        self.assertEqual(resp_test_unauth.status_code, 401)

        resp_del_unauth = client.delete("/api/youtube/cookies")
        self.assertEqual(resp_del_unauth.status_code, 401)

        # Guest status check should not fail and should indicate not logged in
        resp_guest = client.get("/api/youtube/cookies/status")
        self.assertEqual(resp_guest.status_code, 200)
        self.assertFalse(resp_guest.json()["authenticated_user"])

        # Authenticated user lifecycle: upload -> status -> test -> delete
        fake_user = {"id": "user_123", "username": "creator"}
        with patch("routers.youtube_cookies_router.get_current_user_optional", return_value=fake_user):
            resp_upload = client.post(
                "/api/youtube/cookies",
                headers={"Authorization": "Bearer test-token"},
                json={"cookies": SYNTHETIC_NETSCAPE_COOKIES},
            )
            self.assertEqual(resp_upload.status_code, 200)
            body = resp_upload.json()
            self.assertTrue(body["success"])
            self.assertEqual(body["status"]["source"], "user_db")
            self.assertTrue(body["status"]["has_youtube_auth"])
            self.assertNotIn("path", body["status"])
            self.assertNotIn("SYNTHETIC_LOGIN_TOKEN_VALUE", resp_upload.text)

            # Mock yt_dlp.YoutubeDL for live test endpoint
            mock_ydl_instance = MagicMock()
            mock_ydl_instance.extract_info.return_value = {"title": "Mock Verified Video"}
            mock_ydl_cm = MagicMock()
            mock_ydl_cm.__enter__.return_value = mock_ydl_instance
            mock_ydl_cm.__exit__.return_value = False

            with patch.object(ytdlp_utils.yt_dlp, "YoutubeDL", return_value=mock_ydl_cm):
                resp_test = client.post(
                    "/api/youtube/cookies/test",
                    headers={"Authorization": "Bearer test-token"},
                    json={},
                )
            self.assertEqual(resp_test.status_code, 200)
            test_data = resp_test.json()
            self.assertTrue(test_data["valid"])
            self.assertEqual(test_data["video_title"], "Mock Verified Video")
            self.assertTrue(test_data["status"]["last_test_ok"])

            resp_del = client.delete(
                "/api/youtube/cookies",
                headers={"Authorization": "Bearer test-token"},
            )
            self.assertEqual(resp_del.status_code, 200)
            del_data = resp_del.json()
            self.assertTrue(del_data["deleted"])
            self.assertFalse(del_data["status"]["configured"])

    def test_preview_endpoint_passes_authenticated_user_id_to_cookie_context(self):
        client = TestClient(main.app)
        fake_user = {"id": "user_preview_99", "username": "tester"}

        mock_ydl_instance = MagicMock()
        mock_ydl_instance.extract_info.return_value = {
            "id": "dQw4w9WgXcQ",
            "title": "Sample Video",
            "uploader": "Channel",
            "duration": 65,
            "thumbnail": "https://example.com/thumb.jpg",
        }
        mock_ydl_cm = MagicMock()
        mock_ydl_cm.__enter__.return_value = mock_ydl_instance
        mock_ydl_cm.__exit__.return_value = False

        with (
            patch("main.get_current_user_optional", return_value=fake_user),
            patch("main.yt_dlp_options_context", wraps=ytdlp_utils.yt_dlp_options_context) as ctx_spy,
            patch.object(main.yt_dlp, "YoutubeDL", return_value=mock_ydl_cm),
        ):
            resp = client.get(
                "/api/preview?url=https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                headers={"Authorization": "Bearer valid-token"},
            )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["title"], "Sample Video")
        ctx_spy.assert_called()
        self.assertEqual(ctx_spy.call_args.kwargs.get("user_id"), "user_preview_99")

    def test_fallback_cookies_use_ephemeral_copy_and_preserve_source(self):
        with patch.dict(os.environ, {"YOUTUBE_COOKIES": SYNTHETIC_NETSCAPE_COOKIES}):
            source_file = ytdlp_utils.find_cookies_file()
            self.assertIsNotNone(source_file)
            used_path = None
            with ytdlp_utils.yt_dlp_options_context(user_id=None) as opts:
                used_path = Path(opts["cookiefile"])
                self.assertNotEqual(used_path.resolve(), source_file.resolve())
                self.assertTrue(used_path.exists())
                # Simulate yt-dlp mutating its cookiefile on exit
                used_path.write_text("mutated", encoding="utf-8")

            self.assertFalse(used_path.exists())
            self.assertIn("SYNTHETIC_LOGIN_TOKEN_VALUE", source_file.read_text(encoding="utf-8"))

    def test_client_chains_and_attempt_plan_and_error_selection(self):
        # No cookies configured -> single cookieless pass, no android_vr
        plan_no_cookies = ytdlp_utils.get_youtube_attempt_plan(user_id=None)
        self.assertEqual(len(plan_no_cookies), 1)
        for chain in plan_no_cookies[0][2]:
            if chain:
                self.assertNotIn("android_vr", chain)

        # Cookies configured -> authed pass followed by cookieless fallback
        with patch.dict(os.environ, {"YOUTUBE_COOKIES": SYNTHETIC_NETSCAPE_COOKIES}):
            plan_with_cookies = ytdlp_utils.get_youtube_attempt_plan(user_id=None)
            self.assertEqual(len(plan_with_cookies), 2)
            self.assertTrue(plan_with_cookies[0][1])
            self.assertFalse(plan_with_cookies[1][1])

        picked = ytdlp_utils.pick_most_relevant_ytdlp_error([
            RuntimeError("Sign in to confirm you're not a bot"),
            RuntimeError("No player clients have been requested"),
        ])
        self.assertIn("bot", str(picked).lower())

    def test_preview_accepts_schemeless_url_and_unwraps_entries(self):
        client = TestClient(main.app)
        mock_ydl_instance = MagicMock()
        mock_ydl_instance.extract_info.return_value = {
            "entries": [
                {
                    "id": "dQw4w9WgXcQ",
                    "title": "Unwrapped Video",
                    "uploader": "Channel",
                    "duration": 90,
                    "thumbnail": "https://example.com/thumb.jpg",
                }
            ]
        }
        mock_ydl_cm = MagicMock()
        mock_ydl_cm.__enter__.return_value = mock_ydl_instance
        mock_ydl_cm.__exit__.return_value = False

        with (
            patch("main.get_current_user_optional", return_value=None),
            patch.object(main.yt_dlp, "YoutubeDL", return_value=mock_ydl_cm),
        ):
            resp = client.get("/api/preview?url=www.youtube.com/watch?v=dQw4w9WgXcQ")

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["title"], "Unwrapped Video")
        self.assertEqual(body["video_id"], "dQw4w9WgXcQ")

    def test_extract_video_id_supports_live_and_embed(self):
        self.assertEqual(
            main.extract_video_id("https://www.youtube.com/live/dQw4w9WgXcQ?feature=share"),
            "dQw4w9WgXcQ",
        )
        self.assertEqual(
            main.extract_video_id("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"),
            "dQw4w9WgXcQ",
        )

    def test_env_cookies_base64_and_escaped_tabs(self):
        import base64

        b64_raw = base64.urlsafe_b64encode(SYNTHETIC_NETSCAPE_COOKIES.encode("utf-8")).decode("utf-8").rstrip("=")
        noisy_b64 = f"  {b64_raw[:20]}\n{b64_raw[20:]}  "
        with patch.dict(os.environ, {"COOKIES_BASE64": noisy_b64, "YOUTUBE_COOKIES": ""}):
            env_file = ytdlp_utils.init_cookies_from_env()
            self.assertIsNotNone(env_file)
            self.assertTrue(ytdlp_utils.is_valid_cookie_file(env_file))
            self.assertIn("SYNTHETIC_LOGIN_TOKEN_VALUE", env_file.read_text(encoding="utf-8"))

        escaped_single_line = (
            "# Netscape HTTP Cookie File\\n"
            ".youtube.com\\tTRUE\\t/\\tTRUE\\t1900000000\\tLOGIN_INFO\\tESCAPED_TOKEN"
        )
        parsed = ytdlp_utils.parse_and_validate_cookies(escaped_single_line)
        self.assertTrue(parsed["has_youtube_auth"])
        self.assertIn("\tLOGIN_INFO\tESCAPED_TOKEN", parsed["normalized"])

    def test_js_runtimes_proxy_and_po_token_opts(self):
        def fake_which(name):
            return f"/usr/bin/{name}" if name in ("deno", "node") else None

        old_node_proc = MagicMock(stdout="v18.19.0\n", stderr="")
        with (
            patch.object(ytdlp_utils.shutil, "which", side_effect=fake_which),
            patch.object(ytdlp_utils.subprocess, "run", return_value=old_node_proc),
            patch.dict(
                os.environ,
                {
                    "YTDLP_PROXY": "http://proxy.example:8080",
                    "YOUTUBE_PO_TOKEN": "web.gvs+tok1, mweb.gvs+tok2",
                },
            ),
        ):
            opts = ytdlp_utils._build_yt_dlp_opts(None, "")
            self.assertEqual(opts["js_runtimes"], {"deno": {}})
            self.assertEqual(opts["proxy"], "http://proxy.example:8080")
            self.assertEqual(opts["extractor_args"]["youtube"]["po_token"], ["web.gvs+tok1", "mweb.gvs+tok2"])
            self.assertIn("ejs:github", opts["remote_components"])

        new_node_proc = MagicMock(stdout="v22.11.0\n", stderr="")
        with (
            patch.object(ytdlp_utils.shutil, "which", side_effect=fake_which),
            patch.object(ytdlp_utils.subprocess, "run", return_value=new_node_proc),
        ):
            opts_new = ytdlp_utils._build_yt_dlp_opts(None, "")
            self.assertEqual(opts_new["js_runtimes"], {"deno": {}, "node": {}})

    def test_decryption_key_mismatch_surfaces_in_status(self):
        ytdlp_utils.save_user_cookies("user_key_test", SYNTHETIC_NETSCAPE_COOKIES)
        with patch.dict(os.environ, {"COOKIE_ENCRYPTION_KEY": "different-encryption-key-after-restart"}):
            status = ytdlp_utils.get_user_cookies_status("user_key_test")
            self.assertFalse(status["configured"])
            self.assertFalse(status["has_youtube_auth"])
            self.assertEqual(status["source"], "user_db")
            self.assertIn("COOKIE_ENCRYPTION_KEY", status["message"])

    def test_clean_ytdlp_error_distinguishes_used_cookies(self):
        msg_with_cookies = ytdlp_utils.clean_ytdlp_error(
            "Sign in to confirm you're not a bot",
            cookies_were_used=True,
        )
        self.assertIn("Cookies Rejected or Expired", msg_with_cookies)
        msg_without_cookies = ytdlp_utils.clean_ytdlp_error(
            "Sign in to confirm you're not a bot",
            cookies_were_used=False,
        )
        self.assertIn("[YouTube Bot Check Triggered in Deployment]", msg_without_cookies)


if __name__ == "__main__":
    unittest.main()
