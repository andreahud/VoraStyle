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
