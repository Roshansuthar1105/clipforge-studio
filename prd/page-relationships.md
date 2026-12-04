# Page Navigation & Relationships (`page-relationships.md`)

ClipForge Studio uses client-side hash routing (`#<view>`) managed in `frontend/src/App.tsx`. There is no separate URL path router; all views render inside the shared application shell (`Header` + `GlobalJobProgress` + `<main>` + Modals + `ToastContainer`).

---

## 1. View & Route Inventory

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

## 2. Navigation Graph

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

## 3. Detailed Navigation Rules & Context Passing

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
