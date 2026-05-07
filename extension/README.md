# VoraStyle Clipper — Chrome Extension (MV3)

A browser extension for the VoraStyle Creative Curation Collective. Clip any product image from the web straight into your VoraStyle library — same idea as the original Polyvore clipper, modernised for Chromium MV3.

> **Status:** Working draft (v0.1.0). Loads as an unpacked extension in Chrome / Edge / Brave / Arc. Safari port follows the same MV3 manifest with minor wrapping (see ARCHITECTURE.md).

## Features

- **Right-click any image** on any website → *Clip image to VoraStyle*.
- **Right-click anywhere** on a product page → *Clip this page to VoraStyle* (uses og:image + page metadata, falls back to server-side clipper).
- **Floating "+ Clip to VoraStyle" button** on every page (content script) — picks the largest image automatically.
- **Toolbar popup** for sign-in (stores JWT in `chrome.storage.local`), one-click "Clip current page", deep-link to library.
- Desktop **notifications** on success / failure.

## Install (Developer mode)

1. Visit `chrome://extensions/`.
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked**, select the `/app/extension/` folder.
4. Pin the extension; click the icon → enter your VoraStyle email + password.
5. (Optional) Override the API base URL if running locally.

The extension is wired by default to `https://curate-collective.preview.emergentagent.com`. Change the URL in the popup to point at any other VoraStyle deployment.

## How it talks to the backend

| User action | Endpoint | Auth |
|---|---|---|
| Popup sign-in | `POST /api/auth/login` → stores `token` in `chrome.storage.local` as `vs_token` | none |
| Right-click image / floating-button / popup "Clip current page" | `POST /api/products/clip-image` | `Authorization: Bearer ${vs_token}` |
| Right-click page (no og:image found) | `POST /api/products/clip` (server-side scrape) | `Authorization: Bearer ${vs_token}` |
| Popup "Open library" | Opens `${api}/products` in a new tab | session cookie or token (already in browser) |

`/api/products/clip-image` is the new endpoint built specifically for the extension — it accepts the image URL, the page URL, and any metadata the content script could extract (og:title, og:site_name, og:price), and stores a product record in the user's library tagged `via: "extension"`.

## Files

| File | Purpose |
|---|---|
| `manifest.json` | MV3 manifest. Permissions: `contextMenus, storage, activeTab, scripting, notifications`. Host permissions: `<all_urls>`. |
| `background.js` | Service worker. Registers context menus on install, handles clicks, fetches metadata via `chrome.scripting.executeScript`, calls the backend, fires notifications. |
| `content.js` | Injected into every page. Renders a Shadow-DOM floating "+ Clip to VoraStyle" button + inline toast. Picks the best image from the page. |
| `popup.html` / `popup.css` / `popup.js` | Toolbar popup — sign-in form, signed-in dashboard, "Clip current page", deep-link to library. |
| `icons/` | 16 / 32 / 48 / 128 px PNG icons (black square, red accent, white V). Replace with the official VoraStyle mark when ready. |

## Storage keys (per-user, per-browser)

- `vs_api` — API base URL (default `https://curate-collective.preview.emergentagent.com`).
- `vs_token` — JWT access token from `/api/auth/login`.
- `vs_user` — last known user object (`{id, username, plan, …}`).

## Privacy notes

- The extension reads page metadata and the user's right-clicked image **only when the user explicitly triggers a clip**.
- It does **not** track browsing or send analytics.
- All traffic goes directly to the configured VoraStyle API base URL.

## Roadmap

- Per-clip category picker (fashion / interior) in the right-click flow.
- Preview thumbnail before submit (small overlay near the cursor).
- Auto-detect schema.org/Product markup for richer metadata.
- Drag-an-image-onto-the-icon clip mode.
- Safari port via `safari-web-extension-converter`.
- Firefox port (manifest is already MV3-compatible, with the `browser_specific_settings` shim added at packaging time).

See `ARCHITECTURE.md` for the technical design.
