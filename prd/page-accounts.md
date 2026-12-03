# Page PRD: Social Channel Hub (`#accounts`)

## 1. Page Functionality Overview
Manages connected YouTube, Instagram, and Facebook publishing accounts via OAuth popups, 1-click Meta token discovery, manual token entry, `.env` syncing, connection health checks, and YouTube bot-bypass cookie configuration.

---

## 2. Route & Entry Points
- **Hash Route**: `#accounts`
- **Entry Points**:
  - Top Navigation Header → `Accounts` tab
  - Guide View (`#guide`) → `Back to Accounts` button or automatic redirect after 1-click Meta auto-connect

---

## 3. Layout Areas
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

## 4. Field Inventory

### 4.1 Manual Token Setup Modal (`ManualAccountModal.tsx`)

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `platform` | Select (`instagram` / `facebook` / `youtube`) | Yes | `instagram` | Target social platform |
| `name` | Text | Yes | `""` | Display alias / account or page name |
| `access_token` | Textarea | Yes | `""` | Page Access Token or OAuth token |
| `account_id` / `page_id` | Text | Yes (when `instagram` or `facebook`) | `""` | Instagram Business Account ID or Facebook Page ID |

> **Needs Manual Confirmation (Contract Mismatch)**:
> `ManualAccountModal.tsx` sends `{ platform, name, access_token, account_id, page_id }` to `POST /accounts/manual`, whereas backend `ManualAccountPayload` in `routers/accounts_router.py` expects `{ platform, alias, access_token, channel_id, refresh_token, avatar_url }` (`alias` is required without default). Submitting the Manual Token form in its current state will fail Pydantic validation (`422 Unprocessable Entity`) unless aligned.

### 4.2 YouTube Cookies & Bot Bypass Modal (`YouTubeCookiesModal.tsx`)

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| Current Status Box | Read-only Diagnostics | — | Fetched on open | Shows whether authenticated YouTube cookies are active (`has_youtube_auth`) and diagnostic message |
| `cookies.txt` File Picker | File Input (`.txt`) | No | — | Reads a local Netscape cookies file into the textarea |
| `cookiesText` | Textarea | Yes | `""` | Raw Netscape HTTP Cookie File text |

---

## 5. Interaction Logic (User Action → System Response)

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

## 6. API Dependencies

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
