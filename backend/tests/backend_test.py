"""Moodly backend API tests"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://curate-collective.preview.emergentagent.com").rstrip("/")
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
    assert data["user"]["email"] == f"test_{suffix}@moodly.com"  # backend lowercases
    # cookie set?
    assert any(c.name == "access_token" for c in r.cookies) or "access_token" in r.headers.get("set-cookie", "")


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


def test_me_unauth(s):
    r = requests.get(f"{API}/auth/me", timeout=20)
    assert r.status_code == 401


# Products
def test_products_list(s):
    r = s.get(f"{API}/products", timeout=20)
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list)
    assert len(items) >= 16


def test_products_filter_category(s):
    r = s.get(f"{API}/products?category=fashion", timeout=20)
    assert r.status_code == 200
    for p in r.json():
        assert p["category"] == "fashion"


def test_products_search(s):
    r = s.get(f"{API}/products?q=chair", timeout=20)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_create_product_auth(s, admin_token):
    body = {"title": "TEST_Product", "image_url": "https://example.com/x.jpg",
            "brand": "TestBrand", "price": "$10", "category": "fashion"}
    r = s.post(f"{API}/products", json=body, headers=auth(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["title"] == "TEST_Product"


def test_clip_url(s, admin_token):
    # Use a stable URL with og:image — example.com lacks og tags. Try GitHub.
    r = s.post(f"{API}/products/clip", json={"url": "https://github.com"},
               headers=auth(admin_token), timeout=60)
    # GitHub has og:image
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["image_url"]
    assert data["title"]


# Sets
def test_sets_list(s):
    r = s.get(f"{API}/sets", timeout=20)
    assert r.status_code == 200
    sets = r.json()
    assert len(sets) >= 2
    titles = [x["title"] for x in sets]
    assert "Quiet Living Room" in titles
    assert "Minimal Editorial Look" in titles


@pytest.fixture(scope="session")
def created_set(s, demo_token):
    body = {
        "title": "TEST_Set",
        "description": "test",
        "cover_image": "https://example.com/cover.jpg",
        "items": [{"product_id": "p1", "image_url": "https://example.com/x.jpg",
                   "x": 10, "y": 10, "width": 100, "height": 100, "rotation": 0, "z_index": 1}],
        "tags": ["test"], "category": "fashion"
    }
    r = s.post(f"{API}/sets", json=body, headers=auth(demo_token), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def test_create_set(created_set):
    assert created_set["title"] == "TEST_Set"
    assert created_set["author"]["username"] == "studio_noir"
    assert len(created_set["items"]) == 1


def test_get_set(s, created_set, demo_token):
    sid = created_set["id"]
    r = s.get(f"{API}/sets/{sid}", headers=auth(demo_token), timeout=20)
    assert r.status_code == 200
    assert r.json()["id"] == sid
    assert "liked_by_me" in r.json()


def test_like_toggle(s, created_set, admin_token):
    sid = created_set["id"]
    r1 = s.post(f"{API}/sets/{sid}/like", headers=auth(admin_token), timeout=20)
    assert r1.status_code == 200
    assert r1.json()["liked"] is True
    # check counter
    r_get = s.get(f"{API}/sets/{sid}", timeout=20)
    assert r_get.json()["likes_count"] >= 1
    r2 = s.post(f"{API}/sets/{sid}/like", headers=auth(admin_token), timeout=20)
    assert r2.json()["liked"] is False


def test_comments(s, created_set, demo_token):
    sid = created_set["id"]
    r = s.post(f"{API}/sets/{sid}/comments", json={"text": "TEST_comment"},
               headers=auth(demo_token), timeout=20)
    assert r.status_code == 200, r.text
    assert r.json()["text"] == "TEST_comment"
    r2 = s.get(f"{API}/sets/{sid}/comments", timeout=20)
    assert r2.status_code == 200
    assert any(c["text"] == "TEST_comment" for c in r2.json())


# Users / Follow
def test_get_user(s, admin_token):
    me = s.get(f"{API}/auth/me", headers=auth(admin_token), timeout=20).json()
    r = s.get(f"{API}/users/{me['id']}", timeout=20)
    assert r.status_code == 200
    assert r.json()["id"] == me["id"]


def test_follow_toggle(s, admin_token, demo_token):
    # Use fresh requests to avoid cookie precedence over Bearer token
    me_admin = requests.get(f"{API}/auth/me", headers=auth(admin_token), timeout=20).json()
    me_demo = requests.get(f"{API}/auth/me", headers=auth(demo_token), timeout=20).json()
    assert me_admin["id"] != me_demo["id"]
    r = requests.post(f"{API}/users/{me_demo['id']}/follow", headers=auth(admin_token), timeout=20)
    assert r.status_code == 200, r.text
    state1 = r.json()["following"]
    r2 = requests.post(f"{API}/users/{me_demo['id']}/follow", headers=auth(admin_token), timeout=20)
    assert r2.json()["following"] != state1


# Subscription
def test_plans(s):
    r = s.get(f"{API}/subscription/plans", timeout=20)
    assert r.status_code == 200
    plans = r.json()
    ids = [p["id"] for p in plans]
    assert set(ids) == {"free", "plus", "pro"}


def test_upgrade(s, admin_token):
    r = s.post(f"{API}/subscription/upgrade?plan_id=plus", headers=auth(admin_token), timeout=20)
    assert r.status_code == 200
    assert r.json()["plan"] == "plus"
    me = s.get(f"{API}/auth/me", headers=auth(admin_token), timeout=20).json()
    assert me["plan"] == "plus"
    # restore
    s.post(f"{API}/subscription/upgrade?plan_id=pro", headers=auth(admin_token), timeout=20)
