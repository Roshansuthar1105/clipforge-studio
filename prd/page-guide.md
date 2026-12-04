# Page PRD: Social Channel Setup & Automation Guide (`#guide`)

## 1. Page Functionality Overview
Provides a 1-click Meta token auto-connector that discovers and links all managed Facebook Pages and Instagram Business accounts in a single step, alongside step-by-step setup documentation for Instagram Graph API, Facebook Pages, and YouTube Data API v3.

---

## 2. Route & Entry Points
- **Hash Route**: `#guide`
- **Entry Points**:
  - Social Channel Hub (`#accounts`) → `Setup Guide` button
  - Social Channel Hub (`#accounts`) → `1-Click Auto-Connect` button

---

## 3. Layout Areas
1. **Top Header / Breadcrumb Bar**:
   - `Back to Accounts` button
   - Title (`Social Channel Setup & Automation Guide`) and subtitle
2. **1-Click Automated Meta Connector Card**:
   - Link to external Meta Graph API Explorer (`https://developers.facebook.com/tools/explorer/`)
   - Token input bar (`Paste User Access Token (EAA...) here...`) and `Auto-Connect All` submit button
3. **Platform Documentation Tab Switcher**:
   - `Instagram Reels Guide`
   - `Facebook Pages Guide`
   - `YouTube Shorts Guide`
4. **Guide Content Card**:
   - Step-by-step instructions, required OAuth scopes (`instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`), and YouTube OAuth redirect URI reference (`http://localhost:10000/accounts/youtube/callback`).

---

## 4. Field Inventory

| Field Name | Type | Required | Default | Business Meaning |
| :--- | :--- | :--- | :--- | :--- |
| `autoToken` | Text Input | Yes | `""` | Meta User Access Token or Page Access Token (`EAA...`) used to auto-discover Pages and linked Instagram accounts |
| `activeTab` | Tab Selector (`instagram` / `facebook` / `youtube`) | Yes | `instagram` | Selects which platform setup guide is displayed |

---

## 5. Interaction Logic (User Action → System Response)

1. **1-Click Meta Auto-Connect**:
   - User pastes a Meta access token and clicks `Auto-Connect All` → System sends `POST /accounts/auto-connect-meta` with `{ access_token }` → Backend exchanges short-lived tokens for long-lived tokens where applicable, discovers all Facebook Pages and linked Instagram Business/Creator accounts, persists them, refreshes the accounts list, shows a toast summarizing how many Facebook Pages and Instagram accounts were linked, clears the input, and automatically navigates back to `#accounts`.
   - On failure (e.g., invalid token or no linked Business/Creator accounts) → Displays error toast and remains on `#guide`.
2. **Switch Documentation Tabs**:
   - User clicks `Instagram Reels Guide`, `Facebook Pages Guide`, or `YouTube Shorts Guide` → Displays the corresponding setup steps and required permissions.
3. **Return to Accounts**:
   - User clicks `Back to Accounts` → Navigates back to `#accounts`.

---

## 6. API Dependencies

| Method & Endpoint | Trigger | Data Sent / Received |
| :--- | :--- | :--- |
| `POST /accounts/auto-connect-meta` | Submit `Auto-Connect All` form | Sends `{ access_token }`; receives `{ success, total_connected, facebook_pages_count, instagram_accounts_count, accounts }` |
| `GET /accounts` | Triggered after successful auto-connect | Refreshes connected accounts store |
