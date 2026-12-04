"""
services/url_utils.py — Dynamic base URL and OAuth redirect URI resolution
for both local development and cloud deployments (e.g. Render).
"""

from __future__ import annotations

import os
from typing import Optional
from urllib.parse import urlparse

from fastapi import Request


def is_local_url(url: Optional[str]) -> bool:
    """Return True if *url* points to localhost / loopback."""
    if not url:
        return False
    raw = str(url).strip()
    if not raw:
        return False
    try:
        host = (urlparse(raw).hostname or "").lower()
    except Exception:
        host = ""
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
        return True
    lower = raw.lower()
    return "localhost" in lower or "127.0.0.1" in lower


def is_render_environment() -> bool:
    """Return True when running inside a Render web service."""
    return bool(
        os.getenv("RENDER", "").strip()
        or os.getenv("RENDER_EXTERNAL_URL", "").strip()
        or os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    )


def get_render_external_url() -> str:
    """Return Render's auto-injected external HTTPS URL if present."""
    ext_url = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    if ext_url:
        return ext_url
    ext_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if ext_host:
        if ext_host.startswith("http://") or ext_host.startswith("https://"):
            return ext_host.rstrip("/")
        return f"https://{ext_host}".rstrip("/")
    return ""


def get_request_base_url(request: Optional[Request]) -> Optional[str]:
    """Extract the external scheme + host base URL from an incoming FastAPI Request."""
    if request is None:
        return None
    try:
        fwd_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        fwd_host = request.headers.get("x-forwarded-host", "").split(",")[0].strip()
        host = fwd_host or request.headers.get("host", "").strip() or request.url.netloc
        if not host:
            return None
        scheme = fwd_proto or request.url.scheme or "http"
        return f"{scheme}://{host}".rstrip("/")
    except Exception:
        return None


def get_public_base_url(request: Optional[Request] = None) -> str:
    """
    Resolve the active base URL dynamically:
      1. Explicit non-local PUBLIC_BASE_URL (e.g. custom domain or ngrok tunnel)
      2. Render auto-injected RENDER_EXTERNAL_URL / RENDER_EXTERNAL_HOSTNAME
      3. Incoming request origin (respecting X-Forwarded-Proto / X-Forwarded-Host)
      4. Explicit local PUBLIC_BASE_URL (if set and not overridden above)
      5. Fallback: http://localhost:${PORT:-10000}
    """
    env_public = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    render_url = get_render_external_url()
    req_base = get_request_base_url(request)

    if env_public and not is_local_url(env_public):
        return env_public

    if render_url:
        return render_url

    if req_base:
        if not is_local_url(req_base) or not env_public:
            return req_base

    if env_public:
        return env_public

    port = os.getenv("PORT", "10000").strip() or "10000"
    return f"http://localhost:{port}"


def resolve_oauth_redirect_uri(
    env_var_name: str,
    callback_path: str,
    base_url: Optional[str] = None,
    request: Optional[Request] = None,
) -> str:
    """
    Resolve an OAuth redirect URI from env or dynamically from the active host.
    Ignores a localhost env override when running on Render or behind a non-local host.
    """
    configured = os.getenv(env_var_name, "").strip()
    effective_base = (base_url or "").strip().rstrip("/") or get_public_base_url(request)
    if configured:
        if is_local_url(configured) and (is_render_environment() or not is_local_url(effective_base)):
            pass
        else:
            return configured

    clean_path = callback_path if callback_path.startswith("/") else f"/{callback_path}"
    return f"{effective_base.rstrip('/')}{clean_path}"
