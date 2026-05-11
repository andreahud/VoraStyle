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
- **AI Backdrop Generator (Phase 4)** — `POST /api/images/generate-backdrop` (Nano Banana via Emergent universal LLM key) + `GET /api/images/backdrop-presets` exposing 8 curated presets (Soft Studio, Marble, Linen, Concrete, Oak Wood, Handmade Paper, Warm Gradient, Cool Gradient). Editor top bar gains a `Backdrop` button → floating `<BackdropPopover />` with preset grid + free-text prompt. Generated PNG/JPG is saved to object storage (extension matches actual mime) and stored as `set.backdrop_url`; the canvas renders it as `background-image`. Published `/sets/:id` view replays the same backdrop.
- **Variant Attribution Chip** — every canvas item that uses a community variant displays a tiny `◇ @username` chip pinned above the image (Editor + SetDetail). Closes the social loop: original creators get visible credit when other curators include their edit. Backed by `CanvasItem.variant_author_username` already persisted on save.
- **Manual Edit modal — Crop / Eraser / Lasso (3 tools)** — three-tab toolbar at the top of the modal:
  - *Crop* (shipped earlier) — drag corner handles to trim.
  - *Eraser* — adjustable brush (6–120 px), click-and-drag paints `destination-out` strokes; renders a transparent PNG.
  - *Lasso* — click to add polygon points, "Close path" → polygon clip rendered to PNG and auto-cropped to the polygon's bbox so the canvas item isn't padded.
  Each tool shares the existing two save paths (`Apply to canvas` private + `Save & share` as a `product_variant`).
- **Three-category taxonomy** — DB-backed (`categories` collection, auto-seeded on first boot). Admins can CRUD via `/api/admin/categories` (GET/POST/PATCH/DELETE). Public `/api/categories` returns each category + sub with `thumbnail_url`. `_refresh_taxonomy_cache()` keeps the in-memory normalisation cache in sync after every admin edit.
  - **Fashion (18):** women · men · kids · dresses · outerwear · denim · pants · knitwear · tops · shorts · skirts · shoes · bags · beachwear · intimates · accessories · jewelry · beauty
  - **Home (10):** furniture · art · lighting · bath · bedding · decor · dining · kitchen · outdoors · rugs (DB value `interior` for back-compat, label "Home")
  - **Design Elements (8):** people_print · typography · shapes · frames_borders · magazine_articles · writings_pictures · scenes · paints
- JWT auth (register/login/logout/me) with httpOnly cookies + Bearer token fallback. **Bearer takes priority over cookie**.
- **Auto-thumbnail**: every category whose `thumbnail_url=''` gets the latest matching product image attached on boot.
- Product library with search + category + **subcategory** filter; **138+ products**.
- `GET /api/products?mine=true&subcategory=…` — filters to the signed-in user's own clips/uploads.
- `/api/products/clip` & `/api/products/clip-image` & `/api/products/upload`.
- **Product Variants** with social loop — `/api/products/{id}/variants` (GET/POST/DELETE; supports `?sort=most_used`). `used_count` auto-increments on set save. Editor product cards show a `◇ ×N` badge → inline strip with original + variant thumbnails (red use-count badge, hover tooltip with author + note).
- **Background-remove speed** — pre-warmed at app startup (both `isnet-general-use` and `u2netp` sessions ready). Editor toolbar `Quality / Fast` toggle persisted in `localStorage`.
- **Set sub-category filter** — `/api/sets?subcategory=…` matches set, item-level subs, OR tags.
- **Visual Category Grid** in the Editor's right panel (top → sub → product items).
- Drag-and-drop canvas editor: tabbed library (All · Fashion · Home · Design Elements), search, sub-cat chip row, Clip URL, floating contextual toolbar (Remove BG, Manual Edit, Flip H/V, Rotate, Front/Back, Delete).
- Discover feed + Landing community feed with category filter + 4-col mosaic.
- Profile + follow/unfollow.
- Support / Tip Jar page (`/support`) + donations (mock) endpoint.
- Header social-icons row (inline-SVG, prod-safe).
- **Global Footer** on every page (hidden in `/editor`).
- **Browser extension v0.2** at `/app/extension/`.
- **Admin Console** (`/admin`): five tabs — Stats / Users / Products / Categories / Sets. AI Suggest for Categories.
- Pinterest **Claim Website** verification meta tag baked into `<head>`.
- Legal pages `/privacy` and `/terms`.

## CHANGELOG (latest first)
- **2026-02-11 — Phase 4 · Total Aesthetic Reset (Editorial Sanctuary Blueprint)**:
  - **Homepage hero**:
    - Sub-text trimmed to "Aesthetic living, palettes, and visual inspiration." (was a longer sentence).
    - Primary CTA renamed `The Studio` → **`Begin the Story`** (routes to `/register`). Secondary CTA: `Open The Studio`.
    - **Current Moods** rebranded to editorial Vibes: **Quiet Luxury · Moody Corners · Earth & Linen · Sunday Spaces · Minimalist Bath · Sun-drenched Kitchen**.
  - **The Studio · "Choose Your Light"**: brand-new fullscreen starting state replaces the blank-canvas state. Curators pick **Moody · Linen · Amber** from a 3-tile gradient picker before they begin. Each light applies a sentinel backdrop (`:light/moody` etc.) which the canvas + published SetDetail render as a CSS gradient (no AI call, no network). Choice persists in `sessionStorage`, with a "Skip · start on a blank spread" escape. Existing Backdrop popover can still overwrite with an AI image.
  - **The Studio · Ghost UI**: top bar and the right-side Library panel now render at 70%/65% opacity at rest; `hover` or `focus-within` lifts to full opacity with a 300ms transition. Floating contextual toolbar still progressive-discloses on item selection.
  - **The Studio · Vibes rail**: new `◇ By Vibe` chip row above the chapter grid. Five vibes — **Quiet Luxury · Moody Corners · Sunday Spaces · Earth & Linen · Collected Objects** — each maps to a curated search query and toggles the products feed in one tap.
  - All changes lint green; smoke-tested live on both `/` and `/editor` (with admin auth). Fashion content scan returned `[]` again.

- **2026-02-11 — Phase 3 · Editorial Sanctuary + Fashion-Leak Hard Purge**:
  - **CRITICAL audit fix**: A red Nike Free Flyknit sneaker (Unsplash `photo-1542291026-7eec264c27ff`, originally seeded as a "lamp" thumbnail) was leaking into the Studio's Lighting sub-cat tile. Root cause: a single mis-curated Unsplash ID + an auto-thumbnail path that only overwrites empty `thumbnail_url`s.
  - **Defence-in-depth fashion blacklist** (`server.py`):
    - `FASHION_LEAK_URL_PATTERNS` — 32 known Unsplash IDs of shoes/bags/dresses/etc.
    - `FASHION_LEAK_TITLE_PATTERNS` — 28 apparel keywords (Nike, sneaker, dress, handbag, etc.).
    - `_is_fashion_leak(url, title)` helper applied at every product write-path (`POST /api/products`, `/clip`, `/clip-image`) — apparel hits **400** at the gateway, never enters the DB.
    - Boot-time **deep purge** deletes any matching product, scrubs `set.items[]` arrays, and **force-overwrites every Phase-3 sub-cat thumbnail** to a hand-audited `INTERIOR_SAFE_THUMBS[]` entry — even if the DB carries a contaminated URL.
    - Reseeded `Lighting → photo-1493663284031-b7e3aefcae8e` (moody reading nook · grey tufted sofa + lamp). Confirmed clean by image-content analyser.
    - Removed `White Sneakers / Common Projects` line from legacy `FALLBACK_PRODUCTS`.
  - **Navbar — "The Curator"**: renamed `The Archive Tool` link to italic-serif **The Curator** with an Abstract-V SVG mark, "Save inspiration" caption underneath, and the native tooltip "Add pieces from your favorite sites to your VoraStyle Archive."
  - **Homepage onboarding** (`/`): new "Meet *The Curator* · Save inspiration" band beneath the hero — Abstract-V tile + "Build your own private archive." headline + "Save textures, lighting, and gathered pieces from any corner of the web directly into your Studio." copy + "Open The Curator" CTA.
  - **Studio taxonomy redesign**:
    - HOME subs: **Spaces · Seating · Tables · Lighting · Textiles · Atmospheres · Palettes** (7)
    - DESIGN ELEMENTS subs: **People & Print · Text · Shapes · Frames · Magazine Articles · Writings** (6)
    - Top-label revert: `Design Atmospheres` → `Design Elements`.
    - Boot-time **sub-cat migration** (idempotent): legacy values (`furniture`, `art`, `bath`, `bedding`, `decor`, `dining`, `kitchen`, `outdoors`, `rugs`, `typography`, `frames_borders`, `writings_pictures`, `scenes`, `paints`) remapped on `db.products` + `db.sets.items[]` + `db.categories`. Logs `merged/renamed N legacy subs, migrated N products, …`.
  - **Palette → button**: replaced the "Attach to composition" checkbox with a proper **`Attach to board`** pill button in the Studio (toggles `✓ Attached to board` when active). Same `palette_attached` flag persists to the published set and renders the HEX-labelled bar.
  - **Stability**:
    - Image proxy: added 3rd UA profile (no `Referer`, no `Sec-Fetch`), bumped timeout `12s → 20s`, fixed `Sec-Fetch-Site` (`same-origin → cross-site`), clearer 502 error message pointing curators to the extension.
    - Backdrop ghosting: canvas div now keyed on `backdropUrl` (forces fresh DOM node on swap) + explicit `backgroundColor: transparent` when a backdrop is active + 300ms opacity transition.
    - "0 items" hydration: SetDetail drawer + Products page now track an explicit `productsHydrated` flag — never displays "0 / empty" while still loading; "Sources unavailable for this composition." reads when fetch succeeded but every referenced product is gone.
  - **Defaults**: `Editor.jsx` clip + upload + set-category dropdowns now default to `interior` (was `fashion`); set-category dropdown shows **Home · Design Elements** (Fashion option removed).

- **2026-02-11 — Phase 3 · Editorial Vocabulary Pivot**:
  - Replaced technical/utility labels across the site + Studio with editorial language so curators feel like they're keeping a design journal, not using a tool.
  - Mapping applied: `Objects/Items` → **Gathered Pieces**, `Elements` → **Atmospheres**, `Categories` → **Archive**, `sub-category` → **Chapter**, `Uploads/Upload` → **Collect / Collected Objects**, `Scenes` → **Spaces**, `Paint chips & colors` → **Palettes**, `Library` → **Archive**.
  - **Backend self-heal**: idempotent DB relabel on every boot (`design_elements` → "Design Atmospheres", `scenes` → "Spaces", `paints` → "Palettes"). Logs `Phase-3 vocabulary self-heal: relabeled N categories.`
  - **Studio (`/editor`)** copy: top counter `N items` → `N pieces`; right-panel header → `◇ The Archive · pick a chapter`; meta → `N pieces / N chapters`; placeholder `Drag items from the right` → `Drag pieces from the right`; upload button `Upload` → `Collect`; upload dialog → "Collect to the Archive / Pick a chapter once — every Collected Object lands in that shelf"; form labels `Category / Sub-category` → `Archive / Chapter`; palette extractor empty state → "Gather pieces to extract a palette".
  - **Products page (`/products`)** rebranded as **"The Archive · Gathered Pieces"** with copy "Every piece gathered by the collective. Compose them into your spaces." `My Library` → `My Archive`; `Upload` button → `Collect`; empty states use "gathered pieces".
  - **Admin Console** tab labels: `Products` → `Gathered Pieces`, `Categories` → `Archive`. "Add a category" → "Add a chapter". Category card meta: "N sub · N products" → "N chapters · N pieces". Dropdown labels updated.
  - **SetDetail** drawer CTA: "View collection · N item(s)" → "N piece(s)".
- **2026-02-11 — Phase 2 · Brand Reset & Interior Transformation**:
  - **Fashion category retired** — every Fashion top + 18 sub-categories removed from `db.categories`; ~80 fashion products purged; every fashion-tagged set deleted. Self-healing purge runs on every backend boot.
  - **Frontend taxonomy** now `CATEGORIES = [Home, Design Elements]` only. Default category fallback flipped from `fashion` → `interior` across server.py + Editor.jsx.
  - **6 new masterpiece moodboards** seeded with backdrop-driven layouts: Moody Reading Nook · Quiet Luxury Living · European Sunday · Earthy Textures · Minimalist Bath · Sun-drenched Kitchen. Each set's first item is a full-bleed Unsplash atmospheric photo (800×800) with 3 product accents composed on top — feels human-curated, not catalogue.
  - **4 featured sets refreshed** to interior-only: Japandi · Quiet Hours, Modern Organic · Earthy Loft, Quiet Luxury · Living, Earthy Textures · The Atelier Wall.
  - **Hide palette bars** on homepage + Discover (`<SetCard hidePalette />`). Palette is now reserved for the Studio as an artistic feature.
  - **Studio Palette Extraction** — new client-side extractor (`/app/frontend/src/lib/extractPalette.js`) samples each canvas item via Canvas API, quantises to a 32-bucket RGB space, weights by visible area, drops near-grey extremes, de-clusters, and orders the result by lightness. UI strip under the canvas in `/editor` (`data-testid=palette-strip-wrap`) with `Extract palette` button, persisted to `set.palette` on publish.
  - **Typography pivot**: `.font-heading` → Playfair Display (serif), `.font-body` → Outfit, body bg `#F5F5F3`, text `#333333`. Applied globally.
  - **Homepage Current Moods** + Atmospheric Spreads renamed to match the 6 new mood themes.
  - 11/11 new Phase-2 backend tests green; every frontend testid verified live.
- **2026-02-08 — Phase 6 polish & stability**:
  - **Hero centered**: VoraStyle wordmark + slogan ("Create style. Curate space. / Be a part of the collective.") now centered under the brand on small screens, left-aligned on lg+.
  - **Backdrop apply bug**: popover now preloads the generated image (or 5s fallback) before flipping state — canvas never shows a blank moment between toast and render.
  - **Image proxy hardened**: retries with two real-browser header profiles (Safari + Chrome) including Referer/Accept/Sec-Fetch, plus SSRF guard against private/loopback/link-local/multicast addresses.
  - **Hydration fix**: Landing community feed, Discover, and Products all transparently retry up to 2× with backoff on transient failures — no more "0 sets / 0 products" until reload.
  - **Admin Site Settings tab**: editable brand_name, tagline, support_email, copyright_text, version_label, social URLs (FB/IG/Pi), plus dynamic add/remove rows for footer Explore + Company link arrays. Saves via `PUT /api/admin/settings`. Footer now reads `/api/settings` on mount and renders dynamic copy/links on next page load.
  - **Editor URStyle overhaul**: removed top tabs (`lib-tabs`) and chip row (`lib-subcat-row`). The Visual Category Grid is now the only navigation: top-level tiles → sub-category tiles → items. New `lib-breadcrumb` at the top of the panel with contextual back-button. Empty thumbnails get a typographic stripe pattern with the sub-cat's first letter so the grid never reads "No image".
  - 124/124 backend tests green (13 new).
- **2026-02-08 — Phase 5 polish**:
  - **Hero copy**: set caption "A quiet morning" → "Soft Start to the Weekend".
  - **Bottom CTA**: replaced "Always Free / $0" with "Curate the world the way you see it" + "Join the collective".
  - **About page** (`/about`): editorial story page with values, mission, beliefs, double-CTA. Linked from footer.
  - **Profile / About me**: dedicated panel + Edit Bio dialog (1000-char cap, char counter). New backend `PATCH /api/users/me` (bio / avatar_url / username).
  - **Editor — Community Edits rail**: when a curator selects a canvas item, the right sidebar now surfaces a strip of community variants (original + every variant with use-count badge); tap to swap the canvas item to that variant.
  - **Editor — Upload-with-category dialog**: replaces the silent file picker. Curator picks file + category + sub-category before submit; product saves to the chosen library shelf.
  - **Manual Edit modal**: added unified `Undo` button (per-tool shallow undo) + image-proxy through new `GET /api/images/proxy` to avoid blank-modal CORS taint on remote retailer images. Visible "couldn't load this image" fallback.
  - **Backdrop popover**: dedicated loading panel with progress bar, elapsed timer, and "this is normal" guidance. Backend now retries once on transient failure and reports `attempts` in the response.
  - **Admin Categories**: thumbnail upload (file → `/api/images/upload` → fills `thumbnail_url`) on both add-form and edit-dialog.
  - **Image proxy SSRF guard**: blocks private/loopback/link-local/multicast addresses to keep the public proxy endpoint safe.
  - 111/111 backend tests green.
- **2026-02-08 — Phase 4 ship**:
  - AI Backdrop Generator (Nano Banana) — endpoints, popover, set persistence, published-view replay.
  - Variant Attribution Chip on Editor canvas + SetDetail.
  - Manual Edit modal: Eraser brush + Lasso polygon tools alongside Crop.
  - Backend: `set.backdrop_url`, `BACKDROP_PRESETS`, mime/extension consistency on backdrop storage, validation-before-key-check ordering.

## User Personas
- **Curator** (creator): builds sets, clips products via web or extension, shares to feed.
- **Browser** (consumer): discovers sets, likes, follows.
- **Tipper**: drops a tip in the jar to support free hosting + future Atelier features.

## Backlog
- **P0**: Real Stripe checkout for tips + future Atelier membership.
- **P1**: Followers feed, notifications, user-uploaded avatars, public Chrome Web Store submission of the Clipper, set duplication / "Remix this" button.
- **P1**: Refactor `Editor.jsx` (~700 lines) — extract canvas + library panels into separate components.
- **P1**: Persist preset/prompt metadata on `set.backdrop_url` (today only the resulting image_url is stored), so curators can re-roll the same backdrop later.
- **P2**: Brand affiliate links, set-embed widget, schema.org/Product enrichment in extension.

## Test Credentials
See `/app/memory/test_credentials.md`. (Admin email retained at `admin@moodly.com` for storage continuity; only the visible brand changed.)

## Endpoints
- Auth: `/api/auth/{register,login,logout,me}`
- Users: `GET /api/users/{id}`, `POST /api/users/{id}/follow`, `PATCH /api/users/me` (bio / avatar / username)
- Settings: **`GET /api/settings`** (public), **`PUT /api/admin/settings`** (admin)
- Products: `/api/products` (GET list + filters), `POST /api/products`, `POST /api/products/clip`, `POST /api/products/clip-image`, `POST /api/products/upload`
- Variants: `GET/POST /api/products/{id}/variants`, `DELETE /api/products/variants/{variant_id}`
- Images: `POST /api/images/remove-bg`, `POST /api/images/upload`, `GET /api/images/proxy?url=…` (SSRF-guarded, multi-UA), `POST /api/images/generate-backdrop`, `GET /api/images/backdrop-presets`, `GET /api/files/{path}`
- Sets: `/api/sets` (CRUD; supports `backdrop_url`), `POST /api/sets/{id}/like`, `GET/POST /api/sets/{id}/comments`
- Categories: `GET /api/categories`, `GET/POST/PATCH/DELETE /api/admin/categories`, `POST /api/admin/categories/suggest`
- Subscription (mock): `/api/subscription/plans`, `POST /api/subscription/upgrade`
- Donations (mock): `POST /api/donations`, `GET /api/donations/stats`
