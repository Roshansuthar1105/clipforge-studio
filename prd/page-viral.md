# Page PRD: Opus AI Viral Moments Engine (`#viral`)

## 1. Page Functionality Overview
Analyzes a selected downloaded source video or YouTube URL using Whisper transcription and Llama 3.3 virality scoring to identify high-retention moments, display ranked hook cards, and dispatch single or batch 9:16 viral reel slicing jobs.

---

## 2. Route & Entry Points
- **Hash Route**: `#viral`
- **Entry Points**:
  - Media Library (`#library`) → `Source Downloads` tab → `Detect Viral Moments` button (passes `sourceFile`)
- **Note on Direct Navigation**: Navigating directly to `#viral` without coming from Library leaves `sourceFile` and `sourceUrl` undefined, showing `"No video loaded — click Back to choose a video in Library or Studio"`.

---

## 3. Layout Areas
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

## 4. Field Inventory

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

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `POST /api/viral-moments/detect` | `Analyze & Detect Hooks` button | Sends `{ url, source_file, max_moments: 6, min_duration: 30, max_duration: 65 }`; receives `{ moments[], video_title, duration }` |
| `POST /api/jobs` | `Create Reel` or `Create All` button | Sends `{ url, source_file, slicing_mode: 'ai_viral', moments, prepend_hook, burn_subtitles }`; receives `{ job_id }` |
