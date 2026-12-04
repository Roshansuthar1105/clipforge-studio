# Page PRD: Job Queue, Scheduled Posts & Publish Audit Log (`#jobs`)

## 1. Page Functionality Overview
Provides a centralized operations center with three sub-tabs to monitor background video slicing and subtitle mounting jobs, manage upcoming and completed scheduled auto-publish posts, and inspect the historical social media publish audit log.

---

## 2. Route & Entry Points
- **Hash Route**: `#jobs`
- **Entry Points**:
  - Top Navigation Header → `Job Queue` tab
  - Redirected automatically after slicing viral reels from `#viral` (`Create Reel` / `Create All Viral Reels`)

---

## 3. Layout Areas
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
5. **Associated Modals** (documented in [global-shell-and-modals.md](global-shell-and-modals.md)):
   - `PublishDetailsModal` (opened via `Details` on Scheduled Posts or Audit Log)
   - `EditScheduleModal` (opened via `Edit Schedule` on pending Scheduled Posts)

---

## 4. Field Inventory

| Field / Control Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `activeTab` | Sub-Tab (`jobs` / `scheduled` / `history`) | Yes | `jobs` | Switches between Background Jobs, Scheduled Posts, and Publish Audit Log |
| `activeJobFilter` | Filter Pill (`all` / `running` / `completed` / `error`) | Yes | `all` | Filters background slicing jobs client-side by status category |
| `scheduleFilter` | Filter Pill (`all` / `scheduled` / `completed` / `failed`) | Yes | `all` | Queries backend scheduled posts filtered by status |
| `activePublishFilter` | Filter Pill (`all` / `youtube` / `instagram` / `facebook`) | Yes | `all` | Filters publish audit log client-side by target platform |

---

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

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
