# VoraStyle Clipper — Architecture

> Goal: a frictionless one-click clipper that turns any product on the web into a tile in the user's VoraStyle library — equivalent to the original Polyvore clipper, modernised for Manifest V3 + Safari Web Extensions.

## High-level flow

```
                     ┌──────────────────────────────┐
                     │  Web page (any retailer)     │
                     │  • <img> elements            │
                     │  • <meta property="og:*">    │
                     │  • schema.org/Product JSON   │
                     └──────┬──────────────────┬────┘
                            │ right-click       │ floating "+" button
                            ▼                   ▼
        ┌──────────────────────────────┐   ┌──────────────────────────┐
        │ background.js (service       │   │ content.js (injected)    │
        │  worker, MV3)                │   │  • picks best image      │
        │  • contextMenus.onClicked    │   │  • shows shadow-DOM toast│
        │  • scripting.executeScript   │   │  • sends VS_CLIP_IMAGE   │
        │    → page metadata           │   │    msg to background     │
        └──────┬───────────────────────┘   └──────────┬───────────────┘
               │                                      │
               └────────────► fetch ◄─────────────────┘
                                 │
                                 ▼
              ┌───────────────────────────────────────┐
              │  VoraStyle backend (FastAPI)           │
              │  POST /api/products/clip-image        │
              │  POST /api/products/clip   (fallback) │
              │  Auth: Bearer <vs_token>              │
              └──────────┬────────────────────────────┘
                         │ insert
                         ▼
              ┌───────────────────────────────────────┐
              │  MongoDB `products` collection         │
              │  { id, image_url, source_url, title,  │
              │    brand, price, category, via:       │
              │    "extension", added_by, created_at }│
              └───────────────────────────────────────┘
                         │
                         ▼
              ┌───────────────────────────────────────┐
              │  React app `/products` library, also  │
              │  available in `/editor` items panel.  │
              └───────────────────────────────────────┘
```

## Components

### 1. `manifest.json` (MV3)
- `manifest_version: 3` — required for new Chrome / Edge / Brave / Arc submissions.
- Permissions: `contextMenus`, `storage`, `activeTab`, `scripting`, `notifications`.
- `host_permissions: ["<all_urls>"]` so the content script + executeScript can read `og:*` and `<img>` from any retailer page.
- Service worker (`background.js`) instead of legacy event pages.
- Single content script injected at `document_idle` to avoid layout-shift races.

### 2. `background.js` (service worker)
- On install registers two context menus: `vs-clip-image` (image-only) and `vs-clip-page` (page/selection/link).
- On menu click:
  1. Calls `chrome.scripting.executeScript` to read `og:title`, `og:site_name`, `og:price`, `og:image` from the page.
  2. POSTs `/api/products/clip-image` with `{image_url, source_url, title, brand, price, category}`.
  3. Falls back to server-side `/api/products/clip` if the page has no `og:image` and the user clicked "Clip this page".
  4. Fires a desktop notification on success/failure.
- Listens for `chrome.runtime.onMessage` so popup + content can trigger clips programmatically.

### 3. `content.js`
- Injects a floating Shadow-DOM button at `document.documentElement` level (immune to host-page CSS).
- Picks the largest `<img>` (or `og:image`) as the best candidate.
- Sends `{type:"VS_CLIP_IMAGE", payload:{...}}` to the background worker.
- Shows an inline toast with the result.

### 4. `popup.html / popup.js`
- Two states driven from `chrome.storage.local`:
  - **Signed out**: API base URL + email + password → calls `/api/auth/login`, stores `vs_token` + `vs_user`.
  - **Signed in**: shows `@username`, exposes "Clip current page", "Open library", "Sign out".
- Validates session with `GET /api/auth/me`. If 401, falls back to cached `vs_user` until next login.

### 5. Backend additions

A new endpoint `POST /api/products/clip-image` (already shipped in `/app/backend/server.py`):

```python
class ClipImageIn(BaseModel):
    image_url: str
    source_url: Optional[str] = ""
    title: Optional[str] = ""
    brand: Optional[str] = ""
    price: Optional[str] = ""
    category: Optional[str] = "fashion"

@api_router.post("/products/clip-image")
async def clip_image(body: ClipImageIn, user: dict = Depends(get_current_user)):
    # Validates http(s) image URL, sanitises strings, persists with via:"extension"
    ...
```

The extension uses **Bearer-token auth** (not cookies) because cross-origin cookies from a content script are blocked by SameSite policies.

## Auth model

| Surface | Token storage | Sent as |
|---|---|---|
| React webapp | `localStorage["moodly_token"]` (and httpOnly cookie set by backend) | Cookie `access_token` + `Authorization: Bearer` |
| Browser extension | `chrome.storage.local["vs_token"]` | `Authorization: Bearer` |

The backend's `get_current_user` already prefers cookie, then falls back to `Authorization: Bearer` — so the extension Just Works™ without backend changes.

## Browser support matrix

| Browser | Status | Notes |
|---|---|---|
| Chrome / Brave / Arc / Edge / Opera | ✅ Works as-is via `chrome.*` namespace | Pinned in toolbar |
| Firefox | ⚙️ Drop-in with `browser_specific_settings` block + `browser` namespace polyfill | MV3 GA in FF 109+ |
| Safari (macOS / iOS 17+) | ⚙️ Wrap with `safari-web-extension-converter` (Xcode tool). Same source. | App Store distribution |

## Future-proofing

- **Image proxying**: today the canvas displays the original retailer URL. If retailers start blocking hotlinking, add `POST /api/products/clip-image-binary` that accepts a base64 payload from the extension and stores in Emergent object storage.
- **Auto-cutout on clip**: trigger `/api/images/remove-bg` immediately after a successful clip so cutouts land in the library automatically. Toggle in popup.
- **Schema.org enrichment**: extend `executeScript` to parse `<script type="application/ld+json">` for `Product`/`Offer` types (gets exact name, brand, price, currency, availability).
- **OAuth via Emergent Google Auth**: replace email+password popup with a one-click Google sign-in pulling the same JWT.
- **Bulk clip**: select multiple images on a Pinterest / look-book page and clip them all in one request (`POST /api/products/clip-image-batch`).

## Threat model (brief)

- **XSS via host page content** — content script uses Shadow DOM and never injects untrusted markup; messages to background are typed.
- **Token theft via malicious page** — `vs_token` is in `chrome.storage.local`, isolated from page JS context (extension-only).
- **API abuse** — clip endpoints require auth and could be rate-limited per-user (TODO before public launch).
