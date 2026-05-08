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
- JWT auth (register/login/logout/me) with httpOnly cookies + Bearer token fallback. **Bearer takes priority over cookie** so an active admin tab is never silently re-auth'd if a different account registers in the same tab.
- **Three-category taxonomy** — now **DB-backed** (`categories` collection, auto-seeded on first boot). Admins can CRUD via `/api/admin/categories` (GET/POST/PATCH/DELETE). Public `/api/categories` returns each category + sub with `thumbnail_url`. `_refresh_taxonomy_cache()` keeps the in-memory normalisation cache in sync after every admin edit.
  - **Fashion (18):** women · men · kids · dresses · outerwear · denim · pants · knitwear · tops · shorts · skirts · shoes · bags · beachwear · intimates · accessories · jewelry · beauty
  - **Home (10):** furniture · art · lighting · bath · bedding · decor · dining · kitchen · outdoors · rugs (DB value `interior` for back-compat, label "Home")
  - **Design Elements (8):** people_print · typography · shapes · frames_borders · magazine_articles · writings_pictures · scenes · paints
- **Auto-thumbnail**: every category whose `thumbnail_url=''` gets the latest matching product image attached on boot — so the visual category grid in the editor and the admin Categories tab look populated even before a curator uploads custom artwork.
- Product library with search + category + **subcategory** filter; **138+ products**.
- `GET /api/products?mine=true&subcategory=…` — filters to the signed-in user's own clips/uploads (My Library view).
- `/api/products/clip` — robust scraper (UA-spoof, OG/twitter/JSON-LD/largest-img fallback). For JS-only retailers (Talbots, Zara, Nordstrom…) returns a clear 400 pointing to the browser extension.
- `/api/products/clip-image` — direct image clip used by extension; tagged `via:"extension"`. Accepts category + subcategory, persists invalid values as `''`.
- `/api/products/upload` — multipart upload via Emergent object storage; supports subcategory.
- **Manual Edit modal (BETA)** — accessible from the canvas toolbar's `Edit` button. Currently ships **Crop** (drag corner handles, real on-the-fly canvas re-render). Two save paths: *Apply to canvas* (private, just to the active set) and *Save & share* (publishes the edit as a `product_variant` against the original product so other curators see it as an option). Eraser brush + lasso/pen polygon are scoped follow-ups.
- **Product Variants** with social loop — every community edit lives at `/api/products/{id}/variants` (GET/POST/DELETE; supports `?sort=most_used`). Original product is never overwritten. Each variant tracks `used_count` — every time a curator publishes a set referencing a `variant_id`, the corresponding variant's counter increments automatically. Editor product cards show a `◇ ×N` badge on hover when the product has any community edits; clicking the badge opens an inline strip with the original + every variant thumbnail (red `×N` use-count badge, hover tooltip with author + note), and choosing one drops it onto the canvas with the variant captured. Author + admin only can delete a variant.
- **Background-remove speed** — pre-warmed at app startup (both `isnet-general-use` and `u2netp` sessions ready in memory before first request). New `quality: "fast" | "quality"` parameter on `/api/images/remove-bg`. Editor toolbar gains a **Quality / Fast** toggle that persists in `localStorage`. Fast mode benchmarks ~1s on a 300px Unsplash photo.
- **Set sub-category filter** — `/api/sets?subcategory=…` matches against the set's own field, item-level sub-categories, OR tags. Discover, Landing community feed, and the Editor's set-save flow all populate the field automatically (dominant sub from the canvas items).
- **CanvasItem** now persists `category` + `subcategory` + `variant_id` on every dropped item so set-level filters and "use community variant" flows have the data they need.
- **Clipper popup v0.3** — Category selection moved into a dedicated, framed "Categorise everything you clip" panel at the top of the signed-in popup (linen background, red ◇ heading, prominent type) so organising is the first thing a curator sees, not a footnote.
- Sets CRUD with canvas items (x/y/w/h/rotation/z_index/flipped_x/flipped_y).
- **Visual Category Grid** in the Editor's right panel: when no specific sub-category is chosen, the panel shows large image-led tiles — top-level (Fashion/Home/Design Elements) → sub-category cards with auto-thumbnails → product items. Adopts the user-friendly URStyle layout in the VoraStyle minimalist aesthetic. "Browse categories" back-link returns the user to the tile view.
- Drag-and-drop canvas editor: items panel on **right with TABBED layout** (All · Fashion · Home · Design Elements), search bar that re-prompts per tab, horizontally-scrollable sub-category chip row, Clip-URL dialog with category+sub-category selectors, floating contextual toolbar (Remove BG, Flip H, Flip V, Rotate, Front, Back, Delete), keyboard delete, in-place resize.
- Set detail page with proportional canvas render, likes, comments.
- Discover feed + Landing community feed with category filter (now incl. Design Elements) + search + 4-col Polyvore-style mosaic grid.
- Profile pages with follow/unfollow.
- Support / Tip Jar page (`/support`) — replaces Pricing as the monetisation model. 4 tip tiers + custom amount + Atelier membership placeholder.
- Donations endpoint (`POST /api/donations`, `GET /api/donations/stats`) — mock, ready for Stripe later.
- 6 hand-curated demo sets seeded.
- **Header (Navbar)** now hosts the social-icons row top-right (Facebook, Instagram, Pinterest) — **inline-SVG, zero external dependency** so the icons are guaranteed to render in production builds and can never tree-shake away.
- **Homepage hero** restructured: VoraStyle wordmark at 7xl/8xl is the first visual element, Beta badge inline; the "Create style. / Curate space. / Be a part of the collective." slogan sits below at a smaller scale; copy and CTAs follow.
- **Global Footer** on every page (hidden in `/editor` only): Brand + tagline + boxed-variant social icons, Explore, Company (Contact, Tip, Privacy Policy, Terms of Service), Support@VoraStyle.com mailto, © 2026 + Beta badge.
- **Browser extension v0.2** at `/app/extension/`: MV3 manifest + `background.js` (forwards default category/subcategory from chrome.storage on every clip) + `content.js` (Shadow-DOM injected button, JSON-LD aware, srcset largest-pick, skips icons <120²) + `popup.html|css|js` (live taxonomy fetch from `/api/categories`, persisted default category & subcategory selectors). DEFAULT_API → `https://vorastyle.com`.
- **Admin Console** (`/admin`): five tabs — Stats / Users / **Products** / **Categories** / Sets. Roles: user / curator / admin. Per-user Curator + Admin promote buttons + bulk-delete checkboxes. Self-row protected. **Admin Products tab**: search, category + sub-category filters, per-product Edit (title/brand/price/category/sub-category) + Delete. **Admin Categories tab**: add a new top-level or sub category with a single form, **AI Suggest button** (Gemini Nano Banana via Emergent universal LLM key) auto-fills slug + generates an editorial thumbnail in one click, edit label + thumbnail, delete (with safe-guards: tops with subs/products are blocked, sub deletion clears subcategory on attached products rather than orphaning). Backend tests: 78/78 passing (iteration_9).
- All admin action buttons explicitly use `cursor-pointer` + `disabled:opacity-40 disabled:cursor-not-allowed` so they *visibly* feel interactive on every browser/build.
- Pinterest **Claim Website** verification meta tag baked into `<head>`: `<meta name="p:domain_verify" content="5282caebe8db81b487c669a881e1da8f"/>`.
- Social URLs configurable via `REACT_APP_FACEBOOK_URL` / `INSTAGRAM_URL` / `PINTEREST_URL` (current values: VoraStyle512 FB, vorastyle512 IG, vorastyle Pinterest).
- New legal pages `/privacy` and `/terms` with editorial boilerplate.
- `/products` — All/My Library scope toggle + auto-refresh on tab focus (fixes "lag" between extension clip and library refresh).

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
