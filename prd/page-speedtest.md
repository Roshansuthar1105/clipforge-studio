# Page PRD: Internet Speed & Video Bandwidth Test (`#speedtest`)

## 1. Page Functionality Overview
Measures either the user's browser-to-ClipForge connection or the ClipForge backend server's external connection to Cloudflare Edge CDN (ping, jitter, download Mbps, upload Mbps), assesses video processing/publishing readiness, and logs session test history.

---

## 2. Route & Entry Points
- **Hash Route**: `#speedtest`
- **Entry Points**:
  - Top Navigation Header → `Speed Test` pill button

---

## 3. Layout Areas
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

## 4. Field Inventory

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `testMode` | Toggle (`client` / `server`) | Yes | `client` | Selects whether to benchmark the user's browser-to-server link or the backend server's external internet link |

---

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `GET /api/speedtest/ping` | Browser test Stage 1 (×4) | Receives `{ status, timestamp }` for RTT latency |
| `GET /api/speedtest/download?bytes=6000000` | Browser test Stage 2 | Streams 6 MB binary zeros (`application/octet-stream`) |
| `POST /api/speedtest/upload` | Browser test Stage 3 | Sends 2.5 MB binary payload; receives `{ status, received_bytes, duration_seconds, mbps }` |
| `GET /api/speedtest/server` | Server test button | Receives `{ ping_ms, jitter_ms, download_mbps, upload_mbps, rating, quality, status, timestamp }` |
