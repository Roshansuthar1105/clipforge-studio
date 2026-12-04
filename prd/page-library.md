# Page PRD: Media Library (`#library`)

## 1. Page Functionality Overview
Allows the user to browse, search, preview, download, subtitle-edit, publish, and delete all rendered 9:16 video clips (grouped by source video folder) as well as cached full-length downloaded source videos, while monitoring and reclaiming disk storage.

---

## 2. Route & Entry Points
- **Hash Route**: `#library`
- **Entry Points**:
  - Top Navigation Header → `Library` tab
  - Top Navigation Header → Storage Meter pill (`X MB` / `Storage`)
  - Subtitle Studio (`#subtitles`) → `Back` or `Open Media Library`

---

## 3. Layout Areas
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

## 4. Field Inventory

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

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

| Method & Endpoint | Trigger | Purpose |
| :--- | :--- | :--- |
| `GET /api/clips` | Page mount / refresh event | Fetch all rendered clips and folder groupings |
| `GET /api/downloads` | Page mount / refresh event | Fetch all cached downloaded source videos |
| `GET /api/media/storage` | After loading library data | Update used disk space (MB) and free disk space (GB) |
| `DELETE /api/media/clips?filename=...` | Delete clip button | Delete single clip and its sidecar metadata/subtitles/thumbnail |
| `DELETE /api/media/clips/folder?folder_path=...` | Delete folder button | Delete an entire clip folder and all files inside |
| `DELETE /api/media/downloads?filename=...` | Delete download button | Delete single cached source video |
| `DELETE /api/media/{target}` | `Clean Sources` / `Clean Clips` | Bulk clean `downloads` or `clips` (note `clips` expects `confirm_all=true` on backend) |
