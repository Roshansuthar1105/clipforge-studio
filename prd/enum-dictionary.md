# Enumeration Value & Status Code Dictionary (`enum-dictionary.md`)

All enumerations, status strings, preset identifiers, and system constants below are extracted directly from the frontend (`frontend/src/types/index.ts`, `stores/`, components) and backend (`main.py`, `routers/`, `publisher/`, `services/`).

---

## 1. Navigation & View Modes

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

## 2. Video Slicing & Processing Jobs

### 2.1 Job Status (`Job.status`)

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

### 2.2 Job Sub-Stage (`Job.stage`)

| Code | Meaning | Source |
| :--- | :--- | :--- |
| `downloading` | yt-dlp is downloading source video | `main.py` |
| `transcribing` | Groq Whisper is transcribing source audio once before clipping | `main.py` |
| `clipping` | FFmpeg workers are encoding vertical 9:16 clips | `main.py` |

### 2.3 Slicing Modes & Framing Formats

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

## 3. Subtitles, Styling & Text Overlays

### 3.1 Subtitle Burn Job Status (`SubtitleJob.status`)

| Code | Meaning | Source |
| :--- | :--- | :--- |
| `processing` | Single or folder-wide subtitle burn is actively rendering | `subtitles_router.py` |
| `completed` | Subtitle burn finished (`progress: 100`) | `subtitles_router.py` |
| `error` | Subtitle burn failed with error message | `subtitles_router.py` |
| `failed` | Treated as terminal failure in disk persistence check | `subtitles_router.py` |

### 3.2 Group Clip Result Status (`SubtitleJob.results[].status`)

| Code | Meaning | Source |
| :--- | :--- | :--- |
| `success` | Clip subtitles mounted successfully | `subtitles_router.py` |
| `skipped` | Skipped because no speech cues or overlays were found | `subtitles_router.py` |
| `error` | Failed while rendering this specific clip | `subtitles_router.py` |

### 3.3 Subtitle Style Presets (`STYLE_PRESETS`)

| Preset Key | Font | Size | Text Color | Highlight Color | Outline Color | Outline Width | Shadow | Uppercase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `hormozi` | `Arial Black` | `48` | `#FFFFFF` | `#FACC15` (Yellow) | `#000000` | `0.5` | `1.5` | `true` |
| `devin` | `Arial Black` | `48` | `#FFFFFF` | `#06B6D4` (Cyan) | `#000000` | `0.5` | `1.5` | `true` |
| `beast` | `Arial Black` | `50` | `#FFFFFF` | `#EF4444` (Red) | `#000000` | `0.75` | `1.5` | `true` |
| `neon` | `Arial Black` | `46` | `#22C55E` (Green) | `#EC4899` (Pink) | `#052e16` | `0.5` | `1.5` | `true` |
| `minimal` | `Arial` | `44` | `#FFFFFF` | `#93C5FD` (Soft Blue) | `#1E293B` | `0.4` | `1.0` | `false` |

### 3.4 Subtitle Studio Tabs, Positions, Transforms & Export Formats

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

## 4. Social Accounts & OAuth

### 4.1 Social Platforms (`Account.platform`)

| Code | UI Display Name | Default Capabilities |
| :--- | :--- | :--- |
| `youtube` | YouTube Shorts | OAuth 2.0 (`accounts/youtube/login`) or Manual Token; uploads Shorts via YouTube Data API v3 |
| `instagram` | Instagram Reels | Meta OAuth (`accounts/instagram/login`), 1-Click Meta Auto-Connect, Manual Token, `.env` sync |
| `facebook` | Facebook Reels / Pages | Discovered via Meta OAuth, 1-Click Meta Auto-Connect, Manual Token, `.env` sync |

### 4.2 Account Connection Health & Cookies Status

| Group | Value | Meaning |
| :--- | :--- | :--- |
| **Health Status (`GET /accounts/{id}/test`)** | `ok` (`valid: true`) | Token validated (and refreshed for YouTube) |
| | `error` (`valid: false`) | Token invalid, expired, or account not found |
| **Cookies Source (`GET /api/youtube/cookies/status`)** | `none` | No cookies file or browser configured |
| | `file` | Loaded from `cookies.txt` (via env var, upload, or disk) |
| | `browser (<name>)` | Using `COOKIES_FROM_BROWSER` env var |
| | `error` | Error reading cookies file |

---

## 5. Publishing & Auto-Scheduling

### 5.1 Single & Batch Publish Statuses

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

### 5.2 Meta Publish Service Enums (`services/models.py`, `/api/v1/meta-publish`)

| Enum | Values | Meaning |
| :--- | :--- | :--- |
| `PublishPlatform` | `instagram_reels`, `facebook_reels`, `facebook_video` | Target Meta format |
| `PublishStatus` | `pending`, `uploading`, `processing`, `published`, `failed` | Lifecycle of single Meta publish attempt |

### 5.3 Scheduled Posts (`ScheduledPost.status`)

| Code | Meaning | Allowed UI Actions |
| :--- | :--- | :--- |
| `scheduled` | Waiting for `scheduled_time` | `Details`, `Edit Schedule`, `Publish Now`, `Cancel/Delete` |
| `publishing` | Dispatched by scheduler or `Publish Now` and awaiting completion | `Details`, `Delete` (Edit/Publish Now hidden) |
| `completed` | Published to targets (`published_urls` populated) | `Details`, `Delete` |
| `failed` | All targets failed during scheduled dispatch | `Details`, `Delete` |
| `cancelled` | Cancelled state (supported by backend query filter) | — |

### 5.4 Privacy & Filter Values

| Group | Values | Notes |
| :--- | :--- | :--- |
| **YouTube / Schedule Privacy** | `public`, `private`, `unlisted` | Frontend `PublishModal` & `EditScheduleModal` default to `public` |
| **Schedule List Filter** | `all`, `scheduled`, `completed`, `failed` | Backend also supports `cancelled` |
| **Publish History Filter** | `all`, `youtube`, `instagram`, `facebook` | Filters audit log by target platform |

---

## 6. Library, Speed Test & Notifications

| Group | Values | Meaning |
| :--- | :--- | :--- |
| **Library Sub-Tabs** | `clips`, `downloads` | Rendered 9:16 Clips vs Source Downloads |
| **Media Clean Targets** | `downloads`, `clips`, `all` | Target for bulk media deletion (`DELETE /api/media/{target}`) |
| **Speed Test Mode** | `client`, `server` | Browser-to-ClipForge vs ClipForge-Server-to-Cloudflare |
| **Speed Test Stage** | `idle`, `ping`, `download`, `upload`, `completed` | Current measurement phase |
| **Server Speed Quality (`quality`)** | `excellent` (`≥50↓ / ≥20↑ Mbps`), `great` (`≥25↓ / ≥10↑`), `good` (`≥10↓ / ≥5↑`), `fair` (`>0`), `poor` (`0`) | Note: Client-side `getPublishingVerdict` uses `excellent`, `great`, `good`, `moderate` |
| **Toast Types** | `info`, `success`, `error`, `warning` | Visual severity styles in `ToastContainer` |

---

## 7. HTTP Error Status Codes Used by Backend

| HTTP Status | Meaning in ClipForge Studio |
| :--- | :--- |
| `200 OK` | Request succeeded |
| `400 Bad Request` | Invalid input (short username/password, invalid platform, empty cookies, empty cues/overlays, invalid schedule/batch retry state, invalid preview URL) |
| `401 Unauthorized` | Invalid login credentials or unauthenticated `/api/auth/me` request |
| `404 Not Found` | Missing job, clip, download file, folder, subtitle job, transcript, viral cache, account, publish record, or scheduled post |
| `500 Internal Server Error` | Unhandled processing, FFmpeg, yt-dlp, transcription, or OAuth error |
| `503 Service Unavailable` | Auth signup/login attempted while MongoDB is disconnected |
