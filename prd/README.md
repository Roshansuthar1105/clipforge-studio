# ClipForge Studio — As-Is Product Requirements Documentation (PRD)

This directory contains the reverse-engineered product documentation for **ClipForge Studio** (`D:\Projects\clipforge-studio`), describing what features the existing application currently has, how each page and modal works from a user perspective, and how the React frontend interacts with the Python FastAPI backend.

> **Scope & Accuracy Note**: All documentation in `prd/` reflects the actual implemented codebase. Any ambiguous behavior or frontend–backend contract discrepancies are explicitly marked as **Needs Manual Confirmation**.

---

## 1. Global Project Directory Structure

### 1.1 React Frontend (`frontend/`)

| Path | Role |
| :--- | :--- |
| `frontend/index.html` | HTML entry shell for the React SPA |
| `frontend/vite.config.ts` | Vite dev server (port `5173`) with proxy rules for `/api`, `/media`, `/accounts`, `/publish` to `http://localhost:10000`, building into `frontend/dist` |
| `frontend/package.json` | React 19, TypeScript, Tailwind CSS v4, Zustand, Axios, Lucide icons |
| `frontend/src/main.tsx` | Application bootstrap |
| `frontend/src/App.tsx` | Top-level hash-based view router, global modals, and persistent layout shell |
| `frontend/src/types/index.ts` | Shared TypeScript interfaces for users, jobs, clips, downloads, accounts, subtitles, overlays, viral moments, publish records, and scheduled posts |
| `frontend/src/api/client.ts` | Axios HTTP client with bearer token injection (`clipforge_token`) and toast event dispatcher |
| `frontend/src/hooks/useLockBodyScroll.ts` | Body scroll lock utility while modals are open |
| **Layout & Common** | |
| `frontend/src/components/layout/Header.tsx` | Sticky navigation bar, tab switcher, MongoDB status pill, storage meter, speed test shortcut, and user auth menu |
| `frontend/src/components/layout/GlobalJobProgress.tsx` | Live progress banners for video slicing, subtitle mounting, and social publishing |
| `frontend/src/components/common/ToastContainer.tsx` | Floating bottom-right toast notification stack (4.5s auto-dismiss) |
| **Main Views (Top Nav Tabs)** | |
| `frontend/src/components/studio/StudioView.tsx` | Slicing Studio (`#studio`) |
| `frontend/src/components/jobs/JobsView.tsx` | Background Jobs, Scheduled Posts, and Publish Audit Log (`#jobs`) |
| `frontend/src/components/library/LibraryView.tsx` | Rendered Clips and Source Downloads Library (`#library`) |
| `frontend/src/components/accounts/AccountsView.tsx` | Social Channel Hub (`#accounts`) |
| **Dedicated Full-Page Views** | |
| `frontend/src/components/subtitles/SubtitleStudioView.tsx` | Subtitle & Caption Studio (`#subtitles`) |
| `frontend/src/components/viral/ViralMomentsView.tsx` | Opus AI Viral Moments Analyzer (`#viral`) |
| `frontend/src/components/accounts/GuideView.tsx` | Social Channel Setup & 1-Click Meta Connector Guide (`#guide`) |
| `frontend/src/components/speedtest/SpeedTestView.tsx` | Network & Server Speed Test (`#speedtest`) |
| **Modals** | |
| `frontend/src/components/auth/AuthModal.tsx` | Log In / Sign Up modal |
| `frontend/src/components/player/PhonePlayerModal.tsx` | 9:16 phone-frame clip preview player with live unburned subtitle/overlay rendering |
| `frontend/src/components/publisher/PublishModal.tsx` | Single/batch immediate publish and scheduled auto-publish modal |
| `frontend/src/components/publisher/PublishDetailsModal.tsx` | Detailed upload/schedule report and raw JSON inspector modal |
| `frontend/src/components/schedule/EditScheduleModal.tsx` | Edit scheduled post time, title, caption, and target channels modal |
| `frontend/src/components/accounts/ManualAccountModal.tsx` | Manual social token setup modal |
| `frontend/src/components/accounts/YouTubeCookiesModal.tsx` | YouTube cookies diagnostics and Netscape cookie upload modal |
| **State Stores (`frontend/src/stores/`)** | `useAuthStore.ts`, `useStudioStore.ts`, `useJobsStore.ts`, `useLibraryStore.ts`, `useAccountsStore.ts`, `usePublishStore.ts`, `useScheduleStore.ts`, `useSubtitleStore.ts` |

### 1.2 Python Backend (Root + Modules)

| Path | Role |
| :--- | :--- |
| `main.py` | FastAPI application entry point, startup lifecycle (folder organization, stale job cleanup, cookie init, scheduler daemon startup), static serving (`frontend/dist` or `static/`), video download/FFmpeg slicing job engine, and core media/job/preview/cookie endpoints |
| `config.py` | Pydantic `.env` configuration settings for Meta Graph API, polling intervals, upload chunking, clips directory, and Groq API key |
| `db.py` | MongoDB persistence layer (`users`, `sessions`, `accounts`, `jobs`, `scheduled_posts`, clip metadata) with connection fallback |
| `storage.py` | Thread-safe JSON flat-file persistence in `data/` (`accounts.json`, `publish_history.json`) with MongoDB delegation where available |
| **API Routers (`routers/`)** | |
| `routers/auth_router.py` | `/api/auth/*` — User registration, login, session profile, logout, DB status |
| `routers/accounts_router.py` | `/accounts/*` — Social account listing, `.env` sync, health test, disconnect, YouTube/Instagram OAuth flows, manual connect, 1-click Meta auto-connect |
| `routers/publish_router.py` | `/publish/*` — Single clip publish, batch sequential publish, retry/skip halted batch, job status, publish history CRUD |
| `routers/meta_publish_router.py` | `/api/v1/meta-publish/*` — Direct Meta publishing & token exchange/discovery utility endpoints (not directly called by React frontend) |
| `routers/schedule_router.py` | `/api/schedule/*` — Scheduled post CRUD and immediate publish trigger |
| `routers/speedtest_router.py` | `/api/speedtest/*` — Client ping/download/upload throughput endpoints and server-to-Cloudflare speed test |
| `routers/subtitles_router.py` | `/api/subtitles/*` — Video transcription, clip subtitle retrieval/save/auto-sync/translate/Hinglish conversion, SRT/ASS download, single & batch subtitle burning |
| `routers/viral_router.py` | `/api/viral-moments/*` — Cached viral moments lookup and AI viral moment detection |
| **Domain Packages** | |
| `accounts/` | `models.py`, `manager.py`, `youtube_oauth.py`, `instagram_oauth.py` |
| `publisher/` | `models.py`, `schedule_models.py`, `jobs.py`, `scheduler.py`, `history.py`, `youtube_publisher.py`, `instagram_publisher.py` |
| `services/` | `models.py`, `meta_auth.py`, `facebook_publisher.py`, `instagram_publisher.py`, `transcription_service.py`, `subtitle_service.py`, `viral_moment_service.py`, `ffmpeg_utils.py`, `ytdlp_utils.py` |
| `static/` | Legacy static HTML/CSS/JS fallback served at `/` if `frontend/dist/index.html` is missing |
| `data/` | Runtime data storage (`downloads/`, `clips/`, `transcripts/`, `accounts.json`, `publish_history.json`, `scheduled_posts.json`, `subtitle_jobs.json`, `cookies.txt`, `hinglish_word_cache.json`) |

---

## 2. Document Index

| Document | Description |
| :--- | :--- |
| [page-relationships.md](page-relationships.md) | Navigation hierarchy, hash routes, modal triggers, and cross-page workflows |
| [enum-dictionary.md](enum-dictionary.md) | Complete dictionary of status codes, modes, presets, platforms, and validation rules |
| [global-shell-and-modals.md](global-shell-and-modals.md) | Top header, global job progress banners, toast notifications, and shared dialog modals |
| [page-studio.md](page-studio.md) | Slicing Studio (`#studio`) |
| [page-jobs.md](page-jobs.md) | Job Queue, Scheduled Posts & Publish Audit Log (`#jobs`) |
| [page-library.md](page-library.md) | Media Library — Rendered Clips & Source Downloads (`#library`) |
| [page-accounts.md](page-accounts.md) | Social Channel Hub (`#accounts`) |
| [page-subtitles.md](page-subtitles.md) | Subtitle & Caption Studio (`#subtitles`) |
| [page-viral.md](page-viral.md) | Opus AI Viral Moments Engine (`#viral`) |
| [page-guide.md](page-guide.md) | Social Channel Setup & 1-Click Meta Connector Guide (`#guide`) |
| [page-speedtest.md](page-speedtest.md) | Internet Speed & Video Bandwidth Test (`#speedtest`) |
| [backend-api.md](backend-api.md) | Complete Python FastAPI endpoint inventory and frontend–backend data interactions |
