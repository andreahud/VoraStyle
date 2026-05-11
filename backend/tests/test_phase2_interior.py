"""Phase-2 Brand Reset & Interior Transformation backend tests.

Verifies:
- Fashion category purge (no fashion category/sub/products/sets)
- Categories now only [interior, design_elements]
- 4 featured + 6 new mood sets present (interior-only)
- Each mood set has full-bleed Unsplash backdrop as items[0]
- POST /api/sets palette field is accepted/persisted
"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "admin@moodly.com", "password": "Admin@123"}


@pytest.fixture(scope="session")
def admin_token():
    r = requests.post(f"{API}/auth/login", json=ADMIN, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _auth(t):
    return {"Authorization": f"Bearer {t}"}


# ------------------- Categories: only interior + design_elements -------------------
def test_categories_no_fashion_top_level():
    r = requests.get(f"{API}/categories", timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    cat_values = [c["value"] for c in data["categories"]]
    assert "fashion" not in cat_values, f"Fashion should be purged, got {cat_values}"
    assert set(cat_values) == {"interior", "design_elements"}, \
        f"Expected exactly interior+design_elements, got {cat_values}"


def test_categories_no_fashion_subcategories():
    r = requests.get(f"{API}/categories", timeout=20)
    assert r.status_code == 200
    subs = r.json()["subcategories"]
    assert "fashion" not in subs, f"Fashion subs leaked: {list(subs.keys())}"
    # The classic fashion sub keys must NOT appear under any parent
    fashion_subs = {"women", "men", "shoes", "bags", "dresses", "denim",
                    "kids", "outerwear", "pants", "knitwear", "tops",
                    "shorts", "skirts", "beachwear", "intimates",
                    "accessories", "jewelry", "beauty"}
    all_sub_values = {s["value"] for lst in subs.values() for s in lst}
    leaked = fashion_subs & all_sub_values
    assert not leaked, f"Fashion sub values leaked into other parents: {leaked}"


# ------------------- Products: zero fashion -------------------
def test_products_zero_fashion():
    r = requests.get(f"{API}/products?limit=500", timeout=30)
    assert r.status_code == 200
    items = r.json()
    fashion = [p for p in items if p.get("category") == "fashion"]
    assert fashion == [], \
        f"Found {len(fashion)} fashion products still present, e.g. {fashion[:3]}"
    cats = {p.get("category") for p in items}
    assert cats.issubset({"interior", "design_elements"}), \
        f"Unexpected categories present in /products: {cats}"


def test_products_filter_fashion_returns_empty():
    r = requests.get(f"{API}/products?category=fashion&limit=200", timeout=20)
    assert r.status_code == 200
    assert r.json() == [], "fashion category filter must return [] post-purge"


# ------------------- Sets: zero fashion, 4 featured + 6 mood -------------------
def test_sets_zero_fashion():
    r = requests.get(f"{API}/sets?limit=100", timeout=30)
    assert r.status_code == 200
    sets = r.json()
    fashion = [s for s in sets if s.get("category") == "fashion"]
    assert fashion == [], \
        f"Found {len(fashion)} fashion sets, e.g. titles={[s.get('title') for s in fashion[:3]]}"
    cats = {s.get("category") for s in sets}
    assert cats.issubset({"interior", "design_elements"}), f"Unexpected: {cats}"


EXPECTED_FEATURED = {
    "Japandi · Quiet Hours",
    "Modern Organic · Earthy Loft",
    "Quiet Luxury · Living",
    "Earthy Textures · The Atelier Wall",
}

EXPECTED_MOODS = {
    "Moody Reading Nook",
    "Quiet Luxury Living",
    "European Sunday",
    "Earthy Textures",
    "Minimalist Bath",
    "Sun-drenched Kitchen",
}

EXPECTED_MOOD_KEYS = {
    "moody-reading-nook", "quiet-luxury-living", "european-sunday",
    "earthy-textures", "minimalist-bath", "sun-drenched-kitchen",
}


def test_sets_featured_titles_present():
    r = requests.get(f"{API}/sets?category=interior,design_elements&limit=50", timeout=30)
    assert r.status_code == 200
    titles = {s["title"] for s in r.json()}
    missing = EXPECTED_FEATURED - titles
    assert not missing, f"Missing featured sets: {missing}. Got: {titles}"


def test_sets_six_mood_sets_present():
    r = requests.get(f"{API}/sets?category=interior,design_elements&limit=50", timeout=30)
    assert r.status_code == 200
    titles = {s["title"] for s in r.json()}
    missing = EXPECTED_MOODS - titles
    assert not missing, f"Missing mood sets: {missing}. Got: {titles}"


def test_sets_combined_category_filter_returns_at_least_10():
    r = requests.get(f"{API}/sets?category=interior,design_elements&limit=50", timeout=30)
    assert r.status_code == 200
    sets = r.json()
    interior_de = [s for s in sets if s.get("category") in ("interior", "design_elements")]
    # 4 featured + 6 mood == 10 at minimum
    assert len(interior_de) >= 10, f"Expected >=10 interior/design_elements sets, got {len(interior_de)}"


def test_mood_sets_have_kebab_tag_keys():
    r = requests.get(f"{API}/sets?category=interior,design_elements&limit=50", timeout=30)
    assert r.status_code == 200
    sets = r.json()
    found_keys = set()
    for s in sets:
        if s["title"] in EXPECTED_MOODS:
            tags = set(s.get("tags") or [])
            for k in EXPECTED_MOOD_KEYS:
                if k in tags:
                    found_keys.add(k)
    missing = EXPECTED_MOOD_KEYS - found_keys
    assert not missing, f"Missing kebab-case mood keys in tags: {missing}"


def test_mood_sets_have_unsplash_backdrop_as_first_item():
    """Each mood set's items[0] should be a full-bleed Unsplash atmospheric
    backdrop at x=0,y=0,width=800,height=800, with 3 product accents on top."""
    r = requests.get(f"{API}/sets?category=interior,design_elements&limit=50", timeout=30)
    assert r.status_code == 200
    sets = r.json()
    mood_sets = [s for s in sets if s["title"] in EXPECTED_MOODS]
    assert len(mood_sets) >= 6, f"Need 6 mood sets, got {len(mood_sets)}"

    failures = []
    for s in mood_sets:
        items = s.get("items") or []
        if len(items) < 2:
            failures.append(f"{s['title']}: only {len(items)} items")
            continue
        backdrop = items[0]
        if not (backdrop.get("x") == 0 and backdrop.get("y") == 0
                and backdrop.get("width") == 800 and backdrop.get("height") == 800):
            failures.append(
                f"{s['title']}: items[0] not full-bleed: "
                f"x={backdrop.get('x')},y={backdrop.get('y')},"
                f"w={backdrop.get('width')},h={backdrop.get('height')}"
            )
            continue
        url = backdrop.get("image_url", "") or ""
        if "unsplash" not in url.lower():
            failures.append(f"{s['title']}: items[0] image_url not unsplash: {url[:80]}")
            continue
        # at least 3 accents on top of backdrop
        accents = items[1:]
        if len(accents) < 3:
            failures.append(f"{s['title']}: only {len(accents)} accents (need >=3)")
    assert not failures, "Mood set layout failures:\n  - " + "\n  - ".join(failures)


# ------------------- POST /api/sets palette field -------------------
def test_post_set_persists_palette_field(admin_token):
    body = {
        "title": f"TEST_PaletteSet_{uuid.uuid4().hex[:6]}",
        "description": "phase-2 palette regression",
        "cover_image": "/api/files/x.png",
        "items": [],
        "tags": ["test"],
        "category": "interior",
        "palette": ["#3a2c20", "#71594a", "#a48b78", "#d3c1ad", "#f4ead8"],
    }
    r = requests.post(f"{API}/sets", json=body,
                      headers=_auth(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    try:
        # POST response should include palette
        assert r.json().get("palette") == body["palette"], \
            f"POST response palette mismatch: {r.json().get('palette')}"
        # GET should also persist
        rg = requests.get(f"{API}/sets/{sid}", timeout=20)
        assert rg.status_code == 200
        got = rg.json().get("palette")
        assert got == body["palette"], f"Persisted palette mismatch: {got}"
    finally:
        requests.delete(f"{API}/sets/{sid}", headers=_auth(admin_token), timeout=20)
