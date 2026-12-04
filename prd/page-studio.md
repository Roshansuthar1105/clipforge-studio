# Page PRD: Slicing Studio (`#studio`)

## 1. Page Functionality Overview
Allows the user to load a YouTube video URL or a previously downloaded local video, choose between sequential chronological slicing or AI viral moment extraction, configure timeline boundaries and 9:16 vertical framing, and launch either a fast single-clip preview or a full background rendering job.

---

## 2. Route & Entry Points
- **Hash Route**: `#studio` (default landing view)
- **Entry Points**:
  - Top Navigation Header → `Studio` tab or ClipForge logo
  - Media Library (`#library`) → `Source Downloads` tab → `Slice in Studio` button on any downloaded video (automatically populates and loads that video's metadata)

---

## 3. Layout Areas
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

## 4. Field Inventory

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

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `GET /api/downloads` | Page mount / Refresh button | Receives `downloads[]` list with filename, title, size, duration |
| `GET /api/downloads/{filename}/info` | Local file selected or pasted | Receives local video metadata (`title`, `duration`, `thumbnail`, `source_file`) |
| `GET /api/preview?url=...` | `Fetch Info` / input blur for URL | Receives YouTube metadata (`title`, `channel`, `duration`, `thumbnail`) |
| `GET /api/cache-check?url=...` | After URL preview fetch | Receives `{ cached, file, video_id }` |
| `POST /api/viral-moments/detect` | `Scan Viral Moments` button | Sends `{ url / source_file, max_moments, min_duration, max_duration }`; receives `{ moments[] }` |
| `POST /api/jobs` | `Preview First Clip` or `Render All` | Sends `ClipRequest` parameters; receives `{ job_id, status, ... }` |
| `GET /api/jobs/{job_id}` | Polling every 1.5s after submit | Handled via global job tracker (`GlobalJobProgress`) |
