# Moodly — Polyvore-style Mood Board Platform

## Original Problem
Build a fashion and interior design mood-board platform identical to the former Polyvore.com. Key features: drag-and-drop canvas editor, product database/web clipper, social network, monthly subscription monetization.

## Architecture
- **Backend**: FastAPI + MongoDB (motor), JWT auth, Emergent object storage for image uploads.
- **Frontend**: React 19 + Tailwind + shadcn/ui, BrowserRouter, AuthContext.
- **Design**: Editorial high-fashion aesthetic — Playfair Display + Outfit + JetBrains Mono. Sharp 1px borders, white/black/red palette.

## Implemented (Feb 2026)
- JWT auth (register/login/logout/me) with httpOnly cookies + Bearer fallback for tools.
- Product library with search + category filter; seeded with 16 fashion + interior products.
- Web clipper (`POST /api/products/clip`) — extracts og:image/title/price from any URL.
- Image upload via Emergent object storage (`POST /api/products/upload`).
- Sets CRUD with canvas items (x/y/width/height/rotation/z_index).
- Drag-and-drop canvas editor with: drag from library, reposition, resize handle, rotation slider, layer up/down, delete (Delete key), inspector panel.
- Set detail page with proportional canvas render, likes, comments.
- Discover feed with category filter + search + asymmetric grid.
- Profile pages with follow/unfollow, sets count, followers count.
- Pricing page (Free / Plus $4.99 / Pro $9.99) with mock upgrade flow.
- Sample sets seeded for demo user.

## User Personas
- **Curator** (creator): builds sets, clips products, shares to feed.
- **Browser** (consumer): discovers sets, likes, follows.
- **Subscriber**: upgrades for unlimited sets + advanced tools.

## Backlog
- P0: Stripe checkout (currently mock), set duplication/remix flow.
- P1: Followers feed (only sets from people you follow), notifications, user-uploaded avatars.
- P2: Set boards/collections, brand affiliate links, embed widget for sets.

## Test Credentials
See `/app/memory/test_credentials.md`.
