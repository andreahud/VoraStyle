# VoraStyle — Creative Curation Collective

## Original Problem
Build a fashion + interior design mood-board platform identical to the former Polyvore.com. Drag-and-drop canvas editor for sets, product database/web clipper, social network, monthly subscription mock.

Subsequent pivots: free-to-use + tip jar; modernised Polyvore UI (slim header, mosaic feed, floating editor toolbar); rebrand to **VoraStyle — Creative Curation Collective**; AI background-removal + flip controls; massive product library expansion; browser-extension architecture.

## Architecture
- **Backend**: FastAPI + MongoDB (motor), JWT auth (cookie + Bearer), Emergent object storage, rembg/u2netp (offline AI cutouts), DummyJSON product seeder.
- **Frontend**: React 19 + Tailwind + shadcn/ui, BrowserRouter, AuthContext.
- **Browser extension** (`/app/extension/`): Manifest V3, service worker (background.js), content script with Shadow-DOM clipper button, popup with sign-in.
- **Design**: Editorial high-fashion → modernised Polyvore. Playfair Display headings + Outfit body + JetBrains Mono micro-type. Sharp 1px borders, white/black/red palette.

## Brand
- Name: **VoraStyle**
- Tagline: **Creative Curation Collective**
- Domain colors: `#1A1A1A` / `#FFFFFF` / `#E03C31` (red accent)

## Implemented (Feb 2026)
- JWT auth (register/login/logout/me) with httpOnly cookies + Bearer token fallback for tools/extension. **Bearer takes priority over cookie** so an active admin tab is never silently re-auth'd if a different account registers in the same tab.
- Product library with search + category filter; **138+ products** (61 hand-seeded + 77 from public DummyJSON API across 13 subcategories).
- `GET /api/products?mine=true` — filters to the signed-in user's own clips/uploads (My Library view).
- `/api/products/clip` — server-side scrape (og:image/title/price/JSON-LD Product schema/largest-img fallback). Sends a real Chrome User-Agent + Accept-Language so retailer bot-walls don't trigger. JS-only retailers (Talbots, Zara, Nordstrom…) return a clear error pointing the user to the browser extension instead.
- `/api/products/clip-image` — direct image clip endpoint used by the browser extension; tagged `via:"extension"`.
- `/api/products/upload` — multipart upload via Emergent object storage.
- `/api/images/remove-bg` — AI background removal (rembg + u2netp local model, no third-party key).
- Sets CRUD with canvas items (x/y/w/h/rotation/z_index/flipped_x/flipped_y).
- Drag-and-drop canvas editor: items panel on **right**, floating contextual toolbar (Remove BG, Flip H, Flip V, Rotate, Front, Back, Delete), keyboard delete, in-place resize.
- Set detail page with proportional canvas render, likes, comments.
- Discover feed with category filter + search + 4-col Polyvore-style mosaic grid.
- Profile pages with follow/unfollow.
- Support / Tip Jar page (`/support`) — replaces Pricing as the monetisation model. 4 tip tiers + custom amount + Atelier membership placeholder.
- Donations endpoint (`POST /api/donations`, `GET /api/donations/stats`) — mock, ready for Stripe later.
- Pricing endpoint slimmed to Free + Atelier (placeholder, not gating any feature).
- 6 hand-curated demo sets seeded.
- **Clipper page (`/clipper`)** — full extension docs in-app: hero with mock browser context-menu, 3 ways to clip, MV3 architecture + actual JS code, API reference, browser support matrix, privacy.
- Browser extension drafted at `/app/extension/`: `manifest.json` (MV3) + `background.js` + `content.js` (Shadow-DOM injected button) + `popup.html|css|js` + 4 PNG icons + `README.md` + `ARCHITECTURE.md`. DEFAULT_API now points to `https://vorastyle.com`.
- **Admin Console** (`/admin`): stats / users / sets tabs. Roles: user / curator / admin. Per-user **Curator + Admin promote** buttons + bulk-delete checkboxes (`POST /api/admin/users/bulk-delete`). Self-row protected. Cascade-deletes sets/likes/comments/follows.
- **Global Footer** (`/app/frontend/src/components/Footer.jsx`) on every page: VoraStyle brand, tagline, social icons (Facebook + Instagram + Pinterest), Explore links, Company links (Contact, Tip, **Privacy Policy**, **Terms of Service**), prominent `Support@VoraStyle.com` mailto, © 2026 + Beta badge. Hidden inside `/editor` so the canvas keeps the full viewport.
- New legal pages `/privacy` and `/terms` with editorial boilerplate.

## User Personas
- **Curator** (creator): builds sets, clips products via web or extension, shares to feed.
- **Browser** (consumer): discovers sets, likes, follows.
- **Tipper**: drops a tip in the jar to support free hosting + future Atelier features.

## Backlog
- P0: Real Stripe checkout for tips + future Atelier membership.
- P1: Followers feed, notifications, user-uploaded avatars, public Chrome Web Store submission of the Clipper.
- P2: Set duplication/remix, brand affiliate links, set-embed widget, schema.org/Product enrichment in extension.

## Test Credentials
See `/app/memory/test_credentials.md`. (Admin email retained at `admin@moodly.com` for storage continuity; only the visible brand changed.)

## Endpoints
- Auth: `/api/auth/{register,login,logout,me}`
- Products: `/api/products` (GET list + filters), `POST /api/products`, `POST /api/products/clip`, `POST /api/products/clip-image`, `POST /api/products/upload`
- Images: `POST /api/images/remove-bg`, `GET /api/files/{path}`
- Sets: `/api/sets` (CRUD), `POST /api/sets/{id}/like`, `GET/POST /api/sets/{id}/comments`
- Users: `GET /api/users/{id}`, `POST /api/users/{id}/follow`
- Subscription (mock): `/api/subscription/plans`, `POST /api/subscription/upgrade`
- Donations (mock): `POST /api/donations`, `GET /api/donations/stats`
