"""
tests/test_url_utils.py
Unit tests verifying dynamic base URL & OAuth redirect URI resolution
across local development and Render / reverse-proxied deployments.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import main
from accounts import instagram_oauth, youtube_oauth
from services import url_utils


class TestDynamicUrlResolution(unittest.TestCase):
    def test_defaults_to_localhost_port_10000_when_unset(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(url_utils.get_public_base_url(), "http://localhost:10000")

    def test_uses_custom_port_env_locally(self):
        with patch.dict(os.environ, {"PORT": "8080"}, clear=True):
            self.assertEqual(url_utils.get_public_base_url(), "http://localhost:8080")

    def test_prefers_render_external_url_over_localhost_env(self):
        env = {
            "RENDER": "true",
            "RENDER_EXTERNAL_URL": "https://clipforge-studio-h8te.onrender.com",
            "PUBLIC_BASE_URL": "http://localhost:10000",
            "GOOGLE_REDIRECT_URI": "http://localhost:10000/accounts/youtube/callback",
            "META_REDIRECT_URI": "http://localhost:10000/accounts/instagram/callback",
        }
        with patch("accounts.youtube_oauth.load_dotenv"), \
             patch("accounts.instagram_oauth.load_dotenv"), \
             patch.dict(os.environ, env, clear=True):
            self.assertEqual(
                url_utils.get_public_base_url(),
                "https://clipforge-studio-h8te.onrender.com",
            )
            self.assertEqual(
                youtube_oauth.get_google_redirect_uri(),
                "https://clipforge-studio-h8te.onrender.com/accounts/youtube/callback",
            )
            self.assertEqual(
                instagram_oauth.get_meta_redirect_uri(),
                "https://clipforge-studio-h8te.onrender.com/accounts/instagram/callback",
            )

    def test_explicit_non_local_public_and_redirect_urls_win(self):
        env = {
            "RENDER": "true",
            "RENDER_EXTERNAL_URL": "https://clipforge-studio-h8te.onrender.com",
            "PUBLIC_BASE_URL": "https://studio.example.com",
            "GOOGLE_REDIRECT_URI": "https://studio.example.com/custom/yt/cb",
            "META_REDIRECT_URI": "https://studio.example.com/custom/ig/cb",
        }
        with patch("accounts.youtube_oauth.load_dotenv"), \
             patch("accounts.instagram_oauth.load_dotenv"), \
             patch.dict(os.environ, env, clear=True):
            self.assertEqual(url_utils.get_public_base_url(), "https://studio.example.com")
            self.assertEqual(
                youtube_oauth.get_google_redirect_uri(),
                "https://studio.example.com/custom/yt/cb",
            )
            self.assertEqual(
                instagram_oauth.get_meta_redirect_uri(),
                "https://studio.example.com/custom/ig/cb",
            )

    def test_oauth_config_endpoint_derives_from_forwarded_headers(self):
        client = TestClient(main.app)
        with patch("accounts.youtube_oauth.load_dotenv"), \
             patch("accounts.instagram_oauth.load_dotenv"), \
             patch.dict(os.environ, {}, clear=True):
            resp = client.get(
                "/accounts/oauth-config",
                headers={
                    "x-forwarded-proto": "https",
                    "x-forwarded-host": "clipforge-studio-h8te.onrender.com",
                },
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["public_base_url"], "https://clipforge-studio-h8te.onrender.com")
            self.assertEqual(
                data["youtube_redirect_uri"],
                "https://clipforge-studio-h8te.onrender.com/accounts/youtube/callback",
            )
            self.assertEqual(
                data["instagram_redirect_uri"],
                "https://clipforge-studio-h8te.onrender.com/accounts/instagram/callback",
            )


if __name__ == "__main__":
    unittest.main()
