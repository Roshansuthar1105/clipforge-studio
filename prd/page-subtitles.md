# Page PRD: Subtitle & Caption Studio (`#subtitles`)

## 1. Page Functionality Overview
Provides a dedicated full-screen workspace to preview a 9:16 vertical clip with real-time animated word-by-word subtitles and custom text banners, convert speech to Hinglish or English, edit timings and word highlights, export `.srt`/`.ass` subtitle files, and burn subtitles or text overlays permanently into a single clip or an entire folder of reels.

---

## 2. Route & Entry Points
- **Hash Route**: `#subtitles`
- **Entry Points**:
  - Media Library (`#library`) → Clip Card → Subtitles icon (single-clip mode)
  - Media Library (`#library`) → Folder Header → `Mount Subtitles` button (batch group mode)
  - Phone Player Modal → `Edit Subtitles` button (single-clip mode)
  - Direct refresh on `#subtitles` restores the last selected clip from `sessionStorage` (`clipforge_active_subtitle_clip`) if present; otherwise displays a `No Reel Selected` empty state with an `Open Media Library` button.

---

## 3. Layout Areas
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

## 4. Field Inventory

### 4.1 Subtitle Styling & Caption Fields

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

### 4.2 Add Text on Video (Overlay) Fields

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

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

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
