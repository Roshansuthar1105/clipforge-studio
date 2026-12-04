# Python Backend API & Frontend Data Interaction (`backend-api.md`)

All backend endpoints are served by the FastAPI application in `main.py` and 8 included routers under `routers/`. In development, Vite (`frontend/vite.config.ts`) proxies `/api`, `/media`, `/accounts`, and `/publish` to `http://localhost:10000`. In production, `main.py` serves `frontend/dist/index.html` (or `static/index.html` fallback) at `/`.

---

## 1. Core App, Health & Static Serving (`main.py`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /` | Serves the built React SPA (`frontend/dist/index.html`) or legacy `static/index.html` | Returns `FileResponse` HTML (`404` if missing) | Browser initial load |
| `GET /health` | Health check probe | `{ "status": "ok" }` | Deployment / monitoring health probe (not called by React UI) |
| Static `/assets`, `/static` | Serves compiled Vite assets and legacy static files | Static files | Loaded automatically by `index.html` |

---

## 2. Authentication & Database Status (`routers/auth_router.py`, prefix `/api/auth`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/auth/status` | Checks MongoDB connectivity and optionally resolves current session user from `Authorization: Bearer <token>` | Response: `{ db_connected: bool, user: User \| null }` | Called on app startup (`useAuthStore.checkDbStatus`) to drive the Header MongoDB status pill |
| `POST /api/auth/signup` | Registers a new user in MongoDB (`username` ≥ 3 chars, `password` ≥ 4 chars) and creates an active session token | Body: `{ username, email?, password, name?, full_name? }` → Response: `{ success, message, user, token }` (`503` if MongoDB offline, `400` if invalid/duplicate) | Called by `AuthModal` Sign Up form; stores `clipforge_token` in `localStorage` |
| `POST /api/auth/login` | Authenticates user credentials against MongoDB and issues a session token | Body: `{ username, password }` → Response: `{ success, message, user, token }` (`503` if MongoDB offline, `401` if invalid) | Called by `AuthModal` Log In form; stores `clipforge_token` in `localStorage` |
| `GET /api/auth/me` | Validates bearer token and returns the authenticated user profile | Header: `Authorization: Bearer <token>` → Response: `{ user }` (`401` if invalid/missing) | Called on app startup (`useAuthStore.initAuth`) to restore user session |
| `POST /api/auth/logout` | Revokes the active session token in MongoDB | Header: `Authorization: Bearer <token>` → Response: `{ success, message }` | Called by Header user dropdown `Log Out` button; clears `clipforge_token` |

---

## 3. Video Preview, Cache & YouTube Cookies (`main.py`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/youtube/cookies/status` | Inspects `cookies.txt`, env vars (`YOUTUBE_COOKIES`, `COOKIES_CONTENT`, `COOKIES_BASE64`, etc.), or `COOKIES_FROM_BROWSER` for YouTube bot-bypass readiness | Response: `{ configured, source, path, has_youtube_auth, cookie_count, message }` | Called when opening or refreshing `YouTubeCookiesModal` in `#accounts` |
| `POST /api/youtube/cookies` | Saves raw Netscape cookie text to `data/cookies.txt` (auto-prepending Netscape header if missing) | Body: `{ cookies: str }` → Response: `{ success, message, status }` (`400` if empty) | Called by `YouTubeCookiesModal` `Save & Activate Cookies` button |
| `GET /api/cache-check` | Checks if a YouTube URL or local `/media/downloads/` path already exists in `data/downloads` | Query: `url: str` → Response: `{ cached: bool, video_id, file }` | Called by `StudioView` after fetching a URL preview to display `Cached on Server` badge |
| `GET /api/preview` | Extracts video metadata via `yt-dlp` (cycling client chains to avoid bot checks) or resolves local download metadata if input is a local path | Query: `url: str` → Response: `{ title, channel, duration, duration_formatted, thumbnail, view_count, upload_date, video_id, ... }` | Called by `StudioView` `Fetch Info` / input blur; note `VideoMetadata` expects `views` while backend returns `view_count` (**Needs Manual Confirmation**) |

---

## 4. Video Slicing & Background Jobs (`main.py`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `POST /api/jobs` | Creates and dispatches a background thread (`process_job`) to download (if not cached), optionally detect AI viral moments / transcribe via Groq Whisper, and slice 9:16 clips via FFmpeg | Body: `ClipRequest` (`url`, `source_file`, `clip_length`, `max_clips`, `start_time`, `end_time`, `background_style`, `is_preview`, `slicing_mode`, `moments`, `prepend_hook`, `burn_subtitles`, etc.) → Response: `{ job_id, id, status: "queued", ... }` | Called by `StudioView` (`Preview First Clip` / `Render All`) and `ViralMomentsView` (`Create Reel` / `Create All Viral Reels`) |
| `GET /api/jobs` | Lists up to 50 recent jobs merged from MongoDB and in-memory active jobs, scoped to current user or `guest`/`global` | Response: `{ jobs: Job[] }` sorted newest-first | Called by `JobsView` on mount and after job completion |
| `GET /api/jobs/{job_id}` | Returns live snapshot of a specific job (status, progress, stage, current clip, download MB/speed, files) | Response: `Job` (`404` if missing) | Polled every 1.5s by `useJobsStore.startJobPolling` (`GlobalJobProgress` banner) |
| `POST /api/jobs/{job_id}/cancel` | Sets cancellation event for a running/queued job and marks status `cancelled` | Response: `{ success, message, job }` (`404` if missing) | Called by `Cancel` button in `GlobalJobProgress` and `JobsView` |
| `DELETE /api/jobs/{job_id}` | Removes a job record from in-memory map and MongoDB | Response: `{ success, message, deleted }` | Called by Trash button on finished/failed jobs in `JobsView` |
| `DELETE /api/jobs` | Clears completed, cancelled, and failed job records from memory and MongoDB | Response: `{ success, message }` | Called by `Clear Completed` button in `JobsView` |
| `GET /api/jobs/{job_id}/files/{filename:path}` | Streams a specific clip file belonging to `job_id` with byte-range support | Response: `FileResponse` (`video/mp4`, `Accept-Ranges: bytes`) | Legacy/direct job file download endpoint; React UI downloads clips via `/media/clips/...` |

---

## 5. Media Library, Serving & Storage Cleanup (`main.py`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/clips` | Scans `data/clips/**/*.mp4` (excluding `_temp_burn.mp4`), reads `.meta.json` and `.subtitles.json`, maps publish status from `publish_history.json`, and returns flat clips + folder groups sorted by recency & part number | Response: `{ clips: ClipItem[], groups: Group[], total_clips, total_groups }` | Called by `LibraryView` (`useLibraryStore.loadLibraryData`) |
| `GET /media/clips/{filename:path}` | Serves generated clip `.mp4` with HTTP range support | `FileResponse` (`video/mp4`) | Used as `<video src>` and `<a download>` in `LibraryView`, `PhonePlayerModal`, and `SubtitleStudioView` |
| `GET /media/clip-thumbs/{filename:path}` & `GET /media/clips/{filename:path}/thumb` | Serves or generates a cached 180×320 JPEG thumbnail for a clip | `FileResponse` (`image/jpeg`, cached 1 day) | Used as clip card thumbnail `<img>` in `LibraryView` |
| `GET /api/downloads` | Scans `data/downloads` (`.mp4`, `.mkv`, `.webm`) and returns metadata (size, cached duration, YouTube ID, thumbnail) | Response: `{ downloads: DownloadItem[], count, total_mb }` | Called by `StudioView` dropdown and `LibraryView` `Source Downloads` tab |
| `GET /media/downloads/{filename:path}` | Serves downloaded source video file with range support | `FileResponse` (`video/mp4`) | Accessible for direct playback/URL resolution |
| `GET /media/download-thumbs/{filename:path}` | Serves or generates a JPEG thumbnail for a downloaded source video | `FileResponse` (`image/jpeg`) | Fallback thumbnail URL returned by `/api/downloads/{filename}/info` |
| `GET /api/downloads/{filename:path}/info` | Returns duration, clean title, video ID, size, and thumbnail for a specific downloaded file | Response: `DownloadItem` / preview metadata (`404` if missing) | Called by `StudioView` when selecting a local downloaded video or coming from `Slice in Studio` |
| `GET /api/media/storage` | Scans `downloads/` and `clips/` to compute disk usage (`total_mb`, `downloads_mb`, `clips_mb`, `free_disk_gb`) | Response: storage metrics + file lists | Called on app init (Header storage pill) and `LibraryView` refresh |
| `DELETE /api/media/downloads` | Deletes a single download (`?filename=...`) or all downloads (if `filename` omitted) | Query: `filename?` → `{ success, deleted_count, freed_mb, message }` | Called by `LibraryView` (`Delete source video` with `?filename`, `Clean Sources` without `?filename`) |
| `DELETE /api/media/clips` | Deletes a single clip + sidecars (`?filename=...` / `?name=...`), or all clips only if `confirm_all=true` | Query: `filename?, name?, confirm_all=false` → `{ success, deleted_count, freed_mb, message }` (`400` if neither `filename` nor `confirm_all=true`) | Single delete called by `LibraryView` clip trash button. **Needs Manual Confirmation**: `Clean Clips` calls `DELETE /api/media/clips` without `confirm_all=true`, triggering `400` |
| `DELETE /api/media/clips/folder` | Recursively deletes a clip subfolder (blocking deletion of root `clips` / `my_clips` / `data` dirs) | Query: `folder_path?`, `folder?` → `{ success, deleted_count, freed_mb, message }` | Called by folder Trash button in `LibraryView` |
| `DELETE /api/media/all` | Purges both all downloads and all clips | Response: `{ success, deleted_count, freed_mb, message }` | Supported in `apiClient.cleanMedia('all')`; no UI button currently triggers `'all'` |

---

## 6. Social Accounts & OAuth (`routers/accounts_router.py`, prefix `/accounts`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /accounts` | Auto-syncs `.env` Meta accounts and lists user + global accounts with tokens redacted (`***`) | Response: `{ accounts: Account[] }` | Called by `AccountsView`, `PublishModal`, and `EditScheduleModal` |
| `POST /accounts/sync-env` | Imports `META_PAGE_ACCESS_TOKEN`, `FACEBOOK_PAGE_ID`, and `INSTAGRAM_ACCOUNT_ID` from `.env` and fetches Page/IG names & avatars | Response: `{ success, synced_count, message, accounts }` | Called by Sync icon button in `AccountsView` |
| `DELETE /accounts/{account_id}` | Removes a connected account from MongoDB and `accounts.json` | Response: `{ success, message }` (`404` if not found) | Called by Trash button on account card in `AccountsView` |
| `GET /accounts/{account_id}/test` & `GET /accounts/{account_id}/status` | Validates token health (refreshing YouTube token if needed, or querying Meta Graph API) | Response: `{ valid, ok, status, message, expires_at? }` | Called by `Test Connection` button in `AccountsView` |
| `GET /accounts/youtube/login` | Redirects browser popup to Google OAuth consent screen | Query: `user_id?` → `307 RedirectResponse` | Opened in 600×700 popup by `YouTube` button in `AccountsView` |
| `GET /accounts/youtube/connect` | Returns `{ auth_url }` JSON instead of redirecting | Response: `{ auth_url }` | Alternative API flow (not used by React UI) |
| `GET /accounts/youtube/callback` | Exchanges Google OAuth `code`, stores YouTube account, and renders HTML that `postMessage`s `OAUTH_AUTH_SUCCESS` / `account_connected` and closes popup | Query: `code?, state?, error?` → `HTMLResponse` | OAuth redirect target for Google popup |
| `GET /accounts/instagram/login` | Redirects browser popup to Meta OAuth consent screen | Query: `user_id?` → `307 RedirectResponse` | Opened in 600×700 popup by `Meta / Instagram` button in `AccountsView` |
| `GET /accounts/instagram/connect` | Returns `{ auth_url }` JSON instead of redirecting | Response: `{ auth_url }` | Alternative API flow (not used by React UI) |
| `GET /accounts/instagram/callback` | Exchanges Meta OAuth `code` for long-lived token, discovers Facebook Pages & Instagram Business accounts, stores them, and renders popup close HTML | Query: `code?, state?, error?, error_description?` → `HTMLResponse` | OAuth redirect target for Meta popup |
| `POST /accounts/manual` | Saves manually supplied account credentials (`youtube`, `instagram`, `facebook`) | Body: `{ platform, alias, access_token, channel_id?, refresh_token?, avatar_url? }` → `{ success, account }` | Called by `ManualAccountModal` (**Needs Manual Confirmation**: frontend sends `name`/`account_id` instead of `alias`/`channel_id`) |
| `POST /accounts/auto-connect-meta` | Accepts any Meta token, exchanges for long-lived token if possible, discovers all managed FB Pages & linked IG Business accounts, and saves them | Body: `{ access_token }` → `{ success, total_connected, facebook_pages_count, instagram_accounts_count, accounts }` | Called by `GuideView` `1-Click Automated Meta Connector` form |

---

## 7. Publishing & Publish History (`routers/publish_router.py`, prefix `/publish`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `POST /publish` & `POST /publish/` | Starts background single-clip publish job across selected YouTube/Instagram/Facebook accounts; writes final result to `publish_history.json` | Body: `PublishRequest` (`clip_path`/`clip_url`/`clip_name`, `targets`/`target_account_ids`, `title`, `caption`, `privacy`) → Response: job object (`job_id`, `status: "uploading"`, `targets[]`) | Called by `PublishModal` in single-clip immediate mode |
| `GET /publish/status/{job_id}` & `GET /publish/{job_id}/status` | Returns live per-target progress/URLs/errors for a single publish job (or from history if finished) | Response: publish job status (`404` if missing) | Polled every 1.5s by `usePublishStore` after single publish |
| `POST /publish/batch` & `POST /publish/batch/` | Sorts clips ascending by part number and runs sequential publishing (Part 1 → Part N) with up to 3 retries per target; halts (`paused_on_failure`) if a part fails to preserve narrative order | Body: `BatchPublishRequest` → Response: batch job object (`batch_id`, `total_clips`, `clips[]`, `status: "running"`) | Called by `PublishModal` in multi-clip immediate mode |
| `GET /publish/batch/{batch_id}` & `GET /publish/batch/{batch_id}/status` | Returns live progress of current clip and overall batch sequence | Response: `BatchPublishJob` (`404` if missing) | Polled every 1.5s by `usePublishStore` during batch publish |
| `POST /publish/batch/{batch_id}/retry` | Retries failed Part N of a halted batch job and resumes sequence | Response: updated batch job (`400` if invalid) | Backend-only currently; **Needs Manual Confirmation** (no retry button in React UI) |
| `POST /publish/batch/{batch_id}/skip` | Skips failed Part N and resumes batch publishing at Part N+1 | Response: updated batch job (`400` if invalid) | Backend-only currently; **Needs Manual Confirmation** (no skip button in React UI) |
| `GET /publish/history` & `GET /publish/history/` | Lists all publish history records from `publish_history.json` | Response: `{ records: [], history: [] }` | Called by `JobsView` `Publish Audit Log` tab |
| `DELETE /publish/history` | Clears all publish history records | Response: `{ success, message }` | Called by `Clear Audit Log` button in `JobsView` |
| `DELETE /publish/history/{job_id}` | Deletes a single publish record by `job_id` | Response: `{ success, message }` (`404` if missing) | Called by Trash button on audit log card in `JobsView` |

---

## 8. Direct Meta Publish Utility Router (`routers/meta_publish_router.py`, prefix `/api/v1/meta-publish`)

> **Frontend Usage Note**: None of these endpoints are called by the React frontend (`frontend/src/api/client.ts`); they are standalone API / setup endpoints driven by `.env` credentials (`config.py`).

| Method & Route | Function | Request / Response |
| :--- | :--- | :--- |
| `POST /api/v1/meta-publish/` | Publishes a clip directly using `.env` Meta settings to `instagram_reels`, `facebook_reels`, and/or `facebook_video` | Body: `MetaPublishRequest` → `MetaPublishResponse` |
| `POST /api/v1/meta-publish/auth/exchange-token` | Exchanges a short-lived Meta user token for a 60-day long-lived token | Query: `short_lived_token` → `{ long_lived_token, expires_in_seconds, next_step }` |
| `POST /api/v1/meta-publish/auth/page-token` | Fetches a never-expiring Page Access Token for a `page_id` | Query: `long_lived_user_token, page_id` → `{ page_access_token, expires, action_required }` |
| `GET /api/v1/meta-publish/auth/discover` | Lists Facebook Pages and linked Instagram accounts for a user token | Query: `user_token` → `{ pages, tip }` |

---

## 9. Auto-Scheduler (`routers/schedule_router.py`, prefix `/api/schedule`)

A background scheduler daemon (`start_scheduler_daemon` in `publisher/scheduler.py`) starts on server launch, polls scheduled posts every 15 seconds, and automatically dispatches `publish_scheduled_post_now` when `scheduled_time <= now`.

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `POST /api/schedule` | Creates a scheduled post in MongoDB (or `data/scheduled_posts.json` fallback) after validating clip file | Body: `CreateScheduleRequest` (`clip_path`, `targets`, `title?`, `caption?`, `privacy?`, `scheduled_time`) → `ScheduledPost` | Called by `PublishModal` when `publishMode === 'schedule'` |
| `GET /api/schedule` | Lists scheduled posts filtered by `status` (`all`, `scheduled`, `completed`, `failed`, `cancelled`), sorted by `scheduled_time` ascending | Query: `status?="all"` → `{ posts: ScheduledPost[] }` | Called by `JobsView` on mount, filter click, and every 10s |
| `GET /api/schedule/{schedule_id}` | Retrieves a single scheduled post | Response: `ScheduledPost` (`404` if missing) | Not directly called by React UI (data already in list) |
| `PUT /api/schedule/{schedule_id}` | Updates `scheduled_time`, `title`, `caption`, `targets`, or `privacy` | Body: `UpdateScheduleRequest` → updated `ScheduledPost` (`404` if missing) | Called by `EditScheduleModal` `Save Changes` |
| `DELETE /api/schedule/{schedule_id}` | Cancels and deletes a scheduled post | Response: `{ success, message }` (`404` if missing) | Called by Trash button on scheduled post card in `JobsView` |
| `POST /api/schedule/{schedule_id}/publish-now` | Immediately triggers publishing for a scheduled post and tracks completion in background thread | Response: `{ success, job_id, schedule_id }` (`400` if missing or already publishing) | Called by `Publish Now` button in `JobsView` |

---

## 10. Subtitles & Transcription Engine (`routers/subtitles_router.py`, prefix `/api/subtitles`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/subtitles/transcripts/{video_id}` | Retrieves stored transcript JSON from `data/transcripts/` | Response: transcript JSON (`404` if missing) | Backend/API utility (not directly called by React UI) |
| `POST /api/subtitles/videos/{video_id}/transcribe` | Transcribes a downloaded video in `data/downloads/` using Groq Whisper | Response: `{ success, video_id, language, segments_count, duration, full_text }` | Backend/API utility (not directly called by React UI) |
| `GET /api/subtitles/clips/{clip_name:path}/subtitles` | Loads `.subtitles.json` cues, styles, overlays, and `clean_url` (`.raw.mp4` master if available) | Response: `{ cues, style, styles, overlays, clean_url?, caption?, has_subtitles }` | Called by `SubtitleStudioView` on open and `PhonePlayerModal` on open |
| `POST /api/subtitles/clips/{clip_name:path}/subtitles/save` | Saves edited cues, styles, and overlays (auto-converting Devanagari to Hinglish) and updates clip `.meta.json` | Body: `SubtitleSaveRequest` → `{ success, message }` | Wired to `useSubtitleStore.saveDraft` (no standalone Save button in `SubtitleStudioView`) |
| `POST /api/subtitles/clips/{clip_name:path}/subtitles/auto-sync` | Re-chunks or transcribes clip audio via Groq Whisper into 2–4 word voice-synced bites | Body: `SubtitleAutoSyncRequest` → `{ success, cues, styles, caption, max_words, highlight_mode, message }` | Called by `Auto-Sync` button in `SubtitleStudioView` `Cues` tab |
| `POST /api/subtitles/clips/{clip_name:path}/subtitles/translate` | Converts cues to Hinglish (`mode="hinglish"`, default) or translates to English via Groq Whisper (`mode="english"`) | Query: `mode?="hinglish"`, Body?: `{ cues }` → `{ success, cues, styles, caption, transcript, mode, message }` | Called by `Translate to EN` button in `SubtitleStudioView` (**Needs Manual Confirmation**: frontend omits `?mode=english`) |
| `POST /api/subtitles/clips/{clip_name:path}/subtitles/hinglish` | Dedicated Hinglish (Romanized Hindi, zero Devanagari) conversion endpoint | Body?: `{ cues }` → same as `/translate` with `mode="hinglish"` | Called by `Hinglish (A-Z)` button in `SubtitleStudioView` |
| `GET /api/subtitles/clips/{clip_name:path}/subtitles/download` | Exports `.srt` or `.ass` subtitle file, enforcing Hinglish conversion before download | Query: `format="srt" \| "ass"` → `Response` attachment file | Called by `SRT` and `ASS` buttons in `SubtitleStudioView` |
| `POST /api/subtitles/clips/{clip_name:path}/subtitles/burn` | Starts background thread to burn subtitles and/or text overlays via FFmpeg onto clean master `.raw.mp4`, replacing original clip (when `replace_original=true`) and regenerating thumbnail | Body: `SubtitleBurnRequest` → `{ success, job_id, status: "processing", filename, url, caption, message, stage_msg }` (`400` if both cues and overlays empty) | Called by `Burn Subtitles to Video` and single-clip `Confirm & Mount` overlay in `SubtitleStudioView` |
| `POST /api/subtitles/groups/{folder_path:path}/subtitles/burn` | Starts parallel background worker pool (`ThreadPoolExecutor`) to mount subtitles and overlays across all `.mp4` clips in a folder | Body: `GroupSubtitleBurnRequest` → `{ success, job_id, folder_name, total_clips, message }` | Called by `Mount All in Group` and folder-wide `Confirm & Mount` overlay in `SubtitleStudioView` |
| `GET /api/subtitles/subtitle-jobs/{job_id}` | Returns live progress (`progress`, `current_clip_progress`, `current_clip_index`, `total_clips`, `results[]`) for a single or group subtitle burn job | Response: `SubtitleJob` (`404` if missing) | Polled every 1s by `useSubtitleStore` after starting single or group burn |

---

## 11. AI Viral Moments (`routers/viral_router.py`, prefix `/api/viral-moments`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/viral-moments/{video_id}` | Returns pre-computed `.viral_moments.json` from `data/transcripts/` if cached | Response: cached viral moments JSON (`404` if not cached) | Backend cache lookup (not called directly by React UI) |
| `POST /api/viral-moments/detect` | Resolves `source_file` or downloads `url` via `yt-dlp`, transcribes via Groq Whisper, and runs Llama 3.3 viral scoring (falling back to heuristic timeline detection on error) | Body: `{ url?, source_file?, max_moments, min_duration, max_duration }` → `{ video_id, video_title, source_file, duration, total_moments, moments[], has_groq_key, success }` | Called by `StudioView` (`Scan Viral Moments`) and `ViralMomentsView` (`Analyze & Detect Hooks`) |

---

## 12. Speed Test (`routers/speedtest_router.py`, prefix `/api/speedtest`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/speedtest/ping` | Minimal RTT latency probe | `{ status: "ok", timestamp }` | Called ×4 by `SpeedTestView` in `Browser Device` mode |
| `GET /api/speedtest/download` | Streams `bytes` (100 KB–50 MB, default 5 MB) of zero bytes in 64 KB chunks with no-cache headers | Query: `bytes` → `StreamingResponse` (`application/octet-stream`) | Called by `SpeedTestView` (`bytes=6000000`) in `Browser Device` mode |
| `POST /api/speedtest/upload` | Consumes binary request stream and calculates client-to-server upload Mbps | Raw binary body → `{ status, received_bytes, duration_seconds, mbps }` | Called by `SpeedTestView` (2.5 MB payload) in `Browser Device` mode |
| `GET /api/speedtest/server` | Measures server-to-Cloudflare latency (3 pings), 10 MB download, and 3 MB upload, returning speed metrics and quality rating | Response: `{ ping_ms, jitter_ms, download_mbps, upload_mbps, rating, quality, status, timestamp }` | Called by `SpeedTestView` in `ClipForge Server` mode |
