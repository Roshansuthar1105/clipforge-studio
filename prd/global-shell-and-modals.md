# Global Shell, Persistent Banners & Shared Modals (`global-shell-and-modals.md`)

## 1. Overview
The persistent application shell wraps all 8 views with a sticky top navigation header, live background task progress banners, floating toast alerts, and global dialog modals for authentication, video playback, social publishing, and schedule editing.

---

## 2. Persistent Layout Areas

### 2.1 Top Navigation Header (`Header.tsx`)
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

### 2.2 Global Active Job Progress Banners (`GlobalJobProgress.tsx`)
Displayed immediately below the header whenever at least one background operation is active (or recently completed within 15 seconds):
1. **Video Processing Job Banner**: Shows status badge (`Downloading`, `Clipping`, or job status), `Clip X/Y` counter, stage message, overall `%` and step `%`, dual progress bars (current clip or source download + overall), 4-step stepper (`1. Queue` → `2. Download` → `3. Slice Reels` → `4. Ready`), `Cancel` button (while running) or `Dismiss` button (when completed), and close (`X`) button. Auto-dismisses 15s after completion.
2. **Subtitle Mounting Engine Banner**: Shows `Mounting Subtitles` / `Completed` badge, `Reel X/Y` counter (for folder batch jobs), stage message, dual progress bars, and `X` dismiss button. Auto-dismisses 15s after completion.
3. **Social Media Publishing Banner**: Shows `Publishing...` / `Batch Posting` / `Completed` badge, `File X/Y` counter (for batch publishing), stage message, dual progress bars, destination channel pills with live status dot, percentage, and external link icon once published. Auto-dismisses 15s after completion.

### 2.3 Floating Toast Notifications (`ToastContainer.tsx`)
- Bottom-right overlay stack displaying `info`, `success`, `error`, and `warning` messages. Each toast auto-closes after 4.5 seconds or when the user clicks `X`.

---

## 3. Shared Dialog Modals

### 3.1 Authentication Modal (`AuthModal.tsx`)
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

### 3.2 Phone Player Modal (`PhonePlayerModal.tsx`)
Triggered by clicking the play overlay on any clip card in `LibraryView`.

- **Layout**: 9:16 smartphone mockup frame with Dynamic Island notch, HTML5 video player (`controls`, `autoPlay`, `loop`), live unburned text overlay and animated subtitle cue preview (hidden if clip already has burned-in subtitles `has_subtitles === true`), and bottom action bar (`Edit Subtitles`, `Publish`, `Download MP4`).
- **API Dependency**: `GET /api/subtitles/clips/{clipName}/subtitles` on open to fetch cues, styles, overlays, and `has_subtitles` flag.
- **Interaction Logic**:
  - User clicks `Edit Subtitles` → Closes modal and opens `#subtitles` for that clip.
  - User clicks `Publish` → Closes modal and opens `PublishModal` with that clip pre-selected.
  - User clicks Download icon → Downloads MP4 directly from clip URL.

---

### 3.3 Publish / Schedule Reel Modal (`PublishModal.tsx`)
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

### 3.4 Publish Details Modal (`PublishDetailsModal.tsx`)
Triggered by clicking `Details` on any Scheduled Post or Publish Audit Log item in `JobsView`.

- **Displayed Content**: Overall status badge, Job ID or Schedule ID, Post Title, Caption & Hashtags, Clip Filename, Start/Schedule/Completion timestamps, list of destination channels with per-channel status badge, stage message, progress bar (if uploading), error callout, external `Open Reel / Short` link + `Copy` link button, and a collapsible `Technical Diagnostic Metadata (JSON)` viewer.

---

### 3.5 Edit Schedule Modal (`EditScheduleModal.tsx`)
Triggered by clicking `Edit Schedule` on a `scheduled` post in `JobsView`.

| Field Name | Type | Required | Business Meaning |
| :--- | :--- | :--- | :--- |
| `scheduledTime` | `datetime-local` | Yes | Updated local date/time for auto-publishing |
| `title` | Text | Yes | Updated post title |
| `caption` | Textarea | No | Updated caption and hashtags |
| `selectedAccountIds` | Multi-select Cards | No (if empty, keeps existing targets) | Updated target social accounts |

- **Interaction Logic**: User submits `Save Changes` → Calls `PUT /api/schedule/{schedule_id}` → Closes modal, shows confirmation toast, and reloads scheduled posts. (Note: `privacy` state is preserved from the existing post and passed through, though no privacy dropdown is rendered in the form.)

---

## 4. API Dependencies (Global Shell & Shared Modals)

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
