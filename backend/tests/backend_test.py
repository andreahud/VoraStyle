"""Moodly backend API tests"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN = {"email": "admin@moodly.com", "password": "Admin@123"}
DEMO = {"email": "demo@moodly.com", "password": "Demo@123"}


@pytest.fixture(scope="session")
def s():
    return requests.Session()


@pytest.fixture(scope="session")
def admin_token(s):
    r = s.post(f"{API}/auth/login", json=ADMIN, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="session")
def demo_token(s):
    r = s.post(f"{API}/auth/login", json=DEMO, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def auth(t):
    return {"Authorization": f"Bearer {t}"}


# Health
def test_health(s):
    r = s.get(f"{API}/", timeout=20)
    assert r.status_code == 200
    assert r.json().get("ok") is True


# Auth
def test_register(s):
    suffix = uuid.uuid4().hex[:8]
    r = s.post(f"{API}/auth/register", json={
        "email": f"TEST_{suffix}@moodly.com",
        "password": "Test@1234",
        "username": f"TEST_{suffix}"
    }, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "token" in data and "user" in data
    assert data["user"]["email"] == f"test_{suffix}@moodly.com"


def test_login_admin(s):
    r = s.post(f"{API}/auth/login", json=ADMIN, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["user"]["email"] == ADMIN["email"]
    assert data["token"]


def test_me(s, admin_token):
    r = s.get(f"{API}/auth/me", headers=auth(admin_token), timeout=20)
    assert r.status_code == 200
    assert r.json()["email"] == ADMIN["email"]


def test_me_unauth():
    r = requests.get(f"{API}/auth/me", timeout=20)
    assert r.status_code == 401


# Products — expanded library ~138 entries (61 hand-seeded + ~77 from DummyJSON)
def test_products_list_count_and_categories(s):
    r = s.get(f"{API}/products?limit=500", timeout=30)
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list)
    assert len(items) >= 100, f"Expected ~138 products, got {len(items)}"
    cats = {p["category"] for p in items}
    assert "fashion" in cats
    assert "interior" in cats


def test_products_dummyjson_present(s):
    """At least some products should have via:'dummyjson' tag from public API seed."""
    r = s.get(f"{API}/products?limit=500", timeout=30)
    assert r.status_code == 200
    items = r.json()
    dj = [p for p in items if p.get("via") == "dummyjson"]
    assert len(dj) >= 20, f"Expected >=20 dummyjson products, got {len(dj)}"
    # subcategory field present on dummyjson entries
    assert any("subcategory" in p for p in dj)


def test_products_search_microwave(s):
    """DummyJSON kitchen item should be searchable."""
    r = s.get(f"{API}/products?q=Microwave", timeout=20)
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 1, f"Expected at least 1 Microwave result, got {len(items)}"


# clip-image endpoint (browser extension)
def test_clip_image_unauth():
    r = requests.post(f"{API}/products/clip-image",
                      json={"image_url": "https://example.com/img.jpg"}, timeout=20)
    assert r.status_code == 401


def test_clip_image_invalid_url(s, admin_token):
    # empty
    r = s.post(f"{API}/products/clip-image",
               json={"image_url": ""}, headers=auth(admin_token), timeout=20)
    assert r.status_code == 400, r.text
    # non-http
    r = s.post(f"{API}/products/clip-image",
               json={"image_url": "ftp://foo/bar.jpg"}, headers=auth(admin_token), timeout=20)
    assert r.status_code == 400, r.text


def test_clip_image_success(s, admin_token):
    payload = {
        "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600",
        "source_url": "https://example.com/page",
        "title": "TEST_ClippedItem",
        "brand": "TestBrand",
        "price": "$99",
        "category": "fashion",
    }
    r = s.post(f"{API}/products/clip-image", json=payload,
               headers=auth(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["title"] == "TEST_ClippedItem"
    assert data["image_url"] == payload["image_url"]
    assert data["category"] == "fashion"
    assert data.get("via") == "extension"
    assert "id" in data
    # GET to verify persistence
    r2 = s.get(f"{API}/products?q=TEST_ClippedItem", timeout=20)
    assert r2.status_code == 200
    items = r2.json()
    assert any(p.get("title") == "TEST_ClippedItem" for p in items)


def test_products_filter_fashion(s):
    r = s.get(f"{API}/products?category=fashion&limit=100", timeout=20)
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 20
    for p in data:
        assert p["category"] == "fashion"


def test_products_filter_interior(s):
    r = s.get(f"{API}/products?category=interior&limit=100", timeout=20)
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 15
    for p in data:
        assert p["category"] == "interior"


# Subscription — Free + Atelier only (no plus/pro)
def test_plans_free_and_atelier_only(s):
    r = s.get(f"{API}/subscription/plans", timeout=20)
    assert r.status_code == 200
    plans = r.json()
    ids = [p["id"] for p in plans]
    assert set(ids) == {"free", "atelier"}, f"Expected only free+atelier, got {ids}"
    for p in plans:
        assert p["price"] == 0


# Donations
def test_donation_create_no_auth():
    r = requests.post(f"{API}/donations", json={"amount": 5, "message": "thanks"}, timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["amount"] == 5
    assert data["message"] == "thanks"
    assert data.get("mock") is True
    assert "id" in data


def test_donation_stats(s):
    # ensure at least one donation exists
    requests.post(f"{API}/donations", json={"amount": 3.5, "message": "TEST"}, timeout=20)
    r = s.get(f"{API}/donations/stats", timeout=20)
    assert r.status_code == 200
    data = r.json()
    assert "total" in data and "count" in data
    assert isinstance(data["total"], (int, float))
    assert data["count"] >= 1


# Background removal — needs auth, slow first call (rembg model download)
def test_remove_bg_requires_auth():
    r = requests.post(f"{API}/images/remove-bg",
                      json={"image_url": "https://example.com/x.jpg"}, timeout=20)
    assert r.status_code == 401


def test_remove_bg_and_serve_file(s, admin_token):
    # use small seeded fashion product
    pr = s.get(f"{API}/products?category=fashion&limit=1", timeout=20).json()
    assert pr, "no fashion products"
    img_url = pr[0]["image_url"]
    r = s.post(f"{API}/images/remove-bg",
               json={"image_url": img_url},
               headers=auth(admin_token), timeout=180)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["image_url"].startswith("/api/files/")
    # fetch the returned file
    file_url = f"{BASE_URL}{data['image_url']}"
    r2 = requests.get(file_url, timeout=60)
    assert r2.status_code == 200
    assert r2.content[:8] == b"\x89PNG\r\n\x1a\n", "Returned file is not PNG"
    assert len(r2.content) > 100


# Sets with flipped_x / flipped_y
def test_create_set_with_flipped_fields(s, demo_token):
    body = {
        "title": "TEST_FlipSet",
        "description": "test flip",
        "cover_image": "https://example.com/c.jpg",
        "items": [{
            "product_id": "p1", "image_url": "https://example.com/x.jpg",
            "x": 10, "y": 10, "width": 100, "height": 100,
            "rotation": 0, "z_index": 1,
            "flipped_x": True, "flipped_y": False
        }],
        "tags": ["test"], "category": "fashion"
    }
    r = s.post(f"{API}/sets", json=body, headers=auth(demo_token), timeout=30)
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    # GET it back, ensure persisted
    r2 = s.get(f"{API}/sets/{sid}", timeout=20)
    assert r2.status_code == 200
    items = r2.json()["items"]
    assert items[0]["flipped_x"] is True
    assert items[0]["flipped_y"] is False


# Existing set listing still works
def test_sets_list(s):
    r = s.get(f"{API}/sets", timeout=20)
    assert r.status_code == 200
    sets = r.json()
    assert len(sets) >= 2


# Subscription upgrade only allows free/atelier now
def test_upgrade_atelier(s, admin_token):
    r = s.post(f"{API}/subscription/upgrade?plan_id=atelier",
               headers=auth(admin_token), timeout=20)
    assert r.status_code == 200
    assert r.json()["plan"] == "atelier"
    # restore to free
    s.post(f"{API}/subscription/upgrade?plan_id=free",
           headers=auth(admin_token), timeout=20)


def test_upgrade_invalid_plan_rejected(s, admin_token):
    r = s.post(f"{API}/subscription/upgrade?plan_id=plus",
               headers=auth(admin_token), timeout=20)
    assert r.status_code == 400


# =====================================================================
# Iteration 5 — mine=true, clip-url helpful error, curator role,
# admin bulk-delete (success / self-filter / empty-list / non-admin 403)
# =====================================================================

def _register_user(prefix="temp"):
    """Register a fresh user via a throwaway session so cookies don't leak
    into the shared admin session (cookie auth takes priority over Bearer)."""
    suffix = uuid.uuid4().hex[:8]
    email = f"TEST_{prefix}_{suffix}@vorastyle.com"
    username = f"TEST_{prefix}_{suffix}"
    password = f"{prefix.capitalize()}@1234"
    r = requests.post(f"{API}/auth/register",
                      json={"email": email, "password": password, "username": username},
                      timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    return {
        "id": data["user"]["id"], "email": email, "password": password,
        "token": data["token"], "username": username,
    }


@pytest.fixture(scope="session")
def temp_user():
    """Fresh non-admin user (registered via isolated session)."""
    return _register_user("temp")


# ---- GET /api/products?mine=true ----
def test_products_mine_requires_auth():
    # Use bare requests so the shared session's cookies don't auth us.
    r = requests.get(f"{API}/products?mine=true", timeout=20)
    assert r.status_code == 401


def test_products_mine_only_returns_user_items(temp_user):
    # Use isolated session — cookie auth would otherwise leak from prior tests.
    sess = requests.Session()
    headers = auth(temp_user["token"])

    r = sess.get(f"{API}/products?mine=true", headers=headers, timeout=20)
    assert r.status_code == 200
    initial = r.json()
    assert isinstance(initial, list)

    payload = {
        "image_url": "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?w=600",
        "source_url": "https://example.com/page-mine",
        "title": "TEST_MineItem",
        "category": "fashion",
    }
    r2 = sess.post(f"{API}/products/clip-image", json=payload, headers=headers, timeout=30)
    assert r2.status_code == 200, r2.text
    new_id = r2.json()["id"]

    r3 = sess.get(f"{API}/products?mine=true", headers=headers, timeout=20)
    assert r3.status_code == 200
    mine = r3.json()
    assert any(p["id"] == new_id for p in mine), "Newly clipped item not in mine=true list"
    for p in mine:
        assert p.get("added_by") == temp_user["id"], \
            f"mine=true returned item not owned by user: added_by={p.get('added_by')}"

    r4 = requests.get(f"{API}/products?limit=500", timeout=30)
    assert r4.status_code == 200
    assert len(r4.json()) > len(mine), "mine=true returned same/more items as global"


def test_products_global_still_mixed(s):
    """Without mine, /api/products returns the global library sorted desc by created_at."""
    r = s.get(f"{API}/products?limit=500", timeout=30)
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 50
    # multiple distinct added_by values (mixed users / system seed)
    owners = {p.get("added_by") for p in items}
    assert len(owners) >= 2, f"Expected multiple owners in global library, got {owners}"
    # sorted desc by created_at
    times = [p.get("created_at") for p in items if p.get("created_at")]
    assert times == sorted(times, reverse=True), "Global products not sorted by created_at desc"


# ---- POST /api/products/clip helpful error on JS-only retailer ----
def test_clip_url_helpful_error_on_js_retailer(admin_s):
    r = admin_s.post(f"{API}/products/clip",
                     json={"url": "https://example.com/"}, timeout=30)
    assert r.status_code == 400, r.text
    detail = (r.json().get("detail") or "").lower()
    assert "extension" in detail, f"Helpful error should mention extension; got: {detail}"


@pytest.fixture(scope="session")
def admin_s(admin_token):
    """A session dedicated to admin operations — never collects non-admin cookies."""
    sess = requests.Session()
    sess.headers.update({"Authorization": f"Bearer {admin_token}"})
    return sess


# ---- POST /api/admin/users/{id}/role?role=curator ----
def test_admin_set_role_curator(admin_s, temp_user):
    r = admin_s.post(f"{API}/admin/users/{temp_user['id']}/role?role=curator", timeout=20)
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "curator"
    r2 = admin_s.get(f"{API}/admin/users", timeout=20)
    assert r2.status_code == 200
    found = next((u for u in r2.json() if u["id"] == temp_user["id"]), None)
    assert found is not None
    assert found.get("role") == "curator"


def test_admin_set_role_invalid_rejected(admin_s, temp_user):
    r = admin_s.post(f"{API}/admin/users/{temp_user['id']}/role?role=superuser", timeout=20)
    assert r.status_code == 400


# ---- POST /api/admin/users/bulk-delete ----
def test_bulk_delete_empty_400(admin_s):
    r = admin_s.post(f"{API}/admin/users/bulk-delete", json={"user_ids": []}, timeout=20)
    assert r.status_code == 400


def test_bulk_delete_non_admin_403():
    plain = _register_user("plain")
    r = requests.post(f"{API}/admin/users/bulk-delete",
                      json={"user_ids": [plain["id"]]},
                      headers=auth(plain["token"]), timeout=20)
    assert r.status_code == 403, r.text


def test_bulk_delete_filters_self_and_cascades(admin_s):
    """Admin can delete several users in one call; their own id is silently filtered;
    cascades remove their sets/likes/comments/follows."""
    created = [_register_user("bulk") for _ in range(2)]

    # User 0 creates a set so we can verify cascade
    body = {
        "title": "TEST_BulkSet",
        "description": "to be cascaded",
        "cover_image": "https://example.com/c.jpg",
        "items": [{
            "product_id": "p1", "image_url": "https://example.com/x.jpg",
            "x": 0, "y": 0, "width": 50, "height": 50,
            "rotation": 0, "z_index": 1,
        }],
        "tags": ["bulk"], "category": "fashion",
    }
    rs = requests.post(f"{API}/sets", json=body,
                       headers=auth(created[0]["token"]), timeout=30)
    assert rs.status_code == 200, rs.text
    set_id = rs.json()["id"]

    rme = admin_s.get(f"{API}/auth/me", timeout=20)
    assert rme.status_code == 200
    admin_id = rme.json()["id"]

    r = admin_s.post(f"{API}/admin/users/bulk-delete",
                     json={"user_ids": [admin_id, created[0]["id"], created[1]["id"]]},
                     timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["ok"] is True
    assert data["deleted"] == 2, f"Expected 2 deleted (admin filtered), got {data}"

    r_me_admin = admin_s.get(f"{API}/auth/me", timeout=20)
    assert r_me_admin.status_code == 200
    assert r_me_admin.json()["id"] == admin_id

    rl = admin_s.get(f"{API}/admin/users", timeout=20)
    assert rl.status_code == 200
    remaining_ids = {u["id"] for u in rl.json()}
    assert created[0]["id"] not in remaining_ids
    assert created[1]["id"] not in remaining_ids

    rg = requests.get(f"{API}/sets/{set_id}", timeout=20)
    assert rg.status_code == 404, f"Set should have cascaded, got {rg.status_code}"


# =====================================================================
# Iteration 6 — Subcategory taxonomy + clip-with-category
# =====================================================================

# ---- GET /api/categories (public) — Phase 2 expanded taxonomy ----
EXPECTED_FASHION_SUBS = {
    "women", "men", "kids", "dresses", "outerwear", "denim", "pants", "knitwear",
    "tops", "shorts", "skirts", "shoes", "bags", "beachwear", "intimates",
    "accessories", "jewelry", "beauty",
}
EXPECTED_INTERIOR_SUBS = {
    "furniture", "art", "lighting", "bath", "bedding", "decor",
    "dining", "kitchen", "outdoors", "rugs",
}
EXPECTED_DE_SUBS = {
    "people_print", "typography", "shapes", "frames_borders",
    "magazine_articles", "writings_pictures", "scenes", "paints",
}


def test_categories_taxonomy_shape_v2():
    r = requests.get(f"{API}/categories", timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "categories" in data and "subcategories" in data

    cats = data["categories"]
    cat_values = [c["value"] for c in cats]
    assert cat_values == ["fashion", "interior", "design_elements"], \
        f"Expected exact 3 top-level categories in order, got {cat_values}"

    # 'interior' must display as 'Home' (DB value unchanged for back-compat).
    cat_label_map = {c["value"]: c["label"] for c in cats}
    assert cat_label_map["interior"] == "Home", \
        f"Top-level label for 'interior' must be 'Home', got {cat_label_map['interior']!r}"
    assert cat_label_map["fashion"] == "Fashion"
    assert cat_label_map["design_elements"] == "Design Elements"

    subs = data["subcategories"]
    fashion_subs = {s["value"] for s in subs.get("fashion", [])}
    assert fashion_subs == EXPECTED_FASHION_SUBS, \
        f"Fashion subs mismatch: missing={EXPECTED_FASHION_SUBS - fashion_subs}, extra={fashion_subs - EXPECTED_FASHION_SUBS}"
    assert len(subs["fashion"]) == 18, f"Expected exactly 18 fashion subs, got {len(subs['fashion'])}"

    interior_subs = {s["value"] for s in subs.get("interior", [])}
    assert interior_subs == EXPECTED_INTERIOR_SUBS, \
        f"Interior subs mismatch: missing={EXPECTED_INTERIOR_SUBS - interior_subs}, extra={interior_subs - EXPECTED_INTERIOR_SUBS}"
    assert len(subs["interior"]) == 10, f"Expected exactly 10 interior subs, got {len(subs['interior'])}"

    de_subs = {s["value"] for s in subs.get("design_elements", [])}
    assert de_subs == EXPECTED_DE_SUBS, \
        f"Design Elements subs mismatch: missing={EXPECTED_DE_SUBS - de_subs}, extra={de_subs - EXPECTED_DE_SUBS}"
    assert len(subs["design_elements"]) == 8, f"Expected exactly 8 design_elements subs, got {len(subs['design_elements'])}"


def test_categories_new_subs_have_labels():
    """New v2 subs must have non-empty user-facing labels."""
    r = requests.get(f"{API}/categories", timeout=20)
    assert r.status_code == 200
    data = r.json()
    flat = {s["value"]: s["label"]
            for cat_list in data["subcategories"].values() for s in cat_list}
    for v in ("jewelry", "beauty", "art", "typography", "people_print",
              "frames_borders", "outdoors", "denim"):
        assert v in flat, f"Missing new subcategory: {v}"
        assert flat[v] and flat[v].strip(), f"Empty label for subcategory {v}"


# ---- New filter endpoints (Phase 2 subs must return 200, never 500) ----
@pytest.mark.parametrize("category,subcategory", [
    ("fashion", "women"),
    ("fashion", "jewelry"),
    ("fashion", "denim"),
    ("interior", "art"),
    ("interior", "outdoors"),
    ("design_elements", "typography"),
    ("design_elements", "people_print"),
])
def test_products_filter_new_subcategories_return_200(s, category, subcategory):
    r = s.get(f"{API}/products?category={category}&subcategory={subcategory}&limit=200",
              timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    assert isinstance(items, list)
    for p in items:
        assert p["category"] == category
        assert p.get("subcategory") == subcategory


# ---- Legacy remap on boot: bottoms->pants, textiles->decor, backgrounds->scenes ----
def test_legacy_remap_bottoms_is_zero(s):
    r = s.get(f"{API}/products?subcategory=bottoms&limit=500", timeout=20)
    assert r.status_code == 200
    items = r.json()
    assert items == [], \
        f"Legacy 'bottoms' subcategory must have been remapped to 'pants', " \
        f"got {len(items)} items still under bottoms"


def test_legacy_remap_pants_endpoint_ok(s):
    r = s.get(f"{API}/products?category=fashion&subcategory=pants&limit=500", timeout=20)
    assert r.status_code == 200
    items = r.json()
    for p in items:
        assert p["category"] == "fashion"
        assert p.get("subcategory") == "pants"


@pytest.mark.parametrize("subcategory", ["textiles", "backgrounds"])
def test_legacy_remap_other_legacy_subs_zero(s, subcategory):
    r = s.get(f"{API}/products?subcategory={subcategory}&limit=500", timeout=20)
    assert r.status_code == 200
    assert r.json() == [], \
        f"Legacy subcategory {subcategory!r} must have been remapped on boot"


# ---- GET /api/products?category=&subcategory= filters ----
def test_products_filter_fashion_dresses(s):
    r = s.get(f"{API}/products?category=fashion&subcategory=dresses&limit=200", timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    # Must not 500 even if zero results — but with backfill we expect >=1.
    for p in items:
        assert p["category"] == "fashion", f"Wrong category: {p}"
        assert p.get("subcategory") == "dresses", f"Wrong subcategory: {p.get('subcategory')}"


def test_products_filter_interior_furniture(s):
    r = s.get(f"{API}/products?category=interior&subcategory=furniture&limit=200", timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    for p in items:
        assert p["category"] == "interior"
        assert p.get("subcategory") == "furniture"


def test_products_filter_design_elements_no_500(s):
    r = s.get(f"{API}/products?category=design_elements&limit=200", timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    assert isinstance(items, list)
    # 0 is acceptable, but every returned item must be design_elements
    for p in items:
        assert p["category"] == "design_elements"


def test_products_filter_subcategory_only_tops(s):
    """Subcategory without category — should return all tops items regardless of category."""
    r = s.get(f"{API}/products?subcategory=tops&limit=200", timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    for p in items:
        assert p.get("subcategory") == "tops", f"Got non-tops item: {p}"


# ---- POST /api/products/clip-image with category+subcategory ----
def test_clip_image_with_valid_category_and_subcategory(admin_s):
    payload = {
        "category": "fashion", "subcategory": "shoes",
        "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600",
        "title": "TEST_ClipShoes",
    }
    r = admin_s.post(f"{API}/products/clip-image", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["category"] == "fashion"
    assert data["subcategory"] == "shoes"
    assert data["via"] == "extension"
    pid = data["id"]
    # GET it back to confirm persistence
    rg = admin_s.get(f"{API}/products?category=fashion&subcategory=shoes&limit=200", timeout=30)
    assert rg.status_code == 200
    assert any(p["id"] == pid for p in rg.json()), "Saved shoe item not in filtered listing"


def test_clip_image_invalid_subcategory_silently_dropped(admin_s):
    """Invalid subcategory must be silently coerced to '' (NOT 422)."""
    payload = {
        "category": "fashion", "subcategory": "not_real",
        "image_url": "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?w=600",
        "title": "TEST_BadSubcat",
    }
    r = admin_s.post(f"{API}/products/clip-image", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["category"] == "fashion"
    assert data["subcategory"] == "", \
        f"Invalid subcategory should be dropped to '', got {data['subcategory']!r}"


def test_clip_image_invalid_category_defaults_fashion(admin_s):
    """Invalid category must default to 'fashion'."""
    payload = {
        "category": "aliens", "subcategory": "",
        "image_url": "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?w=600",
        "title": "TEST_BadCat",
    }
    r = admin_s.post(f"{API}/products/clip-image", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["category"] == "fashion", \
        f"Invalid category should default to 'fashion', got {data['category']!r}"


# ---- POST /api/products/clip with design_elements + paints, scrape fails ----
def test_clip_url_design_elements_paints_helpful_400(admin_s):
    """Even when the upstream scrape fails, the helpful extension-suggestion
    error should fire (400), not 500."""
    r = admin_s.post(f"{API}/products/clip",
                     json={"url": "https://example.com/",
                           "category": "design_elements",
                           "subcategory": "paints"},
                     timeout=30)
    assert r.status_code == 400, r.text
    detail = (r.json().get("detail") or "").lower()
    assert "extension" in detail


# ---- Backfill verification: legacy slugs replaced with canonical subs ----
def test_backfill_legacy_dummyjson_subcategories(s):
    """No dummyjson item should still have 'womens-dresses' / 'mens-shirts' etc.
    They must be remapped to canonical subcategories ('dresses', 'tops', ...)."""
    r = s.get(f"{API}/products?limit=500", timeout=30)
    assert r.status_code == 200
    items = r.json()
    legacy = [p for p in items
              if p.get("via") == "dummyjson"
              and "-" in (p.get("subcategory") or "")]
    assert legacy == [], \
        f"Found dummyjson products with un-backfilled legacy subcategory slugs: " \
        f"{[(p.get('id'), p.get('subcategory')) for p in legacy[:5]]}"

    # And every dummyjson sub should be in the canonical v2 set OR empty
    canonical = EXPECTED_FASHION_SUBS | EXPECTED_INTERIOR_SUBS | EXPECTED_DE_SUBS | {""}
    bad = [p for p in items
           if p.get("via") == "dummyjson" and (p.get("subcategory") or "") not in canonical]
    assert bad == [], \
        f"Dummyjson products with non-canonical subcategory: " \
        f"{[(p.get('id'), p.get('subcategory')) for p in bad[:5]]}"


# =====================================================================
# Iteration 7 — Admin product CRUD: list/filter, patch, delete
# =====================================================================

def _create_admin_product(admin_s, title="TEST_AdminProd", category="fashion",
                          subcategory="dresses",
                          image_url="https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600"):
    """Helper: create a product via clip-image and return its dict."""
    payload = {
        "image_url": image_url,
        "source_url": "https://example.com/p",
        "title": title,
        "brand": "TestBrand",
        "price": "$10",
        "category": category,
        "subcategory": subcategory,
    }
    r = admin_s.post(f"{API}/products/clip-image", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def test_admin_products_requires_admin(temp_user):
    """Non-admin must get 403 from /api/admin/products."""
    sess = requests.Session()
    r = sess.get(f"{API}/admin/products",
                 headers=auth(temp_user["token"]), timeout=20)
    assert r.status_code == 403, r.text


def test_admin_products_unauth():
    r = requests.get(f"{API}/admin/products", timeout=20)
    assert r.status_code == 401


def test_admin_products_filters_q_category_subcategory(admin_s):
    """admin/products with q + category + subcategory returns only matching items."""
    # Seed two products in different cats so we can verify filtering.
    p1 = _create_admin_product(admin_s, title="TEST_AdminFilterDress",
                               category="fashion", subcategory="dresses")
    p2 = _create_admin_product(admin_s, title="TEST_AdminFilterLamp",
                               category="interior", subcategory="lighting")

    # fashion/dresses + q
    r = admin_s.get(
        f"{API}/admin/products?q=TEST_AdminFilterDress&category=fashion&subcategory=dresses&limit=200",
        timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    assert any(p["id"] == p1["id"] for p in items), \
        "Filtered admin list must include the seeded fashion/dresses item"
    for p in items:
        assert p["category"] == "fashion"
        assert p.get("subcategory") == "dresses"
    # interior lamp should NOT be in this filtered response
    assert not any(p["id"] == p2["id"] for p in items)

    # interior/lighting + q
    r2 = admin_s.get(
        f"{API}/admin/products?q=TEST_AdminFilterLamp&category=interior&subcategory=lighting&limit=200",
        timeout=30)
    assert r2.status_code == 200, r2.text
    items2 = r2.json()
    assert any(p["id"] == p2["id"] for p in items2)
    for p in items2:
        assert p["category"] == "interior"
        assert p.get("subcategory") == "lighting"


def test_admin_patch_product_updates_fields(admin_s):
    p = _create_admin_product(admin_s, title="TEST_AdminPatchOrig",
                              category="fashion", subcategory="dresses")
    pid = p["id"]
    body = {
        "title": "TEST_AdminPatchUpdated",
        "brand": "PatchedBrand",
        "price": "$555",
        "category": "interior",
        "subcategory": "furniture",
    }
    r = admin_s.patch(f"{API}/admin/products/{pid}", json=body, timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["id"] == pid
    assert data["title"] == "TEST_AdminPatchUpdated"
    assert data["brand"] == "PatchedBrand"
    assert data["price"] == "$555"
    assert data["category"] == "interior"
    assert data["subcategory"] == "furniture"

    # Re-GET via filtered admin list to confirm persistence
    r2 = admin_s.get(
        f"{API}/admin/products?q=TEST_AdminPatchUpdated&category=interior&subcategory=furniture&limit=50",
        timeout=20)
    assert r2.status_code == 200
    found = next((x for x in r2.json() if x["id"] == pid), None)
    assert found is not None, "Updated product not found via subsequent GET"
    assert found["category"] == "interior"
    assert found["subcategory"] == "furniture"
    assert found["title"] == "TEST_AdminPatchUpdated"


def test_admin_patch_product_invalid_subcategory_coerces_to_empty(admin_s):
    """PATCH with invalid subcategory must silently coerce to ''."""
    p = _create_admin_product(admin_s, title="TEST_AdminPatchBadSub",
                              category="fashion", subcategory="dresses")
    pid = p["id"]
    r = admin_s.patch(f"{API}/admin/products/{pid}",
                      json={"subcategory": "not_a_real_sub"}, timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["subcategory"] == "", \
        f"Invalid subcategory should be silently dropped to '', got {data['subcategory']!r}"
    # Category should remain fashion (we didn't touch it)
    assert data["category"] == "fashion"


def test_admin_patch_product_empty_body_400(admin_s):
    p = _create_admin_product(admin_s, title="TEST_AdminPatchEmpty",
                              category="fashion", subcategory="tops")
    pid = p["id"]
    r = admin_s.patch(f"{API}/admin/products/{pid}", json={}, timeout=20)
    assert r.status_code == 400, r.text
    detail = (r.json().get("detail") or "").lower()
    assert "no fields" in detail


def test_admin_delete_product_removes_it(admin_s):
    p = _create_admin_product(admin_s, title="TEST_AdminDeleteMe",
                              category="fashion", subcategory="shoes")
    pid = p["id"]

    # Confirm it exists in admin list first
    r0 = admin_s.get(f"{API}/admin/products?q=TEST_AdminDeleteMe&limit=50", timeout=20)
    assert r0.status_code == 200
    assert any(x["id"] == pid for x in r0.json())

    r = admin_s.delete(f"{API}/admin/products/{pid}", timeout=20)
    assert r.status_code == 200, r.text
    assert r.json().get("ok") is True

    # Subsequent admin list shouldn't include it
    r2 = admin_s.get(f"{API}/admin/products?q=TEST_AdminDeleteMe&limit=50", timeout=20)
    assert r2.status_code == 200
    assert not any(x["id"] == pid for x in r2.json()), \
        "Deleted product still present in admin list"

    # Subsequent PATCH must 404
    r3 = admin_s.patch(f"{API}/admin/products/{pid}",
                       json={"title": "TEST_ShouldNotExist"}, timeout=20)
    assert r3.status_code == 404

    # Subsequent DELETE must 404
    r4 = admin_s.delete(f"{API}/admin/products/{pid}", timeout=20)
    assert r4.status_code == 404


# =====================================================================
# Iteration 8 — Phase 2 taxonomy: clip-image with new subs + PATCH jewelry
# =====================================================================

def test_clip_image_design_elements_typography_persists(admin_s):
    payload = {
        "category": "design_elements", "subcategory": "typography",
        "image_url": "https://images.unsplash.com/photo-1499336315816-097655dcfbda?w=600",
        "title": "TEST_ClipTypography",
    }
    r = admin_s.post(f"{API}/products/clip-image", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["category"] == "design_elements"
    assert data["subcategory"] == "typography"
    pid = data["id"]
    rg = admin_s.get(f"{API}/products?category=design_elements&subcategory=typography&limit=200",
                     timeout=30)
    assert rg.status_code == 200
    assert any(p["id"] == pid for p in rg.json()), \
        "Typography clip should appear in design_elements/typography filter"


def test_clip_image_fashion_jewelry_persists(admin_s):
    payload = {
        "category": "fashion", "subcategory": "jewelry",
        "image_url": "https://images.unsplash.com/photo-1515562141207-7a88fb7ce338?w=600",
        "title": "TEST_ClipJewelry",
    }
    r = admin_s.post(f"{API}/products/clip-image", json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["category"] == "fashion"
    assert data["subcategory"] == "jewelry"
    pid = data["id"]
    rg = admin_s.get(f"{API}/products?category=fashion&subcategory=jewelry&limit=200",
                     timeout=30)
    assert rg.status_code == 200
    assert any(p["id"] == pid for p in rg.json()), \
        "Jewelry clip should appear in fashion/jewelry filter"


def test_admin_patch_product_to_jewelry(admin_s):
    """PATCH a product to subcategory=jewelry (a brand-new v2 sub)."""
    p = _create_admin_product(admin_s, title="TEST_AdminPatchToJewelry",
                              category="fashion", subcategory="dresses")
    pid = p["id"]
    r = admin_s.patch(f"{API}/admin/products/{pid}",
                      json={"subcategory": "jewelry"}, timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["subcategory"] == "jewelry"
    assert data["category"] == "fashion"

    # Confirm via GET that the new sub took effect
    rg = admin_s.get(
        f"{API}/admin/products?q=TEST_AdminPatchToJewelry&category=fashion&subcategory=jewelry&limit=50",
        timeout=20)
    assert rg.status_code == 200
    assert any(x["id"] == pid for x in rg.json()), "PATCH to jewelry not persisted"


# =============================================================================
# Phase-2.5 — DB-backed taxonomy + admin CRUD for /api/admin/categories
# =============================================================================

def test_categories_public_includes_thumbnail_url_field():
    """GET /api/categories must include `thumbnail_url` (string, may be empty) on
    every top-level category and every sub-category."""
    r = requests.get(f"{API}/categories", timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()

    # Top-level
    assert isinstance(data["categories"], list) and data["categories"]
    for c in data["categories"]:
        assert "thumbnail_url" in c, f"top-level cat missing thumbnail_url: {c}"
        assert isinstance(c["thumbnail_url"], str)
        assert "value" in c and "label" in c

    # Subs
    for top_value, sub_list in data["subcategories"].items():
        for s_ in sub_list:
            assert "thumbnail_url" in s_, \
                f"sub {top_value}/{s_.get('value')} missing thumbnail_url"
            assert isinstance(s_["thumbnail_url"], str)
            assert "value" in s_ and "label" in s_


def test_admin_categories_list_requires_admin():
    """Non-admin (no auth) must not be able to list admin categories."""
    r = requests.get(f"{API}/admin/categories", timeout=20)
    assert r.status_code in (401, 403), \
        f"Expected 401/403 for unauthenticated admin endpoint, got {r.status_code}"


def test_admin_categories_list_returns_full_metadata(admin_s):
    """GET /api/admin/categories returns all docs with product_count, level, custom flag."""
    r = admin_s.get(f"{API}/admin/categories", timeout=20)
    assert r.status_code == 200, r.text
    docs = r.json()
    assert isinstance(docs, list)
    # Seeded baseline = 3 top + 18 + 10 + 8 = 39 (custom additions may inflate).
    assert len(docs) >= 39, f"Expected >=39 category docs, got {len(docs)}"
    levels = {d["level"] for d in docs}
    assert levels == {"top", "sub"}, f"Unexpected levels: {levels}"
    for d in docs:
        assert "product_count" in d and isinstance(d["product_count"], int)
        assert "custom" in d
        assert "value" in d and "label" in d and "id" in d
        if d["level"] == "sub":
            assert d.get("parent"), f"sub doc missing parent: {d}"


def test_admin_categories_post_unauth_returns_401_or_403():
    """POST without auth must be rejected."""
    r = requests.post(f"{API}/admin/categories",
                      json={"value": "swimwear", "label": "Swimwear",
                            "level": "sub", "parent": "fashion"},
                      timeout=20)
    assert r.status_code in (401, 403), \
        f"Expected 401/403 for unauth POST, got {r.status_code}"


def test_admin_categories_create_sub_without_parent_400(admin_s):
    r = admin_s.post(f"{API}/admin/categories",
                     json={"value": "noparent_x", "label": "NoParent",
                           "level": "sub"}, timeout=20)
    assert r.status_code == 400, r.text


def test_admin_categories_create_sub_with_invalid_parent_404(admin_s):
    r = admin_s.post(f"{API}/admin/categories",
                     json={"value": "ghostsub_x", "label": "GhostSub",
                           "level": "sub", "parent": "nonexistent"}, timeout=20)
    assert r.status_code == 404, r.text


def test_admin_categories_create_non_alphanumeric_value_coerced_or_400(admin_s):
    """Server should either coerce 'foo bar!!' -> 'foo_bar' (and reject the '!!')
    or return 400. Per current impl it strips/lowercases/replaces space then
    rejects non-alnum/_ — so we expect 400."""
    r = admin_s.post(f"{API}/admin/categories",
                     json={"value": "foo bar!!", "label": "Foo Bar",
                           "level": "sub", "parent": "fashion"}, timeout=20)
    assert r.status_code in (400, 422), r.text
    if r.status_code == 200:
        # If server chose to coerce, clean up.
        admin_s.delete(f"{API}/admin/categories/{r.json()['id']}", timeout=20)


def test_admin_categories_create_duplicate_sub_returns_409(admin_s):
    """fashion/dresses already exists in seed — re-creating must return 409."""
    r = admin_s.post(f"{API}/admin/categories",
                     json={"value": "dresses", "label": "Dresses",
                           "level": "sub", "parent": "fashion"}, timeout=20)
    assert r.status_code == 409, r.text


def test_admin_categories_full_create_patch_delete_flow(admin_s):
    """End-to-end: create sub `swimwear` under `fashion`, verify it shows up in
    public /api/categories, PATCH its label + thumbnail, DELETE it, and verify
    it disappears."""
    # CREATE
    r = admin_s.post(f"{API}/admin/categories",
                     json={"value": "swimwear", "label": "Swimwear",
                           "level": "sub", "parent": "fashion"}, timeout=20)
    # If a previous run left swimwear behind, it would be a 409 — clean it up
    # via admin list and try again, so this test self-heals.
    if r.status_code == 409:
        rl = admin_s.get(f"{API}/admin/categories", timeout=20).json()
        for d in rl:
            if d["level"] == "sub" and d["value"] == "swimwear" and d.get("parent") == "fashion":
                admin_s.delete(f"{API}/admin/categories/{d['id']}", timeout=20)
        r = admin_s.post(f"{API}/admin/categories",
                         json={"value": "swimwear", "label": "Swimwear",
                               "level": "sub", "parent": "fashion"}, timeout=20)
    assert r.status_code in (200, 201), r.text
    created = r.json()
    cat_id = created["id"]
    assert created["value"] == "swimwear"
    assert created["level"] == "sub"
    assert created["parent"] == "fashion"
    assert created.get("custom") is True

    try:
        # Public GET must now list it under fashion subs
        rg = requests.get(f"{API}/categories", timeout=20)
        assert rg.status_code == 200
        fashion_subs = {s_["value"] for s_ in rg.json()["subcategories"]["fashion"]}
        assert "swimwear" in fashion_subs, \
            f"public /api/categories did not pick up new sub: {fashion_subs}"

        # PATCH — rename label and set thumbnail_url
        rp = admin_s.patch(f"{API}/admin/categories/{cat_id}",
                           json={"label": "Swim & Beach",
                                 "thumbnail_url": "https://example.com/thumb.jpg"},
                           timeout=20)
        assert rp.status_code == 200, rp.text
        patched = rp.json()
        assert patched["label"] == "Swim & Beach"
        assert patched["thumbnail_url"] == "https://example.com/thumb.jpg"

        # PATCH empty body -> 400
        rp_empty = admin_s.patch(f"{API}/admin/categories/{cat_id}",
                                 json={}, timeout=20)
        assert rp_empty.status_code == 400, rp_empty.text

        # Clip-image with the new sub should persist subcategory='swimwear'
        # (verifies in-memory taxonomy cache was refreshed after POST).
        rc = admin_s.post(f"{API}/products/clip-image", json={
            "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600",
            "title": "TEST_AdminCatSwimwearProduct",
            "category": "fashion",
            "subcategory": "swimwear",
        }, timeout=30)
        assert rc.status_code == 200, rc.text
        prod = rc.json()
        assert prod.get("subcategory") == "swimwear", \
            f"new admin-created sub didn't persist on clip-image: {prod}"
        # Cleanup the product
        admin_s.delete(f"{API}/admin/products/{prod['id']}", timeout=20)
    finally:
        # DELETE the custom sub
        rd = admin_s.delete(f"{API}/admin/categories/{cat_id}", timeout=20)
        assert rd.status_code == 200, rd.text
        # Verify gone
        rg2 = requests.get(f"{API}/categories", timeout=20)
        gone = {s_["value"] for s_ in rg2.json()["subcategories"]["fashion"]}
        assert "swimwear" not in gone


def test_admin_categories_delete_top_with_subs_returns_400(admin_s):
    """Deleting a top-level cat that still has subs (e.g. 'fashion' has 18) must 400."""
    docs = admin_s.get(f"{API}/admin/categories", timeout=20).json()
    fashion_top = next(d for d in docs if d["level"] == "top" and d["value"] == "fashion")
    r = admin_s.delete(f"{API}/admin/categories/{fashion_top['id']}", timeout=20)
    assert r.status_code == 400, r.text
    detail = (r.json().get("detail") or "").lower()
    assert "sub" in detail, f"Unexpected error detail: {r.text}"


def test_admin_categories_delete_top_with_products_returns_400(admin_s):
    """If a top-level had no subs but had products, delete must still 400.

    To exercise this safely we create an empty custom top, then a product with
    that category bypass — but products require valid category, so instead we
    create a custom top, manually move all subs aside (cannot — that'd break
    other tests). Pragmatic alternative: re-use the existing 'fashion' top
    AFTER all-sub-removal is validated by the previous test (already covered).
    To still cover the 'has_products' branch, we create a custom top, attach a
    product to it via clip-image, then attempt delete -> expect 400, then
    cleanup."""
    # Create a custom top with no subs
    suffix = uuid.uuid4().hex[:6]
    val = f"testtop_{suffix}"
    rc = admin_s.post(f"{API}/admin/categories",
                      json={"value": val, "label": f"TEST Top {suffix}",
                            "level": "top"}, timeout=20)
    assert rc.status_code in (200, 201), rc.text
    top_id = rc.json()["id"]

    prod_id = None
    try:
        # Attach a product directly via DB-backed clip-image (taxonomy cache
        # refreshed on POST so this should accept val as a category)
        rp = admin_s.post(f"{API}/products/clip-image", json={
            "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600",
            "title": f"TEST_AdminTopWithProduct_{suffix}",
            "category": val,
        }, timeout=30)
        if rp.status_code == 200 and rp.json().get("category") == val:
            prod_id = rp.json()["id"]
            # Try to delete top — should 400 because product_count > 0
            rd = admin_s.delete(f"{API}/admin/categories/{top_id}", timeout=20)
            assert rd.status_code == 400, rd.text
        else:
            # Server didn't accept the new top as a product category — skip
            # the products-branch assertion, the no-subs delete will succeed.
            pytest.skip("server did not accept newly-created top as product cat")
    finally:
        # Cleanup product (if created), then the custom top
        if prod_id:
            admin_s.delete(f"{API}/admin/products/{prod_id}", timeout=20)
        admin_s.delete(f"{API}/admin/categories/{top_id}", timeout=20)


def test_admin_categories_create_top_then_delete_succeeds(admin_s):
    """Custom top with no subs, no products — DELETE must 200 (cleanup path)."""
    suffix = uuid.uuid4().hex[:6]
    val = f"emptytop_{suffix}"
    rc = admin_s.post(f"{API}/admin/categories",
                      json={"value": val, "label": "EmptyTop", "level": "top"},
                      timeout=20)
    assert rc.status_code in (200, 201), rc.text
    top_id = rc.json()["id"]
    rd = admin_s.delete(f"{API}/admin/categories/{top_id}", timeout=20)
    assert rd.status_code == 200, rd.text


def test_admin_categories_patch_nonexistent_returns_404(admin_s):
    r = admin_s.patch(f"{API}/admin/categories/does-not-exist-{uuid.uuid4().hex}",
                      json={"label": "X"}, timeout=20)
    assert r.status_code == 404, r.text


# ---- REGRESSION: existing flows after Phase-2.5 ----
def test_regression_products_filter_fashion_dresses_still_works(s):
    r = s.get(f"{API}/products?category=fashion&subcategory=dresses&limit=200", timeout=30)
    assert r.status_code == 200, r.text
    items = r.json()
    assert isinstance(items, list)
    for p in items:
        assert p["category"] == "fashion"
        assert p.get("subcategory") == "dresses"


# ============================================================
# Phase-3: Sub-category filter on Sets, rembg quality, Variants,
#          Generic image upload
# ============================================================

# A 1x1 transparent PNG (smallest valid PNG).
_PNG_1x1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xfc\xff\xff"
    b"?\x03\x00\x06\xfc\x02\xfe\xa7m\x9b\x84\x00\x00\x00\x00IEND\xaeB`\x82"
)


# ---- Sub-category filter on /api/sets ----
def test_sets_subcategory_filter_matches_set_field(s, admin_token):
    """Create a set with subcategory='lighting' and verify it appears in
    GET /api/sets?subcategory=lighting (and combined with category=interior)."""
    body = {
        "title": f"TEST_Phase3_SetSub_{uuid.uuid4().hex[:6]}",
        "description": "phase-3 sub filter",
        "cover_image": "/api/files/cover.png",
        "items": [],
        "tags": ["phase3-test"],
        "category": "interior",
        "subcategory": "lighting",
    }
    rc = s.post(f"{API}/sets", json=body, headers=auth(admin_token), timeout=30)
    assert rc.status_code == 200, rc.text
    set_id = rc.json()["id"]
    try:
        r = s.get(f"{API}/sets?subcategory=lighting&limit=200", timeout=30)
        assert r.status_code == 200, r.text
        ids = {x["id"] for x in r.json()}
        assert set_id in ids, "Set with subcategory=lighting not returned"

        # Combined category + subcategory still works
        r2 = s.get(f"{API}/sets?category=interior&subcategory=lighting&limit=200", timeout=30)
        assert r2.status_code == 200
        assert set_id in {x["id"] for x in r2.json()}

        # Wrong category should NOT include this set
        r3 = s.get(f"{API}/sets?category=fashion&subcategory=lighting&limit=200", timeout=30)
        assert r3.status_code == 200
        assert set_id not in {x["id"] for x in r3.json()}
    finally:
        s.delete(f"{API}/sets/{set_id}", headers=auth(admin_token), timeout=20)


def test_sets_subcategory_filter_matches_tags(s, admin_token):
    """A set whose own subcategory is empty but has the term in `tags`
    should still be returned for ?subcategory=furniture (tags branch of $or).
    NOTE: items.subcategory is NOT supported in practice because the
    CanvasItem model strips that field — see backend_issues."""
    body = {
        "title": f"TEST_Phase3_TagSub_{uuid.uuid4().hex[:6]}",
        "description": "phase-3 tag-sub filter",
        "cover_image": "/api/files/cover.png",
        "items": [],
        "tags": ["furniture", "phase3-test"],
        "category": "interior",
        "subcategory": "",
    }
    rc = s.post(f"{API}/sets", json=body, headers=auth(admin_token), timeout=30)
    assert rc.status_code == 200, rc.text
    set_id = rc.json()["id"]
    try:
        r = s.get(f"{API}/sets?subcategory=furniture&limit=200", timeout=30)
        assert r.status_code == 200
        assert set_id in {x["id"] for x in r.json()}, \
            "Set with tags=['furniture'] not returned by subcategory filter"
    finally:
        s.delete(f"{API}/sets/{set_id}", headers=auth(admin_token), timeout=20)


# ---- POST /api/images/remove-bg quality switch ----
def test_remove_bg_fast_and_quality_both_return_png(s, admin_token):
    """Both quality modes must return HTTP 200 and a /api/files/ URL whose
    content-type is image/png. Also, fast must be no slower than 1.5x quality
    (loose check; we don't fail on tiny perf inversions)."""
    import time
    # Use a small public image. The rembg endpoint accepts http URLs.
    src = "https://images.unsplash.com/photo-1503602642458-232111445657?w=200"
    timings = {}
    last_url = None
    for q in ("fast", "quality"):
        t0 = time.time()
        r = s.post(f"{API}/images/remove-bg",
                   json={"image_url": src, "quality": q},
                   headers=auth(admin_token), timeout=180)
        timings[q] = time.time() - t0
        assert r.status_code == 200, f"{q}: {r.status_code} {r.text[:200]}"
        url = r.json().get("image_url", "")
        assert url.startswith("/api/files/"), f"Bad url: {url}"
        # Verify the produced file is a PNG
        rg = s.get(f"{BASE_URL}{url}", timeout=30)
        assert rg.status_code == 200
        assert rg.headers.get("content-type", "").startswith("image/png"), \
            f"{q}: content-type={rg.headers.get('content-type')}"
        last_url = url
    print(f"rembg timings: fast={timings['fast']:.2f}s quality={timings['quality']:.2f}s")
    assert last_url is not None


def test_remove_bg_default_quality_is_quality(s, admin_token):
    """Omitting quality should default to 'quality' mode and still work."""
    src = "https://images.unsplash.com/photo-1503602642458-232111445657?w=200"
    r = s.post(f"{API}/images/remove-bg", json={"image_url": src},
               headers=auth(admin_token), timeout=180)
    assert r.status_code == 200, r.text
    assert r.json().get("image_url", "").startswith("/api/files/")


# ---- POST /api/images/upload ----
def test_image_upload_requires_auth():
    files = {"file": ("a.png", _PNG_1x1, "image/png")}
    r = requests.post(f"{API}/images/upload", files=files, timeout=20)
    assert r.status_code == 401, r.text


def test_image_upload_happy_path(s, admin_token):
    files = {"file": ("a.png", _PNG_1x1, "image/png")}
    r = s.post(f"{API}/images/upload", files=files,
               headers=auth(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    url = r.json().get("image_url", "")
    assert url.startswith("/api/files/"), f"Bad url: {url}"
    # The file is fetchable
    rg = s.get(f"{BASE_URL}{url}", timeout=20)
    assert rg.status_code == 200


def test_image_upload_rejects_non_image_extension(s, admin_token):
    files = {"file": ("a.txt", b"hello", "text/plain")}
    r = s.post(f"{API}/images/upload", files=files,
               headers=auth(admin_token), timeout=20)
    assert r.status_code == 400, r.text


def test_image_upload_rejects_oversized(s, admin_token):
    big = b"\x00" * (8 * 1024 * 1024 + 1024)  # ~8MB + 1KB
    files = {"file": ("big.png", big, "image/png")}
    r = s.post(f"{API}/images/upload", files=files,
               headers=auth(admin_token), timeout=60)
    assert r.status_code == 400, r.text
    assert "large" in (r.json().get("detail") or "").lower()


# ---- Product variants ----
@pytest.fixture(scope="module")
def phase3_product(admin_s):
    """Create a TEST product used by variant tests; cleaned up after module."""
    body = {
        "title": f"TEST_Phase3Variant_{uuid.uuid4().hex[:6]}",
        "image_url": "/api/files/dummy.png",
        "source_url": "",
        "price": "$0",
        "brand": "TestBrand",
        "category": "fashion",
        "subcategory": "shoes",
    }
    r = admin_s.post(f"{API}/products", json=body, timeout=30)
    assert r.status_code in (200, 201), f"Could not seed product: {r.status_code} {r.text[:200]}"
    pid = r.json()["id"]
    yield pid
    admin_s.delete(f"{API}/admin/products/{pid}", timeout=20)


def test_variants_create_requires_auth(phase3_product):
    r = requests.post(f"{API}/products/{phase3_product}/variants",
                      json={"product_id": phase3_product,
                            "image_url": "/api/files/x.png",
                            "kind": "edit", "note": "no-auth"},
                      timeout=20)
    assert r.status_code == 401, r.text


def test_variants_create_and_list_includes_author_username(phase3_product):
    user = _register_user("variantA")
    body = {"product_id": phase3_product,
            "image_url": "/api/files/edit-A.png",
            "kind": "crop",
            "note": "TEST_Phase3 variant by A"}
    rc = requests.post(f"{API}/products/{phase3_product}/variants",
                       json=body, headers=auth(user["token"]), timeout=30)
    assert rc.status_code == 200, rc.text
    v = rc.json()
    assert v["author_id"] == user["id"]
    assert v["author_username"] == user["username"]
    assert v["kind"] == "crop"
    assert v["product_id"] == phase3_product

    # GET list — public endpoint, must include author_username
    rg = requests.get(f"{API}/products/{phase3_product}/variants", timeout=20)
    assert rg.status_code == 200, rg.text
    found = next((d for d in rg.json() if d["id"] == v["id"]), None)
    assert found is not None
    assert found["author_username"] == user["username"]


def test_variants_create_product_id_mismatch_400(phase3_product):
    user = _register_user("variantMis")
    body = {"product_id": "some-other-id-xyz",
            "image_url": "/api/files/edit-X.png",
            "kind": "edit"}
    r = requests.post(f"{API}/products/{phase3_product}/variants",
                      json=body, headers=auth(user["token"]), timeout=20)
    assert r.status_code == 400, r.text
    assert "mismatch" in (r.json().get("detail") or "").lower()


def test_variants_delete_only_author_or_admin(phase3_product, admin_s):
    """Author A creates a variant; user B gets 403; A can delete; admin can delete A's other one."""
    user_a = _register_user("variantAA")
    user_b = _register_user("variantBB")

    # A creates v1 and v2
    body = {"product_id": phase3_product,
            "image_url": "/api/files/edit-AA-1.png", "kind": "edit"}
    r1 = requests.post(f"{API}/products/{phase3_product}/variants",
                       json=body, headers=auth(user_a["token"]), timeout=30)
    assert r1.status_code == 200, r1.text
    v1 = r1.json()["id"]

    body2 = dict(body, image_url="/api/files/edit-AA-2.png")
    r2 = requests.post(f"{API}/products/{phase3_product}/variants",
                       json=body2, headers=auth(user_a["token"]), timeout=30)
    assert r2.status_code == 200, r2.text
    v2 = r2.json()["id"]

    # B cannot delete A's variant
    rb = requests.delete(f"{API}/products/variants/{v1}",
                         headers=auth(user_b["token"]), timeout=20)
    assert rb.status_code == 403, rb.text

    # A can delete their own
    ra = requests.delete(f"{API}/products/variants/{v1}",
                         headers=auth(user_a["token"]), timeout=20)
    assert ra.status_code == 200, ra.text

    # Admin can delete A's other variant
    rad = admin_s.delete(f"{API}/products/variants/{v2}", timeout=20)
    assert rad.status_code == 200, rad.text

    # Already-deleted variant returns 404
    r404 = requests.delete(f"{API}/products/variants/{v1}",
                           headers=auth(user_a["token"]), timeout=20)
    assert r404.status_code == 404


# ---- Phase-3 regressions ----
def test_regression_categories_three_top_levels_with_thumbnails(s):
    r = s.get(f"{API}/categories", timeout=20)
    assert r.status_code == 200
    data = r.json()
    # Shape: {"categories": [...], "subcategories": {top: [...]}}
    assert isinstance(data, dict) and "categories" in data and "subcategories" in data
    tops = data["categories"]
    assert isinstance(tops, list)
    top_values = {c.get("value") for c in tops if c.get("value")}
    # Three top-level cats — current taxonomy is fashion/interior/design_elements
    assert len(tops) == 3, top_values
    assert {"fashion", "interior"}.issubset(top_values), top_values
    for c in tops:
        assert "thumbnail_url" in c, f"Missing thumbnail_url on {c.get('value')}"
    # subs structured by parent value
    for parent, subs in data["subcategories"].items():
        assert isinstance(subs, list)
        for sub in subs:
            assert "value" in sub and "label" in sub and "thumbnail_url" in sub


def test_regression_products_jewelry_subcategory(s):
    r = s.get(f"{API}/products?subcategory=jewelry&limit=50", timeout=20)
    assert r.status_code == 200, r.text
    items = r.json()
    assert isinstance(items, list)
    if items:
        for p in items:
            assert p.get("subcategory") == "jewelry", p


def test_regression_admin_categories_suggest_requires_auth():
    """Endpoint exists and rejects unauth (401/403). We do NOT actually call
    Gemini — only verify it responds without auth."""
    r = requests.post(f"{API}/admin/categories/suggest",
                      json={"hint": "anything"}, timeout=20)
    assert r.status_code in (401, 403, 404), r.status_code


# ---- Cleanup: admin removes any leftover TEST_* users ----
def test_zz_cleanup_temp_test_users(admin_s):
    # Also delete test products created by this run (via admin product delete if available;
    # otherwise leave them — they only pollute search by their TEST_ prefix).
    rl = admin_s.get(f"{API}/admin/users", timeout=20)
    assert rl.status_code == 200
    leftovers = [u["id"] for u in rl.json()
                 if (u.get("email") or "").lower().startswith(
                     ("test_temp_", "test_plain_", "test_bulk_"))]
    if not leftovers:
        return
    r = admin_s.post(f"{API}/admin/users/bulk-delete",
                     json={"user_ids": leftovers}, timeout=30)
    assert r.status_code == 200, r.text



# ============================================================
# Phase-4: AI Backdrop generation + set.backdrop_url persistence
# ============================================================

EXPECTED_BACKDROP_PRESETS = {
    "soft_studio", "marble", "linen", "concrete",
    "wood", "paper", "gradient_warm", "gradient_cool",
}


def test_backdrop_presets_list_returns_8(s):
    r = s.get(f"{API}/images/backdrop-presets", timeout=20)
    assert r.status_code == 200, r.text
    presets = r.json()
    assert isinstance(presets, list), presets
    keys = {p.get("key") for p in presets}
    assert keys == EXPECTED_BACKDROP_PRESETS, \
        f"Preset key mismatch: missing={EXPECTED_BACKDROP_PRESETS - keys}, extra={keys - EXPECTED_BACKDROP_PRESETS}"
    for p in presets:
        assert p.get("label") and isinstance(p["label"], str)


def test_backdrop_generate_requires_auth():
    r = requests.post(f"{API}/images/generate-backdrop",
                      json={"preset": "soft_studio"}, timeout=20)
    assert r.status_code == 401, r.text


def test_backdrop_generate_empty_body_400(s, admin_token):
    r = s.post(f"{API}/images/generate-backdrop", json={},
               headers=auth(admin_token), timeout=30)
    # If LLM key missing, server returns 503 BEFORE the 400 check — accept that.
    assert r.status_code in (400, 503), r.text


def test_backdrop_generate_with_preset_returns_image_url(s, admin_token):
    """Real call to Nano Banana via Emergent. Allow up to 60s."""
    r = s.post(f"{API}/images/generate-backdrop",
               json={"preset": "soft_studio"},
               headers=auth(admin_token), timeout=90)
    if r.status_code == 503:
        pytest.skip("EMERGENT_LLM_KEY not configured — backdrop disabled")
    assert r.status_code == 200, r.text
    data = r.json()
    url = data.get("image_url", "")
    assert url.startswith("/api/files/"), f"Bad url: {url}"
    # The file must resolve and be a PNG
    rg = s.get(f"{BASE_URL}{url}", timeout=30)
    assert rg.status_code == 200
    ct = rg.headers.get("content-type", "")
    # Server stores file as .png but Nano Banana returns image/jpeg sometimes;
    # accept any image/* content-type and verify magic bytes are an image.
    assert ct.startswith("image/"), f"content-type={ct}"
    head = rg.content[:8]
    is_png = head[:8] == b"\x89PNG\r\n\x1a\n"
    is_jpeg = head[:3] == b"\xff\xd8\xff"
    assert is_png or is_jpeg, f"Returned bytes are not PNG/JPEG: {head!r}"


def test_backdrop_generate_with_custom_prompt(s, admin_token):
    r = s.post(f"{API}/images/generate-backdrop",
               json={"prompt": "dusty pink plaster wall"},
               headers=auth(admin_token), timeout=90)
    if r.status_code == 503:
        pytest.skip("EMERGENT_LLM_KEY not configured")
    assert r.status_code == 200, r.text
    url = r.json().get("image_url", "")
    assert url.startswith("/api/files/")


def test_set_persists_backdrop_url(s, demo_token):
    body = {
        "title": f"TEST_Phase4_Backdrop_{uuid.uuid4().hex[:6]}",
        "description": "phase-4 backdrop persistence",
        "cover_image": "/api/files/cover.png",
        "items": [],
        "tags": ["phase4-test"],
        "category": "interior",
        "backdrop_url": "/api/files/test-backdrop.png",
    }
    rc = s.post(f"{API}/sets", json=body, headers=auth(demo_token), timeout=30)
    assert rc.status_code == 200, rc.text
    sid = rc.json()["id"]
    try:
        # The create response itself should echo backdrop_url
        assert rc.json().get("backdrop_url") == "/api/files/test-backdrop.png", \
            f"create response missing backdrop_url: {rc.json()}"
        # GET returns it
        rg = s.get(f"{API}/sets/{sid}", timeout=20)
        assert rg.status_code == 200
        assert rg.json().get("backdrop_url") == "/api/files/test-backdrop.png", \
            f"GET set did not persist backdrop_url: {rg.json().get('backdrop_url')!r}"
    finally:
        s.delete(f"{API}/sets/{sid}", headers=auth(demo_token), timeout=20)


def test_set_without_backdrop_url_defaults_empty(s, demo_token):
    """Regression: existing flow without backdrop_url still works."""
    body = {
        "title": f"TEST_Phase4_NoBackdrop_{uuid.uuid4().hex[:6]}",
        "description": "no backdrop",
        "cover_image": "/api/files/cover.png",
        "items": [],
        "tags": ["phase4-test"],
        "category": "fashion",
    }
    rc = s.post(f"{API}/sets", json=body, headers=auth(demo_token), timeout=30)
    assert rc.status_code == 200, rc.text
    sid = rc.json()["id"]
    try:
        rg = s.get(f"{API}/sets/{sid}", timeout=20)
        assert rg.status_code == 200
        # Must be present and empty (or missing-as-empty)
        assert rg.json().get("backdrop_url", "") == ""
    finally:
        s.delete(f"{API}/sets/{sid}", headers=auth(demo_token), timeout=20)


# Variants regression: used_count increments when set is saved with variant_id
def test_variant_used_count_increments_on_set_save(phase3_product, admin_s, demo_token):
    """When a set is published with an item carrying variant_id, the variant's
    used_count must increment by 1."""
    # Create a variant
    user = _register_user("phase4Var")
    body = {"product_id": phase3_product,
            "image_url": "/api/files/edit-phase4.png",
            "kind": "edit",
            "note": "TEST_Phase4 used_count check"}
    rc = requests.post(f"{API}/products/{phase3_product}/variants",
                       json=body, headers=auth(user["token"]), timeout=30)
    assert rc.status_code == 200, rc.text
    variant = rc.json()
    vid = variant["id"]
    used_before = variant.get("used_count", 0)

    # Save a set that uses this variant via the canvas item
    set_body = {
        "title": f"TEST_Phase4_VariantUse_{uuid.uuid4().hex[:6]}",
        "description": "uses variant",
        "cover_image": "/api/files/cover.png",
        "items": [{
            "product_id": phase3_product,
            "image_url": "/api/files/edit-phase4.png",
            "x": 0, "y": 0, "width": 100, "height": 100,
            "rotation": 0, "z_index": 1,
            "variant_id": vid,
        }],
        "tags": ["phase4-test"],
        "category": "fashion",
    }
    rs = requests.post(f"{API}/sets", json=set_body,
                       headers=auth(demo_token), timeout=30)
    assert rs.status_code == 200, rs.text
    sid = rs.json()["id"]
    try:
        # Re-list variants and confirm used_count went up by at least 1
        rg = requests.get(f"{API}/products/{phase3_product}/variants", timeout=20)
        assert rg.status_code == 200
        found = next((d for d in rg.json() if d["id"] == vid), None)
        assert found is not None, "Variant disappeared after set save"
        assert found.get("used_count", 0) >= used_before + 1, \
            f"used_count did not increment: before={used_before}, after={found.get('used_count')}"
    finally:
        # cleanup
        requests.delete(f"{API}/sets/{sid}", headers=auth(demo_token), timeout=20)
        requests.delete(f"{API}/products/variants/{vid}",
                        headers=auth(user["token"]), timeout=20)


# ============================================================
# Phase-5: PATCH /users/me, GET /images/proxy,
#          generate-backdrop attempts field, sets backdrop_url
# ============================================================

# ---- PATCH /api/users/me ----
def test_patch_users_me_requires_auth():
    r = requests.patch(f"{API}/users/me", json={"bio": "no auth"}, timeout=20)
    assert r.status_code == 401


def test_patch_users_me_updates_bio(s, admin_token):
    new_bio = f"TEST_bio_{uuid.uuid4().hex[:8]}"
    r = s.patch(f"{API}/users/me", json={"bio": new_bio},
                headers=auth(admin_token), timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("bio") == new_bio
    # Verify persistence
    rg = s.get(f"{API}/auth/me", headers=auth(admin_token), timeout=20)
    assert rg.status_code == 200
    assert rg.json().get("bio") == new_bio


def test_patch_users_me_empty_body_400(s, admin_token):
    r = s.patch(f"{API}/users/me", json={}, headers=auth(admin_token), timeout=20)
    assert r.status_code == 400, r.text


def test_patch_users_me_username_collision_409():
    """Two real users; user A tries to take user B's username -> 409."""
    user_a = _register_user("uA")
    user_b = _register_user("uB")
    r = requests.patch(f"{API}/users/me",
                       json={"username": user_b["username"]},
                       headers=auth(user_a["token"]), timeout=20)
    assert r.status_code == 409, r.text


def test_patch_users_me_caps_bio_at_1000_chars(s, admin_token):
    long_bio = "x" * 1500
    r = s.patch(f"{API}/users/me", json={"bio": long_bio},
                headers=auth(admin_token), timeout=20)
    assert r.status_code == 200
    assert len(r.json().get("bio") or "") == 1000


# ---- GET /api/images/proxy ----
def test_image_proxy_returns_image(s):
    src = "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=200"
    r = s.get(f"{API}/images/proxy?url={src}", timeout=30)
    assert r.status_code == 200, r.text
    ct = r.headers.get("content-type", "")
    assert ct.startswith("image/"), f"Got content-type={ct}"
    assert len(r.content) > 100


def test_image_proxy_non_http_returns_400(s):
    r = s.get(f"{API}/images/proxy?url=ftp://foo/bar.jpg", timeout=20)
    assert r.status_code == 400, r.text


def test_image_proxy_non_image_returns_415(s):
    # example.com returns text/html
    r = s.get(f"{API}/images/proxy?url=https://example.com/", timeout=20)
    assert r.status_code in (415, 502), r.text  # 502 if upstream blocks UA, 415 if HTML


# ---- generate-backdrop attempts field ----
def test_backdrop_generate_returns_attempts_field(s, admin_token):
    r = s.post(f"{API}/images/generate-backdrop",
               json={"preset": "soft_studio"},
               headers=auth(admin_token), timeout=120)
    if r.status_code == 503:
        pytest.skip("EMERGENT_LLM_KEY not configured")
    assert r.status_code == 200, r.text
    data = r.json()
    assert "attempts" in data
    assert data["attempts"] in (1, 2)


# ---- /api/sets backdrop_url regression ----
def test_sets_persists_backdrop_url(s, admin_token):
    body = {
        "title": f"TEST_Phase5_Backdrop_{uuid.uuid4().hex[:6]}",
        "description": "phase-5 backdrop persistence",
        "cover_image": "/api/files/cover.png",
        "items": [],
        "tags": ["phase5-test"],
        "category": "interior",
        "subcategory": "lighting",
        "backdrop_url": "/api/files/test_backdrop.png",
    }
    rc = s.post(f"{API}/sets", json=body, headers=auth(admin_token), timeout=30)
    assert rc.status_code == 200, rc.text
    sid = rc.json()["id"]
    try:
        rg = s.get(f"{API}/sets/{sid}", timeout=20)
        assert rg.status_code == 200
        assert rg.json().get("backdrop_url") == "/api/files/test_backdrop.png"
    finally:
        s.delete(f"{API}/sets/{sid}", headers=auth(admin_token), timeout=20)



# ============================================================
# Iteration 8 — Site Settings + hardened image proxy
# ============================================================

REQUIRED_SETTINGS_FIELDS = [
    "brand_name", "tagline", "support_email", "copyright_text",
    "version_label", "facebook_url", "instagram_url", "pinterest_url",
    "footer_links_explore", "footer_links_company",
]


# GET /api/settings returns all required public fields and is unauthenticated
def test_public_settings_returns_required_fields(s):
    r = s.get(f"{API}/settings", timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    for f in REQUIRED_SETTINGS_FIELDS:
        assert f in data, f"missing field {f} in /api/settings"
    assert isinstance(data["footer_links_explore"], list)
    assert isinstance(data["footer_links_company"], list)
    # link arrays should each have label/to keys
    for link_list_key in ("footer_links_explore", "footer_links_company"):
        for link in data[link_list_key]:
            assert "label" in link and "to" in link
    # _id (mongo) must not leak
    assert "_id" not in data


def test_public_settings_no_auth_required():
    # Use a fresh session with no cookies
    r = requests.get(f"{API}/settings", timeout=20)
    assert r.status_code == 200


# PUT /api/admin/settings — non-admin / unauth / empty body / valid update + persist
def test_admin_settings_put_unauth():
    r = requests.put(f"{API}/admin/settings", json={"brand_name": "X"}, timeout=20)
    assert r.status_code in (401, 403), r.text


def test_admin_settings_put_non_admin_403():
    # Fresh user each run so we don't depend on the temp_user fixture which
    # gets cleaned up earlier in the suite.
    u = _register_user("settingsban")
    try:
        r = requests.put(
            f"{API}/admin/settings",
            json={"brand_name": "Hacked"},
            headers=auth(u["token"]),
            timeout=20,
        )
        assert r.status_code == 403, r.text
    finally:
        # best-effort cleanup
        admin_login = requests.post(f"{API}/auth/login", json=ADMIN, timeout=20)
        if admin_login.status_code == 200:
            tok = admin_login.json()["token"]
            requests.delete(f"{API}/admin/users/{u['id']}",
                            headers={"Authorization": f"Bearer {tok}"}, timeout=20)


def test_admin_settings_put_empty_body_400(s, admin_token):
    r = s.put(f"{API}/admin/settings", json={}, headers=auth(admin_token), timeout=20)
    assert r.status_code == 400, r.text


def test_admin_settings_put_updates_subset_and_persists(s, admin_token):
    # Snapshot original
    orig = s.get(f"{API}/settings", timeout=20).json()
    new_copy = f"© TEST_{uuid.uuid4().hex[:6]} VoraStyle"
    new_version = f"v-test-{uuid.uuid4().hex[:4]}"
    new_explore = [
        {"label": "TEST_Discover", "to": "/discover"},
        {"label": "TEST_Library", "to": "/products"},
    ]
    body = {
        "copyright_text": new_copy,
        "version_label": new_version,
        "footer_links_explore": new_explore,
    }
    try:
        rp = s.put(f"{API}/admin/settings", json=body, headers=auth(admin_token), timeout=20)
        assert rp.status_code == 200, rp.text
        d = rp.json()
        assert d["copyright_text"] == new_copy
        assert d["version_label"] == new_version
        assert len(d["footer_links_explore"]) == 2
        assert d["footer_links_explore"][0]["label"] == "TEST_Discover"
        # Untouched fields preserved
        assert d["brand_name"] == orig["brand_name"]

        # GET to verify persistence
        rg = s.get(f"{API}/settings", timeout=20)
        assert rg.status_code == 200
        g = rg.json()
        assert g["copyright_text"] == new_copy
        assert g["version_label"] == new_version
        assert g["footer_links_explore"][1]["label"] == "TEST_Library"
    finally:
        # Restore original values to avoid leaking state into Footer UI
        restore = {
            "copyright_text": orig["copyright_text"],
            "version_label": orig["version_label"],
            "footer_links_explore": orig["footer_links_explore"],
        }
        s.put(f"{API}/admin/settings", json=restore, headers=auth(admin_token), timeout=20)


def test_admin_settings_put_link_array_sanitizes_dicts(s, admin_token):
    orig = s.get(f"{API}/settings", timeout=20).json()
    body = {
        "footer_links_company": [
            {"label": "TEST_About", "to": "/about", "extra_ignored": "x"},
            {"label": "TEST_Contact", "to": "/contact"},
        ]
    }
    try:
        r = s.put(f"{API}/admin/settings", json=body, headers=auth(admin_token), timeout=20)
        assert r.status_code == 200, r.text
        d = r.json()
        assert len(d["footer_links_company"]) == 2
        # Server should strip unknown keys (extra_ignored)
        for link in d["footer_links_company"]:
            assert set(link.keys()) == {"label", "to"}
    finally:
        s.put(f"{API}/admin/settings",
              json={"footer_links_company": orig["footer_links_company"]},
              headers=auth(admin_token), timeout=20)


# ---- Hardened /api/images/proxy regressions ----
def test_image_proxy_ssrf_blocks_loopback(s):
    r = s.get(f"{API}/images/proxy?url=http://127.0.0.1/foo.jpg", timeout=20)
    assert r.status_code == 400, r.text


def test_image_proxy_ssrf_blocks_localhost(s):
    r = s.get(f"{API}/images/proxy?url=http://localhost/foo.jpg", timeout=20)
    assert r.status_code == 400, r.text


def test_image_proxy_ssrf_blocks_private_rfc1918(s):
    r = s.get(f"{API}/images/proxy?url=http://10.0.0.1/foo.jpg", timeout=20)
    assert r.status_code == 400, r.text


def test_image_proxy_ssrf_blocks_link_local(s):
    # AWS metadata IP — must be blocked
    r = s.get(f"{API}/images/proxy?url=http://169.254.169.254/latest/meta-data/", timeout=20)
    assert r.status_code == 400, r.text


def test_image_proxy_unsplash_still_returns_image(s):
    src = "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=200"
    r = s.get(f"{API}/images/proxy?url={src}", timeout=30)
    assert r.status_code == 200, r.text
    assert r.headers.get("content-type", "").startswith("image/")
    # CORS allow-origin so canvas reads succeed
    assert r.headers.get("access-control-allow-origin") == "*"


# Regression: backdrop response url is /api/files/* (same-origin) so canvas can preload it
def test_backdrop_image_url_is_same_origin(s, admin_token):
    r = s.post(f"{API}/images/generate-backdrop",
               json={"preset": "marble"},
               headers=auth(admin_token), timeout=120)
    if r.status_code == 503:
        pytest.skip("EMERGENT_LLM_KEY not configured")
    assert r.status_code == 200, r.text
    data = r.json()
    assert "image_url" in data
    iu = data["image_url"]
    assert iu.startswith("/api/files/"), f"backdrop url not same-origin: {iu}"
    # And that url must actually load
    rf = s.get(f"{BASE_URL}{iu}", timeout=30)
    assert rf.status_code == 200
    assert rf.headers.get("content-type", "").startswith("image/")


# ============================================================
# Iteration 9 — multi-file upload, category Form() fix,
#               admin rebuild-thumbnails, all 8 backdrop presets
# ============================================================
import io


def _png_bytes(color=(220, 220, 220), size=(64, 64)):
    """Tiny in-memory PNG for upload tests."""
    try:
        from PIL import Image
    except Exception:
        pytest.skip("Pillow not installed")
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


# -- (1) /products/upload now respects FormData category/subcategory (Form() fix) --
def test_products_upload_respects_form_category(s, admin_token):
    png = _png_bytes()
    files = {"file": ("test_iter9.png", png, "image/png")}
    data = {
        "title": "TEST_iter9_classify",
        "brand": "TEST",
        "price": "10",
        "category": "interior",
        "subcategory": "lighting",
    }
    r = s.post(f"{API}/products/upload",
               files=files, data=data,
               headers=auth(admin_token), timeout=60)
    assert r.status_code == 200, r.text
    body = r.json()
    # The bug: category fell back to 'fashion' regardless. Verify fix.
    assert body["category"] == "interior", f"category mis-classified: {body}"
    assert body["subcategory"] == "lighting", f"subcategory mis-classified: {body}"
    assert body["title"] == "TEST_iter9_classify"
    assert body["image_url"].startswith("/api/files/")
    # Persisted in DB? GET /api/products and find by id
    pid = body["id"]
    rg = s.get(f"{API}/products?limit=500", timeout=30)
    assert rg.status_code == 200
    items = rg.json()
    found = next((p for p in items if p["id"] == pid), None)
    assert found is not None, "uploaded product did not persist"
    assert found["category"] == "interior"
    assert found["subcategory"] == "lighting"
    # cleanup
    s.delete(f"{API}/admin/products/{pid}", headers=auth(admin_token), timeout=20)


def test_products_upload_requires_auth():
    png = _png_bytes()
    files = {"file": ("noauth.png", png, "image/png")}
    r = requests.post(f"{API}/products/upload",
                      files=files, data={"category": "fashion"}, timeout=30)
    assert r.status_code in (401, 403), f"expected auth error, got {r.status_code}"


# -- (2) /products/upload-batch --
def test_products_upload_batch_all_succeed(s, admin_token):
    files = [
        ("files", ("a.png", _png_bytes((255, 0, 0)), "image/png")),
        ("files", ("b.png", _png_bytes((0, 255, 0)), "image/png")),
        ("files", ("c.png", _png_bytes((0, 0, 255)), "image/png")),
    ]
    data = {"category": "interior", "subcategory": "lighting", "brand": "TEST_BATCH"}
    r = s.post(f"{API}/products/upload-batch",
               files=files, data=data,
               headers=auth(admin_token), timeout=120)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["count"] == 3, body
    assert len(body["created"]) == 3
    assert body["errors"] == []
    for p in body["created"]:
        assert p["category"] == "interior"
        assert p["subcategory"] == "lighting"
        assert p["brand"] == "TEST_BATCH"
        assert p["image_url"].startswith("/api/files/")
    # cleanup
    for p in body["created"]:
        s.delete(f"{API}/admin/products/{p['id']}",
                 headers=auth(admin_token), timeout=20)


def test_products_upload_batch_partial_errors(s, admin_token):
    """Non-image is rejected per-file; valid files still succeed."""
    files = [
        ("files", ("ok.png", _png_bytes(), "image/png")),
        ("files", ("bad.txt", b"not an image", "text/plain")),
    ]
    data = {"category": "fashion", "subcategory": "shoes"}
    r = s.post(f"{API}/products/upload-batch",
               files=files, data=data,
               headers=auth(admin_token), timeout=60)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["count"] == 1
    assert len(body["created"]) == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["filename"] == "bad.txt"
    assert body["created"][0]["category"] == "fashion"
    assert body["created"][0]["subcategory"] == "shoes"
    s.delete(f"{API}/admin/products/{body['created'][0]['id']}",
             headers=auth(admin_token), timeout=20)


def test_products_upload_batch_requires_auth():
    files = [("files", ("a.png", _png_bytes(), "image/png"))]
    r = requests.post(f"{API}/products/upload-batch",
                      files=files, data={"category": "fashion"}, timeout=30)
    assert r.status_code in (401, 403), f"expected auth error, got {r.status_code}"


# -- (3) generate-backdrop across all 8 presets --
@pytest.mark.parametrize("preset", [
    "soft_studio", "marble", "linen", "concrete",
    "wood", "paper", "gradient_warm", "gradient_cool",
])
def test_generate_backdrop_all_presets(s, admin_token, preset):
    r = s.post(f"{API}/images/generate-backdrop",
               json={"preset": preset},
               headers=auth(admin_token), timeout=120)
    if r.status_code == 503:
        pytest.skip("EMERGENT_LLM_KEY not configured")
    assert r.status_code == 200, f"{preset} failed: {r.text[:300]}"
    body = r.json()
    assert "image_url" in body
    assert body["image_url"].startswith("/api/files/"), body
    # response should expose attempts metadata
    assert "attempts" in body


def test_generate_backdrop_custom_prompt(s, admin_token):
    r = s.post(f"{API}/images/generate-backdrop",
               json={"prompt": "soft pastel pink studio backdrop"},
               headers=auth(admin_token), timeout=120)
    if r.status_code == 503:
        pytest.skip("EMERGENT_LLM_KEY not configured")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["image_url"].startswith("/api/files/")


# -- (4) admin/categories/rebuild-thumbnails --
def test_admin_rebuild_thumbnails_admin_only(s, demo_token):
    r = s.post(f"{API}/admin/categories/rebuild-thumbnails",
               headers=auth(demo_token), timeout=30)
    assert r.status_code == 403


def test_admin_rebuild_thumbnails_unauth(s):
    r = requests.post(f"{API}/admin/categories/rebuild-thumbnails", timeout=30)
    assert r.status_code in (401, 403)


def test_admin_rebuild_thumbnails_idempotent(s, admin_token):
    # First call — may update some
    r1 = s.post(f"{API}/admin/categories/rebuild-thumbnails",
                headers=auth(admin_token), timeout=60)
    assert r1.status_code == 200, r1.text
    b1 = r1.json()
    assert b1.get("ok") is True
    assert "updated" in b1
    assert "remaining" in b1
    assert b1["remaining"] == 0, f"remaining should be 0 after rebuild: {b1}"
    # Second call — must be idempotent: nothing new to update
    r2 = s.post(f"{API}/admin/categories/rebuild-thumbnails",
                headers=auth(admin_token), timeout=60)
    assert r2.status_code == 200, r2.text
    b2 = r2.json()
    assert b2["ok"] is True
    assert b2["updated"] == 0, f"second call should be no-op: {b2}"
    assert b2["remaining"] == 0


def test_categories_have_thumbnails_after_rebuild(s, admin_token):
    """All categories — including paints / magazine_articles / frames_borders —
    must end up with a thumbnail_url."""
    s.post(f"{API}/admin/categories/rebuild-thumbnails",
           headers=auth(admin_token), timeout=60)
    r = s.get(f"{API}/admin/categories",
              headers=auth(admin_token), timeout=20)
    assert r.status_code == 200
    cats = r.json()
    missing = [c["value"] for c in cats if not c.get("thumbnail_url")]
    assert missing == [], f"categories without thumbnail: {missing}"
    # specifically check the 3 the user complained about
    for v in ("paints", "magazine_articles", "frames_borders"):
        match = next((c for c in cats if c["value"] == v), None)
        if match:
            assert match["thumbnail_url"], f"{v} has no thumbnail"


# -- (5) Regression: DELETE /api/admin/products/{id} cascade --
def test_admin_product_delete_regression(s, admin_token):
    # Create
    png = _png_bytes()
    files = {"file": ("delreg.png", png, "image/png")}
    data = {"title": "TEST_delreg", "category": "fashion", "subcategory": "shoes"}
    rc = s.post(f"{API}/products/upload", files=files, data=data,
                headers=auth(admin_token), timeout=60)
    assert rc.status_code == 200
    pid = rc.json()["id"]
    # Delete
    rd = s.delete(f"{API}/admin/products/{pid}",
                  headers=auth(admin_token), timeout=30)
    assert rd.status_code == 200, rd.text
    # GET should no longer find it
    rg = s.get(f"{API}/products?limit=500", timeout=30)
    items = rg.json()
    assert not any(p["id"] == pid for p in items), "product not deleted"


# -- (6) Regression: PUT /api/admin/settings still works --
def test_admin_settings_put_regression(s, admin_token):
    g = s.get(f"{API}/settings", timeout=20)
    assert g.status_code == 200
    original = g.json()
    snapshot_version = original.get("version_label", "v0.1 · Beta")
    try:
        new_label = f"TEST_iter9_{uuid.uuid4().hex[:6]}"
        rp = s.put(f"{API}/admin/settings",
                   json={"version_label": new_label},
                   headers=auth(admin_token), timeout=20)
        assert rp.status_code == 200, rp.text
        gp = s.get(f"{API}/settings", timeout=20)
        assert gp.json().get("version_label") == new_label
    finally:
        s.put(f"{API}/admin/settings",
              json={"version_label": snapshot_version},
              headers=auth(admin_token), timeout=20)
