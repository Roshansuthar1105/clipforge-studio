# ClipForge Studio — Complete Feature & Product Documentation (Single-File Edition)

This consolidated document combines all frontend page specifications, user workflows, field inventories, page navigation relationships, backend API contracts, and status/enumeration dictionaries for **ClipForge Studio** (`D:\Projects\clipforge-studio`).

## Table of Contents

- [1. Overview & Global Project Structure](#1-overview-global-project-structure)
- [2. Page Navigation & Relationships](#2-page-navigation-relationships)
- [3. Global Shell, Persistent Banners & Shared Modals](#3-global-shell-persistent-banners-shared-modals)
- [4. Page PRD: Slicing Studio (#studio)](#4-page-prd-slicing-studio-studio)
- [5. Page PRD: Job Queue, Scheduled Posts & Publish Audit Log (#jobs)](#5-page-prd-job-queue-scheduled-posts-publish-audit-log-jobs)
- [6. Page PRD: Media Library (#library)](#6-page-prd-media-library-library)
- [7. Page PRD: Social Channel Hub (#accounts)](#7-page-prd-social-channel-hub-accounts)
- [8. Page PRD: Subtitle & Caption Studio (#subtitles)](#8-page-prd-subtitle-caption-studio-subtitles)
- [9. Page PRD: Opus AI Viral Moments Engine (#viral)](#9-page-prd-opus-ai-viral-moments-engine-viral)
- [10. Page PRD: Social Channel Setup & Automation Guide (#guide)](#10-page-prd-social-channel-setup-automation-guide-guide)
- [11. Page PRD: Internet Speed & Video Bandwidth Test (#speedtest)](#11-page-prd-internet-speed-video-bandwidth-test-speedtest)
- [12. Python Backend API & Frontend Data Interactions](#12-python-backend-api-frontend-data-interactions)
- [13. Enumeration Value & Status Code Dictionary](#13-enumeration-value-status-code-dictionary)

---

## 1. Overview & Global Project Structure

This directory contains the reverse-engineered product documentation for **ClipForge Studio** (`D:\Projects\clipforge-studio`), describing what features the existing application currently has, how each page and modal works from a user perspective, and how the React frontend interacts with the Python FastAPI backend.

> **Scope & Accuracy Note**: All documentation in `prd/` reflects the actual implemented codebase. Any ambiguous behavior or frontend–backend contract discrepancies are explicitly marked as **Needs Manual Confirmation**.

---

### 1. Global Project Directory Structure

#### 1.1 React Frontend (`frontend/`)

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

#### 1.2 Python Backend (Root + Modules)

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

## 2. Page Navigation & Relationships

ClipForge Studio uses client-side hash routing (`#<view>`) managed in `frontend/src/App.tsx`. There is no separate URL path router; all views render inside the shared application shell (`Header` + `GlobalJobProgress` + `<main>` + Modals + `ToastContainer`).

---

### 1. View & Route Inventory

| View ID | URL Hash | Category | Component | Default Back Target |
| :--- | :--- | :--- | :--- | :--- |
| `studio` | `#studio` (default) | Primary Nav Tab | `StudioView` | `studio` |
| `jobs` | `#jobs` | Primary Nav Tab | `JobsView` | `studio` |
| `library` | `#library` | Primary Nav Tab | `LibraryView` | `studio` |
| `accounts` | `#accounts` | Primary Nav Tab | `AccountsView` | `studio` |
| `subtitles` | `#subtitles` | Dedicated Full Page | `SubtitleStudioView` | Previous view (fallback: `library`) |
| `viral` | `#viral` | Dedicated Full Page | `ViralMomentsView` | Previous view (fallback: `studio`) |
| `guide` | `#guide` | Dedicated Full Page | `GuideView` | Previous view (fallback: `accounts`) |
| `speedtest` | `#speedtest` | Dedicated Full Page | `SpeedTestView` | Previous view (fallback: `studio`) |

---

### 2. Navigation Graph

```mermaid
flowchart TD
    Header["Persistent Header Bar"] -->|Click Logo / Studio Tab| Studio["Studio (#studio)"]
    Header -->|Click Job Queue Tab| Jobs["Jobs & Schedule (#jobs)"]
    Header -->|Click Library Tab or Storage Pill| Library["Media Library (#library)"]
    Header -->|Click Accounts Tab| Accounts["Social Accounts (#accounts)"]
    Header -->|Click Speed Test Pill| SpeedTest["Speed Test (#speedtest)"]
    Header -->|Click Log In / Sign Up| AuthModal["Auth Modal"]

    Library -->|Click Clip Subtitle Icon or Edit Subtitles in Player| Subtitles["Subtitle Studio (#subtitles)"]
    Library -->|Click Folder 'Mount Subtitles'| SubtitlesBatch["Subtitle Studio - Batch Group Mode (#subtitles)"]
    Library -->|Click Download 'Detect Viral Moments'| Viral["Viral Moments Analyzer (#viral)"]
    Library -->|Click Download 'Slice in Studio'| Studio
    Library -->|Click Clip Play Overlay| PhonePlayer["Phone Player Modal"]
    Library -->|Click Clip Share or 'Publish Selected'| PublishModal["Publish / Schedule Modal"]

    PhonePlayer -->|Click 'Edit Subtitles'| Subtitles
    PhonePlayer -->|Click 'Publish'| PublishModal

    PublishModal -->|Switch to Schedule & Submit| Jobs

    Viral -->|Click 'Create Reel' or 'Create All Viral Reels'| Jobs

    Accounts -->|Click 'Setup Guide' or '1-Click Auto-Connect'| Guide["Channel Setup Guide (#guide)"]
    Accounts -->|Click 'Manual Token'| ManualModal["Manual Account Modal"]
    Accounts -->|Click 'Cookies Bot Bypass'| CookiesModal["YouTube Cookies Modal"]
    Accounts -->|Click 'Meta / Instagram' or 'YouTube'| OAuthPopup["External OAuth Popup Window"]

    Jobs -->|Click 'Details' on Scheduled Post or Audit Log| PublishDetails["Publish Details Modal"]
    Jobs -->|Click 'Edit Schedule' on Pending Scheduled Post| EditSchedule["Edit Schedule Modal"]

    Subtitles -->|Click 'Back' or 'Open Media Library'| Library
    Viral -->|Click 'Back'| PreviousView1["Previous View (Library / Studio)"]
    Guide -->|Click 'Back to Accounts' or Auto-Connect Success| Accounts
    SpeedTest -->|Click 'Back'| PreviousView2["Previous View"]
```

---

### 3. Detailed Navigation Rules & Context Passing

1. **Initial Load & Hash Sync**:
   - On page load, the app reads `window.location.hash`. If the hash matches one of the 8 valid views (`studio`, `jobs`, `library`, `accounts`, `subtitles`, `viral`, `guide`, `speedtest`), that view is opened; otherwise it defaults to `studio`.
   - Browser forward/back (`hashchange` event) updates the active view.
   - Note: Navigating directly to `#subtitles` via URL refresh preserves the last selected clip via `sessionStorage` (`clipforge_active_subtitle_clip`) if present in the same browser tab; otherwise it shows the "No Reel Selected" empty state with a button to return.
   - Navigating directly to `#viral` via URL refresh loses `viralSourceFile` / `viralSourceUrl` React state and displays "No video loaded — click Back to choose a video in Library or Studio".

2. **Header Active Tab Highlighting**:
   - `studio`, `jobs`, `library`, `accounts` highlight their corresponding tab in the top segmented bar.
   - `guide` highlights the `accounts` tab in the header and switches the brand badge to `Channel Guide`.
   - `subtitles` clears main tab highlight and switches the brand badge to `Subtitle Studio`.
   - `viral` clears main tab highlight and switches the brand badge to `Opus AI Viral`.
   - `speedtest` highlights the emerald `Speed Test` pill in the top-right header controls.

3. **Back Button Behavior on Dedicated Pages**:
   - Clicking `Back` returns to `previousView` if `previousView` differs from `currentView`; otherwise falls back per view:
     - `subtitles` → `library`
     - `viral` → `studio`
     - `guide` → `accounts`
     - `speedtest` → `studio`

4. **Cross-View State & Event Side Effects**:
   - **Library → Studio (`Slice in Studio`)**: Pre-loads the selected downloaded filename into `StudioView` (fetching its metadata) and switches to `#studio`.
   - **Library → Subtitle Studio**: Opens `#subtitles` in either single-clip mode or folder batch mode (`groupOptions: { folderPath, count }`).
   - **Phone Player → Subtitle Studio / Publish Modal**: Closes the player modal before opening `#subtitles` or opening `PublishModal`.
   - **Viral Moments → Jobs**: Submitting a single or batch viral reel creation starts background polling in the global job banner and navigates to `#jobs`.
   - **Studio → Global Job Banner**: Submitting a render or preview slice starts background polling in `GlobalJobProgress` while staying on `#studio` (user can switch to `#jobs` manually).
   - **Job / Subtitle / Batch Publish Completion**: Dispatches `clipforge:refresh-library` window event so `LibraryView` automatically reloads when mounted.

---

## 3. Global Shell, Persistent Banners & Shared Modals

### 1. Overview
The persistent application shell wraps all 8 views with a sticky top navigation header, live background task progress banners, floating toast alerts, and global dialog modals for authentication, video playback, social publishing, and schedule editing.

---

### 2. Persistent Layout Areas

#### 2.1 Top Navigation Header (`Header.tsx`)
- **Brand Area (Left)**: Clicking the ClipForge scissors logo or title switches to `#studio`. Displays a dynamic context badge (`STUDIO`, `Subtitle Studio`, `Opus AI Viral`, or `Channel Guide`).
- **Primary Navigation Tabs (Center, Desktop & Mobile Hamburger)**:
  - `Studio` (`#studio`)
  - `Job Queue` (`#jobs`) — displays a pulsing pink count badge when background video jobs are running (`queued`, `pending`, `downloading`, `slicing`, `processing`).
  - `Library` (`#library`) — displays total rendered clips count badge when > 0.
  - `Accounts` (`#accounts`) — displays connected accounts count badge when > 0.
- **System & Auth Controls (Right)**:
  - **MongoDB Status Pill**: Shows green `MongoDB Active` when connected, or red `Offline` when disconnected.
  - **Storage Meter Pill**: Displays total used media disk space in MB (e.g., `124 MB` or `Storage`); clicking navigates to `#library`.
  - **Speed Test Pill**: Toggles/navigates to `#speedtest`.
  - **User Auth Controls**:
    - When logged out: `Log In` and `Sign Up` buttons opening the Auth Modal.
    - When logged in: User avatar pill with username, full name/email dropdown, and `Log Out` button.

#### 2.2 Global Active Job Progress Banners (`GlobalJobProgress.tsx`)
Displayed immediately below the header whenever at least one background operation is active (or recently completed within 15 seconds):
1. **Video Processing Job Banner**: Shows status badge (`Downloading`, `Clipping`, or job status), `Clip X/Y` counter, stage message, overall `%` and step `%`, dual progress bars (current clip or source download + overall), 4-step stepper (`1. Queue` → `2. Download` → `3. Slice Reels` → `4. Ready`), `Cancel` button (while running) or `Dismiss` button (when completed), and close (`X`) button. Auto-dismisses 15s after completion.
2. **Subtitle Mounting Engine Banner**: Shows `Mounting Subtitles` / `Completed` badge, `Reel X/Y` counter (for folder batch jobs), stage message, dual progress bars, and `X` dismiss button. Auto-dismisses 15s after completion.
3. **Social Media Publishing Banner**: Shows `Publishing...` / `Batch Posting` / `Completed` badge, `File X/Y` counter (for batch publishing), stage message, dual progress bars, destination channel pills with live status dot, percentage, and external link icon once published. Auto-dismisses 15s after completion.

#### 2.3 Floating Toast Notifications (`ToastContainer.tsx`)
- Bottom-right overlay stack displaying `info`, `success`, `error`, and `warning` messages. Each toast auto-closes after 4.5 seconds or when the user clicks `X`.

---

### 3. Shared Dialog Modals

#### 3.1 Authentication Modal (`AuthModal.tsx`)
Triggered from Header `Log In` or `Sign Up` buttons.

| Field Name | Type | Required | Business Meaning |
| :--- | :--- | :--- | :--- |
| Mode Tab (`login` / `signup`) | Tab Toggle | Yes | Switches between existing user login and new account registration |
| `username` | Text | Yes | Account username (minimum 3 characters enforced by backend on signup) |
| `full_name` | Text | No (Signup only) | Optional display name for the user profile |
| `email` | Email | Yes (Signup only) | User email address (must be unique in MongoDB) |
| `password` | Password | Yes | Account password (minimum 4 characters enforced by backend on signup) |

**Interaction Logic**:
- User submits form → System sends `POST /api/auth/login` or `POST /api/auth/signup`.
- On success → Stores `clipforge_token` in `localStorage`, updates header to show user profile, closes modal, shows welcome toast.
- On failure (e.g., MongoDB offline `503` or invalid credentials `401`) → Shows error toast; modal stays open.

---

#### 3.2 Phone Player Modal (`PhonePlayerModal.tsx`)
Triggered by clicking the play overlay on any clip card in `LibraryView`.

- **Layout**: 9:16 smartphone mockup frame with Dynamic Island notch, HTML5 video player (`controls`, `autoPlay`, `loop`), live unburned text overlay and animated subtitle cue preview (hidden if clip already has burned-in subtitles `has_subtitles === true`), and bottom action bar (`Edit Subtitles`, `Publish`, `Download MP4`).
- **API Dependency**: `GET /api/subtitles/clips/{clipName}/subtitles` on open to fetch cues, styles, overlays, and `has_subtitles` flag.
- **Interaction Logic**:
  - User clicks `Edit Subtitles` → Closes modal and opens `#subtitles` for that clip.
  - User clicks `Publish` → Closes modal and opens `PublishModal` with that clip pre-selected.
  - User clicks Download icon → Downloads MP4 directly from clip URL.

---

#### 3.3 Publish / Schedule Reel Modal (`PublishModal.tsx`)
Triggered from `LibraryView` (single clip share or `Publish Selected` batch bar) or `PhonePlayerModal`.

| Field Name | Type | Required | Business Meaning |
| :--- | :--- | :--- | :--- |
| `publishMode` (`now` / `schedule`) | Toggle Cards | Yes | Choose immediate upload vs scheduled auto-publish |
| `scheduledDateTime` | `datetime-local` | Yes (when `schedule`) | Local date/time for background auto-publisher (defaults to +1 hour from now) |
| `selectedAccountIds` | Multi-select Cards | Yes (≥1) | Connected YouTube, Instagram, or Facebook destinations |
| `title` | Text | No | Upload title (pre-filled from first clip name). For multi-clip batches, supports `{part}` or `{n}` placeholder (otherwise auto-appends `- Part N`) |
| `caption` | Textarea | No | Post caption/description & hashtags (supports `{part}` / `{n}`; includes quick hashtag buttons: `#shorts`, `#reels`, `#viral`, `#trending`, `#fyp`, `#clipforge`) |

**Interaction Logic**:
- **Immediate Mode (`now`)**:
  - Single clip → Calls `POST /publish`, polls `GET /publish/status/{job_id}` every 1.5s, displays live per-channel progress bars, error messages, and published post links inside the modal and `GlobalJobProgress`.
  - Multiple clips → Sorts clips ascending by part number, calls `POST /publish/batch`, polls `GET /publish/batch/{batch_id}/status` every 1.5s, displays current clip and overall sequence progress. Note: Backend pauses sequence (`paused_on_failure`) if any part fails after 3 retries; **Needs Manual Confirmation**: frontend `PublishModal` displays the pause toast, while backend `POST /publish/batch/{batch_id}/retry` and `/skip` endpoints have no dedicated UI buttons in the React frontend.
- **Schedule Mode (`schedule`)**:
  - Iterates over each selected clip (sorting ascending by part number) and calls `POST /api/schedule` with `privacy: 'public'` and the selected `scheduled_time` (converted to UTC ISO string). Note: All clips in a batch receive the same `scheduled_time`. Closes modal on success.

---

#### 3.4 Publish Details Modal (`PublishDetailsModal.tsx`)
Triggered by clicking `Details` on any Scheduled Post or Publish Audit Log item in `JobsView`.

- **Displayed Content**: Overall status badge, Job ID or Schedule ID, Post Title, Caption & Hashtags, Clip Filename, Start/Schedule/Completion timestamps, list of destination channels with per-channel status badge, stage message, progress bar (if uploading), error callout, external `Open Reel / Short` link + `Copy` link button, and a collapsible `Technical Diagnostic Metadata (JSON)` viewer.

---

#### 3.5 Edit Schedule Modal (`EditScheduleModal.tsx`)
Triggered by clicking `Edit Schedule` on a `scheduled` post in `JobsView`.

| Field Name | Type | Required | Business Meaning |
| :--- | :--- | :--- | :--- |
| `scheduledTime` | `datetime-local` | Yes | Updated local date/time for auto-publishing |
| `title` | Text | Yes | Updated post title |
| `caption` | Textarea | No | Updated caption and hashtags |
| `selectedAccountIds` | Multi-select Cards | No (if empty, keeps existing targets) | Updated target social accounts |

- **Interaction Logic**: User submits `Save Changes` → Calls `PUT /api/schedule/{schedule_id}` → Closes modal, shows confirmation toast, and reloads scheduled posts. (Note: `privacy` state is preserved from the existing post and passed through, though no privacy dropdown is rendered in the form.)

---

### 4. API Dependencies (Global Shell & Shared Modals)

| Endpoint | Used By | Purpose |
| :--- | :--- | :--- |
| `GET /api/auth/status` | Header / App init | Check MongoDB connection status |
| `GET /api/auth/me` | App init | Restore logged-in user from stored token |
| `POST /api/auth/login` | `AuthModal` | Authenticate user and receive bearer token |
| `POST /api/auth/signup` | `AuthModal` | Register new user and receive bearer token |
| `POST /api/auth/logout` | `Header` | Revoke session token on server |
| `GET /api/media/storage` | `Header` / App init | Populate storage meter pill in MB |
| `GET /api/jobs/{jobId}` | `GlobalJobProgress` | Poll active slicing/download job every 1.5s |
| `POST /api/jobs/{jobId}/cancel` | `GlobalJobProgress` | Cancel running slicing/download job |
| `GET /api/subtitles/clips/{clipName}/subtitles` | `PhonePlayerModal` | Load unburned subtitle cues/overlays for preview |
| `GET /api/subtitles/subtitle-jobs/{jobId}` | `GlobalJobProgress` | Poll active subtitle burn job every 1s |
| `POST /publish` | `PublishModal` | Start single-clip multi-channel publish |
| `GET /publish/status/{jobId}` | `PublishModal` | Poll single publish job every 1.5s |
| `POST /publish/batch` | `PublishModal` | Start sequential multi-clip batch publish |
| `GET /publish/batch/{batchId}/status` | `PublishModal` | Poll batch publish job every 1.5s |
| `POST /api/schedule` | `PublishModal` | Create scheduled auto-publish post(s) |
| `PUT /api/schedule/{scheduleId}` | `EditScheduleModal` | Update scheduled post settings |

---

## 4. Page PRD: Slicing Studio (#studio)

### 1. Page Functionality Overview
Allows the user to load a YouTube video URL or a previously downloaded local video, choose between sequential chronological slicing or AI viral moment extraction, configure timeline boundaries and 9:16 vertical framing, and launch either a fast single-clip preview or a full background rendering job.

---

### 2. Route & Entry Points
- **Hash Route**: `#studio` (default landing view)
- **Entry Points**:
  - Top Navigation Header → `Studio` tab or ClipForge logo
  - Media Library (`#library`) → `Source Downloads` tab → `Slice in Studio` button on any downloaded video (automatically populates and loads that video's metadata)

---

### 3. Layout Areas
1. **Step 1 — Source Video Input Card**:
   - Status badges (`Local Video`, `Cached on Server`)
   - URL / local path input box with clear (`X`) button and `Fetch Info` submit button
   - Downloaded Videos quick-selector dropdown + refresh button (shown when at least one downloaded video exists)
   - Video Preview Metadata card (thumbnail, duration badge, title, channel, duration, view count, and editable `Clip Title / YouTube Upload Title` field)
2. **Step 2 — Slicing Mode Toggle Cards**:
   - Two selectable mode cards: `Sequential Part Slicing` vs `AI Viral Moments (Opus Clip)`
3. **Step 3 — Timeline Range Card**:
   - Quick-range preset buttons (`First 30s`, `First 60s`, `First 3 Min`, `Full Video`)
   - `Start Offset (Seconds)` and `End Offset (Seconds)` numeric inputs
4. **Step 4 — Mode-Specific Configuration Card**:
   - *When Sequential Part Slicing is selected*: `Clip Duration` slider + quick buttons (`30s`, `45s`, `60s`, `90s`), `Max Clips to Generate` slider + quick buttons (`1`, `3`, `5`, `10`), `9:16 Vertical Framing Format` cards (`Dynamic Blurred Background`, `Center Crop`, `Original Scale`), and an informational note about clean video slicing (no baked-in text).
   - *When AI Viral Moments is selected*: `Scan Viral Moments` button, two checkboxes (`Prepend 1-5s Shocking Hook Trailer`, `Auto-Burn Word-by-Word Subtitles`), and the Ranked Viral Hooks results list (headline, 0–100 score badge, hook quote, retention reason, start–end timestamps, and duration).
5. **Step 5 — Render Action Bar**:
   - `Preview First Clip (Fast Slice)` button
   - Primary `Render All 9:16 Vertical Clips` (or `Slice N Viral Moments`) button

---

### 4. Field Inventory

| Field Name | Type | Required | Default / Validation | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `url` / `sourceFile` | Text | Yes (one of URL or local file) | Empty string | YouTube URL (`youtube.com`, `youtu.be`), `/media/downloads/...` path, or local filename |
| Downloaded Video Selector | Select Dropdown | No | Empty (`-- Select a downloaded video --`) | Picks an already-downloaded file from server storage for instant metadata loading |
| `titleText` | Text | No | Auto-filled with cleaned video title | Prefix for generated clip filenames, output folder name, and default upload title |
| `slicingMode` | Mode Toggle (`parts` / `viral`) | Yes | `parts` | Selects chronological fixed-interval slicing (`parts`) or AI hook extraction (`viral`) |
| `startTime` | Number (seconds) | Yes | `0` (min `0`) | Start boundary in the source video |
| `endTime` | Number (seconds) | Yes | Video duration or `300` (min `1`) | End boundary in the source video |
| `clipLength` | Range / Number (seconds) | Yes (in `parts` mode) | `60` (range `15`–`180`, step `5`) | Target duration of each chronological clip |
| `maxClips` | Range / Number | Yes (in `parts` mode) | `5` (range `1`–`20`, step `1`) | Maximum number of clips to generate in one job |
| `selectedStyle` | Card Choice (`blur` / `crop` / `fit`) | Yes (in `parts` mode) | `blur` | Vertical 9:16 framing layout (`fit` maps to backend `background_style: "black"`) |
| `viralIncludeTeaser` | Checkbox | No (in `viral` mode) | `true` | Prepends the 1–5s climax hook clip before the main viral segment |
| `viralBurnSubtitles` | Checkbox | No (in `viral` mode) | `true` | Automatically burns animated word-by-word subtitles into viral clips during rendering |

> **Needs Manual Confirmation**:
> - In `useStudioStore`, `viralMaxClips` (`5`), `viralMinDuration` (`30`), and `viralMaxDuration` (`65`) are sent when scanning viral moments, but `StudioView` does not expose UI inputs for those three parameters (unlike `clipLength` and `maxClips` in `parts` mode).
> - `StudioView` displays `metadata.views`, whereas the backend `/api/preview` endpoint returns `view_count` (and `/api/downloads/{filename}/info` returns `view_count: null`). View count may therefore not appear unless mapped.
> - In `submitStudioJob`, `isPreview` caps `clip_length` to `min(30, clipLength)`, `max_clips` to `1`, and `end_time` to `startTime + min(30, clipLength)`, even when `slicingMode === 'viral'`.

---

### 5. Interaction Logic (User Action → System Response)

1. **Page Load**:
   - User opens `#studio` → System fetches already-downloaded source videos (`GET /api/downloads`) to populate the quick-selector dropdown if any exist.
2. **Load Video from URL or Local Path**:
   - User types a URL or `/media/downloads/...` path and presses Enter (`Fetch Info`) or moves focus out of the input when no metadata is loaded yet:
     - If input matches a local download path/filename → System loads local file metadata (`GET /api/downloads/{filename}/info`), marks source as `Local Video` and `Cached on Server`, sets `startTime = 0` and `endTime = duration`, and cleans the title for `titleText`.
     - If input is a YouTube URL → System fetches video details (`GET /api/preview?url=...`) and checks server cache (`GET /api/cache-check?url=...`). Displays thumbnail, title, channel, duration, `Cached on Server` badge (if cached), and populates `titleText` and `endTime`.
   - User clicks `X` in the input bar → Clears URL, local file, metadata, title, timeline bounds, and scanned viral moments.
3. **Pick Downloaded Video from Dropdown / Refresh**:
   - User selects a video from the dropdown → Loads local metadata (`GET /api/downloads/{filename}/info`) and displays the preview card.
   - User clicks the refresh icon → Reloads `GET /api/downloads`.
4. **Select Timeline Preset**:
   - User clicks `First 30s`, `First 60s`, `First 3 Min`, or `Full Video` → Sets `startTime = 0` and `endTime` to `30`, `60`, `180`, or full video duration (capped at video duration).
5. **Switch Slicing Mode**:
   - User clicks `Sequential Part Slicing` or `AI Viral Moments (Opus Clip)` → Switches Step 4 configuration UI and updates primary render button label.
6. **Scan Viral Moments**:
   - User clicks `Scan Viral Moments` (with a valid source loaded) → System sends `POST /api/viral-moments/detect` (downloading the video first if not yet cached, transcribing with Whisper, and analyzing with Llama 3.3 or heuristic fallback) → Displays the ranked viral moment cards with scores, hooks, reasons, and timestamps.
7. **Preview First Clip / Render All Clips**:
   - User clicks `Preview First Clip (Fast Slice)` → Submits `POST /api/jobs` with `is_preview: true`, `max_clips: 1`, `show_title: false`, `show_parts: false`. Starts live job polling in the top `GlobalJobProgress` banner.
   - User clicks `Render All 9:16 Vertical Clips` (or `Slice N Viral Moments`) → Submits `POST /api/jobs` (with `slicing_mode: 'ai_viral'` and `moments` if viral moments were scanned). Starts live job polling in the top `GlobalJobProgress` banner and displays toast notification.

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `GET /api/downloads` | Page mount / Refresh button | Receives `downloads[]` list with filename, title, size, duration |
| `GET /api/downloads/{filename}/info` | Local file selected or pasted | Receives local video metadata (`title`, `duration`, `thumbnail`, `source_file`) |
| `GET /api/preview?url=...` | `Fetch Info` / input blur for URL | Receives YouTube metadata (`title`, `channel`, `duration`, `thumbnail`) |
| `GET /api/cache-check?url=...` | After URL preview fetch | Receives `{ cached, file, video_id }` |
| `POST /api/viral-moments/detect` | `Scan Viral Moments` button | Sends `{ url / source_file, max_moments, min_duration, max_duration }`; receives `{ moments[] }` |
| `POST /api/jobs` | `Preview First Clip` or `Render All` | Sends `ClipRequest` parameters; receives `{ job_id, status, ... }` |
| `GET /api/jobs/{job_id}` | Polling every 1.5s after submit | Handled via global job tracker (`GlobalJobProgress`) |

---

## 5. Page PRD: Job Queue, Scheduled Posts & Publish Audit Log (#jobs)

### 1. Page Functionality Overview
Provides a centralized operations center with three sub-tabs to monitor background video slicing and subtitle mounting jobs, manage upcoming and completed scheduled auto-publish posts, and inspect the historical social media publish audit log.

---

### 2. Route & Entry Points
- **Hash Route**: `#jobs`
- **Entry Points**:
  - Top Navigation Header → `Job Queue` tab
  - Redirected automatically after slicing viral reels from `#viral` (`Create Reel` / `Create All Viral Reels`)

---

### 3. Layout Areas
1. **Top Sub-Tab Bar & Bulk Clear Actions**:
   - Three sub-tabs with item counts:
     - `Background Jobs` (total job count)
     - `Scheduled Posts` (pulsing pink count of pending `scheduled` posts, or total count if 0 pending)
     - `Publish Audit Log` (total publish history count)
   - Contextual right-side clear button: `Clear Completed` (on `Background Jobs` tab when jobs exist) or `Clear Audit Log` (on `Publish Audit Log` tab when records exist).
2. **Tab 1 — Background Jobs**:
   - Status filter pills (`all`, `running`, `completed`, `error`)
   - Active Subtitle Mounting Card (displayed when a subtitle burn job is active or between 1–99% progress), with dual progress bars and dismiss (`X`) button
   - Job list cards showing short job ID (`#xxxxxxxx`), status badge (`Downloading`, `Clipping`, or job status), `Clip X/Y` badge, download MB/speed badge (when downloading), title, stage message, overall `%` & step `%`, dual progress bars, and `Cancel` (`X`) or `Delete` (trash) button
3. **Tab 2 — Scheduled Posts**:
   - Status filter pills (`all`, `scheduled`, `completed`, `failed`)
   - Scheduled post cards showing status icon, title, status badge, relative countdown (`In X hr, Y min` or `Due now (auto-publishing...)`), localized scheduled timestamp, target channel pills, error message callout (if failed), `View Post` links (if completed), and action buttons (`Details`, `Edit Schedule`, `Publish Now`, `Cancel/Delete`)
4. **Tab 3 — Publish Audit Log**:
   - Platform filter pills (`all`, `youtube`, `instagram`, `facebook`)
   - Audit record cards showing title, overall status badge (`completed`, `published`, `failed`, `partial`), job ID, clip filename, publish timestamp, `Details` and `Delete` buttons, and a 2-column grid of destination target cards (platform tag, account alias, target status badge, error snippet, and `View Post` external link)
5. **Associated Modals** (documented in [3. Global Shell, Persistent Banners & Shared Modals](#3-global-shell-persistent-banners-shared-modals)):
   - `PublishDetailsModal` (opened via `Details` on Scheduled Posts or Audit Log)
   - `EditScheduleModal` (opened via `Edit Schedule` on pending Scheduled Posts)

---

### 4. Field Inventory

| Field / Control Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `activeTab` | Sub-Tab (`jobs` / `scheduled` / `history`) | Yes | `jobs` | Switches between Background Jobs, Scheduled Posts, and Publish Audit Log |
| `activeJobFilter` | Filter Pill (`all` / `running` / `completed` / `error`) | Yes | `all` | Filters background slicing jobs client-side by status category |
| `scheduleFilter` | Filter Pill (`all` / `scheduled` / `completed` / `failed`) | Yes | `all` | Queries backend scheduled posts filtered by status |
| `activePublishFilter` | Filter Pill (`all` / `youtube` / `instagram` / `facebook`) | Yes | `all` | Filters publish audit log client-side by target platform |

---

### 5. Interaction Logic (User Action → System Response)

1. **Page Open & Live Polling**:
   - On entering `#jobs`, the system fetches `GET /api/jobs`, `GET /publish/history`, and `GET /api/schedule?status=all`, and refreshes scheduled posts automatically every 10 seconds while on this page.
2. **Background Jobs Actions**:
   - User clicks filter pills (`all`, `running`, `completed`, `error`) → Filters displayed job cards immediately.
   - User clicks `Cancel` (`X`) on a running job → Calls `POST /api/jobs/{jobId}/cancel`, stops active job polling, shows warning toast, and refreshes the job list.
   - User clicks Trash on a finished/failed/cancelled job → Calls `DELETE /api/jobs/{jobId}` and removes the card from the list.
   - User clicks `Clear Completed` → Calls `DELETE /api/jobs` to clear completed/failed/cancelled jobs from server history and reloads the list.
   - User clicks `X` on the Subtitle Mounting card → Dismisses the active subtitle job banner.
3. **Scheduled Posts Actions**:
   - User clicks schedule status filter (`all`, `scheduled`, `completed`, `failed`) → Calls `GET /api/schedule?status={filter}` and updates list.
   - User clicks `Details` → Opens `PublishDetailsModal` showing full schedule metadata, target results, and raw JSON.
   - User clicks `Edit Schedule` (visible only when `status === 'scheduled'`) → Opens `EditScheduleModal` pre-populated with scheduled time, title, caption, and target channels.
   - User clicks `Publish Now` (visible only when `status === 'scheduled'`) → Calls `POST /api/schedule/{id}/publish-now`, immediately dispatches a background publish job, shows toast, and reloads scheduled posts.
   - User clicks Trash (`Cancel scheduled post`) → Calls `DELETE /api/schedule/{id}` and reloads scheduled posts.
4. **Publish Audit Log Actions**:
   - User clicks platform filter (`all`, `youtube`, `instagram`, `facebook`) → Filters records matching that platform.
   - User clicks `Details` → Opens `PublishDetailsModal` with per-channel upload results, copyable post URLs, errors, and raw JSON.
   - User clicks `View Post` on any target → Opens published YouTube Short, Instagram Reel, or Facebook Reel/Video in a new browser tab.
   - User clicks Trash on a record → Calls `DELETE /publish/history/{jobId}` and removes the entry.
   - User clicks `Clear Audit Log` → Calls `DELETE /publish/history` and empties the audit log.

> **Needs Manual Confirmation**:
> - `Clear Audit Log` and `Clear Completed` execute immediately on click without a confirmation modal; confirm whether this single-click deletion is intentional.
> - Background slicing jobs list (`GET /api/jobs`) is loaded on tab mount (and after an active job completes), not polled on a timer while on the `Jobs` tab unless `activeJobId` is actively being polled in `GlobalJobProgress`.

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Purpose |
| :--- | :--- | :--- |
| `GET /api/jobs` | Page mount / job completion / clear | Fetch list of background slicing jobs |
| `POST /api/jobs/{jobId}/cancel` | Cancel button on running job | Request job cancellation |
| `DELETE /api/jobs/{jobId}` | Delete button on finished job | Delete single job record |
| `DELETE /api/jobs` | `Clear Completed` button | Clear all completed/failed/cancelled jobs |
| `GET /api/schedule?status={filter}` | Page mount / 10s interval / filter click | Fetch scheduled posts |
| `PUT /api/schedule/{scheduleId}` | Save in `EditScheduleModal` | Update scheduled post details |
| `POST /api/schedule/{scheduleId}/publish-now` | `Publish Now` button | Immediately publish a scheduled post |
| `DELETE /api/schedule/{scheduleId}` | Trash button on scheduled post | Cancel and delete scheduled post |
| `GET /publish/history` | Page mount | Fetch publish audit log records |
| `DELETE /publish/history/{jobId}` | Delete button on audit record | Delete single publish history entry |
| `DELETE /publish/history` | `Clear Audit Log` button | Clear all publish history records |

---

## 6. Page PRD: Media Library (#library)

### 1. Page Functionality Overview
Allows the user to browse, search, preview, download, subtitle-edit, publish, and delete all rendered 9:16 video clips (grouped by source video folder) as well as cached full-length downloaded source videos, while monitoring and reclaiming disk storage.

---

### 2. Route & Entry Points
- **Hash Route**: `#library`
- **Entry Points**:
  - Top Navigation Header → `Library` tab
  - Top Navigation Header → Storage Meter pill (`X MB` / `Storage`)
  - Subtitle Studio (`#subtitles`) → `Back` or `Open Media Library`

---

### 3. Layout Areas
1. **Top Sub-Tabs & Storage Toolbar**:
   - Sub-tab switcher: `Rendered 9:16 Clips` (with clip count) vs `Source Downloads` (with download count)
   - Search input (`Search reels or titles...`)
   - Disk Space Management toolbar: total used MB, `Clean Sources` button, and `Clean Clips` button
2. **Tab 1 — Rendered 9:16 Clips**:
   - Folder controls bar: `Expand Folders`, `Collapse Folders`, and contextual batch selection bar (`N reel(s) selected`, `Publish Selected (N)`, `Clear`)
   - Collapsible folder group cards:
     - Folder header: expand/collapse chevron, folder icon, folder title, reel count badge, `Select All` / `Deselect All` toggle, `Mount Subtitles` button (opens Subtitle Studio in batch folder mode), and `Delete folder` trash button
     - 9:16 clip card grid (2 to 6 columns responsive):
       - Thumbnail preview with top-left selection checkbox, top-right file size badge (`MB`), bottom-left part badge (`Part N`), and hover Play trigger (opens `PhonePlayerModal`)
       - Clip filename and 4-icon action strip: `Open Subtitle Studio`, `Publish / Schedule Reel`, `Download MP4`, and `Delete clip`
3. **Tab 2 — Source Downloads**:
   - List of cached source videos showing video title, file size (`MB`), duration (`Xm Ys`), and action buttons: `Detect Viral Moments`, `Slice in Studio`, and `Delete source video`
4. **Associated Modals**:
   - `PhonePlayerModal` (opened when clicking play on a clip card)
   - `PublishModal` (opened when clicking share on a single clip or `Publish Selected`)

---

### 4. Field Inventory

| Field / Control Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `activeTab` | Sub-Tab (`clips` / `downloads`) | Yes | `clips` | Switches between rendered clips library and cached source downloads |
| `searchQuery` | Text Search | No | `""` | Filters clips by clip filename (`c.name`) or downloads by title/filename |
| `selectedClips` | Multi-select Set | No | Empty | Tracks clips selected via card checkboxes or folder `Select All` for batch publishing |
| `collapsedFolders` | Set of folder names | No | Empty (all expanded) | Tracks which clip folders are collapsed in the UI |

> **Needs Manual Confirmation**:
> - Search filtering on the `Rendered 9:16 Clips` tab matches only against `clip.name`, not `folderTitle`. Also, if a folder has 0 matching clips when `searchQuery` is non-empty, it is hidden; when `searchQuery` is empty, all folders are shown.
> - `Clean Sources`, `Clean Clips`, `Delete folder`, `Delete clip`, and `Delete source video` trigger immediate deletion without a confirmation dialog.

---

### 5. Interaction Logic (User Action → System Response)

1. **Page Load & Auto-Refresh**:
   - On entering `#library` (or receiving a `clipforge:refresh-library` event after job/subtitle/batch publish completion), the system concurrently loads `GET /api/clips`, `GET /api/downloads`, and `GET /api/media/storage`.
   - Clips are grouped by `folder_name` and sorted numerically by `part_number` ascending (`Part 1`, `Part 2`, ..., `Part 18`).
2. **Search & Folder Folding**:
   - User types in `Search reels or titles...` → Immediately filters visible clip cards and download items.
   - User clicks a folder header → Toggles collapse/expand for that folder.
   - User clicks `Expand Folders` / `Collapse Folders` → Expands or collapses all folders at once.
3. **Selection & Batch Publishing**:
   - User clicks the checkbox on a clip card (or `Select All` / `Deselect All` on a folder) → Updates `selectedClips` count and shows/hides the `Publish Selected (N)` bar.
   - User clicks `Publish Selected (N)` → Sorts selected clips ascending by part number and opens `PublishModal` in batch mode.
4. **Single Clip Actions**:
   - User clicks the play overlay on a clip → Opens `PhonePlayerModal` for 9:16 playback.
   - User clicks the Subtitles icon on a clip → Navigates to `#subtitles` in single-clip mode for that clip.
   - User clicks `Mount Subtitles` on a folder header → Navigates to `#subtitles` in batch group mode for all clips in that folder.
   - User clicks Share on a clip → Opens `PublishModal` with that clip.
   - User clicks Download on a clip → Downloads the `.mp4` directly via `clip.url` (`/media/clips/...`).
   - User clicks Trash on a clip or folder → Calls `DELETE /api/media/clips?filename=...` or `DELETE /api/media/clips/folder?folder_path=...`, shows toast, and reloads library data.
5. **Source Downloads Actions**:
   - User clicks `Detect Viral Moments` → Navigates to `#viral` with `sourceFile` set to that download's filename.
   - User clicks `Slice in Studio` → Loads local video metadata (`GET /api/downloads/{filename}/info`) into Studio state and switches to `#studio`.
   - User clicks Trash on a download → Calls `DELETE /api/media/downloads?filename=...` and reloads library data.
6. **Disk Space Cleanup**:
   - User clicks `Clean Sources` → Calls `DELETE /api/media/downloads` (deletes all cached source downloads), reports freed MB in toast, and refreshes library.
   - User clicks `Clean Clips` → Calls `DELETE /api/media/clips` (note: **Needs Manual Confirmation** — frontend calls `DELETE /api/media/clips` without `?confirm_all=true`, whereas backend `delete_clips` requires `confirm_all=True` when no `filename` is passed, returning HTTP `400`).

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Purpose |
| :--- | :--- | :--- |
| `GET /api/clips` | Page mount / refresh event | Fetch all rendered clips and folder groupings |
| `GET /api/downloads` | Page mount / refresh event | Fetch all cached downloaded source videos |
| `GET /api/media/storage` | After loading library data | Update used disk space (MB) and free disk space (GB) |
| `DELETE /api/media/clips?filename=...` | Delete clip button | Delete single clip and its sidecar metadata/subtitles/thumbnail |
| `DELETE /api/media/clips/folder?folder_path=...` | Delete folder button | Delete an entire clip folder and all files inside |
| `DELETE /api/media/downloads?filename=...` | Delete download button | Delete single cached source video |
| `DELETE /api/media/{target}` | `Clean Sources` / `Clean Clips` | Bulk clean `downloads` or `clips` (note `clips` expects `confirm_all=true` on backend) |

---

## 7. Page PRD: Social Channel Hub (#accounts)

### 1. Page Functionality Overview
Manages connected YouTube, Instagram, and Facebook publishing accounts via OAuth popups, 1-click Meta token discovery, manual token entry, `.env` syncing, connection health checks, and YouTube bot-bypass cookie configuration.

---

### 2. Route & Entry Points
- **Hash Route**: `#accounts`
- **Entry Points**:
  - Top Navigation Header → `Accounts` tab
  - Guide View (`#guide`) → `Back to Accounts` button or automatic redirect after 1-click Meta auto-connect

---

### 3. Layout Areas
1. **Header & Action Toolbar**:
   - Title (`Social Channel Hub`) and description
   - 7 action controls:
     1. `Setup Guide` (navigates to `#guide`)
     2. `1-Click Auto-Connect` (navigates to `#guide`)
     3. `Meta / Instagram` (opens Meta OAuth popup)
     4. `YouTube` (opens Google/YouTube OAuth popup)
     5. `Manual Token` (opens `ManualAccountModal`)
     6. `Cookies (Bot Bypass)` (opens `YouTubeCookiesModal`)
     7. Refresh icon (`Sync .env`)
2. **Connected Accounts Grid** (or empty state card):
   - 1 to 3 column grid of connected account cards showing:
     - Avatar image with platform badge (`Y` / `I` / `F`) or platform icon
     - Account alias / channel title / page name
     - Platform subtitle (`youtube Shorts`, `instagram Reels`, `facebook Reels`)
     - Health status pill (`Active` or `Check`)
     - Optional status message block
     - Card action footer: `Test Connection` button and `Disconnect account` trash button
3. **Associated Modals**:
   - `ManualAccountModal` (global modal opened via `Manual Token`)
   - `YouTubeCookiesModal` (local modal opened via `Cookies (Bot Bypass)`)

---

### 4. Field Inventory

#### 4.1 Manual Token Setup Modal (`ManualAccountModal.tsx`)

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `platform` | Select (`instagram` / `facebook` / `youtube`) | Yes | `instagram` | Target social platform |
| `name` | Text | Yes | `""` | Display alias / account or page name |
| `access_token` | Textarea | Yes | `""` | Page Access Token or OAuth token |
| `account_id` / `page_id` | Text | Yes (when `instagram` or `facebook`) | `""` | Instagram Business Account ID or Facebook Page ID |

> **Needs Manual Confirmation (Contract Mismatch)**:
> `ManualAccountModal.tsx` sends `{ platform, name, access_token, account_id, page_id }` to `POST /accounts/manual`, whereas backend `ManualAccountPayload` in `routers/accounts_router.py` expects `{ platform, alias, access_token, channel_id, refresh_token, avatar_url }` (`alias` is required without default). Submitting the Manual Token form in its current state will fail Pydantic validation (`422 Unprocessable Entity`) unless aligned.

#### 4.2 YouTube Cookies & Bot Bypass Modal (`YouTubeCookiesModal.tsx`)

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| Current Status Box | Read-only Diagnostics | — | Fetched on open | Shows whether authenticated YouTube cookies are active (`has_youtube_auth`) and diagnostic message |
| `cookies.txt` File Picker | File Input (`.txt`) | No | — | Reads a local Netscape cookies file into the textarea |
| `cookiesText` | Textarea | Yes | `""` | Raw Netscape HTTP Cookie File text |

---

### 5. Interaction Logic (User Action → System Response)

1. **Page Load**:
   - On entering `#accounts`, system calls `GET /accounts` (which also auto-syncs `.env` Meta accounts on the backend) and renders the account cards.
2. **OAuth Connection (`Meta / Instagram` or `YouTube`)**:
   - User clicks `Meta / Instagram` or `YouTube` → Opens a 600×700 browser popup window pointing to `/accounts/instagram/login` or `/accounts/youtube/login`.
   - User completes OAuth consent in the popup → Backend callback saves account(s), posts `OAUTH_AUTH_SUCCESS` / `account_connected` message to the opener window, and closes the popup; main app shows success toast and reloads `GET /accounts`.
3. **Setup Guide / 1-Click Auto-Connect**:
   - User clicks `Setup Guide` or `1-Click Auto-Connect` → Navigates to `#guide`.
4. **Manual Token Setup**:
   - User clicks `Manual Token` → Opens `ManualAccountModal`; submitting posts to `POST /accounts/manual` and reloads accounts on success.
5. **Sync `.env` Accounts**:
   - User clicks Sync icon → Calls `POST /accounts/sync-env` to import `META_PAGE_ACCESS_TOKEN`, `FACEBOOK_PAGE_ID`, and `INSTAGRAM_ACCOUNT_ID` from `.env`, shows synced count toast, and refreshes cards.
6. **Test Connection & Disconnect**:
   - User clicks `Test Connection` on an account card → Calls `GET /accounts/{accountId}/test` (refreshes YouTube tokens or validates Meta token against Graph API), displays result toast (`Account valid` or `Token issue`), and reloads accounts.
   - User clicks Trash on an account card → Calls `DELETE /accounts/{accountId}`, shows toast, and reloads accounts.
   - Note: In backend `Account.to_safe_dict()`, `is_valid` is always returned as `True` in list responses; live validation happens when clicking `Test Connection`.
7. **YouTube Cookies Management**:
   - User clicks `Cookies (Bot Bypass)` → Opens `YouTubeCookiesModal` and fetches `GET /api/youtube/cookies/status`.
   - User chooses a `.txt` file or pastes cookie text and clicks `Save & Activate Cookies` → Sends `POST /api/youtube/cookies`, updates diagnostics status box, clears input, and shows success toast.

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Purpose |
| :--- | :--- | :--- |
| `GET /accounts` | Page mount / after mutations | List connected accounts with tokens redacted |
| `GET /accounts/youtube/login` | `YouTube` button (popup) | Redirect to Google OAuth consent screen |
| `GET /accounts/instagram/login` | `Meta / Instagram` button (popup) | Redirect to Meta OAuth consent screen |
| `POST /accounts/manual` | Submit `ManualAccountModal` | Save manually entered account credentials |
| `POST /accounts/sync-env` | Sync `.env` icon button | Import Meta accounts from `.env` |
| `GET /accounts/{accountId}/test` | `Test Connection` button | Validate / refresh token health |
| `DELETE /accounts/{accountId}` | Trash button on card | Disconnect and delete account |
| `GET /api/youtube/cookies/status` | Open or refresh `YouTubeCookiesModal` | Inspect current YouTube cookies status |
| `POST /api/youtube/cookies` | `Save & Activate Cookies` button | Save Netscape cookies text to server |

---

## 8. Page PRD: Subtitle & Caption Studio (#subtitles)

### 1. Page Functionality Overview
Provides a dedicated full-screen workspace to preview a 9:16 vertical clip with real-time animated word-by-word subtitles and custom text banners, convert speech to Hinglish or English, edit timings and word highlights, export `.srt`/`.ass` subtitle files, and burn subtitles or text overlays permanently into a single clip or an entire folder of reels.

---

### 2. Route & Entry Points
- **Hash Route**: `#subtitles`
- **Entry Points**:
  - Media Library (`#library`) → Clip Card → Subtitles icon (single-clip mode)
  - Media Library (`#library`) → Folder Header → `Mount Subtitles` button (batch group mode)
  - Phone Player Modal → `Edit Subtitles` button (single-clip mode)
  - Direct refresh on `#subtitles` restores the last selected clip from `sessionStorage` (`clipforge_active_subtitle_clip`) if present; otherwise displays a `No Reel Selected` empty state with an `Open Media Library` button.

---

### 3. Layout Areas
1. **Top Header / Breadcrumb Bar**:
   - `Back` button (returns to previous view / `#library`)
   - Title (`Subtitle & Caption Studio`), active `clipName`, and optional `Batch (N reels)` badge when opened in folder group mode
   - Primary burn trigger: `Burn Subtitles to Video` (single mode) or `Mount All in Group (N)` (batch group mode)
2. **Left Column — 9:16 Live Phone Preview Player**:
   - `Safe Zones` toggle button (overlays social UI top/bottom/side safe margin box) and time readout (`MM:SS.d / MM:SS.d`)
   - 9:16 phone preview frame playing the clean un-subtitled master (`clean_url`) when available, with live layered rendering of:
     - Active text overlay banner (clickable preview area repositions Y%)
     - Active animated word-by-word subtitle cue (clickable preview area repositions Y%)
     - Center Play/Pause overlay
   - Bottom scrubber bar with Play/Pause button and timeline seek slider
3. **Right Column — Caption Engine & Editor Panel**:
   - **Caption Engine Controls**:
     - Utility action buttons: `Hinglish (A-Z)`, `Translate to EN`, `SRT` download, `ASS` download
     - 5 Style Preset buttons: `hormozi`, `devin`, `beast`, `neon`, `minimal`
     - 3 Style Sliders: `Font Size`, `Subtitle Y Pos`, `Words / Screen`
   - **3 Editor Sub-Tabs**:
     1. `Bulk Text`: Find & Replace bar (`Find word...`, `Replace with...`, `Replace All`), `Copy Caption` button, and multi-line `Complete Spoken Caption / Transcript` textarea
     2. `Cues (N)`: Bulk timing controls (`-0.5s`, `+0.5s`, `Auto-Sync`, `Add Cue`), plus per-cue cards with `#` index, start/end numeric inputs, `Highlight` toggle, delete button, cue text input, and clickable per-word highlight pills
     3. `Add Text on Video`: Banner text input, duration/timing controls (`Whole Video` checkbox or `Start Time` / `End Time` with `Set to Playhead` buttons), placement & alignment (`Top Banner`, `Safe Zone Top`, `Center`, `Safe Zone Bottom`, Y% slider, Left/Center/Right alignment), typography & color styling (font family, font size, text color picker + hex input, outline stroke color + width, background box style + color + opacity), and `Apply & Mount Text Overlay...` button
4. **Modals / Overlays**:
   - **Mount Text Overlay Scope Dialog**: Preview of banner text, duration, position, scope radio selection (`Current Video Only` vs `All Videos Inside this Folder`), `Cancel`, and `Confirm & Mount`.
   - **Full-Screen Burn Progress Overlay**: Displayed while rendering (`isBurning`), showing clip counter (`Reel X of Y` in batch mode), stage message, per-reel progress bar (in batch mode), and overall progress bar.

---

### 4. Field Inventory

#### 4.1 Subtitle Styling & Caption Fields

| Field Name | Type | Required | Default / Range | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `style.preset_name` | Preset Selector | No | `hormozi` (`hormozi`, `devin`, `beast`, `neon`, `minimal`) | Applies preset font, color, highlight color, outline, shadow, and casing |
| `style.font_size` | Range Slider | Yes | `48px` (`36`–`110`, step `2`) | Subtitle font size at 1080×1920 reference resolution |
| `style.position_percent` | Range Slider / Frame Click | Yes | `83%` (`15`–`88` slider; `10`–`90` click) | Vertical subtitle position on 9:16 canvas |
| `style.words_per_screen` | Range Slider | Yes | `3` (`1`–`6`, step `1`) | Re-chunks cues into groups of N words per screen |
| `findWord` / `replaceWord` | Text | No | `""` | Case-insensitive global find-and-replace across all cue texts |
| `caption` | Textarea | No | Joined text of all cues | Full spoken transcript/caption saved in reel metadata |
| `cue.start` / `cue.end` | Number (seconds) | Yes (per cue) | `>= 0`, step `0.1` | Cue start and end timestamps |
| `cue.text` | Text | Yes (per cue) | — | Spoken text displayed for that cue |
| `cue.words[].is_highlighted` | Toggle Pill | No | `false` | Forces a specific word to render in `highlight_color` |

#### 4.2 Add Text on Video (Overlay) Fields

| Field Name | Type | Required | Default / Range | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `overlay.text` | Textarea | Yes (to mount overlay) | `""` | Custom title banner, part label, or hook text overlaid on video |
| `overlay.apply_to_whole` | Checkbox | No | `true` | Displays overlay for entire video (`0s` to duration) |
| `overlay.start_time` / `end_time` | Number (seconds) | Yes (if not whole) | `0` to video duration | Custom visibility window for overlay |
| `overlay.position_preset` | Preset Buttons | No | `top` (`top`, `safe_top`, `center`, `safe_bottom`) | Snaps Y position to predefined vertical anchor |
| `overlay.position_y_pct` | Range Slider / Frame Click | Yes | `14%` (`6`–`92` slider; `8`–`92` click) | Vertical placement percentage |
| `overlay.alignment` | Icon Toggle | Yes | `center` (`left`, `center`, `right`) | Horizontal alignment of overlay text |
| `overlay.font_family` | Select | Yes | `Arial Black` (`Arial Black`, `Montserrat`, `Impact`, `Outfit`, `Arial`) | Font used for overlay banner |
| `overlay.font_size` | Range Slider | Yes | `52px` (`28`–`96`, step `2`) | Overlay font size |
| `overlay.text_color` | Color Picker + Hex | Yes | `#FFFFFF` | Overlay text color |
| `overlay.outline_color` / `outline_width` | Color + Range | Yes | `#000000`, `5px` (`0`–`12`) | Stroke outline around overlay text |
| `overlay.box_style` | Select | Yes | `box` (`none`, `box`, `banner`) | Background shape behind overlay text |
| `overlay.box_color` / `box_opacity` | Color + Range | Conditional (when `box_style !== 'none'`) | `#000000`, `0.65` (`0.2`–`1.0`, step `0.05`) | Background fill color and opacity |
| `overlayScope` | Radio (`current` / `folder`) | Yes (in modal) | `current` | Choose single clip vs all clips in folder |

> **Needs Manual Confirmation**:
> - Clicking `Translate to EN` calls `POST /api/subtitles/clips/{clipName}/subtitles/translate` without passing `?mode=english`. Since the backend `translate_clip_subtitles_endpoint` defaults `mode` to `"hinglish"`, clicking `Translate to EN` currently triggers Hinglish mode on the backend unless `?mode=english` is added.
> - `saveDraft` action exists in `useSubtitleStore`, but there is no standalone "Save Draft" button in `SubtitleStudioView`; edits are persisted to the backend when burning (`Burn Subtitles to Video` / `Mount All in Group` / `Confirm & Mount`), converting to Hinglish/English, or auto-syncing.
> - In `SubtitleStudioView` `Cues` tab, `Add Cue` creates a cue without `words[]`, and `rechunkWordsPerScreen` splits `cue.text` evenly when `words[]` is absent.

---

### 5. Interaction Logic (User Action → System Response)

1. **Page Load**:
   - System loads `GET /api/subtitles/clips/{clipName}/subtitles` to populate cues, caption, styles, overlay, and `clean_url` (unburned master video URL if present).
2. **Preview & Direct Positioning**:
   - User plays/pauses video or drags timeline scrubber → Active cue and active word highlight update in real time; text overlay appears/hides based on `apply_to_whole` or `[start_time, end_time]`.
   - User clicks anywhere on the 9:16 preview frame → Moves subtitle Y position (when on `bulk`/`cues` tab) or overlay Y position (when on `overlay` tab) to the clicked height.
   - User clicks `Safe Zones` → Toggles platform UI safe margin guides on the preview frame.
3. **AI Language & Sync Tools**:
   - User clicks `Hinglish (A-Z)` → Calls `POST /api/subtitles/clips/{clipName}/subtitles/hinglish` with current cues; replaces cues and caption with Romanized Hindi.
   - User clicks `Translate to EN` → Calls `POST /api/subtitles/clips/{clipName}/subtitles/translate` and updates cues and caption (see Needs Manual Confirmation note above).
   - User clicks `Auto-Sync` (in `Cues` tab) → Calls `POST /api/subtitles/clips/{clipName}/subtitles/auto-sync` to align word timings with audio via Whisper.
   - User clicks `SRT` or `ASS` → Triggers browser file download from `GET /api/subtitles/clips/{clipName}/subtitles/download?format=srt|ass` (backend enforces Hinglish output).
4. **Styling & Cue Editing**:
   - User selects a preset (`hormozi`, `devin`, `beast`, `neon`, `minimal`) or adjusts Font Size / Y Pos / Words per Screen → Updates live preview immediately; changing `Words / Screen` re-chunks all cues proportionally.
   - User enters Find & Replace terms and clicks `Replace All` → Replaces all matching words across cues and clears the find/replace inputs.
   - User clicks `-0.5s` / `+0.5s` → Shifts all cue timestamps by ±0.5s (clamped ≥ 0).
   - User clicks `Highlight` on a cue or clicks individual word pills → Toggles highlight state for all words or individual words in that cue.
5. **Burning Subtitles / Mounting Text Overlay**:
   - User clicks `Burn Subtitles to Video` → Calls `POST /api/subtitles/clips/{clipName}/subtitles/burn` (replaces original clip while preserving `.raw.mp4` master), shows full-screen burn overlay and polls `GET /api/subtitles/subtitle-jobs/{jobId}` every 1s until `completed` or `error`. On completion, busts video URL cache (`?t=...`) and refreshes library.
   - User clicks `Mount All in Group (N)` (in batch group mode) → Calls `POST /api/subtitles/groups/{folderPath}/subtitles/burn`, shows dual reel + overall progress, and polls `GET /api/subtitles/subtitle-jobs/{jobId}` every 1s.
   - User configures a text overlay and clicks `Apply & Mount Text Overlay...` → Opens scope modal (`Current Video Only` vs `All Videos Inside this Folder`) → Clicking `Confirm & Mount` executes single or group burn with the configured overlay.

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Purpose |
| :--- | :--- | :--- |
| `GET /api/subtitles/clips/{clipName}/subtitles` | Page open / direct route | Load cues, styles, overlays, and `clean_url` |
| `POST /api/subtitles/clips/{clipName}/subtitles/hinglish` | `Hinglish (A-Z)` button | Convert Devanagari/Hindi cues to Romanized Hinglish |
| `POST /api/subtitles/clips/{clipName}/subtitles/translate` | `Translate to EN` button | Translate cues (see note on `mode` query param) |
| `POST /api/subtitles/clips/{clipName}/subtitles/auto-sync` | `Auto-Sync` button | Re-sync word-level cue timestamps via Whisper |
| `GET /api/subtitles/clips/{clipName}/subtitles/download?format=srt\|ass` | `SRT` / `ASS` buttons | Download formatted subtitle file |
| `POST /api/subtitles/clips/{clipName}/subtitles/burn` | `Burn Subtitles to Video` / overlay `current` | Start single-clip FFmpeg subtitle/overlay burn job |
| `POST /api/subtitles/groups/{folderPath}/subtitles/burn` | `Mount All in Group` / overlay `folder` | Start folder-wide parallel subtitle/overlay burn job |
| `GET /api/subtitles/subtitle-jobs/{jobId}` | Polling every 1s during burn | Track burn progress per reel and overall |
| `POST /api/subtitles/clips/{clipName}/subtitles/save` | Defined in `saveDraft` store action | Persist draft cues/styles/overlays (not wired to a UI button) |

---

## 9. Page PRD: Opus AI Viral Moments Engine (#viral)

### 1. Page Functionality Overview
Analyzes a selected downloaded source video or YouTube URL using Whisper transcription and Llama 3.3 virality scoring to identify high-retention moments, display ranked hook cards, and dispatch single or batch 9:16 viral reel slicing jobs.

---

### 2. Route & Entry Points
- **Hash Route**: `#viral`
- **Entry Points**:
  - Media Library (`#library`) → `Source Downloads` tab → `Detect Viral Moments` button (passes `sourceFile`)
- **Note on Direct Navigation**: Navigating directly to `#viral` without coming from Library leaves `sourceFile` and `sourceUrl` undefined, showing `"No video loaded — click Back to choose a video in Library or Studio"`.

---

### 3. Layout Areas
1. **Top Header / Breadcrumb Bar**:
   - `Back` button (returns to previous view / `#studio`)
   - Title (`Opus Clip AI Viral Engine`) with `Llama 3.3 + Whisper` badge
   - Conditional `Create All N Viral Reels` button (shown once ≥1 moment is detected)
2. **Active Video Target & Scan Card**:
   - Displays active `sourceFile` or `sourceUrl` (or empty warning text)
   - `Analyze & Detect Hooks` button (shows spinner `Analyzing Video...` while scanning)
3. **Slicing Customization Options Bar**:
   - `Prepend 1-5s Climax Teaser Hook` checkbox
   - `Auto-burn Animated Subtitles` checkbox
4. **Detected Viral Moments Grid**:
   - Empty state prompt prior to scanning
   - 2-column grid of moment cards, each showing:
     - `headline`
     - Virality score pill (`{virality_score} / 100 Virality`, green if ≥90, purple otherwise)
     - Opening hook quote (`"{hook}"`)
     - 1-sentence retention `reason`
     - Time range (`MM:SS - MM:SS`) and duration in seconds
     - `Create Reel` button (shows `Slicing...` while dispatching)

---

### 4. Field Inventory

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `sourceFile` / `sourceUrl` | Route Context Prop | Yes (to scan) | Passed from caller | Target downloaded filename or YouTube URL |
| `includeTeaser` | Checkbox | No | `true` | Prepends a 1–5s climax teaser hook before the main clip |
| `burnSubtitles` | Checkbox | No | `true` | Automatically burns animated word-by-word subtitles into generated viral reels |

**Fixed Scan Parameters Sent by Page**:
- `max_moments`: `6`
- `min_duration`: `30`
- `max_duration`: `65`

> **Needs Manual Confirmation**:
> - `Analyze & Detect Hooks` button is only disabled while `isScanning` is true, not when both `sourceFile` and `sourceUrl` are empty; clicking it without a target will hit `POST /api/viral-moments/detect` and return a 400 error toast.
> - Backend `ViralDetectRequest` defaults `min_duration=25.0`, `max_duration=75.0`, and `detect_viral_moments_for_video` only receives `max_moments` (ignoring `min_duration`/`max_duration` from the request payload in `routers/viral_router.py`).

---

### 5. Interaction Logic (User Action → System Response)

1. **Analyze & Detect Hooks**:
   - User clicks `Analyze & Detect Hooks` → System sends `POST /api/viral-moments/detect` with `{ url, source_file, max_moments: 6, min_duration: 30, max_duration: 65 }` → Transcribes video (or loads cached transcript), scores viral segments via Groq Llama 3.3 (or heuristic fallback if offline/no key), and renders the ranked moment cards.
2. **Toggle Slicing Options**:
   - User toggles `Prepend 1-5s Climax Teaser Hook` or `Auto-burn Animated Subtitles` → Updates options applied to subsequent `Create Reel` / `Create All` requests.
3. **Create Single Viral Reel**:
   - User clicks `Create Reel` on a specific moment card → Sends `POST /api/jobs` with `slicing_mode: 'ai_viral'`, `moments: [moment]`, `prepend_hook`, and `burn_subtitles` → Starts background polling in `GlobalJobProgress`, shows success toast, and navigates to `#jobs`.
4. **Create All Viral Reels**:
   - User clicks `Create All N Viral Reels` in the top bar → Sends `POST /api/jobs` with all detected `moments` → Starts background polling in `GlobalJobProgress`, shows batch dispatch toast, and navigates to `#jobs`.
5. **Back Navigation**:
   - User clicks `Back` → Returns to previous view (typically `#library`).

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `POST /api/viral-moments/detect` | `Analyze & Detect Hooks` button | Sends `{ url, source_file, max_moments: 6, min_duration: 30, max_duration: 65 }`; receives `{ moments[], video_title, duration }` |
| `POST /api/jobs` | `Create Reel` or `Create All` button | Sends `{ url, source_file, slicing_mode: 'ai_viral', moments, prepend_hook, burn_subtitles }`; receives `{ job_id }` |

---

## 10. Page PRD: Social Channel Setup & Automation Guide (#guide)

### 1. Page Functionality Overview
Provides a 1-click Meta token auto-connector that discovers and links all managed Facebook Pages and Instagram Business accounts in a single step, alongside step-by-step setup documentation for Instagram Graph API, Facebook Pages, and YouTube Data API v3.

---

### 2. Route & Entry Points
- **Hash Route**: `#guide`
- **Entry Points**:
  - Social Channel Hub (`#accounts`) → `Setup Guide` button
  - Social Channel Hub (`#accounts`) → `1-Click Auto-Connect` button

---

### 3. Layout Areas
1. **Top Header / Breadcrumb Bar**:
   - `Back to Accounts` button
   - Title (`Social Channel Setup & Automation Guide`) and subtitle
2. **1-Click Automated Meta Connector Card**:
   - Link to external Meta Graph API Explorer (`https://developers.facebook.com/tools/explorer/`)
   - Token input bar (`Paste User Access Token (EAA...) here...`) and `Auto-Connect All` submit button
3. **Platform Documentation Tab Switcher**:
   - `Instagram Reels Guide`
   - `Facebook Pages Guide`
   - `YouTube Shorts Guide`
4. **Guide Content Card**:
   - Step-by-step instructions, required OAuth scopes (`instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`), and YouTube OAuth redirect URI reference (`http://localhost:10000/accounts/youtube/callback`).

---

### 4. Field Inventory

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `autoToken` | Text Input | Yes | `""` | Meta User Access Token or Page Access Token (`EAA...`) used to auto-discover Pages and linked Instagram accounts |
| `activeTab` | Tab Selector (`instagram` / `facebook` / `youtube`) | Yes | `instagram` | Selects which platform setup guide is displayed |

---

### 5. Interaction Logic (User Action → System Response)

1. **1-Click Meta Auto-Connect**:
   - User pastes a Meta access token and clicks `Auto-Connect All` → System sends `POST /accounts/auto-connect-meta` with `{ access_token }` → Backend exchanges short-lived tokens for long-lived tokens where applicable, discovers all Facebook Pages and linked Instagram Business/Creator accounts, persists them, refreshes the accounts list, shows a toast summarizing how many Facebook Pages and Instagram accounts were linked, clears the input, and automatically navigates back to `#accounts`.
   - On failure (e.g., invalid token or no linked Business/Creator accounts) → Displays error toast and remains on `#guide`.
2. **Switch Documentation Tabs**:
   - User clicks `Instagram Reels Guide`, `Facebook Pages Guide`, or `YouTube Shorts Guide` → Displays the corresponding setup steps and required permissions.
3. **Return to Accounts**:
   - User clicks `Back to Accounts` → Navigates back to `#accounts`.

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `POST /accounts/auto-connect-meta` | Submit `Auto-Connect All` form | Sends `{ access_token }`; receives `{ success, total_connected, facebook_pages_count, instagram_accounts_count, accounts }` |
| `GET /accounts` | Triggered after successful auto-connect | Refreshes connected accounts store |

---

## 11. Page PRD: Internet Speed & Video Bandwidth Test (#speedtest)

### 1. Page Functionality Overview
Measures either the user's browser-to-ClipForge connection or the ClipForge backend server's external connection to Cloudflare Edge CDN (ping, jitter, download Mbps, upload Mbps), assesses video processing/publishing readiness, and logs session test history.

---

### 2. Route & Entry Points
- **Hash Route**: `#speedtest`
- **Entry Points**:
  - Top Navigation Header → `Speed Test` pill button

---

### 3. Layout Areas
1. **Top Banner & Mode Selector**:
   - Optional `Back` button, page title (`Internet Speed & Video Bandwidth Test`), and subtitle
   - Segmented mode pill: `Browser Device` (`client`) vs `ClipForge Server` (`server`)
2. **Main Interactive Speedometer Card**:
   - Live stage status badge (`Ready to Test`, `Measuring Latency (Ping)...`, `Measuring Download Speed...`, `Measuring Upload Speed...`, `Test Completed`)
   - Radial speedometer gauge (0–200 Mbps arc with animated needle and central numeric Mbps readout)
   - Primary action button: `Start Device Speed Test` or `Start Server Speed Test` (disabled while running)
   - 4-column Live Metrics Grid:
     1. `Ping (Latency)` + `Jitter` in ms
     2. `Download Speed` in Mbps
     3. `Upload Speed` in Mbps
     4. `Tested Target` (`Browser Client` / `Local Edge Pipeline` vs `ClipForge Core` / `Cloudflare Edge CDN`)
   - Conditional `ClipForge Publishing Readiness` diagnostic verdict banner (shown after test completion)
3. **Session History Table**:
   - Displayed once at least one test has completed in the current browser session (up to 10 most recent records), showing `Time`, `Node` (`Browser` or `Server`), `Ping`, `Download`, `Upload`, and `Rating` badge.

---

### 4. Field Inventory

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `testMode` | Toggle (`client` / `server`) | Yes | `client` | Selects whether to benchmark the user's browser-to-server link or the backend server's external internet link |

---

### 5. Interaction Logic (User Action → System Response)

1. **Switch Test Mode**:
   - User clicks `Browser Device` or `ClipForge Server` (only allowed when not running) → Updates target node labels and test execution method.
2. **Run Browser Device Test (`testMode === 'client'`)**:
   - User clicks `Start Device Speed Test`:
     - **Stage 1 (Ping)**: Sends 4 sequential `GET /api/speedtest/ping` requests (60ms apart) and computes average Ping (ms) and Jitter (`max - min` ms).
     - **Stage 2 (Download)**: Streams `GET /api/speedtest/download?bytes=6000000` (6 MB) and updates live Mbps gauge as chunks arrive.
     - **Stage 3 (Upload)**: Generates a 2.5 MB byte payload and sends `POST /api/speedtest/upload`, reading measured upload Mbps.
     - **Completion**: Calculates publishing verdict (`excellent`, `great`, `good`, `moderate`), prepends result to session history table (max 10 items), and shows success toast.
3. **Run ClipForge Server Test (`testMode === 'server'`)**:
   - User clicks `Start Server Speed Test` → Calls `GET /api/speedtest/server` (backend measures 3 pings to Cloudflare, a 10 MB download from Cloudflare, and a 3 MB upload to Cloudflare while frontend animates the gauge) → Populates Ping, Jitter, Download, Upload, server `rating` verdict, and prepends record to session history.
4. **Navigate Away / Back**:
   - Leaving the page aborts any in-flight browser fetch requests via `AbortController`. Clicking `Back` returns to the previous view.

---

### 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `GET /api/speedtest/ping` | Browser test Stage 1 (×4) | Receives `{ status, timestamp }` for RTT latency |
| `GET /api/speedtest/download?bytes=6000000` | Browser test Stage 2 | Streams 6 MB binary zeros (`application/octet-stream`) |
| `POST /api/speedtest/upload` | Browser test Stage 3 | Sends 2.5 MB binary payload; receives `{ status, received_bytes, duration_seconds, mbps }` |
| `GET /api/speedtest/server` | Server test button | Receives `{ ping_ms, jitter_ms, download_mbps, upload_mbps, rating, quality, status, timestamp }` |

---

## 12. Python Backend API & Frontend Data Interactions

All backend endpoints are served by the FastAPI application in `main.py` and 8 included routers under `routers/`. In development, Vite (`frontend/vite.config.ts`) proxies `/api`, `/media`, `/accounts`, and `/publish` to `http://localhost:10000`. In production, `main.py` serves `frontend/dist/index.html` (or `static/index.html` fallback) at `/`.

---

### 1. Core App, Health & Static Serving (`main.py`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /` | Serves the built React SPA (`frontend/dist/index.html`) or legacy `static/index.html` | Returns `FileResponse` HTML (`404` if missing) | Browser initial load |
| `GET /health` | Health check probe | `{ "status": "ok" }` | Deployment / monitoring health probe (not called by React UI) |
| Static `/assets`, `/static` | Serves compiled Vite assets and legacy static files | Static files | Loaded automatically by `index.html` |

---

### 2. Authentication & Database Status (`routers/auth_router.py`, prefix `/api/auth`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/auth/status` | Checks MongoDB connectivity and optionally resolves current session user from `Authorization: Bearer <token>` | Response: `{ db_connected: bool, user: User \| null }` | Called on app startup (`useAuthStore.checkDbStatus`) to drive the Header MongoDB status pill |
| `POST /api/auth/signup` | Registers a new user in MongoDB (`username` ≥ 3 chars, `password` ≥ 4 chars) and creates an active session token | Body: `{ username, email?, password, name?, full_name? }` → Response: `{ success, message, user, token }` (`503` if MongoDB offline, `400` if invalid/duplicate) | Called by `AuthModal` Sign Up form; stores `clipforge_token` in `localStorage` |
| `POST /api/auth/login` | Authenticates user credentials against MongoDB and issues a session token | Body: `{ username, password }` → Response: `{ success, message, user, token }` (`503` if MongoDB offline, `401` if invalid) | Called by `AuthModal` Log In form; stores `clipforge_token` in `localStorage` |
| `GET /api/auth/me` | Validates bearer token and returns the authenticated user profile | Header: `Authorization: Bearer <token>` → Response: `{ user }` (`401` if invalid/missing) | Called on app startup (`useAuthStore.initAuth`) to restore user session |
| `POST /api/auth/logout` | Revokes the active session token in MongoDB | Header: `Authorization: Bearer <token>` → Response: `{ success, message }` | Called by Header user dropdown `Log Out` button; clears `clipforge_token` |

---

### 3. Video Preview, Cache & YouTube Cookies (`main.py`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/youtube/cookies/status` | Inspects `cookies.txt`, env vars (`YOUTUBE_COOKIES`, `COOKIES_CONTENT`, `COOKIES_BASE64`, etc.), or `COOKIES_FROM_BROWSER` for YouTube bot-bypass readiness | Response: `{ configured, source, path, has_youtube_auth, cookie_count, message }` | Called when opening or refreshing `YouTubeCookiesModal` in `#accounts` |
| `POST /api/youtube/cookies` | Saves raw Netscape cookie text to `data/cookies.txt` (auto-prepending Netscape header if missing) | Body: `{ cookies: str }` → Response: `{ success, message, status }` (`400` if empty) | Called by `YouTubeCookiesModal` `Save & Activate Cookies` button |
| `GET /api/cache-check` | Checks if a YouTube URL or local `/media/downloads/` path already exists in `data/downloads` | Query: `url: str` → Response: `{ cached: bool, video_id, file }` | Called by `StudioView` after fetching a URL preview to display `Cached on Server` badge |
| `GET /api/preview` | Extracts video metadata via `yt-dlp` (cycling client chains to avoid bot checks) or resolves local download metadata if input is a local path | Query: `url: str` → Response: `{ title, channel, duration, duration_formatted, thumbnail, view_count, upload_date, video_id, ... }` | Called by `StudioView` `Fetch Info` / input blur; note `VideoMetadata` expects `views` while backend returns `view_count` (**Needs Manual Confirmation**) |

---

### 4. Video Slicing & Background Jobs (`main.py`)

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

### 5. Media Library, Serving & Storage Cleanup (`main.py`)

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

### 6. Social Accounts & OAuth (`routers/accounts_router.py`, prefix `/accounts`)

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

### 7. Publishing & Publish History (`routers/publish_router.py`, prefix `/publish`)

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

### 8. Direct Meta Publish Utility Router (`routers/meta_publish_router.py`, prefix `/api/v1/meta-publish`)

> **Frontend Usage Note**: None of these endpoints are called by the React frontend (`frontend/src/api/client.ts`); they are standalone API / setup endpoints driven by `.env` credentials (`config.py`).

| Method & Route | Function | Request / Response |
| :--- | :--- | :--- |
| `POST /api/v1/meta-publish/` | Publishes a clip directly using `.env` Meta settings to `instagram_reels`, `facebook_reels`, and/or `facebook_video` | Body: `MetaPublishRequest` → `MetaPublishResponse` |
| `POST /api/v1/meta-publish/auth/exchange-token` | Exchanges a short-lived Meta user token for a 60-day long-lived token | Query: `short_lived_token` → `{ long_lived_token, expires_in_seconds, next_step }` |
| `POST /api/v1/meta-publish/auth/page-token` | Fetches a never-expiring Page Access Token for a `page_id` | Query: `long_lived_user_token, page_id` → `{ page_access_token, expires, action_required }` |
| `GET /api/v1/meta-publish/auth/discover` | Lists Facebook Pages and linked Instagram accounts for a user token | Query: `user_token` → `{ pages, tip }` |

---

### 9. Auto-Scheduler (`routers/schedule_router.py`, prefix `/api/schedule`)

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

### 10. Subtitles & Transcription Engine (`routers/subtitles_router.py`, prefix `/api/subtitles`)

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

### 11. AI Viral Moments (`routers/viral_router.py`, prefix `/api/viral-moments`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/viral-moments/{video_id}` | Returns pre-computed `.viral_moments.json` from `data/transcripts/` if cached | Response: cached viral moments JSON (`404` if not cached) | Backend cache lookup (not called directly by React UI) |
| `POST /api/viral-moments/detect` | Resolves `source_file` or downloads `url` via `yt-dlp`, transcribes via Groq Whisper, and runs Llama 3.3 viral scoring (falling back to heuristic timeline detection on error) | Body: `{ url?, source_file?, max_moments, min_duration, max_duration }` → `{ video_id, video_title, source_file, duration, total_moments, moments[], has_groq_key, success }` | Called by `StudioView` (`Scan Viral Moments`) and `ViralMomentsView` (`Analyze & Detect Hooks`) |

---

### 12. Speed Test (`routers/speedtest_router.py`, prefix `/api/speedtest`)

| Method & Route | Function | Request / Response | Frontend Interaction |
| :--- | :--- | :--- | :--- |
| `GET /api/speedtest/ping` | Minimal RTT latency probe | `{ status: "ok", timestamp }` | Called ×4 by `SpeedTestView` in `Browser Device` mode |
| `GET /api/speedtest/download` | Streams `bytes` (100 KB–50 MB, default 5 MB) of zero bytes in 64 KB chunks with no-cache headers | Query: `bytes` → `StreamingResponse` (`application/octet-stream`) | Called by `SpeedTestView` (`bytes=6000000`) in `Browser Device` mode |
| `POST /api/speedtest/upload` | Consumes binary request stream and calculates client-to-server upload Mbps | Raw binary body → `{ status, received_bytes, duration_seconds, mbps }` | Called by `SpeedTestView` (2.5 MB payload) in `Browser Device` mode |
| `GET /api/speedtest/server` | Measures server-to-Cloudflare latency (3 pings), 10 MB download, and 3 MB upload, returning speed metrics and quality rating | Response: `{ ping_ms, jitter_ms, download_mbps, upload_mbps, rating, quality, status, timestamp }` | Called by `SpeedTestView` in `ClipForge Server` mode |

---

## 13. Enumeration Value & Status Code Dictionary

All enumerations, status strings, preset identifiers, and system constants below are extracted directly from the frontend (`frontend/src/types/index.ts`, `stores/`, components) and backend (`main.py`, `routers/`, `publisher/`, `services/`).

---

### 1. Navigation & View Modes

| Group | Value | Display / Meaning | Source |
| :--- | :--- | :--- | :--- |
| **App Views (`AppView`)** | `studio` | Slicing Studio main workspace | `App.tsx`, `Header.tsx` |
| | `jobs` | Background Jobs, Scheduled Posts & Audit Log | `App.tsx`, `Header.tsx` |
| | `library` | Media Library (Rendered Clips & Source Downloads) | `App.tsx`, `Header.tsx` |
| | `accounts` | Social Channel Hub | `App.tsx`, `Header.tsx` |
| | `subtitles` | Dedicated Subtitle & Caption Studio page | `App.tsx`, `Header.tsx` |
| | `viral` | Dedicated Opus AI Viral Moments page | `App.tsx`, `Header.tsx` |
| | `guide` | Dedicated Channel Setup & Auto-Connect Guide page | `App.tsx`, `Header.tsx` |
| | `speedtest` | Dedicated Internet & Server Speed Test page | `App.tsx`, `Header.tsx` |

---

### 2. Video Slicing & Processing Jobs

#### 2.1 Job Status (`Job.status`)

| Code | Category | Frontend Display / Behavior | Backend Origin |
| :--- | :--- | :--- | :--- |
| `queued` | Running | Shown as running; counted in header Job Queue badge; step 1 active | `main.py` (`create_job`) |
| `pending` | Running | Treated as running in filters and header badge | `types/index.ts` |
| `downloading` | Running | Amber badge (`Downloading`); step 2 active; shows `download_details` MB/%/speed | `main.py` (`process_job`) |
| `slicing` | Running | Treated as running; step 3 active | `types/index.ts`, `GlobalJobProgress.tsx` |
| `processing` | Running | Indigo badge (or `Clipping` if `stage === 'clipping'`); step 3 active | `main.py` (`process_job`) |
| `completed` | Terminal | Emerald badge; step 4 active; triggers library refresh & 15s auto-dismiss banner | `main.py` (`process_job`) |
| `failed` | Terminal | Rose badge; stops polling and displays error toast | `main.py` (`process_job`) |
| `error` | Terminal | Treated same as `failed` in frontend filters | `types/index.ts`, `useJobsStore.ts` |
| `cancelled` | Terminal | Rose badge; stops polling after user cancellation | `main.py` (`cancel_job_endpoint`) |

#### 2.2 Job Sub-Stage (`Job.stage`)

| Code | Meaning | Source |
| :--- | :--- | :--- |
| `downloading` | yt-dlp is downloading source video | `main.py` |
| `transcribing` | Groq Whisper is transcribing source audio once before clipping | `main.py` |
| `clipping` | FFmpeg workers are encoding vertical 9:16 clips | `main.py` |

#### 2.3 Slicing Modes & Framing Formats

| Group | Value (Frontend) | Value (Backend) | Business Meaning |
| :--- | :--- | :--- | :--- |
| **Slicing Mode** | `parts` | `fixed` | Sequential chronological slicing (Part 1, Part 2, ...) |
| | `viral` | `ai_viral` | AI Viral Moments mode using Groq Whisper + Llama 3.3 |
| **Framing Style** | `blur` | `blur` | 9:16 canvas with blurred background expansion + centered foreground |
| | `crop` | `crop` | Direct 9:16 center crop filling the frame |
| | `fit` | `black` | Original aspect ratio fitted inside 1080×1440 with black top/bottom bars |
| **Timeline Presets** | `30s` | `start=0, end=min(30, duration)` | First 30 seconds |
| | `60s` | `start=0, end=min(60, duration)` | First 60 seconds |
| | `3m` | `start=0, end=min(180, duration)` | First 3 minutes |
| | `full` | `start=0, end=duration` | Entire video duration |
| **Job Queue Filter** | `all` | — | Show all jobs |
| | `running` | — | `queued`, `pending`, `downloading`, `slicing`, `processing` |
| | `completed` | — | `completed` |
| | `error` | — | `error`, `failed`, `cancelled` |

---

### 3. Subtitles, Styling & Text Overlays

#### 3.1 Subtitle Burn Job Status (`SubtitleJob.status`)

| Code | Meaning | Source |
| :--- | :--- | :--- |
| `processing` | Single or folder-wide subtitle burn is actively rendering | `subtitles_router.py` |
| `completed` | Subtitle burn finished (`progress: 100`) | `subtitles_router.py` |
| `error` | Subtitle burn failed with error message | `subtitles_router.py` |
| `failed` | Treated as terminal failure in disk persistence check | `subtitles_router.py` |

#### 3.2 Group Clip Result Status (`SubtitleJob.results[].status`)

| Code | Meaning | Source |
| :--- | :--- | :--- |
| `success` | Clip subtitles mounted successfully | `subtitles_router.py` |
| `skipped` | Skipped because no speech cues or overlays were found | `subtitles_router.py` |
| `error` | Failed while rendering this specific clip | `subtitles_router.py` |

#### 3.3 Subtitle Style Presets (`STYLE_PRESETS`)

| Preset Key | Font | Size | Text Color | Highlight Color | Outline Color | Outline Width | Shadow | Uppercase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `hormozi` | `Arial Black` | `48` | `#FFFFFF` | `#FACC15` (Yellow) | `#000000` | `0.5` | `1.5` | `true` |
| `devin` | `Arial Black` | `48` | `#FFFFFF` | `#06B6D4` (Cyan) | `#000000` | `0.5` | `1.5` | `true` |
| `beast` | `Arial Black` | `50` | `#FFFFFF` | `#EF4444` (Red) | `#000000` | `0.75` | `1.5` | `true` |
| `neon` | `Arial Black` | `46` | `#22C55E` (Green) | `#EC4899` (Pink) | `#052e16` | `0.5` | `1.5` | `true` |
| `minimal` | `Arial` | `44` | `#FFFFFF` | `#93C5FD` (Soft Blue) | `#1E293B` | `0.4` | `1.0` | `false` |

#### 3.4 Subtitle Studio Tabs, Positions, Transforms & Export Formats

| Group | Value | Meaning |
| :--- | :--- | :--- |
| **Editor Tabs** | `bulk` | Bulk Find & Replace + Full Transcript/Caption Editor |
| | `cues` | One-by-One Cue Editor (timing, text, per-word highlights) |
| | `overlay` | Dynamic Text Overlay & Title Banner designer |
| **Subtitle Position Presets** | `top` | `20%` Y (`384px` of `1920`) |
| | `middle` | `50%` Y (`960px` of `1920`) |
| | `safe` | `83%` Y (`1594px` of `1920`) — Default |
| | `bottom` | `88%` Y (`1690px` of `1920`) |
| **Text Overlay Position Presets** | `top` | `10%` Y |
| | `safe_top` | `16%` Y |
| | `center` | `50%` Y |
| | `safe_bottom` | `80%` Y |
| | `bottom` | `88%` Y (defined in store; UI exposes 4 buttons: `top`, `safe_top`, `center`, `safe_bottom`) |
| **Overlay Alignment** | `left`, `center`, `right` | Horizontal text alignment on 9:16 frame |
| **Overlay Box Style** | `none` | Transparent background |
| | `box` | Rounded background box around text |
| | `banner` | Full-width background banner |
| **Overlay Font Family Options** | `Arial Black`, `Montserrat`, `Impact`, `Outfit`, `Arial` | Selectable fonts in Overlay tab |
| **Text Transform** | `none`, `uppercase`, `title` | Case transformation (`title` supported in backend `apply_text_transform`) |
| **Highlight Mode** | `active_word`, `voice_synced`, `static`, `disabled` | Word highlight mode in backend auto-sync/burn |
| **Subtitle Download Format** | `srt`, `ass` | SubRip (`.srt`) or Advanced SubStation Alpha (`.ass`) |
| **Translation Mode** | `hinglish`, `english` | Romanized Hindi (`hinglish`) or English translation (`english`) |

---

### 4. Social Accounts & OAuth

#### 4.1 Social Platforms (`Account.platform`)

| Code | UI Display Name | Default Capabilities |
| :--- | :--- | :--- |
| `youtube` | YouTube Shorts | OAuth 2.0 (`accounts/youtube/login`) or Manual Token; uploads Shorts via YouTube Data API v3 |
| `instagram` | Instagram Reels | Meta OAuth (`accounts/instagram/login`), 1-Click Meta Auto-Connect, Manual Token, `.env` sync |
| `facebook` | Facebook Reels / Pages | Discovered via Meta OAuth, 1-Click Meta Auto-Connect, Manual Token, `.env` sync |

#### 4.2 Account Connection Health & Cookies Status

| Group | Value | Meaning |
| :--- | :--- | :--- |
| **Health Status (`GET /accounts/{id}/test`)** | `ok` (`valid: true`) | Token validated (and refreshed for YouTube) |
| | `error` (`valid: false`) | Token invalid, expired, or account not found |
| **Cookies Source (`GET /api/youtube/cookies/status`)** | `none` | No cookies file or browser configured |
| | `file` | Loaded from `cookies.txt` (via env var, upload, or disk) |
| | `browser (<name>)` | Using `COOKIES_FROM_BROWSER` env var |
| | `error` | Error reading cookies file |

---

### 5. Publishing & Auto-Scheduling

#### 5.1 Single & Batch Publish Statuses

| Entity | Value | Meaning |
| :--- | :--- | :--- |
| **Single Publish Job (`PublishRecord.status`)** | `uploading` | Active upload across target channels |
| | `completed` | All targets succeeded (`published` also accepted in UI styling) |
| | `partial` | Some targets succeeded and some failed |
| | `failed` | All targets failed |
| **Batch Publish Job (`BatchPublishJob.status`)** | `running` | Sequential upload (Part 1 → Part N) in progress |
| | `paused_on_failure` | Halted at failed part `N` to preserve part order; remaining parts held |
| | `completed` | All clips in batch published |
| **Target Status (`PublishTargetStatus.status`)** | `queued` | Waiting in queue |
| | `uploading` | Actively uploading to platform |
| | `processing` | Platform processing (defined in `TargetStatus` model) |
| | `success` | Published with post URL |
| | `failed` | Failed with error details |
| | `held` | Held in batch mode because an earlier part failed |

#### 5.2 Meta Publish Service Enums (`services/models.py`, `/api/v1/meta-publish`)

| Enum | Values | Meaning |
| :--- | :--- | :--- |
| `PublishPlatform` | `instagram_reels`, `facebook_reels`, `facebook_video` | Target Meta format |
| `PublishStatus` | `pending`, `uploading`, `processing`, `published`, `failed` | Lifecycle of single Meta publish attempt |

#### 5.3 Scheduled Posts (`ScheduledPost.status`)

| Code | Meaning | Allowed UI Actions |
| :--- | :--- | :--- |
| `scheduled` | Waiting for `scheduled_time` | `Details`, `Edit Schedule`, `Publish Now`, `Cancel/Delete` |
| `publishing` | Dispatched by scheduler or `Publish Now` and awaiting completion | `Details`, `Delete` (Edit/Publish Now hidden) |
| `completed` | Published to targets (`published_urls` populated) | `Details`, `Delete` |
| `failed` | All targets failed during scheduled dispatch | `Details`, `Delete` |
| `cancelled` | Cancelled state (supported by backend query filter) | — |

#### 5.4 Privacy & Filter Values

| Group | Values | Notes |
| :--- | :--- | :--- |
| **YouTube / Schedule Privacy** | `public`, `private`, `unlisted` | Frontend `PublishModal` & `EditScheduleModal` default to `public` |
| **Schedule List Filter** | `all`, `scheduled`, `completed`, `failed` | Backend also supports `cancelled` |
| **Publish History Filter** | `all`, `youtube`, `instagram`, `facebook` | Filters audit log by target platform |

---

### 6. Library, Speed Test & Notifications

| Group | Values | Meaning |
| :--- | :--- | :--- |
| **Library Sub-Tabs** | `clips`, `downloads` | Rendered 9:16 Clips vs Source Downloads |
| **Media Clean Targets** | `downloads`, `clips`, `all` | Target for bulk media deletion (`DELETE /api/media/{target}`) |
| **Speed Test Mode** | `client`, `server` | Browser-to-ClipForge vs ClipForge-Server-to-Cloudflare |
| **Speed Test Stage** | `idle`, `ping`, `download`, `upload`, `completed` | Current measurement phase |
| **Server Speed Quality (`quality`)** | `excellent` (`≥50↓ / ≥20↑ Mbps`), `great` (`≥25↓ / ≥10↑`), `good` (`≥10↓ / ≥5↑`), `fair` (`>0`), `poor` (`0`) | Note: Client-side `getPublishingVerdict` uses `excellent`, `great`, `good`, `moderate` |
| **Toast Types** | `info`, `success`, `error`, `warning` | Visual severity styles in `ToastContainer` |

---

### 7. HTTP Error Status Codes Used by Backend

| HTTP Status | Meaning in ClipForge Studio |
| :--- | :--- |
| `200 OK` | Request succeeded |
| `400 Bad Request` | Invalid input (short username/password, invalid platform, empty cookies, empty cues/overlays, invalid schedule/batch retry state, invalid preview URL) |
| `401 Unauthorized` | Invalid login credentials or unauthenticated `/api/auth/me` request |
| `404 Not Found` | Missing job, clip, download file, folder, subtitle job, transcript, viral cache, account, publish record, or scheduled post |
| `500 Internal Server Error` | Unhandled processing, FFmpeg, yt-dlp, transcription, or OAuth error |
| `503 Service Unavailable` | Auth signup/login attempted while MongoDB is disconnected |

