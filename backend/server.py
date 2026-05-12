from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import os
import uuid
import logging
import requests
import bcrypt
import jwt
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from io import BytesIO

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, UploadFile, File, Form, Depends, Header, Query
from fastapi.responses import Response as FastAPIResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
# ---------- Setup ----------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

JWT_ALGORITHM = "HS256"
APP_NAME = os.environ.get("APP_NAME", "moodly")
STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY")
storage_key = None


# ---------- Models ----------
class UserOut(BaseModel):
    id: str
    email: str
    username: str
    bio: Optional[str] = ""
    avatar_url: Optional[str] = ""
    plan: str = "free"
    followers_count: int = 0
    following_count: int = 0
    sets_count: int = 0


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)
    username: str = Field(min_length=2, max_length=32)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProductIn(BaseModel):
    title: str
    image_url: str
    source_url: Optional[str] = ""
    price: Optional[str] = ""
    brand: Optional[str] = ""
    category: Optional[str] = "interior"
    subcategory: Optional[str] = ""


class ClipUrlIn(BaseModel):
    url: str
    category: Optional[str] = ""
    subcategory: Optional[str] = ""


class ClipImageIn(BaseModel):
    image_url: str
    source_url: Optional[str] = ""
    title: Optional[str] = ""
    brand: Optional[str] = ""
    price: Optional[str] = ""
    category: Optional[str] = "interior"
    subcategory: Optional[str] = ""


class CanvasItem(BaseModel):
    product_id: str
    image_url: str
    x: float
    y: float
    width: float
    height: float
    rotation: float = 0
    z_index: int = 1
    flipped_x: bool = False
    flipped_y: bool = False
    # Carried over from the source product so set-level filters
    # like /sets?subcategory=furniture can still match a moodboard
    # whose authoring user didn't pick a dominant sub-category.
    category: Optional[str] = ""
    subcategory: Optional[str] = ""
    variant_id: Optional[str] = ""  # if user picked a community variant
    variant_author_username: Optional[str] = ""
    variant_kind: Optional[str] = ""  # "crop" / "bg-remove" / "edit"


class SetIn(BaseModel):
    title: str
    description: Optional[str] = ""
    cover_image: Optional[str] = ""
    items: List[CanvasItem] = []
    tags: List[str] = []
    category: str = "interior"
    subcategory: Optional[str] = ""
    palette: List[str] = []
    palette_attached: Optional[bool] = False
    backdrop_url: Optional[str] = ""


class CommentIn(BaseModel):
    text: str


class DonationIn(BaseModel):
    amount: float
    message: Optional[str] = ""


# ---------- Auth helpers ----------
def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(p: str, hashed: str) -> bool:
    return bcrypt.checkpw(p.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(uid: str, email: str) -> str:
    payload = {"sub": uid, "email": email, "type": "access",
               "exp": datetime.now(timezone.utc) + timedelta(days=7)}
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALGORITHM)


def public_user(u: dict) -> dict:
    return {
        "id": u["id"],
        "email": u.get("email", ""),
        "username": u.get("username", ""),
        "bio": u.get("bio", ""),
        "avatar_url": u.get("avatar_url", ""),
        "plan": u.get("plan", "free"),
        "role": u.get("role", "user"),
        "followers_count": u.get("followers_count", 0),
        "following_count": u.get("following_count", 0),
        "sets_count": u.get("sets_count", 0),
    }


async def get_admin_user(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return user


async def get_current_user(request: Request) -> dict:
    # Prefer an explicit Authorization: Bearer header over the cookie.
    # This way an active admin tab can never have its identity silently
    # overridden by a stale cookie left over from a different account
    # (e.g. testing /auth/register on the same tab).
    token = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token")
        user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        user.pop("password_hash", None)
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


async def get_optional_user(request: Request) -> Optional[dict]:
    try:
        return await get_current_user(request)
    except HTTPException:
        return None


def set_auth_cookies(response: Response, access_token: str):
    response.set_cookie(
        key="access_token", value=access_token, httponly=True,
        secure=True, samesite="none", max_age=7 * 24 * 3600, path="/",
    )


# ---------- Category taxonomy (canonical, mirrors /app/frontend/src/lib/categories.js) ----------
# Phase-3 (Feb 2026): Home subs redesigned around composition primitives;
# Design Elements subs trimmed/renamed. Old subs (furniture/bedding/scenes
# etc.) are kept as ACCEPTED aliases for backward-compat — products still
# tagged with them validate fine and a startup migration remaps them to
# the new schema.
CATEGORY_TAXONOMY = {
    "fashion": {
        "women", "men", "kids", "dresses", "outerwear", "denim", "pants", "knitwear",
        "tops", "shorts", "skirts", "shoes", "bags", "beachwear", "intimates",
        "accessories", "jewelry", "beauty",
    },
    "interior": {
        # new (Phase-3) canonical
        "spaces", "seating", "tables", "lighting", "textiles", "atmospheres", "palettes",
        # legacy aliases — accepted on write, remapped on boot
        "furniture", "art", "bath", "bedding", "decor", "dining",
        "kitchen", "outdoors", "rugs",
    },
    "design_elements": {
        # new (Phase-3) canonical
        "people_print", "text", "shapes", "frames",
        "magazine_articles", "writings",
        # legacy aliases — accepted on write, remapped on boot
        "typography", "frames_borders", "writings_pictures", "scenes", "paints",
    },
}
VALID_CATEGORIES = set(CATEGORY_TAXONOMY.keys())
VALID_SUBCATEGORIES = {s for sub in CATEGORY_TAXONOMY.values() for s in sub}

# Subcategory labels — kept in one place so /api/categories stays in sync.
SUBCATEGORY_LABELS = {
    # fashion (legacy)
    "women": "Women", "men": "Men", "kids": "Kids", "dresses": "Dresses",
    "outerwear": "Outerwear", "denim": "Denim", "pants": "Pants",
    "knitwear": "Knitwear", "tops": "Tops", "shorts": "Shorts",
    "skirts": "Skirts", "shoes": "Shoes", "bags": "Bags",
    "beachwear": "Beachwear", "intimates": "Intimates",
    "accessories": "Accessories", "jewelry": "Jewelry", "beauty": "Beauty",
    # interior — new canonical
    "spaces": "Spaces", "seating": "Seating", "tables": "Tables",
    "lighting": "Lighting", "textiles": "Textiles",
    "atmospheres": "Atmospheres", "palettes": "Palettes",
    # design elements — new canonical
    "people_print": "People & Print", "text": "Text",
    "shapes": "Shapes", "frames": "Frames",
    "magazine_articles": "Magazine Articles", "writings": "Writings",
}

# Legacy → new sub-cat remap, applied at boot (products + sets + category rows).
LEGACY_SUB_REMAP = {
    # under interior
    "furniture": "seating",
    "bedding":   "textiles",
    "rugs":      "textiles",
    "decor":     "atmospheres",
    "art":       "atmospheres",
    "bath":      "atmospheres",
    "kitchen":   "atmospheres",
    "dining":    "tables",
    "outdoors":  "spaces",
    # under design_elements
    "typography":         "text",
    "frames_borders":     "frames",
    "writings_pictures":  "writings",
    "scenes":             "spaces",          # also moves to interior
    "paints":             "palettes",        # also moves to interior
}
# Subs that move TO a different top-level on remap.
LEGACY_SUB_CATEGORY_MOVE = {
    "scenes":  "interior",
    "paints":  "interior",
}


def normalise_category(cat: Optional[str], default: str = "interior") -> str:
    cat = (cat or "").strip().lower()
    return cat if cat in VALID_CATEGORIES else default


def normalise_subcategory(sub: Optional[str], category: str) -> str:
    sub = (sub or "").strip().lower()
    if not sub:
        return ""
    return sub if sub in CATEGORY_TAXONOMY.get(category, set()) else ""


# ---------- Fashion-leak content blacklist ----------
# Hard list of image-URL fragments and title patterns known to be fashion /
# apparel content. The platform is exclusively Interior Design (Phase-2+),
# so any product or thumbnail matching one of these is auto-suppressed on
# boot and rejected at insert-time. Add NEW leaks here when surfaced.
FASHION_LEAK_URL_PATTERNS = [
    # Red Nike Free Flyknit (a previously mis-tagged "lamp" stock photo).
    "1542291026-7eec264c27ff",
    # Other shoe/bag/jewellery Unsplash IDs from the legacy fashion seed.
    "1525966222134-fcfa99b8ae77",  # generic sneaker
    "1638247025967-b4e38f787b76",  # loafer
    "1543163521-1bf539c55dd2",     # heel
    "1608256246200-53e635b5b65f",  # boot
    "1518049362265-d5b2a6b00b37",  # ballet flat
    "1591561954557-26941169b49e",  # handbag
    "1584917865442-de89df76afd3",  # leather bag
    "1548036328-c9fa89d128fa",     # crossbody
    "1597633544424-f5b8fea59f06",  # tote
    "1572635196237-14b3f281503f",  # sunglasses
    "1577803645773-f96470509666",  # sunglasses
    "1601924994987-69e26d50dc26",  # scarf
    "1576871337622-98d48d1cf531",  # beret
    "1624222247344-550fb60583dc",  # belt
    "1515562141207-7a88fb7ce338",  # jewellery
    "1611591437281-460bfbe1220a",  # accessories
    "1522335789203-aaa2f6ea8ee0",  # beauty
    "1483985988355-763728e1935b",  # womenswear runway
    "1490578474895-699cd4e2cf59",  # menswear
    "1519278409-1f56fdda7fe5",     # kidswear
    "1539008835657-9e8e9680c956",  # dresses
    "1515886657613-9f3515b0c78f",  # outerwear
    "1542272604-787c3835535d",     # denim
    "1473966968600-fa801b869a1a",  # pants
    "1576566588028-4147f3842f27",  # knitwear
    "1503342217505-b0a15ec3261c",  # tops
    "1591195853828-11db59a44f6b",  # shorts
    "1577900232427-18219b9166a0",  # skirts
    "1502720433255-614171a1835e",  # beachwear
    "1606760227091-3dd870d97f1d",  # intimates
    "1594633312681-425c7b97ccd1",  # trousers
    "1583496661160-fb5886a13d44",  # skirt
    "1605908502724-9093a79a1b39",  # shorts (tailored)
]
FASHION_LEAK_TITLE_PATTERNS = [
    "nike", "sneaker", "sneakers", "loafer", "loafers",
    "heels", "boots", "ballet flat", "ballet flats",
    "handbag", "crossbody", "tote", "sunglasses",
    "scarf", "beret", "leather belt", "trousers",
    "jeans", "skirt", "shorts", "blouse", "dress", "shirt",
    "outerwear", "knitwear", "intimates", "swimwear",
]

# Vetted, hand-audited interior thumbnails for every NEW Phase-3 sub-cat.
# These are FORCED on every boot — overriding any cached/contaminated URL
# in db.categories — so a fashion-leaked thumbnail can never come back.
#
# Curation rule: the image MUST visibly depict the chapter's subject — a
# Seating tile shows a chair, a Lighting tile shows a lamp, etc. No
# atmospheric room shots in primary subject slots.
INTERIOR_SAFE_THUMBS = {
    # interior subs — each one literally shows the subject
    "seating":     "https://images.unsplash.com/photo-1567538096630-e0c55bd6374c?w=800&auto=format&fit=crop",  # tufted armchair (verified)
    "lighting":    "https://images.unsplash.com/photo-1513506003901-1e6a229e2d15?w=800&auto=format&fit=crop",  # pendant lamp
    "tables":      "https://images.unsplash.com/photo-1503602642458-232111445657?w=800&auto=format&fit=crop",  # wooden table top
    "textiles":    "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=800&auto=format&fit=crop",  # folded linen
    "atmospheres": "https://images.unsplash.com/photo-1416339306562-f3d12fefd36f?w=800&auto=format&fit=crop",  # warm interior atmosphere
    "palettes":    "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=800&auto=format&fit=crop",  # plaster paint chips
    "spaces":      "https://images.unsplash.com/photo-1505691938895-1758d7feb511?w=800&auto=format&fit=crop",  # empty parlour room
    # design_elements subs
    "people_print":      "https://images.unsplash.com/photo-1492551557933-34265f7af79e?w=800&auto=format&fit=crop",
    "text":              "https://images.unsplash.com/photo-1456081101716-74e3df2b00e8?w=800&auto=format&fit=crop",
    "shapes":            "https://images.unsplash.com/photo-1530257609354-1ea22c1a7c86?w=800&auto=format&fit=crop",
    "frames":            "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=800&auto=format&fit=crop",
    "magazine_articles": "https://images.unsplash.com/photo-1455390582262-044cdead277a?w=800&auto=format&fit=crop",
    "writings":          "https://images.unsplash.com/photo-1455390582262-044cdead277a?w=800&auto=format&fit=crop",
}


def _is_fashion_leak(url: str = "", title: str = "") -> bool:
    """Return True if either field matches the fashion-leak blacklist.

    Used to (a) drop bad thumbnails on boot, (b) reject contaminated products
    at insert/update time, (c) filter curated feeds so the homepage cannot
    surface apparel."""
    u = (url or "").lower()
    t = (title or "").lower()
    if u and any(p in u for p in FASHION_LEAK_URL_PATTERNS):
        return True
    if t and any(p in t for p in FASHION_LEAK_TITLE_PATTERNS):
        return True
    return False


# ---------- Storage ----------
def init_storage():
    global storage_key
    if storage_key:
        return storage_key
    if not EMERGENT_KEY:
        return None
    try:
        resp = requests.post(f"{STORAGE_URL}/init",
                             json={"emergent_key": EMERGENT_KEY}, timeout=30)
        resp.raise_for_status()
        storage_key = resp.json()["storage_key"]
        return storage_key
    except Exception as e:
        logger.error(f"Storage init failed: {e}")
        return None


def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    if not key:
        raise HTTPException(status_code=500, detail="Storage unavailable")
    resp = requests.put(f"{STORAGE_URL}/objects/{path}",
                        headers={"X-Storage-Key": key, "Content-Type": content_type},
                        data=data, timeout=120)
    resp.raise_for_status()
    return resp.json()


def get_object(path: str):
    key = init_storage()
    resp = requests.get(f"{STORAGE_URL}/objects/{path}",
                        headers={"X-Storage-Key": key}, timeout=60)
    resp.raise_for_status()
    return resp.content, resp.headers.get("Content-Type", "application/octet-stream")


# ---------- Auth Endpoints ----------
@api_router.post("/auth/register")
async def register(body: RegisterIn, response: Response):
    email = body.email.lower().strip()
    username = body.username.strip()
    if not username or " " in username:
        raise HTTPException(status_code=400, detail="Username can't contain spaces")
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists. Try signing in.")
    uname = await db.users.find_one({"username": username})
    if uname:
        raise HTTPException(status_code=400, detail="That username is taken. Pick another.")
    # bcrypt has a 72-byte cap — clip safely (Pydantic also enforces 72)
    pw = body.password[:72]
    owner_email = (os.environ.get("OWNER_EMAIL") or "").lower().strip()
    role = "admin" if owner_email and email == owner_email else "user"
    user_doc = {
        "id": str(uuid.uuid4()),
        "email": email,
        "username": username,
        "password_hash": hash_password(pw),
        "bio": "",
        "avatar_url": "",
        "plan": "free",
        "followers_count": 0,
        "following_count": 0,
        "sets_count": 0,
        "role": role,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user_doc)
    token = create_access_token(user_doc["id"], email)
    set_auth_cookies(response, token)
    return {"user": public_user(user_doc), "token": token}


@api_router.post("/auth/login")
async def login(body: LoginIn, response: Response):
    email = body.email.lower().strip()
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user or not verify_password(body.password[:72], user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    # Late-binding admin role for the configured owner email
    owner_email = (os.environ.get("OWNER_EMAIL") or "").lower().strip()
    if owner_email and email == owner_email and user.get("role") != "admin":
        await db.users.update_one({"id": user["id"]}, {"$set": {"role": "admin"}})
        user["role"] = "admin"
    token = create_access_token(user["id"], email)
    set_auth_cookies(response, token)
    return {"user": public_user(user), "token": token}


@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    return {"ok": True}


@api_router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    # ensure latest counts
    fresh = await db.users.find_one({"id": user["id"]}, {"_id": 0})
    return public_user(fresh)


class UserUpdateIn(BaseModel):
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    username: Optional[str] = None


@api_router.patch("/users/me")
async def update_me(body: UserUpdateIn, user: dict = Depends(get_current_user)):
    """Self-serve profile editing. Currently supports bio (1000 char cap),
    avatar_url, and username (must be unique, 2–32 chars)."""
    patch = {}
    if body.bio is not None:
        patch["bio"] = body.bio[:1000]
    if body.avatar_url is not None:
        patch["avatar_url"] = body.avatar_url
    if body.username is not None:
        uname = body.username.strip()
        if len(uname) < 2 or len(uname) > 32:
            raise HTTPException(status_code=400, detail="Username must be 2–32 characters")
        existing = await db.users.find_one({"username": uname, "id": {"$ne": user["id"]}}, {"_id": 0, "id": 1})
        if existing:
            raise HTTPException(status_code=409, detail="Username already taken")
        patch["username"] = uname
    if not patch:
        raise HTTPException(status_code=400, detail="No fields to update")
    await db.users.update_one({"id": user["id"]}, {"$set": patch})
    fresh = await db.users.find_one({"id": user["id"]}, {"_id": 0})
    return public_user(fresh)


# ---------- Products ----------
@api_router.get("/products")
async def list_products(q: Optional[str] = None, category: Optional[str] = None,
                        subcategory: Optional[str] = None,
                        limit: int = 60, mine: bool = False,
                        user: Optional[dict] = Depends(get_optional_user)):
    query = {}
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"brand": {"$regex": q, "$options": "i"}},
        ]
    if category and category != "all":
        query["category"] = category
    if subcategory and subcategory != "all":
        query["subcategory"] = subcategory
    if mine:
        if not user:
            raise HTTPException(status_code=401, detail="Sign in to view your library")
        query["added_by"] = user["id"]
    items = await db.products.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return items


@api_router.post("/products")
async def create_product(body: ProductIn, user: dict = Depends(get_current_user)):
    cat = normalise_category(body.category)
    sub = normalise_subcategory(body.subcategory, cat)
    if _is_fashion_leak(url=body.image_url, title=body.title):
        raise HTTPException(status_code=400, detail="Fashion/apparel content is not allowed on VoraStyle — Interior Design only.")
    doc = {
        "id": str(uuid.uuid4()),
        "title": body.title,
        "image_url": body.image_url,
        "source_url": body.source_url,
        "price": body.price,
        "brand": body.brand,
        "category": cat,
        "subcategory": sub,
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.post("/products/clip")
async def clip_url(body: ClipUrlIn, user: dict = Depends(get_current_user)):
    """Server-side web clipper. Extracts product image, title, brand and price
    from any retailer URL using a layered strategy: og: tags → twitter: tags
    → JSON-LD Product schema → largest reasonable <img> on the page.
    Spoofs a real Chrome User-Agent + Accept-Language so retailers like
    Talbots, Nordstrom, etc. don't return a bot wall."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/121.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Cache-Control": "no-cache",
    }
    try:
        r = requests.get(body.url, timeout=20, headers=headers, allow_redirects=True)
        if r.status_code >= 400:
            raise HTTPException(status_code=400, detail=f"Retailer returned HTTP {r.status_code}")
        html = r.text
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {e}")

    import re, json as _json
    from urllib.parse import urljoin

    def og(prop):
        m = re.search(rf'<meta[^>]*property=["\']{prop}["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        if m:
            return m.group(1)
        m = re.search(rf'<meta[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']{prop}["\']', html, re.I)
        if m:
            return m.group(1)
        m = re.search(rf'<meta[^>]*name=["\']{prop}["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        return m.group(1) if m else ""

    def jsonld_product():
        """Walk every <script type='application/ld+json'> for a Product."""
        for raw in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.I | re.S):
            try:
                data = _json.loads(raw.strip())
            except Exception:
                continue
            candidates = data if isinstance(data, list) else [data]
            for d in candidates:
                if not isinstance(d, dict):
                    continue
                # @graph wrapper used by some CMSs
                graph = d.get("@graph")
                if isinstance(graph, list):
                    candidates.extend(graph)
                t = d.get("@type")
                if t == "Product" or (isinstance(t, list) and "Product" in t):
                    img = d.get("image")
                    if isinstance(img, list) and img:
                        img = img[0]
                    if isinstance(img, dict):
                        img = img.get("url") or img.get("@id")
                    offers = d.get("offers") or {}
                    if isinstance(offers, list):
                        offers = offers[0] if offers else {}
                    price = ""
                    if isinstance(offers, dict):
                        price = str(offers.get("price") or offers.get("priceSpecification", {}).get("price") or "")
                    return {
                        "image": img if isinstance(img, str) else "",
                        "title": d.get("name") or "",
                        "brand": (d.get("brand") or {}).get("name") if isinstance(d.get("brand"), dict) else (d.get("brand") or ""),
                        "price": price,
                    }
        return {}

    def biggest_img():
        """Fallback: pick the largest <img> URL by attribute size."""
        best_url, best_score = "", 0
        for m in re.finditer(r'<img[^>]+>', html, re.I):
            tag = m.group(0)
            src = re.search(r'(?:data-src|data-zoom-image|data-large_image|src)=["\']([^"\']+)["\']', tag, re.I)
            if not src:
                continue
            url = src.group(1)
            if url.startswith("data:"):
                continue
            w = re.search(r'width=["\']?(\d+)', tag, re.I)
            h = re.search(r'height=["\']?(\d+)', tag, re.I)
            score = (int(w.group(1)) if w else 200) * (int(h.group(1)) if h else 200)
            if score > best_score:
                best_score = score
                best_url = url
        return best_url

    ld = jsonld_product()
    image = og("og:image") or og("twitter:image") or ld.get("image") or biggest_img()
    title = og("og:title") or og("twitter:title") or ld.get("title") or ""
    if not title:
        m = re.search(r"<title>([^<]+)</title>", html, re.I)
        title = m.group(1) if m else "Untitled"
    price = (og("product:price:amount") or og("og:price:amount")
             or ld.get("price") or "")
    site = og("og:site_name") or ld.get("brand") or ""

    if image and image.startswith("//"):
        image = "https:" + image
    elif image and image.startswith("/"):
        image = urljoin(body.url, image)

    if not image or not image.startswith("http"):
        raise HTTPException(
            status_code=400,
            detail=(
                "Couldn't extract a product image from that URL. "
                "Some retailers (Talbots, Zara, Nordstrom, Shein…) render images via JavaScript "
                "and block server-side scrapes. Use the VoraStyle browser extension instead — "
                "right-click any image on the product page and choose “Clip image to VoraStyle”."
            ),
        )

    # Honour user-supplied category/subcategory; otherwise best-effort guess.
    user_cat = normalise_category(body.category, default="")
    if user_cat:
        cat = user_cat
    else:
        cat = "interior"  # Phase 2: platform is interior-only — every clip lands here unless admin re-classifies.
    sub = normalise_subcategory(body.subcategory, cat)

    if _is_fashion_leak(url=image, title=title):
        raise HTTPException(status_code=400, detail="Fashion/apparel content is not allowed on VoraStyle — Interior Design only.")

    doc = {
        "id": str(uuid.uuid4()),
        "title": title.strip()[:120],
        "image_url": image,
        "source_url": body.url,
        "price": str(price)[:32],
        "brand": str(site)[:64],
        "category": cat,
        "subcategory": sub,
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "via": "url-clip",
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.post("/products/clip-image")
async def clip_image(body: ClipImageIn, user: dict = Depends(get_current_user)):
    """Direct image clip — primarily used by the VoraStyle browser extension when
    a user right-clicks a specific <img> element on an external page.
    Accepts the image URL, the page URL, and any metadata the extension can
    extract from the page (og tags, microdata, schema.org)."""
    if not body.image_url or not body.image_url.startswith("http"):
        raise HTTPException(status_code=400, detail="Valid http(s) image_url required")

    title = (body.title or "").strip()[:120] or "Clipped item"
    cat = normalise_category(body.category)
    sub = normalise_subcategory(body.subcategory, cat)

    if _is_fashion_leak(url=body.image_url, title=title):
        raise HTTPException(status_code=400, detail="Fashion/apparel content is not allowed on VoraStyle — Interior Design only.")

    doc = {
        "id": str(uuid.uuid4()),
        "title": title,
        "image_url": body.image_url,
        "source_url": body.source_url or "",
        "price": (body.price or "")[:32],
        "brand": (body.brand or "")[:64],
        "category": cat,
        "subcategory": sub,
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "via": "extension",
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.post("/products/upload")
async def upload_product(file: UploadFile = File(...),
                         title: str = Form("Uploaded Product"),
                         brand: str = Form(""),
                         price: str = Form(""),
                         category: str = Form("interior"),
                         subcategory: str = Form(""),
                         user: dict = Depends(get_current_user)):
    """Single-file product upload. Reads category/subcategory from the
    FormData body (must use Form() so they don't fall back to query params)."""
    ext = (file.filename or "img.png").rsplit(".", 1)[-1].lower()
    path = f"{APP_NAME}/products/{user['id']}/{uuid.uuid4()}.{ext}"
    data = await file.read()
    result = put_object(path, data, file.content_type or "image/png")
    img_url = f"/api/files/{result['path']}"
    cat = normalise_category(category)
    sub = normalise_subcategory(subcategory, cat)
    doc = {
        "id": str(uuid.uuid4()),
        "title": title,
        "image_url": img_url,
        "source_url": "",
        "price": price,
        "brand": brand,
        "category": cat,
        "subcategory": sub,
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.post("/products/upload-batch")
async def upload_products_batch(
    files: List[UploadFile] = File(...),
    category: str = Form("interior"),
    subcategory: str = Form(""),
    brand: str = Form(""),
    user: dict = Depends(get_current_user),
):
    """Multi-file upload — every file lands in the same category + sub-category.
    Returns the list of created products. Files larger than 8 MB are skipped
    with an `errors` entry so the curator sees per-file feedback."""
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")
    cat = normalise_category(category)
    sub = normalise_subcategory(subcategory, cat)
    created = []
    errors = []
    for f in files:
        try:
            data = await f.read()
            if len(data) > 8 * 1024 * 1024:
                errors.append({"filename": f.filename, "error": "File too large (max 8 MB)"})
                continue
            ext = (f.filename or "img.png").rsplit(".", 1)[-1].lower()
            if ext not in {"png", "jpg", "jpeg", "webp", "gif"}:
                errors.append({"filename": f.filename, "error": "Unsupported file type"})
                continue
            path = f"{APP_NAME}/products/{user['id']}/{uuid.uuid4()}.{ext}"
            result = put_object(path, data, f.content_type or f"image/{ext}")
            img_url = f"/api/files/{result['path']}"
            doc = {
                "id": str(uuid.uuid4()),
                "title": (f.filename or "Untitled").rsplit(".", 1)[0][:120],
                "image_url": img_url,
                "source_url": "",
                "price": "",
                "brand": brand,
                "category": cat,
                "subcategory": sub,
                "added_by": user["id"],
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            await db.products.insert_one(doc)
            doc.pop("_id", None)
            created.append(doc)
        except Exception as e:
            errors.append({"filename": getattr(f, "filename", "?"), "error": str(e)})
    return {"created": created, "errors": errors, "count": len(created)}


@api_router.get("/files/{path:path}")
async def serve_file(path: str):
    try:
        data, ctype = get_object(path)
        return FastAPIResponse(content=data, media_type=ctype)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Not found: {e}")


class RemoveBgIn(BaseModel):
    image_url: str
    quality: Optional[str] = "quality"  # "quality" | "fast"


# ---------- Image tools ----------
_rembg_sessions = {}  # cache by quality

def _get_rembg_session(quality: str = "quality"):
    """Two cached rembg sessions:
      • quality → `isnet-general-use` (~170MB) — robust on furniture/lamps/glass
      • fast    → `u2netp`           (~4MB)   — ~5× faster, good for clean apparel
    Both are downloaded into ~/.u2net/ on first use and kept in memory thereafter."""
    quality = quality if quality in ("quality", "fast") else "quality"
    if quality not in _rembg_sessions:
        from rembg import new_session
        model = "isnet-general-use" if quality == "quality" else "u2netp"
        _rembg_sessions[quality] = new_session(model)
    return _rembg_sessions[quality]


@api_router.post("/images/remove-bg")
async def remove_bg(body: RemoveBgIn, user: dict = Depends(get_current_user)):
    """Download an image (URL or relative /api/files/...), remove background, upload PNG, return new URL."""
    from rembg import remove as rembg_remove
    from PIL import Image

    src = body.image_url
    try:
        if src.startswith("/api/files/"):
            data, _ = get_object(src.replace("/api/files/", "", 1))
        elif src.startswith("http"):
            r = requests.get(src, timeout=30,
                             headers={"User-Agent": "Mozilla/5.0 (Moodly)"})
            r.raise_for_status()
            data = r.content
        else:
            raise HTTPException(status_code=400, detail="Invalid image URL")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not fetch image: {e}")

    try:
        out = rembg_remove(data, session=_get_rembg_session(body.quality or "quality"))
        # Re-encode as PNG
        img = Image.open(BytesIO(out)).convert("RGBA")
        buf = BytesIO()
        img.save(buf, format="PNG", optimize=True)
        png = buf.getvalue()
    except Exception as e:
        logger.exception("rembg failed")
        raise HTTPException(status_code=500, detail=f"Background removal failed: {e}")

    path = f"{APP_NAME}/cutouts/{user['id']}/{uuid.uuid4()}.png"
    result = put_object(path, png, "image/png")
    return {"image_url": f"/api/files/{result['path']}"}


# ---------- Sets ----------
async def _enrich_set(s: dict, current_user: Optional[dict] = None) -> dict:
    s.pop("_id", None)
    author = await db.users.find_one({"id": s["author_id"]}, {"_id": 0, "password_hash": 0})
    s["author"] = {
        "id": author["id"], "username": author["username"],
        "avatar_url": author.get("avatar_url", "")
    } if author else None
    if current_user:
        s["liked_by_me"] = await db.likes.find_one(
            {"set_id": s["id"], "user_id": current_user["id"]}) is not None
    else:
        s["liked_by_me"] = False
    return s


@api_router.post("/sets")
async def create_set(body: SetIn, user: dict = Depends(get_current_user)):
    doc = {
        "id": str(uuid.uuid4()),
        "title": body.title,
        "description": body.description,
        "cover_image": body.cover_image,
        "items": [i.model_dump() for i in body.items],
        "tags": body.tags,
        "category": body.category,
        "subcategory": body.subcategory or "",
        "palette": body.palette or [],
        "palette_attached": bool(body.palette_attached),
        "backdrop_url": body.backdrop_url or "",
        "featured": False,
        "author_id": user["id"],
        "likes_count": 0,
        "comments_count": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.sets.insert_one(doc)
    await db.users.update_one({"id": user["id"]}, {"$inc": {"sets_count": 1}})
    # Bump used_count on every community variant referenced in this set so the
    # "Most-used" sort + the "× N" badge surface the variants curators actually use.
    variant_ids = [i.variant_id for i in body.items if getattr(i, "variant_id", "")]
    if variant_ids:
        await db.product_variants.update_many(
            {"id": {"$in": variant_ids}},
            {"$inc": {"used_count": 1}},
        )
    doc.pop("_id", None)
    return await _enrich_set(doc, user)


@api_router.get("/sets")
async def list_sets(request: Request, category: Optional[str] = None,
                    subcategory: Optional[str] = None,
                    author_id: Optional[str] = None, q: Optional[str] = None,
                    limit: int = 30):
    query = {}
    if category and category != "all":
        # Allow comma-separated values so the homepage can request
        # "interior,design_elements" and get a single combined feed.
        cats = [c.strip() for c in category.split(",") if c.strip()]
        if len(cats) == 1:
            query["category"] = cats[0]
        elif len(cats) > 1:
            query["category"] = {"$in": cats}
    if subcategory and subcategory != "all":
        # Filter against either the set's own subcategory OR any item inside the set
        query["$or"] = [
            {"subcategory": subcategory},
            {"items.subcategory": subcategory},
            {"tags": subcategory},
        ]
    if author_id:
        query["author_id"] = author_id
    if q:
        text_or = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
            {"tags": {"$regex": q, "$options": "i"}},
        ]
        # AND-merge: if subcategory already set $or, combine with $and
        if "$or" in query:
            query = {"$and": [{"$or": query["$or"]}, {"$or": text_or}],
                     **{k: v for k, v in query.items() if k != "$or"}}
        else:
            query["$or"] = text_or
    items = await db.sets.find(query, {"_id": 0}).sort([("featured", -1), ("created_at", -1)]).limit(limit).to_list(limit)
    cu = await get_optional_user(request)
    out = [await _enrich_set(s, cu) for s in items]
    return out


@api_router.get("/sets/{set_id}")
async def get_set(set_id: str, request: Request):
    s = await db.sets.find_one({"id": set_id}, {"_id": 0})
    if not s:
        raise HTTPException(status_code=404, detail="Set not found")
    cu = await get_optional_user(request)
    return await _enrich_set(s, cu)


@api_router.delete("/sets/{set_id}")
async def delete_set(set_id: str, user: dict = Depends(get_current_user)):
    s = await db.sets.find_one({"id": set_id})
    if not s:
        raise HTTPException(status_code=404, detail="Not found")
    if s["author_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Forbidden")
    await db.sets.delete_one({"id": set_id})
    await db.users.update_one({"id": user["id"]}, {"$inc": {"sets_count": -1}})
    return {"ok": True}


@api_router.post("/sets/{set_id}/like")
async def like_set(set_id: str, user: dict = Depends(get_current_user)):
    existing = await db.likes.find_one({"set_id": set_id, "user_id": user["id"]})
    if existing:
        await db.likes.delete_one({"set_id": set_id, "user_id": user["id"]})
        await db.sets.update_one({"id": set_id}, {"$inc": {"likes_count": -1}})
        return {"liked": False}
    await db.likes.insert_one({
        "id": str(uuid.uuid4()),
        "set_id": set_id, "user_id": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    await db.sets.update_one({"id": set_id}, {"$inc": {"likes_count": 1}})
    return {"liked": True}


@api_router.get("/sets/{set_id}/comments")
async def list_comments(set_id: str):
    items = await db.comments.find({"set_id": set_id}, {"_id": 0}).sort("created_at", 1).to_list(200)
    for c in items:
        author = await db.users.find_one({"id": c["user_id"]}, {"_id": 0})
        c["author"] = {"username": author["username"], "avatar_url": author.get("avatar_url", "")} if author else None
    return items


@api_router.post("/sets/{set_id}/comments")
async def post_comment(set_id: str, body: CommentIn, user: dict = Depends(get_current_user)):
    doc = {
        "id": str(uuid.uuid4()),
        "set_id": set_id,
        "user_id": user["id"],
        "text": body.text,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.comments.insert_one(doc)
    await db.sets.update_one({"id": set_id}, {"$inc": {"comments_count": 1}})
    doc.pop("_id", None)
    doc["author"] = {"username": user["username"], "avatar_url": user.get("avatar_url", "")}
    return doc


# ---------- Users / Follow ----------
@api_router.get("/users/{user_id}")
async def get_user(user_id: str):
    u = await db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    return public_user(u)


@api_router.post("/users/{user_id}/follow")
async def follow(user_id: str, user: dict = Depends(get_current_user)):
    if user_id == user["id"]:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")
    existing = await db.follows.find_one({"follower_id": user["id"], "followee_id": user_id})
    if existing:
        await db.follows.delete_one({"follower_id": user["id"], "followee_id": user_id})
        await db.users.update_one({"id": user_id}, {"$inc": {"followers_count": -1}})
        await db.users.update_one({"id": user["id"]}, {"$inc": {"following_count": -1}})
        return {"following": False}
    await db.follows.insert_one({
        "follower_id": user["id"], "followee_id": user_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await db.users.update_one({"id": user_id}, {"$inc": {"followers_count": 1}})
    await db.users.update_one({"id": user["id"]}, {"$inc": {"following_count": 1}})
    return {"following": True}


# ---------- Subscription (mock) ----------
@api_router.get("/subscription/plans")
async def plans():
    return [
        {"id": "free", "name": "Free", "price": 0, "period": "forever",
         "features": ["Unlimited sets", "All editor tools", "Background removal", "Web clipper", "Community feed"]},
        {"id": "atelier", "name": "Atelier (coming later)", "price": 0, "period": "tbd",
         "features": ["Custom domain", "Set analytics", "Brand collabs", "Early-access tools"]},
    ]


@api_router.post("/subscription/upgrade")
async def upgrade(plan_id: str, user: dict = Depends(get_current_user)):
    if plan_id not in ("free", "atelier"):
        raise HTTPException(status_code=400, detail="Invalid plan")
    await db.users.update_one({"id": user["id"]}, {"$set": {"plan": plan_id}})
    return {"plan": plan_id, "ok": True, "mock": True}


# ---------- Donations (Buy Me a Coffee–style) ----------
@api_router.post("/donations")
async def create_donation(body: DonationIn, request: Request):
    cu = await get_optional_user(request)
    doc = {
        "id": str(uuid.uuid4()),
        "amount": body.amount,
        "message": body.message or "",
        "user_id": cu["id"] if cu else None,
        "username": cu["username"] if cu else "anonymous",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "mock": True,
    }
    await db.donations.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.get("/donations/stats")
async def donation_stats():
    total = 0.0
    count = 0
    async for d in db.donations.find({}, {"_id": 0, "amount": 1}):
        total += float(d.get("amount", 0))
        count += 1
    return {"total": round(total, 2), "count": count, "currency": "USD", "mock": True}


# ---------- Admin endpoints ----------
@api_router.get("/admin/stats")
async def admin_stats(_: dict = Depends(get_admin_user)):
    users = await db.users.count_documents({})
    admins = await db.users.count_documents({"role": "admin"})
    sets_total = await db.sets.count_documents({})
    sets_featured = await db.sets.count_documents({"featured": True})
    products = await db.products.count_documents({})
    donations_count = await db.donations.count_documents({})
    donations_total = 0.0
    async for d in db.donations.find({}, {"_id": 0, "amount": 1}):
        donations_total += float(d.get("amount", 0))
    likes = await db.likes.count_documents({})
    comments = await db.comments.count_documents({})
    return {
        "users": users, "admins": admins,
        "sets": sets_total, "featured_sets": sets_featured,
        "products": products,
        "donations": {"count": donations_count, "total": round(donations_total, 2)},
        "engagement": {"likes": likes, "comments": comments},
    }


@api_router.get("/admin/users")
async def admin_list_users(_: dict = Depends(get_admin_user), limit: int = 200):
    items = await db.users.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return items


@api_router.post("/admin/users/{user_id}/role")
async def admin_set_role(user_id: str, role: str, _: dict = Depends(get_admin_user)):
    if role not in ("user", "admin", "curator"):
        raise HTTPException(status_code=400, detail="Invalid role")
    res = await db.users.update_one({"id": user_id}, {"$set": {"role": role}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"ok": True, "role": role}


@api_router.delete("/admin/users/{user_id}")
async def admin_delete_user(user_id: str, admin: dict = Depends(get_admin_user)):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="You can't delete your own account here")
    user = await db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    # Cascade: their sets, likes, comments, follows
    await db.sets.delete_many({"author_id": user_id})
    await db.likes.delete_many({"user_id": user_id})
    await db.comments.delete_many({"user_id": user_id})
    await db.follows.delete_many({"$or": [{"follower_id": user_id}, {"followee_id": user_id}]})
    await db.users.delete_one({"id": user_id})
    return {"ok": True}


class BulkDeleteUsersIn(BaseModel):
    user_ids: List[str]


@api_router.post("/admin/users/bulk-delete")
async def admin_bulk_delete_users(body: BulkDeleteUsersIn, admin: dict = Depends(get_admin_user)):
    """Delete many users at once (admin can't delete themselves)."""
    ids = [uid for uid in body.user_ids if uid and uid != admin["id"]]
    if not ids:
        raise HTTPException(status_code=400, detail="No valid user ids supplied")
    # Cascade
    await db.sets.delete_many({"author_id": {"$in": ids}})
    await db.likes.delete_many({"user_id": {"$in": ids}})
    await db.comments.delete_many({"user_id": {"$in": ids}})
    await db.follows.delete_many({"$or": [
        {"follower_id": {"$in": ids}},
        {"followee_id": {"$in": ids}},
    ]})
    res = await db.users.delete_many({"id": {"$in": ids}})
    return {"ok": True, "deleted": res.deleted_count}


@api_router.get("/admin/sets")
async def admin_list_sets(_: dict = Depends(get_admin_user), limit: int = 200):
    sets = await db.sets.find({}, {"_id": 0}).sort([("featured", -1), ("created_at", -1)]).limit(limit).to_list(limit)
    for s in sets:
        author = await db.users.find_one({"id": s["author_id"]}, {"_id": 0})
        s["author"] = {"id": author["id"], "username": author["username"]} if author else None
    return sets


@api_router.delete("/admin/sets/{set_id}")
async def admin_delete_set(set_id: str, _: dict = Depends(get_admin_user)):
    s = await db.sets.find_one({"id": set_id})
    if not s:
        raise HTTPException(status_code=404, detail="Not found")
    await db.sets.delete_one({"id": set_id})
    await db.likes.delete_many({"set_id": set_id})
    await db.comments.delete_many({"set_id": set_id})
    await db.users.update_one({"id": s["author_id"]}, {"$inc": {"sets_count": -1}})
    return {"ok": True}


# ---- Admin / Products ----
@api_router.get("/admin/products")
async def admin_list_products(_: dict = Depends(get_admin_user),
                              q: Optional[str] = None,
                              category: Optional[str] = None,
                              subcategory: Optional[str] = None,
                              limit: int = 200):
    query = {}
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"brand": {"$regex": q, "$options": "i"}},
        ]
    if category and category != "all":
        query["category"] = category
    if subcategory and subcategory != "all":
        query["subcategory"] = subcategory
    items = await db.products.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return items


class ProductPatchIn(BaseModel):
    title: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None


@api_router.patch("/admin/products/{product_id}")
async def admin_patch_product(product_id: str, body: ProductPatchIn,
                              _: dict = Depends(get_admin_user)):
    p = await db.products.find_one({"id": product_id})
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    patch = {}
    if body.title is not None:
        patch["title"] = body.title.strip()[:120]
    if body.brand is not None:
        patch["brand"] = body.brand.strip()[:64]
    if body.price is not None:
        patch["price"] = body.price.strip()[:32]
    if body.category is not None:
        patch["category"] = normalise_category(body.category, default=p.get("category", "interior"))
    if body.subcategory is not None:
        cat = patch.get("category", p.get("category", "interior"))
        patch["subcategory"] = normalise_subcategory(body.subcategory, cat)
    if not patch:
        raise HTTPException(status_code=400, detail="No fields to update")
    await db.products.update_one({"id": product_id}, {"$set": patch})
    updated = await db.products.find_one({"id": product_id}, {"_id": 0})
    return updated


@api_router.delete("/admin/products/{product_id}")
async def admin_delete_product(product_id: str, _: dict = Depends(get_admin_user)):
    res = await db.products.delete_one({"id": product_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Product not found")
    # Cascade: delete every variant attached to this product
    await db.product_variants.delete_many({"product_id": product_id})
    return {"ok": True}


# ---------- Product Variants (community edits) ----------
class VariantIn(BaseModel):
    product_id: str
    image_url: str  # /api/files/... — must already be uploaded
    kind: str = "edit"  # "crop" | "bg-remove" | "edit"
    note: Optional[str] = ""


@api_router.get("/products/{product_id}/variants")
async def list_variants(product_id: str, sort: Optional[str] = None,
                        user: Optional[dict] = Depends(get_optional_user)):
    """List every community-saved edit of this product.
    Each curator can pick one (or the original) when adding the item to a set.
    Pass ?sort=most_used to surface the variants curators reach for most often."""
    cursor = db.product_variants.find({"product_id": product_id}, {"_id": 0})
    if sort == "most_used":
        cursor = cursor.sort([("used_count", -1), ("created_at", -1)])
    else:
        cursor = cursor.sort("created_at", -1)
    docs = await cursor.to_list(50)
    user_ids = list({d.get("author_id") for d in docs if d.get("author_id")})
    authors = {}
    if user_ids:
        async for u in db.users.find({"id": {"$in": user_ids}}, {"_id": 0, "id": 1, "username": 1}):
            authors[u["id"]] = u["username"]
    for d in docs:
        d["author_username"] = authors.get(d.get("author_id"), "")
        d.setdefault("used_count", 0)
    return docs


@api_router.post("/products/{product_id}/variants")
async def create_variant(product_id: str, body: VariantIn, user: dict = Depends(get_current_user)):
    """User saves their cropped / cleaned version of a product as a community
    variant. The original product is never overwritten — visitors see the
    canonical image plus a small strip of variant thumbnails to choose from."""
    if body.product_id != product_id:
        raise HTTPException(status_code=400, detail="product_id mismatch")
    p = await db.products.find_one({"id": product_id}, {"_id": 0})
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    if not body.image_url.startswith("/api/files/") and not body.image_url.startswith("http"):
        raise HTTPException(status_code=400, detail="image_url must be an uploaded file URL")
    doc = {
        "id": str(uuid.uuid4()),
        "product_id": product_id,
        "image_url": body.image_url,
        "kind": body.kind if body.kind in ("crop", "bg-remove", "edit") else "edit",
        "note": (body.note or "")[:120],
        "author_id": user["id"],
        "author_username": user.get("username", ""),
        "used_count": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.product_variants.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.delete("/products/variants/{variant_id}")
async def delete_variant(variant_id: str, user: dict = Depends(get_current_user)):
    v = await db.product_variants.find_one({"id": variant_id})
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    if v.get("author_id") != user["id"] and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only the author or an admin can delete a variant")
    await db.product_variants.delete_one({"id": variant_id})
    return {"ok": True}


# ---------- Image upload (used by canvas crop/edit, returns a /api/files/ URL) ----------
@api_router.post("/images/upload")
async def upload_image(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    """Generic image upload — used by the editor's Crop / Manual-Edit modal
    to get a stable URL for a canvas-edited PNG before saving as a variant."""
    ext = (file.filename or "img.png").rsplit(".", 1)[-1].lower()
    if ext not in {"png", "jpg", "jpeg", "webp"}:
        raise HTTPException(status_code=400, detail="Only PNG/JPG/WEBP supported")
    path = f"{APP_NAME}/edits/{user['id']}/{uuid.uuid4()}.{ext}"
    data = await file.read()
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 8 MB)")
    result = put_object(path, data, file.content_type or f"image/{ext}")
    return {"image_url": f"/api/files/{result['path']}"}


# ---------- Image proxy (for cross-origin canvas reads) ----------
def _is_safe_proxy_host(host: str) -> bool:
    """Block SSRF to private/loopback ranges. Public hosts only."""
    import ipaddress, socket
    try:
        # Resolve once and check every returned address
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False


@api_router.get("/images/proxy")
async def proxy_image(url: str):
    """Fetch a remote image server-side and stream it back same-origin so the
    Manual Edit canvas can read its pixels without tainting (no CORS error).
    Public endpoint — image hosts are public anyway and we never persist.
    Includes an SSRF guard against private/loopback ranges, plus retailer-
    friendly headers (Referer + Accept + Sec-Fetch) and a UA fallback to
    handle hosts that 403 default User-Agents."""
    from urllib.parse import urlparse
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Only http(s) URLs allowed")
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if not host or not _is_safe_proxy_host(host):
        raise HTTPException(status_code=400, detail="Host not allowed")

    # Many retailer CDNs (e.g. some Akamai/Cloudfront tenants) check Referer +
    # Accept and 403 anything that looks like a script. Send a real-browser
    # set of headers, including a Referer matching the image's own host so we
    # look like a regular page-embedded request. Some hosts (Etsy, Shopify
    # private CDNs) instead 403 ANY cross-origin Referer — so the final
    # profile retries with no Referer / no Sec-Fetch.
    base_headers_list = [
        {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
            "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": f"{parsed.scheme}://{parsed.netloc}/",
            "Sec-Fetch-Dest": "image",
            "Sec-Fetch-Mode": "no-cors",
            "Sec-Fetch-Site": "cross-site",
        },
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "image/*,*/*;q=0.8",
            "Referer": f"{parsed.scheme}://{parsed.netloc}/",
        },
        {
            # Bare profile — no Referer, no Sec-Fetch. Last-resort fallback for
            # CDNs that 403 every cross-origin Referer.
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "image/*,*/*;q=0.8",
        },
    ]

    last_status = None
    last_err = None
    for headers in base_headers_list:
        try:
            r = requests.get(url, timeout=20.0, allow_redirects=True, headers=headers)
            last_status = r.status_code
            if r.status_code >= 400:
                # Try the next header profile if the first 4xx'd
                continue
            ct = (r.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
            if not ct.startswith("image/"):
                raise HTTPException(status_code=415, detail="Upstream is not an image")
            return Response(content=r.content, media_type=ct, headers={
                "Cache-Control": "public, max-age=86400",
                "Access-Control-Allow-Origin": "*",
            })
        except HTTPException:
            raise
        except Exception as e:
            last_err = str(e)
            continue
    raise HTTPException(
        status_code=502,
        detail=f"Remote image refused proxy request ({last_status or last_err or 'no response'}). The host blocks server-side fetches — try the browser extension instead.",
    )


# ---------- AI Backdrop generation (Nano Banana) ----------
BACKDROP_PRESETS = {
    "soft_studio": "A clean, minimalist studio backdrop. Soft warm white seamless paper sweep, gentle gradient from top to bottom, subtle natural studio lighting falling from upper left, no objects, no text, photo-realistic editorial fashion magazine background, square 1:1 framing.",
    "marble": "A flat overhead photograph of a polished white Carrara marble surface with subtle grey veining, soft natural daylight, no objects, no text, magazine-quality editorial background, square 1:1 framing.",
    "linen": "A flat overhead photograph of natural undyed linen fabric, gentle creases and weave texture, warm off-white tone, soft window light, no objects, no text, editorial magazine backdrop, square 1:1 framing.",
    "concrete": "A flat polished pale grey concrete surface, subtle aggregate texture, even diffused daylight, no objects, no text, minimalist editorial backdrop, square 1:1 framing.",
    "gradient_warm": "A smooth abstract gradient backdrop transitioning from warm cream at the top to soft terracotta at the bottom, no objects, no text, painterly editorial magazine style, square 1:1 framing.",
    "gradient_cool": "A smooth abstract gradient backdrop transitioning from pale ice blue at the top to deep navy at the bottom, no objects, no text, painterly editorial magazine style, square 1:1 framing.",
    "wood": "A flat overhead photograph of natural oak wood planks, warm honey tone, subtle grain, soft natural daylight, no objects, no text, editorial backdrop, square 1:1 framing.",
    "paper": "A flat sheet of textured handmade off-white paper with very subtle deckle edges, soft even daylight, no objects, no text, minimalist editorial backdrop, square 1:1 framing.",
}


class BackdropIn(BaseModel):
    preset: Optional[str] = ""
    prompt: Optional[str] = ""


@api_router.post("/images/generate-backdrop")
async def generate_backdrop(body: BackdropIn, user: dict = Depends(get_current_user)):
    """AI-generate a square backdrop for the moodboard canvas using Gemini Nano
    Banana. Pass either a `preset` key from BACKDROP_PRESETS or a free-text
    `prompt`. Returns {image_url: /api/files/...}."""
    import base64 as _b64

    # Validate input first so a clear 400 surfaces even in dev envs without an LLM key.
    if body.preset and body.preset in BACKDROP_PRESETS:
        prompt = BACKDROP_PRESETS[body.preset]
    elif body.prompt and body.prompt.strip():
        prompt = (
            f"A flat editorial magazine moodboard backdrop: {body.prompt.strip()}. "
            "No objects, no people, no text, soft natural lighting, square 1:1 framing."
        )
    else:
        raise HTTPException(status_code=400, detail="Provide either a preset or a prompt")

    api_key = os.environ.get("EMERGENT_LLM_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="Emergent LLM key not configured")

    last_err = None
    for attempt in range(2):  # 1 try + 1 retry on transient failure
        try:
            from emergentintegrations.llm.chat import LlmChat, UserMessage
            chat = LlmChat(
                api_key=api_key,
                session_id=f"backdrop-{uuid.uuid4()}",
                system_message="You generate clean, editorial magazine-style square backdrops. Never include any subject, text, or watermark.",
            )
            chat.with_model("gemini", "gemini-3.1-flash-image-preview").with_params(modalities=["image", "text"])
            _, images = await chat.send_message_multimodal_response(UserMessage(text=prompt))
            if not images:
                last_err = "no image returned"
                continue
            img = images[0]
            img_bytes = _b64.b64decode(img["data"])
            # Match the stored extension to the actual mime so the served Content-Type
            # is consistent with the URL — Gemini sometimes returns image/jpeg.
            mime = (img.get("mime_type") or "image/png").lower()
            ext = "png"
            if "jpeg" in mime or "jpg" in mime:
                ext = "jpg"
            elif "webp" in mime:
                ext = "webp"
            path = f"{APP_NAME}/backdrops/{user['id']}/{uuid.uuid4()}.{ext}"
            put_object(path, img_bytes, mime)
            return {"image_url": f"/api/files/{path}", "preset": body.preset or "", "prompt": body.prompt or "", "attempts": attempt + 1}
        except Exception as e:
            last_err = str(e)
            logger.warning(f"Backdrop generation attempt {attempt + 1} failed: {e}")
            continue
    raise HTTPException(status_code=502, detail=f"Backdrop generation failed after retry: {last_err or 'unknown error'}")


@api_router.get("/images/backdrop-presets")
async def list_backdrop_presets():
    """Public list of named backdrop presets the editor surfaces in its popover."""
    return [
        {"key": "soft_studio", "label": "Soft Studio"},
        {"key": "marble", "label": "Marble"},
        {"key": "linen", "label": "Linen"},
        {"key": "concrete", "label": "Concrete"},
        {"key": "wood", "label": "Oak Wood"},
        {"key": "paper", "label": "Handmade Paper"},
        {"key": "gradient_warm", "label": "Warm Gradient"},
        {"key": "gradient_cool", "label": "Cool Gradient"},
    ]


@api_router.post("/admin/sets/{set_id}/feature")
async def admin_toggle_feature(set_id: str, featured: bool, _: dict = Depends(get_admin_user)):
    res = await db.sets.update_one({"id": set_id}, {"$set": {"featured": featured}})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True, "featured": featured}


# ---------- Health ----------
@api_router.get("/")
async def root():
    return {"ok": True, "service": "moodly"}


@api_router.get("/categories")
async def get_taxonomy():
    """Public taxonomy endpoint — DB-backed. Reads from the `categories`
    collection so admins can add/rename/delete categories at runtime via
    /api/admin/categories."""
    docs = await db.categories.find({}, {"_id": 0}).sort("sort_order", 1).to_list(500)
    tops = [d for d in docs if d.get("level") == "top"]
    subs = [d for d in docs if d.get("level") == "sub"]
    return {
        "categories": [
            {"value": t["value"], "label": t["label"], "thumbnail_url": t.get("thumbnail_url", "")}
            for t in tops
        ],
        "subcategories": {
            t["value"]: [
                {"value": s["value"], "label": s["label"], "thumbnail_url": s.get("thumbnail_url", "")}
                for s in subs if s.get("parent") == t["value"]
            ]
            for t in tops
        },
    }


# ---------- Admin / Categories ----------
class CategoryIn(BaseModel):
    value: str = Field(min_length=2, max_length=40)
    label: str = Field(min_length=1, max_length=60)
    level: str  # "top" or "sub"
    parent: Optional[str] = None  # for level=sub, the top value
    thumbnail_url: Optional[str] = ""


class CategoryPatchIn(BaseModel):
    label: Optional[str] = None
    thumbnail_url: Optional[str] = None
    sort_order: Optional[int] = None


async def _refresh_taxonomy_cache():
    """Reload CATEGORY_TAXONOMY from the DB so normalise_*() reflects new admin edits."""
    docs = await db.categories.find({}, {"_id": 0}).to_list(500)
    new_tax = {}
    for d in docs:
        if d.get("level") == "top":
            new_tax.setdefault(d["value"], set())
        elif d.get("level") == "sub" and d.get("parent"):
            new_tax.setdefault(d["parent"], set()).add(d["value"])
    if new_tax:
        CATEGORY_TAXONOMY.clear()
        CATEGORY_TAXONOMY.update(new_tax)
        VALID_CATEGORIES.clear(); VALID_CATEGORIES.update(new_tax.keys())
        VALID_SUBCATEGORIES.clear(); VALID_SUBCATEGORIES.update({s for sub in new_tax.values() for s in sub})


@api_router.get("/admin/categories")
async def admin_list_categories(_: dict = Depends(get_admin_user)):
    """Full taxonomy view for admins, including custom flag + product counts."""
    docs = await db.categories.find({}, {"_id": 0}).sort([("level", 1), ("sort_order", 1)]).to_list(500)
    # Attach product counts per category and sub
    out = []
    for d in docs:
        if d["level"] == "top":
            count = await db.products.count_documents({"category": d["value"]})
        else:
            count = await db.products.count_documents({"category": d["parent"], "subcategory": d["value"]})
        out.append({**d, "product_count": count})
    return out


@api_router.post("/admin/categories")
async def admin_create_category(body: CategoryIn, _: dict = Depends(get_admin_user)):
    if body.level not in ("top", "sub"):
        raise HTTPException(status_code=400, detail="level must be 'top' or 'sub'")
    value = body.value.strip().lower().replace(" ", "_")
    if not value.replace("_", "").isalnum():
        raise HTTPException(status_code=400, detail="value must be alphanumeric / underscore")
    if body.level == "sub":
        if not body.parent:
            raise HTTPException(status_code=400, detail="sub categories require a parent")
        parent = await db.categories.find_one({"level": "top", "value": body.parent})
        if not parent:
            raise HTTPException(status_code=404, detail="parent category not found")
    # Uniqueness inside scope
    existing = await db.categories.find_one({
        "level": body.level, "value": value,
        **({"parent": body.parent} if body.level == "sub" else {}),
    })
    if existing:
        raise HTTPException(status_code=409, detail="A category with that value already exists")
    siblings = await db.categories.count_documents({
        "level": body.level,
        **({"parent": body.parent} if body.level == "sub" else {}),
    })
    doc = {
        "id": str(uuid.uuid4()),
        "value": value,
        "label": body.label.strip(),
        "level": body.level,
        "parent": body.parent if body.level == "sub" else None,  # explicitly None for tops
        "thumbnail_url": body.thumbnail_url or "",
        "sort_order": siblings + 1,
        "custom": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.categories.insert_one(doc)
    doc.pop("_id", None)
    await _refresh_taxonomy_cache()
    return doc


@api_router.patch("/admin/categories/{cat_id}")
async def admin_update_category(cat_id: str, body: CategoryPatchIn, _: dict = Depends(get_admin_user)):
    cat = await db.categories.find_one({"id": cat_id})
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    patch = {}
    if body.label is not None:
        patch["label"] = body.label.strip()[:60]
    if body.thumbnail_url is not None:
        patch["thumbnail_url"] = body.thumbnail_url
        patch["thumb_locked_by_admin"] = True   # never overwritten by boot self-heal
    if body.sort_order is not None:
        patch["sort_order"] = int(body.sort_order)
    if not patch:
        raise HTTPException(status_code=400, detail="No fields to update")
    await db.categories.update_one({"id": cat_id}, {"$set": patch})
    updated = await db.categories.find_one({"id": cat_id}, {"_id": 0})
    return updated


@api_router.post("/admin/categories/suggest")
async def admin_suggest_category(body: dict, _: dict = Depends(get_admin_user)):
    """AI-suggest helper for the admin Categories tab.
    Input  : {label: str}     (e.g. "Workout Wear")
    Output : {value, label, thumbnail_url}
    Slug is generated locally (no LLM cost). Thumbnail is generated by Gemini
    Nano Banana via the Emergent universal LLM key, saved to object storage,
    and returned as a /api/files/... URL the admin can keep or replace."""
    import re as _re, base64 as _b64
    label = (body.get("label") or "").strip()
    if not label:
        raise HTTPException(status_code=400, detail="label required")

    # Slug — pure Python, no LLM
    slug = _re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:40]
    if not slug:
        raise HTTPException(status_code=400, detail="Could not derive slug from label")

    # Thumbnail — Gemini Nano Banana
    thumbnail_url = ""
    api_key = os.environ.get("EMERGENT_LLM_KEY", "")
    if api_key:
        try:
            from emergentintegrations.llm.chat import LlmChat, UserMessage
            chat = LlmChat(
                api_key=api_key,
                session_id=f"cat-thumb-{uuid.uuid4()}",
                system_message="You generate clean, editorial product thumbnails with neutral backgrounds.",
            )
            chat.with_model("gemini", "gemini-3.1-flash-image-preview").with_params(modalities=["image", "text"])
            prompt = (
                f"A minimalist editorial product photograph representing the category '{label}'. "
                "Soft natural lighting, neutral off-white background, single hero subject, "
                "high-end fashion-magazine aesthetic, no text or watermarks, square 1:1 framing."
            )
            _, images = await chat.send_message_multimodal_response(UserMessage(text=prompt))
            if images:
                img = images[0]
                img_bytes = _b64.b64decode(img["data"])
                path = f"{APP_NAME}/categories/{slug}-{uuid.uuid4()}.png"
                put_object(path, img_bytes, img.get("mime_type", "image/png"))
                thumbnail_url = f"/api/files/{path}"
        except Exception as e:
            logger.warning(f"Category thumbnail generation failed: {e}")

    return {"value": slug, "label": label, "thumbnail_url": thumbnail_url}


@api_router.delete("/admin/categories/{cat_id}")
async def admin_delete_category(cat_id: str, _: dict = Depends(get_admin_user)):
    cat = await db.categories.find_one({"id": cat_id})
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    if cat["level"] == "top":
        if await db.categories.count_documents({"level": "sub", "parent": cat["value"]}) > 0:
            raise HTTPException(status_code=400, detail="Delete or reassign all sub-categories first")
        if await db.products.count_documents({"category": cat["value"]}) > 0:
            raise HTTPException(status_code=400, detail="Top-level categories with products cannot be removed")
    else:
        # sub-category: orphaned products keep their cat but lose their sub
        await db.products.update_many(
            {"category": cat.get("parent"), "subcategory": cat["value"]},
            {"$set": {"subcategory": ""}},
        )
    await db.categories.delete_one({"id": cat_id})
    await _refresh_taxonomy_cache()
    return {"ok": True}


@api_router.post("/admin/categories/rebuild-thumbnails")
async def admin_rebuild_thumbnails(_: dict = Depends(get_admin_user)):
    """One-shot: replace empty `thumbnail_url`s with the latest matching product
    image, or a curated editorial default. Useful after bulk-deleting products
    or adding new sub-categories. Existing custom thumbnails are NOT overwritten."""
    DEFAULT_THUMBS = {
        "fashion":         "https://images.unsplash.com/photo-1490481651871-ab68de25d43d?w=800&auto=format&fit=crop",
        "interior":        "https://images.unsplash.com/photo-1505691938895-1758d7feb511?w=800&auto=format&fit=crop",
        "design_elements": "https://images.unsplash.com/photo-1513475382585-d06e58bcb0e0?w=800&auto=format&fit=crop",
        "women":      "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=600&auto=format&fit=crop",
        "men":        "https://images.unsplash.com/photo-1490578474895-699cd4e2cf59?w=600&auto=format&fit=crop",
        "kids":       "https://images.unsplash.com/photo-1519278409-1f56fdda7fe5?w=600&auto=format&fit=crop",
        "dresses":    "https://images.unsplash.com/photo-1539008835657-9e8e9680c956?w=600&auto=format&fit=crop",
        "outerwear":  "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600&auto=format&fit=crop",
        "denim":      "https://images.unsplash.com/photo-1542272604-787c3835535d?w=600&auto=format&fit=crop",
        "pants":      "https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=600&auto=format&fit=crop",
        "knitwear":   "https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=600&auto=format&fit=crop",
        "tops":       "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?w=600&auto=format&fit=crop",
        "shorts":     "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?w=600&auto=format&fit=crop",
        "skirts":     "https://images.unsplash.com/photo-1577900232427-18219b9166a0?w=600&auto=format&fit=crop",
        "shoes":      "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=600&auto=format&fit=crop",
        "bags":       "https://images.unsplash.com/photo-1591561954557-26941169b49e?w=600&auto=format&fit=crop",
        "beachwear":  "https://images.unsplash.com/photo-1502720433255-614171a1835e?w=600&auto=format&fit=crop",
        "intimates":  "https://images.unsplash.com/photo-1606760227091-3dd870d97f1d?w=600&auto=format&fit=crop",
        "accessories":"https://images.unsplash.com/photo-1611591437281-460bfbe1220a?w=600&auto=format&fit=crop",
        "jewelry":    "https://images.unsplash.com/photo-1515562141207-7a88fb7ce338?w=600&auto=format&fit=crop",
        "beauty":     "https://images.unsplash.com/photo-1522335789203-aaa2f6ea8ee0?w=600&auto=format&fit=crop",
        "furniture":  "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?w=600&auto=format&fit=crop",
        "art":        "https://images.unsplash.com/photo-1531913764164-f85c52e6e654?w=600&auto=format&fit=crop",
        "lighting":   "https://images.unsplash.com/photo-1524634126442-357e0eac3c14?w=600&auto=format&fit=crop",
        "bath":       "https://images.unsplash.com/photo-1552321554-5fefe8c9ef14?w=600&auto=format&fit=crop",
        "bedding":    "https://images.unsplash.com/photo-1540518614846-7eded433c457?w=600&auto=format&fit=crop",
        "decor":      "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=600&auto=format&fit=crop",
        "dining":     "https://images.unsplash.com/photo-1592078615290-033ee584e267?w=600&auto=format&fit=crop",
        "kitchen":    "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=600&auto=format&fit=crop",
        "outdoors":   "https://images.unsplash.com/photo-1503602642458-232111445657?w=600&auto=format&fit=crop",
        "rugs":       "https://images.unsplash.com/photo-1600166898405-da9535204843?w=600&auto=format&fit=crop",
        "people_print": "https://images.unsplash.com/photo-1492551557933-34265f7af79e?w=600&auto=format&fit=crop",
        "typography":   "https://images.unsplash.com/photo-1456081101716-74e3df2b00e8?w=600&auto=format&fit=crop",
        "shapes":       "https://images.unsplash.com/photo-1530257609354-1ea22c1a7c86?w=600&auto=format&fit=crop",
        "frames_borders": "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=600&auto=format&fit=crop",
        "magazine_articles":"https://images.unsplash.com/photo-1455390582262-044cdead277a?w=600&auto=format&fit=crop",
        "writings_pictures":"https://images.unsplash.com/photo-1455390582262-044cdead277a?w=600&auto=format&fit=crop",
        "scenes":       "https://images.unsplash.com/photo-1506744038136-46273834b3fb?w=600&auto=format&fit=crop",
        "paints":       "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=600&auto=format&fit=crop",
    }
    updated = 0
    cats = await db.categories.find({"$or": [{"thumbnail_url": ""}, {"thumbnail_url": None}]}).to_list(500)
    for c in cats:
        thumb = ""
        if c["level"] == "top":
            # Top-level tiles always prefer the curated editorial default.
            thumb = DEFAULT_THUMBS.get(c["value"], "")
        else:
            sample = await db.products.find_one(
                {"category": c.get("parent"), "subcategory": c["value"]},
                sort=[("created_at", -1)],
            )
            thumb = (sample or {}).get("image_url") or DEFAULT_THUMBS.get(c["value"], "")
        if thumb:
            await db.categories.update_one({"id": c["id"]}, {"$set": {"thumbnail_url": thumb}})
            updated += 1
    await _refresh_taxonomy_cache()
    return {"ok": True, "updated": updated, "remaining": await db.categories.count_documents({"thumbnail_url": ""})}


# ---------- Site settings (admin-editable footer / brand chrome) ----------
DEFAULT_SETTINGS = {
    "id": "site",
    "brand_name": "VoraStyle",
    "tagline": "The creative curation collective for fashion & interior design.",
    "support_email": "Support@VoraStyle.com",
    "copyright_text": "© 2026 VoraStyle · Creative Curation Collective",
    "version_label": "v0.1 · Beta",
    "facebook_url": "https://www.facebook.com/people/VoraStyle/61583141074512/",
    "instagram_url": "https://www.instagram.com/vorastyle512/",
    "pinterest_url": "https://www.pinterest.com/vorastyle/",
    "footer_links_explore": [
        {"label": "Discover sets", "to": "/discover"},
        {"label": "The Clipper library", "to": "/products"},
        {"label": "Create a set", "to": "/editor"},
        {"label": "Browser extension", "to": "/clipper"},
    ],
    "footer_links_company": [
        {"label": "About", "to": "/about"},
        {"label": "Contact", "to": "/contact"},
        {"label": "Tip the collective", "to": "/support"},
        {"label": "Privacy Policy", "to": "/privacy"},
        {"label": "Terms of Service", "to": "/terms"},
    ],
}


async def _ensure_settings():
    cur = await db.settings.find_one({"id": "site"}, {"_id": 0})
    if not cur:
        await db.settings.insert_one(DEFAULT_SETTINGS.copy())
        cur = DEFAULT_SETTINGS.copy()
    return cur


@api_router.get("/settings")
async def public_settings():
    """Public settings consumed by the Footer / Navbar — no auth required."""
    s = await _ensure_settings()
    s.pop("_id", None)
    return s


class SettingsIn(BaseModel):
    brand_name: Optional[str] = None
    tagline: Optional[str] = None
    support_email: Optional[str] = None
    copyright_text: Optional[str] = None
    version_label: Optional[str] = None
    facebook_url: Optional[str] = None
    instagram_url: Optional[str] = None
    pinterest_url: Optional[str] = None
    footer_links_explore: Optional[List[dict]] = None
    footer_links_company: Optional[List[dict]] = None


@api_router.put("/admin/settings")
async def admin_update_settings(body: SettingsIn, _: dict = Depends(get_admin_user)):
    """Admin-only PUT to update any subset of site settings. Only fields sent
    are mutated. Footer link arrays must be lists of {label,to}."""
    await _ensure_settings()
    patch = {k: v for k, v in body.model_dump().items() if v is not None}
    if "footer_links_explore" in patch:
        patch["footer_links_explore"] = [
            {"label": str(l.get("label", ""))[:40], "to": str(l.get("to", ""))[:200]}
            for l in patch["footer_links_explore"] if isinstance(l, dict)
        ]
    if "footer_links_company" in patch:
        patch["footer_links_company"] = [
            {"label": str(l.get("label", ""))[:40], "to": str(l.get("to", ""))[:200]}
            for l in patch["footer_links_company"] if isinstance(l, dict)
        ]
    if not patch:
        raise HTTPException(status_code=400, detail="No fields to update")
    await db.settings.update_one({"id": "site"}, {"$set": patch})
    s = await db.settings.find_one({"id": "site"}, {"_id": 0})
    return s


# ---------- Clipper extension download ----------
@api_router.get("/clipper/download")
async def download_clipper():
    """Stream a zip of /app/extension/ so users can install the VoraStyle Clipper
    as an unpacked Chrome extension without needing GitHub."""
    import zipfile, io
    ext_dir = Path("/app/extension")
    if not ext_dir.exists():
        raise HTTPException(status_code=404, detail="Extension files not found")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in ext_dir.rglob("*"):
            if path.is_file():
                zf.write(path, arcname=str(path.relative_to(ext_dir)))
    buf.seek(0)
    return FastAPIResponse(
        content=buf.read(),
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="vorastyle-clipper.zip"'},
    )


# ---------- Seed ----------
SAMPLE_PRODUCTS = [
    # ---------- Fashion: dresses & tops ----------
    {"title": "Editorial White Dress", "image_url": "https://images.unsplash.com/photo-1766299233598-76fee044482e?w=600", "brand": "Atelier", "price": "$420", "category": "fashion"},
    {"title": "Black Slip Dress", "image_url": "https://images.unsplash.com/photo-1771591393474-1c32da40db7d?w=600", "brand": "Noir", "price": "$380", "category": "fashion"},
    {"title": "Silk Blouse", "image_url": "https://images.unsplash.com/photo-1564257631407-4deb1f99d992?w=600", "brand": "COS", "price": "$210", "category": "fashion"},
    {"title": "Cashmere Sweater", "image_url": "https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=600", "brand": "Acne Studios", "price": "$520", "category": "fashion"},
    {"title": "Linen Shirt", "image_url": "https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?w=600", "brand": "Uniqlo", "price": "$60", "category": "fashion"},
    {"title": "Wool Blazer", "image_url": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=600", "brand": "The Row", "price": "$1,290", "category": "fashion"},
    {"title": "Wrap Coat", "image_url": "https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=600", "brand": "Toteme", "price": "$890", "category": "fashion"},
    {"title": "Trench Coat", "image_url": "https://images.unsplash.com/photo-1591369822096-ffd140ec948f?w=600", "brand": "Burberry", "price": "$1,990", "category": "fashion"},

    # ---------- Fashion: bottoms ----------
    {"title": "Pleated Trousers", "image_url": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=600", "brand": "COS", "price": "$135", "category": "fashion"},
    {"title": "Wide Leg Jeans", "image_url": "https://images.unsplash.com/photo-1542272604-787c3835535d?w=600", "brand": "Levi's", "price": "$120", "category": "fashion"},
    {"title": "Pleated Mini Skirt", "image_url": "https://images.unsplash.com/photo-1583496661160-fb5886a13d44?w=600", "brand": "Sandro", "price": "$310", "category": "fashion"},
    {"title": "Tailored Shorts", "image_url": "https://images.unsplash.com/photo-1605908502724-9093a79a1b39?w=600", "brand": "Massimo Dutti", "price": "$95", "category": "fashion"},

    # ---------- Fashion: shoes (retired Phase-2 — kept empty to preserve list shape) ----------

    # ---------- Fashion: bags & accessories ----------
    {"title": "Leather Handbag", "image_url": "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600", "brand": "Maison", "price": "$890", "category": "fashion"},
    {"title": "Mini Top Handle Bag", "image_url": "https://images.unsplash.com/photo-1591561954557-26941169b49e?w=600", "brand": "Jacquemus", "price": "$650", "category": "fashion"},
    {"title": "Crossbody Bag", "image_url": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=600", "brand": "Coach", "price": "$395", "category": "fashion"},
    {"title": "Canvas Tote", "image_url": "https://images.unsplash.com/photo-1597633544424-f5b8fea59f06?w=600", "brand": "Marni", "price": "$280", "category": "fashion"},
    {"title": "Vintage Sunglasses", "image_url": "https://images.unsplash.com/photo-1572635196237-14b3f281503f?w=600", "brand": "Ray-Ban", "price": "$180", "category": "fashion"},
    {"title": "Cat-Eye Sunglasses", "image_url": "https://images.unsplash.com/photo-1577803645773-f96470509666?w=600", "brand": "Saint Laurent", "price": "$420", "category": "fashion"},
    {"title": "Silk Scarf", "image_url": "https://images.unsplash.com/photo-1601924994987-69e26d50dc26?w=600", "brand": "Hermès", "price": "$340", "category": "fashion"},
    {"title": "Wool Beret", "image_url": "https://images.unsplash.com/photo-1576871337622-98d48d1cf531?w=600", "brand": "Maison Michel", "price": "$220", "category": "fashion"},
    {"title": "Leather Belt", "image_url": "https://images.unsplash.com/photo-1624222247344-550fb60583dc?w=600", "brand": "Anderson's", "price": "$165", "category": "fashion"},

    # ---------- Fashion: jewellery ----------
    {"title": "Gold Hoop Earrings", "image_url": "https://images.unsplash.com/photo-1535632787350-4e68ef0ac584?w=600", "brand": "Aurora", "price": "$120", "category": "fashion"},
    {"title": "Pearl Necklace", "image_url": "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?w=600", "brand": "Mejuri", "price": "$240", "category": "fashion"},
    {"title": "Gold Chain Bracelet", "image_url": "https://images.unsplash.com/photo-1611591437281-460bfbe1220a?w=600", "brand": "Tiffany & Co.", "price": "$380", "category": "fashion"},
    {"title": "Stacking Rings", "image_url": "https://images.unsplash.com/photo-1605100804763-247f67b3557e?w=600", "brand": "Catbird", "price": "$150", "category": "fashion"},
    {"title": "Wristwatch", "image_url": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600", "brand": "Cartier", "price": "$3,200", "category": "fashion"},

    # ---------- Interior: seating ----------
    {"title": "Minimalist White Chair", "image_url": "https://images.unsplash.com/photo-1547587091-f883cf8f0c12?w=600", "brand": "MUJI", "price": "$249", "category": "interior"},
    {"title": "Modern Living Room", "image_url": "https://images.unsplash.com/photo-1760072513442-9872656c1b07?w=600", "brand": "Studio", "price": "$1,890", "category": "interior"},
    {"title": "Linen Sofa", "image_url": "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?w=600", "brand": "Article", "price": "$1,299", "category": "interior"},
    {"title": "Lounge Chair", "image_url": "https://images.unsplash.com/photo-1506439773649-6e0eb8cfb237?w=600", "brand": "Eames", "price": "$2,495", "category": "interior"},
    {"title": "Velvet Armchair", "image_url": "https://images.unsplash.com/photo-1567538096630-e0c55bd6374c?w=600", "brand": "&Tradition", "price": "$1,650", "category": "interior"},
    {"title": "Wooden Dining Chair", "image_url": "https://images.unsplash.com/photo-1499933374294-4584851497cc?w=600", "brand": "Hans Wegner", "price": "$890", "category": "interior"},

    # ---------- Interior: tables ----------
    {"title": "Wooden Coffee Table", "image_url": "https://images.unsplash.com/photo-1532372576444-dda954194ad0?w=600", "brand": "Muji", "price": "$640", "category": "interior"},
    {"title": "Marble Side Table", "image_url": "https://images.unsplash.com/photo-1565374395542-0ce18882c857?w=600", "brand": "CB2", "price": "$420", "category": "interior"},
    {"title": "Round Dining Table", "image_url": "https://images.unsplash.com/photo-1604578762246-41134e37f9cc?w=600", "brand": "Saarinen", "price": "$2,890", "category": "interior"},

    # ---------- Interior: lighting ----------
    {"title": "Brass Floor Lamp", "image_url": "https://images.unsplash.com/photo-1513506003901-1e6a229e2d15?w=600", "brand": "Flos", "price": "$580", "category": "interior"},
    {"title": "Pendant Lamp", "image_url": "https://images.unsplash.com/photo-1524634126442-357e0eac3c14?w=600", "brand": "Louis Poulsen", "price": "$890", "category": "interior"},
    {"title": "Table Lamp", "image_url": "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?w=600", "brand": "Gubi", "price": "$320", "category": "interior"},

    # ---------- Interior: textiles ----------
    {"title": "Wool Throw Blanket", "image_url": "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=600", "brand": "Tekla", "price": "$210", "category": "interior"},
    {"title": "Linen Bedding Set", "image_url": "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?w=600", "brand": "Parachute", "price": "$340", "category": "interior"},
    {"title": "Persian Area Rug", "image_url": "https://images.unsplash.com/photo-1600166898405-da9535204843?w=600", "brand": "Beni Ourain", "price": "$1,490", "category": "interior"},
    {"title": "Velvet Cushion", "image_url": "https://images.unsplash.com/photo-1584100936595-c0654b55a2e2?w=600", "brand": "HAY", "price": "$95", "category": "interior"},

    # ---------- Interior: decor ----------
    {"title": "Ceramic Vase", "image_url": "https://images.unsplash.com/photo-1493663284031-b7e3aefcae8e?w=600", "brand": "HAY", "price": "$78", "category": "interior"},
    {"title": "Sculptural Vase", "image_url": "https://images.unsplash.com/photo-1578500494198-246f612d3b3d?w=600", "brand": "Ferm Living", "price": "$145", "category": "interior"},
    {"title": "Indoor Plant", "image_url": "https://images.unsplash.com/photo-1485955900006-10f4d324d411?w=600", "brand": "The Sill", "price": "$65", "category": "interior"},
    {"title": "Monstera Deliciosa", "image_url": "https://images.unsplash.com/photo-1614594975525-e45190c55d0b?w=600", "brand": "Plant Co.", "price": "$120", "category": "interior"},
    {"title": "Abstract Art Print", "image_url": "https://images.unsplash.com/photo-1547891654-e66ed7ebb968?w=600", "brand": "Atelier Cph", "price": "$180", "category": "interior"},
    {"title": "Mirror with Frame", "image_url": "https://images.unsplash.com/photo-1618220179428-22790b461013?w=600", "brand": "Menu", "price": "$420", "category": "interior"},
    {"title": "Candle Set", "image_url": "https://images.unsplash.com/photo-1602178141046-4fbed59be1ec?w=600", "brand": "Diptyque", "price": "$240", "category": "interior"},
    {"title": "Wooden Bowl", "image_url": "https://images.unsplash.com/photo-1578749556568-bc2c40e68b61?w=600", "brand": "Ferm", "price": "$55", "category": "interior"},
    {"title": "Coffee Table Books", "image_url": "https://images.unsplash.com/photo-1535905557558-afc4877a26fc?w=600", "brand": "Phaidon", "price": "$95", "category": "interior"},
]


async def seed():
    # indexes
    await db.users.create_index("email", unique=True)
    await db.users.create_index("username", unique=True)
    await db.sets.create_index("author_id")
    await db.products.create_index("category")
    await db.likes.create_index([("set_id", 1), ("user_id", 1)], unique=True)

    # admin
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@moodly.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin@123")
    admin = await db.users.find_one({"email": admin_email})
    if not admin:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "username": "moodly_admin",
            "password_hash": hash_password(admin_password),
            "bio": "Curator at Moodly",
            "avatar_url": "",
            "plan": "pro",
            "followers_count": 0,
            "following_count": 0,
            "sets_count": 0,
            "role": "admin",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    elif not verify_password(admin_password, admin["password_hash"]):
        await db.users.update_one({"email": admin_email},
                                  {"$set": {"password_hash": hash_password(admin_password)}})

    # demo user
    demo_email = "demo@moodly.com"
    demo = await db.users.find_one({"email": demo_email})
    if not demo:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": demo_email,
            "username": "studio_noir",
            "password_hash": hash_password("Demo@123"),
            "bio": "Editorial fashion + interior styling",
            "avatar_url": "",
            "plan": "plus",
            "followers_count": 0,
            "following_count": 0,
            "sets_count": 0,
            "role": "user",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    # ----- Seed taxonomy collection (so admins can edit it via /admin/categories).
    # If the collection is empty, populate it from the canonical CATEGORY_TAXONOMY
    # dictionary; otherwise leave the admin-curated state alone.
    if await db.categories.count_documents({}) == 0:
        TOP_ORDER = [
            ("interior",        "Home"),
            ("design_elements", "Design Atmospheres"),
        ]
        SUB_ORDER = {
            "interior": [
                "spaces", "seating", "tables", "lighting",
                "textiles", "atmospheres", "palettes",
            ],
            "design_elements": [
                "people_print", "text", "shapes", "frames",
                "magazine_articles", "writings",
            ],
        }
        seed_docs = []
        now = datetime.now(timezone.utc).isoformat()
        for i, (val, lab) in enumerate(TOP_ORDER):
            seed_docs.append({
                "id": str(uuid.uuid4()), "value": val, "label": lab, "level": "top",
                "parent": None, "thumbnail_url": "", "sort_order": i + 1,
                "custom": False, "created_at": now,
            })
            for j, sub in enumerate(SUB_ORDER.get(val, [])):
                seed_docs.append({
                    "id": str(uuid.uuid4()), "value": sub,
                    "label": SUBCATEGORY_LABELS.get(sub, sub.replace("_", " ").title()),
                    "level": "sub", "parent": val, "thumbnail_url": "",
                    "sort_order": j + 1, "custom": False, "created_at": now,
                })
        await db.categories.insert_many(seed_docs)

    # ----- Phase 2: platform is now exclusively Interior Design & Aesthetics.
    # On every boot, wipe any Fashion-tagged remnants — the category itself, all
    # its sub-categories, every product still tagged category=fashion, and every
    # set still tagged category=fashion. This is idempotent and safe to re-run.
    FASHION_SUBS = [
        "women", "men", "kids", "dresses", "outerwear", "denim",
        "pants", "knitwear", "tops", "shorts", "skirts", "shoes",
        "bags", "beachwear", "intimates", "accessories", "jewelry", "beauty",
    ]
    res_cats = await db.categories.delete_many({"$or": [
        {"value": "fashion", "level": "top"},
        {"parent": "fashion"},
        {"value": {"$in": FASHION_SUBS}, "level": "sub"},
    ]})
    res_prods = await db.products.delete_many({"category": "fashion"})
    res_sets = await db.sets.delete_many({"category": "fashion"})
    if res_cats.deleted_count or res_prods.deleted_count or res_sets.deleted_count:
        logger.info(
            f"Phase-2 fashion purge: removed {res_cats.deleted_count} categories, "
            f"{res_prods.deleted_count} products, {res_sets.deleted_count} sets."
        )
        await _refresh_taxonomy_cache()

    # ----- Phase 3: sub-cat redesign migration. Idempotent. On every boot:
    #   1. Revert top-level "design_elements" label to "Design Elements" (if a
    #      previous build briefly used "Design Atmospheres").
    #   2. Walk every legacy sub-cat (furniture, art, scenes, paints, …) and
    #      either merge it into the new canonical sub (deleting the legacy
    #      doc) or rename the legacy doc in-place (preserving its thumbnail).
    #   3. Migrate every product + every set.items[] tagged with legacy
    #      sub-cats to the new sub-cat (and re-parent scenes/paints under
    #      "interior").
    #   4. Insert any missing new sub-cat docs with curated thumbnails.
    NEW_INTERIOR_SUBS = ["spaces", "seating", "tables", "lighting",
                         "textiles", "atmospheres", "palettes"]
    NEW_DESIGN_SUBS  = ["people_print", "text", "shapes", "frames",
                        "magazine_articles", "writings"]

    # 1. Top label revert
    await db.categories.update_many(
        {"value": "design_elements", "level": "top"},
        {"$set": {"label": "Design Elements"}},
    )

    # 2. Sub-cat merge/rename
    migrated_subs = 0
    for legacy_val, new_val in LEGACY_SUB_REMAP.items():
        new_parent = LEGACY_SUB_CATEGORY_MOVE.get(legacy_val)  # only for scenes/paints
        legacy_doc = await db.categories.find_one({"value": legacy_val, "level": "sub"})
        if not legacy_doc:
            continue
        new_doc = await db.categories.find_one({"value": new_val, "level": "sub"})
        new_label = SUBCATEGORY_LABELS.get(new_val, new_val.title())
        if new_doc:
            # Merge: keep the new doc, delete the legacy. If the legacy has a
            # custom thumbnail and the new one is blank, copy it across first.
            if legacy_doc.get("thumbnail_url") and not new_doc.get("thumbnail_url"):
                await db.categories.update_one(
                    {"id": new_doc["id"]},
                    {"$set": {"thumbnail_url": legacy_doc["thumbnail_url"]}},
                )
            await db.categories.delete_one({"id": legacy_doc["id"]})
        else:
            # Rename the legacy doc in-place.
            update = {"value": new_val, "label": new_label}
            if new_parent:
                update["parent"] = new_parent
            await db.categories.update_one({"id": legacy_doc["id"]}, {"$set": update})
        migrated_subs += 1

    # 3. Migrate products + set.items[] in bulk.
    migrated_products = 0
    migrated_set_items = 0
    for legacy_val, new_val in LEGACY_SUB_REMAP.items():
        new_parent = LEGACY_SUB_CATEGORY_MOVE.get(legacy_val)
        prod_update = {"subcategory": new_val}
        if new_parent:
            prod_update["category"] = new_parent
        r = await db.products.update_many({"subcategory": legacy_val}, {"$set": prod_update})
        migrated_products += r.modified_count
        # Sets: items is an array of dicts — use positional arrayFilters.
        set_update = {"items.$[el].subcategory": new_val}
        if new_parent:
            set_update["items.$[el].category"] = new_parent
        r2 = await db.sets.update_many(
            {"items.subcategory": legacy_val},
            {"$set": set_update},
            array_filters=[{"el.subcategory": legacy_val}],
        )
        migrated_set_items += r2.modified_count

    # 4. Insert any missing new sub-cat docs (with curated thumbnails).
    NEW_SUB_THUMBS = {
        "spaces":      "https://images.unsplash.com/photo-1505691938895-1758d7feb511?w=600&auto=format&fit=crop",
        "seating":     "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?w=600&auto=format&fit=crop",
        "tables":      "https://images.unsplash.com/photo-1592078615290-033ee584e267?w=600&auto=format&fit=crop",
        "lighting":    "https://images.unsplash.com/photo-1524634126442-357e0eac3c14?w=600&auto=format&fit=crop",
        "textiles":    "https://images.unsplash.com/photo-1540518614846-7eded433c457?w=600&auto=format&fit=crop",
        "atmospheres": "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=600&auto=format&fit=crop",
        "palettes":    "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=600&auto=format&fit=crop",
        "people_print":      "https://images.unsplash.com/photo-1492551557933-34265f7af79e?w=600&auto=format&fit=crop",
        "text":              "https://images.unsplash.com/photo-1456081101716-74e3df2b00e8?w=600&auto=format&fit=crop",
        "shapes":            "https://images.unsplash.com/photo-1530257609354-1ea22c1a7c86?w=600&auto=format&fit=crop",
        "frames":            "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=600&auto=format&fit=crop",
        "magazine_articles": "https://images.unsplash.com/photo-1455390582262-044cdead277a?w=600&auto=format&fit=crop",
        "writings":          "https://images.unsplash.com/photo-1455390582262-044cdead277a?w=600&auto=format&fit=crop",
    }
    inserted_subs = 0
    now_iso = datetime.now(timezone.utc).isoformat()
    for parent, ordered in (("interior", NEW_INTERIOR_SUBS), ("design_elements", NEW_DESIGN_SUBS)):
        for idx, val in enumerate(ordered):
            existing = await db.categories.find_one({"value": val, "level": "sub", "parent": parent})
            if existing:
                # Ensure correct label + parent (in case it was renamed).
                want_label = SUBCATEGORY_LABELS.get(val, val.title())
                patch = {}
                if existing.get("label") != want_label:
                    patch["label"] = want_label
                if existing.get("parent") != parent:
                    patch["parent"] = parent
                if patch:
                    await db.categories.update_one({"id": existing["id"]}, {"$set": patch})
                continue
            await db.categories.insert_one({
                "id": str(uuid.uuid4()), "value": val,
                "label": SUBCATEGORY_LABELS.get(val, val.title()),
                "level": "sub", "parent": parent,
                "thumbnail_url": NEW_SUB_THUMBS.get(val, ""),
                "sort_order": idx + 1, "custom": False, "created_at": now_iso,
            })
            inserted_subs += 1

    if migrated_subs or migrated_products or migrated_set_items or inserted_subs:
        logger.info(
            f"Phase-3 sub-cat migration: merged/renamed {migrated_subs} legacy subs, "
            f"migrated {migrated_products} products, {migrated_set_items} set docs, "
            f"inserted {inserted_subs} new subs."
        )
        await _refresh_taxonomy_cache()

    # ----- Phase-3 fashion-leak deep purge. Runs on EVERY boot and is
    # idempotent. (1) Force-overwrite every Phase-3 sub-cat's thumbnail_url
    # to the hand-audited INTERIOR_SAFE_THUMBS value — no exceptions. This
    # guarantees a Nike-shoe URL (or any other fashion image) cannot persist
    # on a Studio/category tile even if it was uploaded by an admin or
    # carried over from a legacy doc. (2) Delete every product whose
    # image_url OR title matches the fashion-leak blacklist.
    # ----- Phase-4 thumbnail self-heal. Only forces a fresh thumbnail on
    # a sub-cat when its current URL is empty OR present in a known-bad
    # legacy list. Admin-customised thumbnails (set via PATCH
    # /api/admin/categories/{id}) are PRESERVED across restarts.
    KNOWN_BAD_THUMB_FRAGMENTS = [
        "1542291026-7eec264c27ff",  # red Nike shoe (legacy contamination)
        "1567016526105-22da7c13161a",  # bar stool mis-labelled atmospheres
        "1592078615290-033ee584e267",  # round black-chair table thumb
        "1540518614846-7eded433c457",  # colorful bedroom mis-labelled textiles
        "1493663284031-b7e3aefcae8e",  # grey sofa mis-labelled lighting
    ]
    thumb_forced = 0
    for sub_val, safe_url in INTERIOR_SAFE_THUMBS.items():
        existing = await db.categories.find_one(
            {"value": sub_val, "level": "sub"},
            {"_id": 0, "thumbnail_url": 1, "thumb_locked_by_admin": 1},
        )
        if not existing:
            continue
        # Respect admin overrides — once a human explicitly sets a thumbnail
        # we never overwrite it from boot.
        if existing.get("thumb_locked_by_admin"):
            continue
        cur = existing.get("thumbnail_url") or ""
        needs_fix = (
            not cur or
            any(frag in cur for frag in KNOWN_BAD_THUMB_FRAGMENTS) or
            any(frag in cur for frag in FASHION_LEAK_URL_PATTERNS)
        )
        if needs_fix and cur != safe_url:
            await db.categories.update_one(
                {"value": sub_val, "level": "sub"},
                {"$set": {"thumbnail_url": safe_url}},
            )
            thumb_forced += 1

    leak_query = {"$or": [
        {"image_url": {"$regex": "|".join(FASHION_LEAK_URL_PATTERNS)}},
        {"title": {"$regex": "|".join(FASHION_LEAK_TITLE_PATTERNS), "$options": "i"}},
    ]}
    leak_prods = await db.products.delete_many(leak_query)
    # Also strip leaked items from any existing set.items[].
    leak_sets = await db.sets.update_many(
        {"items": {"$elemMatch": {"$or": [
            {"image_url": {"$regex": "|".join(FASHION_LEAK_URL_PATTERNS)}},
            {"title": {"$regex": "|".join(FASHION_LEAK_TITLE_PATTERNS), "$options": "i"}},
        ]}}},
        {"$pull": {"items": {"$or": [
            {"image_url": {"$regex": "|".join(FASHION_LEAK_URL_PATTERNS)}},
            {"title": {"$regex": "|".join(FASHION_LEAK_TITLE_PATTERNS), "$options": "i"}},
        ]}}},
    )
    if thumb_forced or leak_prods.deleted_count or leak_sets.modified_count:
        logger.info(
            f"Phase-3 fashion-leak deep purge: forced {thumb_forced} subcat thumbnails, "
            f"deleted {leak_prods.deleted_count} contaminated products, "
            f"scrubbed {leak_sets.modified_count} set documents."
        )
        await _refresh_taxonomy_cache()

    # ----- Phase-4 set-item metadata backfill. Older seed sets stored only
    # {product_id, image_url, x, y, …} on each canvas item, which left the
    # View Collection drawer fallback rendering "Untitled piece · NO LINK"
    # whenever the referenced product was deleted or never existed. Walk
    # every set, look up the (possibly still alive) product, and bake the
    # title/brand/price/source_url onto the item itself. Idempotent — only
    # touches items missing a `title`.
    bf_items = 0
    bf_sets = 0
    async for s in db.sets.find({"items": {"$exists": True, "$ne": []}}):
        changed = False
        new_items = []
        for it in s.get("items", []):
            if it.get("title"):
                new_items.append(it)
                continue
            pid = it.get("product_id")
            patch = {
                "title": "Untitled piece",
                "brand": "", "price": "", "source_url": "",
            }
            if pid:
                prod = await db.products.find_one({"id": pid}, {"_id": 0, "title": 1, "brand": 1, "price": 1, "source_url": 1})
                if prod:
                    patch["title"] = prod.get("title") or "Untitled piece"
                    patch["brand"] = prod.get("brand") or ""
                    patch["price"] = prod.get("price") or ""
                    patch["source_url"] = prod.get("source_url") or ""
            new_items.append({**it, **patch})
            changed = True
            bf_items += 1
        if changed:
            await db.sets.update_one({"id": s["id"]}, {"$set": {"items": new_items}})
            bf_sets += 1
    if bf_sets:
        logger.info(f"Phase-4 item-metadata backfill: enriched {bf_items} items across {bf_sets} sets.")

    # ----- Phase-4 orphan-set heal. If a curated mood set references
    # product_ids that no longer exist in db.products (purges, manual
    # admin deletes, legacy seed drift), the View Collection drawer can
    # only show "Untitled piece · NO LINK" fallbacks. Detect those sets
    # and delete them so the mood-set seeder below re-creates them with
    # fresh products AND fresh embedded item metadata. Only touches sets
    # tagged as curated moods so it never affects user-authored sets.
    NEW_MOOD_TAGS_HEAL = ["earthy-textures", "quiet-luxury-living", "modern-organic",
                          "japandi", "minimalist-bath", "sun-drenched-kitchen",
                          "moody-corners", "european-sunday"]
    orphaned_dropped = 0
    async for s in db.sets.find({"tags": {"$in": NEW_MOOD_TAGS_HEAL}}):
        items = s.get("items", [])
        if not items:
            continue
        # Skip the backdrop (z_index==1, full canvas). Check ACCENT items only.
        accent_items = [it for it in items if it.get("z_index", 0) > 1]
        if not accent_items:
            continue
        # Either: none of the accent products exist (data orphan) OR none of
        # the accent items carry a `title` field (pre-Phase-4 seed shape).
        accent_pids = [it["product_id"] for it in accent_items if it.get("product_id")]
        alive = await db.products.count_documents({"id": {"$in": accent_pids}}) if accent_pids else 0
        no_titles = all(not it.get("title") for it in accent_items)
        # Drop only when the set is BOTH orphaned (no live products) AND
        # carries no fallback titles. Atmospheric sets intentionally use
        # random product_ids — those are fine as long as titles exist.
        if alive == 0 and no_titles:
            await db.sets.delete_one({"id": s["id"]})
            orphaned_dropped += 1
    if orphaned_dropped:
        logger.info(f"Phase-4 orphan-set heal: dropped {orphaned_dropped} curated sets so the seeder can rebuild them.")

    # ----- Auto-thumbnail each category from the first product image found in it.
    # Runs every boot but is cheap (one query per category) and keeps the visual
    # grid populated even after admins create new categories without uploading
    # a thumbnail. Falls back to a curated editorial Unsplash image per sub-cat
    # when no products exist yet (so the URStyle visual grid never reads "blank").
    DEFAULT_THUMBS = {
        # top-level
        "fashion":         "https://images.unsplash.com/photo-1490481651871-ab68de25d43d?w=800&auto=format&fit=crop",
        "interior":        "https://images.unsplash.com/photo-1505691938895-1758d7feb511?w=800&auto=format&fit=crop",
        "design_elements": "https://images.unsplash.com/photo-1513475382585-d06e58bcb0e0?w=800&auto=format&fit=crop",
        # fashion subs
        "women":           "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=600&auto=format&fit=crop",
        "men":             "https://images.unsplash.com/photo-1490578474895-699cd4e2cf59?w=600&auto=format&fit=crop",
        "kids":            "https://images.unsplash.com/photo-1519278409-1f56fdda7fe5?w=600&auto=format&fit=crop",
        "dresses":         "https://images.unsplash.com/photo-1539008835657-9e8e9680c956?w=600&auto=format&fit=crop",
        "outerwear":       "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600&auto=format&fit=crop",
        "denim":           "https://images.unsplash.com/photo-1542272604-787c3835535d?w=600&auto=format&fit=crop",
        "pants":           "https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=600&auto=format&fit=crop",
        "knitwear":        "https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=600&auto=format&fit=crop",
        "tops":            "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?w=600&auto=format&fit=crop",
        "shorts":          "https://images.unsplash.com/photo-1591195853828-11db59a44f6b?w=600&auto=format&fit=crop",
        "skirts":          "https://images.unsplash.com/photo-1577900232427-18219b9166a0?w=600&auto=format&fit=crop",
        "shoes":           "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=600&auto=format&fit=crop",
        "bags":            "https://images.unsplash.com/photo-1591561954557-26941169b49e?w=600&auto=format&fit=crop",
        "beachwear":       "https://images.unsplash.com/photo-1502720433255-614171a1835e?w=600&auto=format&fit=crop",
        "intimates":       "https://images.unsplash.com/photo-1606760227091-3dd870d97f1d?w=600&auto=format&fit=crop",
        "accessories":     "https://images.unsplash.com/photo-1611591437281-460bfbe1220a?w=600&auto=format&fit=crop",
        "jewelry":         "https://images.unsplash.com/photo-1515562141207-7a88fb7ce338?w=600&auto=format&fit=crop",
        "beauty":          "https://images.unsplash.com/photo-1522335789203-aaa2f6ea8ee0?w=600&auto=format&fit=crop",
        # home subs
        "furniture":       "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?w=600&auto=format&fit=crop",
        "art":             "https://images.unsplash.com/photo-1531913764164-f85c52e6e654?w=600&auto=format&fit=crop",
        "lighting":        "https://images.unsplash.com/photo-1524634126442-357e0eac3c14?w=600&auto=format&fit=crop",
        "bath":            "https://images.unsplash.com/photo-1552321554-5fefe8c9ef14?w=600&auto=format&fit=crop",
        "bedding":         "https://images.unsplash.com/photo-1540518614846-7eded433c457?w=600&auto=format&fit=crop",
        "decor":           "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=600&auto=format&fit=crop",
        "dining":          "https://images.unsplash.com/photo-1592078615290-033ee584e267?w=600&auto=format&fit=crop",
        "kitchen":         "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=600&auto=format&fit=crop",
        "outdoors":        "https://images.unsplash.com/photo-1503602642458-232111445657?w=600&auto=format&fit=crop",
        "rugs":            "https://images.unsplash.com/photo-1600166898405-da9535204843?w=600&auto=format&fit=crop",
        # design_elements subs
        "people_print":    "https://images.unsplash.com/photo-1492551557933-34265f7af79e?w=600&auto=format&fit=crop",
        "typography":      "https://images.unsplash.com/photo-1456081101716-74e3df2b00e8?w=600&auto=format&fit=crop",
        "shapes":          "https://images.unsplash.com/photo-1530257609354-1ea22c1a7c86?w=600&auto=format&fit=crop",
        "frames_borders":  "https://images.unsplash.com/photo-1513519245088-0e12902e5a38?w=600&auto=format&fit=crop",
        "magazine_articles":"https://images.unsplash.com/photo-1455390582262-044cdead277a?w=600&auto=format&fit=crop",
        "writings_pictures":"https://images.unsplash.com/photo-1455390582262-044cdead277a?w=600&auto=format&fit=crop",
        "scenes":          "https://images.unsplash.com/photo-1506744038136-46273834b3fb?w=600&auto=format&fit=crop",
        "paints":          "https://images.unsplash.com/photo-1513364776144-60967b0f800f?w=600&auto=format&fit=crop",
    }
    cats_no_thumb = await db.categories.find({"thumbnail_url": ""}).to_list(200)
    for c in cats_no_thumb:
        # Top-level tiles always prefer the curated editorial default — a random
        # latest-product image is rarely the right cover for "Fashion" overall.
        # Sub-cats prefer real product photos and fall back to the curated
        # default when no product exists yet.
        if c["level"] == "top":
            thumb = DEFAULT_THUMBS.get(c["value"], "")
        else:
            sample = await db.products.find_one(
                {"category": c["parent"], "subcategory": c["value"]},
                sort=[("created_at", -1)],
            )
            thumb = (sample or {}).get("image_url") or DEFAULT_THUMBS.get(c["value"], "")
        if thumb:
            await db.categories.update_one(
                {"id": c["id"]}, {"$set": {"thumbnail_url": thumb}}
            )

    # Refresh in-memory taxonomy cache so normalisation matches the DB
    await _refresh_taxonomy_cache()

    # products — upsert by title. Phase 2: skip any fashion entries in
    # SAMPLE_PRODUCTS — the platform is interior-only now.
    admin_user = await db.users.find_one({"email": admin_email})
    for p in SAMPLE_PRODUCTS:
        if p.get("category") == "fashion":
            continue
        existing = await db.products.find_one({"title": p["title"]})
        if not existing:
            await db.products.insert_one({
                "id": str(uuid.uuid4()),
                **p,
                "source_url": "",
                "added_by": admin_user["id"],
                "created_at": datetime.now(timezone.utc).isoformat(),
            })

    # Bulk-import from DummyJSON (free public API) — adds real interior products
    # to widen the library. Fashion slugs were removed in Phase 2.
    if await db.products.count_documents({"via": "dummyjson"}) == 0:
        DUMMY_CATEGORIES = {
            # category_slug : our_category
            "furniture": "interior", "home-decoration": "interior",
        }
        for slug, our_cat in DUMMY_CATEGORIES.items():
            try:
                resp = requests.get(
                    f"https://dummyjson.com/products/category/{slug}?limit=20",
                    timeout=15,
                )
                if resp.status_code != 200:
                    continue
                for p in resp.json().get("products", []):
                    if not p.get("thumbnail"):
                        continue
                    title = (p.get("title") or "").strip()[:120]
                    existing = await db.products.find_one({"title": title})
                    if existing:
                        continue
                    await db.products.insert_one({
                        "id": str(uuid.uuid4()),
                        "title": title,
                        "image_url": p.get("thumbnail"),
                        "source_url": "",
                        "price": f"${p.get('price')}" if p.get("price") else "",
                        "brand": (p.get("brand") or "").strip()[:64] or "DummyJSON",
                        "category": our_cat,
                        "subcategory": slug,
                        "added_by": admin_user["id"],
                        "via": "dummyjson",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    })
            except Exception as e:
                logger.warning(f"DummyJSON seed for {slug} failed: {e}")

    # ----- One-shot backfill: map legacy subcategory slugs (mens-shirts, womens-dresses…)
    # onto the canonical VoraStyle taxonomy that the new UI filters by.
    SLUG_TO_SUBCAT = {
        "mens-shirts":      "tops",
        "tops":             "tops",
        "womens-dresses":   "dresses",
        "mens-shoes":       "shoes",
        "womens-shoes":     "shoes",
        "womens-bags":      "accessories",
        "womens-jewellery": "accessories",
        "mens-watches":     "accessories",
        "womens-watches":   "accessories",
        "sunglasses":       "accessories",
        "furniture":            "furniture",
        "home-decoration":      "decor",
        "kitchen-accessories":  "decor",
    }
    if await db.products.count_documents({"subcategory_normalised": {"$exists": False}, "via": "dummyjson"}) > 0:
        for slug, sub in SLUG_TO_SUBCAT.items():
            await db.products.update_many(
                {"subcategory": slug, "via": "dummyjson"},
                {"$set": {"subcategory": sub, "subcategory_normalised": True}},
            )
        # Mark anything else as normalised so we don't re-run this every boot
        await db.products.update_many(
            {"via": "dummyjson", "subcategory_normalised": {"$exists": False}},
            {"$set": {"subcategory_normalised": True}},
        )

    # ----- Re-normalise after taxonomy v2 (Phase 2 expansion).
    # Legacy values that no longer exist in the taxonomy must be remapped
    # so old products still appear under a real filter.
    LEGACY_REMAP = {
        "fashion": {
            "bottoms": "pants",         # consolidated into pants
        },
        "interior": {
            "textiles": "decor",        # absorbed into decor
        },
        "design_elements": {
            "backgrounds": "scenes",    # merged
        },
    }
    for cat, mapping in LEGACY_REMAP.items():
        for old, new in mapping.items():
            await db.products.update_many(
                {"category": cat, "subcategory": old},
                {"$set": {"subcategory": new, "subcategory_remapped_v2": True}},
            )

    # Phase-2 catch-up remap: items previously seeded as 'accessories' that are
    # actually bags / jewelry (now their own subcategories) — match by source slug.
    PHASE2_DUMMY_REMAP = [
        ({"via": "dummyjson", "title": {"$regex": "bag", "$options": "i"}, "subcategory": "accessories"},      "bags"),
        ({"via": "dummyjson", "title": {"$regex": "jewell|ring|bracelet|earring|necklace", "$options": "i"}, "subcategory": "accessories"}, "jewelry"),
        ({"via": "dummyjson", "subcategory": "decor", "title": {"$regex": "kitchen|knife|sieve|microwave|lunch", "$options": "i"}}, "kitchen"),
    ]
    for filt, new in PHASE2_DUMMY_REMAP:
        await db.products.update_many(filt, {"$set": {"subcategory": new}})

    # Curator account for masterpiece featured sets
    curator_email = "studio@vorastyle.com"
    curator = await db.users.find_one({"email": curator_email})
    if not curator:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": curator_email,
            "username": "vorastyle_studio",
            "password_hash": hash_password("VoraStudio@2026"),
            "bio": "Editor's pick · curated by the VoraStyle studio.",
            "avatar_url": "",
            "plan": "atelier",
            "followers_count": 0,
            "following_count": 0,
            "sets_count": 0,
            "role": "curator",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    # Sample sets — Masterpiece collection (4 hand-curated featured sets).
    # Phase 2: platform is now exclusively interior — wipe any legacy fashion
    # featured sets before we count, so the re-seed runs cleanly.
    await db.sets.delete_many({"featured": True, "category": "fashion"})
    if await db.sets.count_documents({"featured": True}) < 4:
        # Wipe earlier auto-generated demo sets to avoid clutter
        await db.sets.delete_many({"featured": {"$ne": True}})

        curator_user = await db.users.find_one({"email": curator_email})

        async def _img(title_match: str) -> Optional[str]:
            p = await db.products.find_one({"title": title_match}, {"_id": 0})
            return p["image_url"] if p else None

        async def _master(title, description, category, tags, palette, item_specs):
            existing = await db.sets.find_one({"title": title})
            if existing:
                return
            items = []
            for i, spec in enumerate(item_specs):
                img = await _img(spec["match"])
                if not img:
                    continue
                items.append({
                    "product_id": str(uuid.uuid4()),
                    "image_url": img,
                    # Title from the spec's match query — readable in the
                    # View Collection drawer even though these atmospheric
                    # items aren't linked to shoppable products.
                    "title": spec["match"],
                    "brand": "", "price": "", "source_url": "",
                    "x": spec["x"], "y": spec["y"],
                    "width": spec["w"], "height": spec["h"],
                    "rotation": spec.get("r", 0),
                    "z_index": i + 1,
                    "flipped_x": False, "flipped_y": False,
                })
            if not items:
                return
            await db.sets.insert_one({
                "id": str(uuid.uuid4()),
                "title": title, "description": description,
                "cover_image": items[0]["image_url"],
                "items": items, "tags": tags, "category": category,
                "palette": palette,
                "featured": True,
                "author_id": curator_user["id"],
                "likes_count": 0, "comments_count": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
            await db.users.update_one({"id": curator_user["id"]}, {"$inc": {"sets_count": 1}})

        # 1. Japandi · Quiet Hours
        await _master(
            "Japandi · Quiet Hours",
            "Soft oak, raw linen and a single ceramic. The Japandi mood — Scandinavian restraint meets Japanese stillness.",
            "interior",
            ["japandi", "minimal", "warm", "organic", "wood"],
            ["#E8E2D5", "#B8A88A", "#5C5751", "#D4A788", "#1A1A1A"],
            [
                {"match": "Linen Sofa",          "x": 110, "y": 230, "w": 420, "h": 280},
                {"match": "Wooden Dining Chair", "x": 560, "y": 230, "w": 180, "h": 280},
                {"match": "Ceramic Vase",        "x": 200, "y":  70, "w": 130, "h": 160},
                {"match": "Monstera Deliciosa",  "x": 520, "y":  60, "w": 230, "h": 170},
                {"match": "Wooden Coffee Table", "x":  90, "y": 540, "w": 320, "h": 200},
                {"match": "Table Lamp",          "x": 440, "y": 540, "w": 180, "h": 220},
            ],
        )

        # 2. Modern Organic · Earthy Loft
        await _master(
            "Modern Organic · Earthy Loft",
            "Velvet, brass and a rolled Persian. Earthy palette, sculptural silhouettes — the new organic modern.",
            "interior",
            ["modern-organic", "earthy", "textured", "loft"],
            ["#F4ECE0", "#C49B6B", "#8C5E3C", "#3F4A3A", "#A88660"],
            [
                {"match": "Velvet Armchair",       "x": 120, "y": 220, "w": 360, "h": 320},
                {"match": "Brass Floor Lamp",      "x": 540, "y": 100, "w": 180, "h": 440},
                {"match": "Persian Area Rug",      "x":  80, "y": 580, "w": 540, "h": 160},
                {"match": "Indoor Plant",          "x":  70, "y":  60, "w": 180, "h": 200},
                {"match": "Sculptural Vase",       "x": 290, "y":  80, "w": 170, "h": 200},
                {"match": "Coffee Table Books",    "x": 640, "y": 580, "w": 140, "h": 160},
            ],
        )

        # 3. Quiet Luxury Living
        await _master(
            "Quiet Luxury · Living",
            "Tonal layers, bouclé and plaster — a living room that whispers.",
            "interior",
            ["quiet-luxury-living", "neutral", "tonal", "modern-organic"],
            ["#F4ECDF", "#D6CBB6", "#A8987F", "#6E6253", "#333333"],
            [
                {"match": "Linen Sofa",          "x":  90, "y": 260, "w": 380, "h": 260},
                {"match": "Velvet Armchair",     "x": 500, "y": 240, "w": 230, "h": 300},
                {"match": "Ceramic Vase",        "x": 220, "y":  80, "w": 130, "h": 160},
                {"match": "Brass Floor Lamp",    "x": 360, "y":  50, "w": 130, "h": 230},
                {"match": "Coffee Table Books",  "x": 100, "y": 560, "w": 180, "h": 160},
                {"match": "Persian Area Rug",    "x": 290, "y": 580, "w": 440, "h": 140},
            ],
        )

        # 4. Earthy Textures · The Atelier Wall
        await _master(
            "Earthy Textures · The Atelier Wall",
            "Clay, oak, plaster and weave — texture as the only ornament.",
            "interior",
            ["earthy-textures", "natural", "tactile", "modern-organic"],
            ["#EFE5D2", "#D4B58A", "#A07A52", "#5C4A35", "#333333"],
            [
                {"match": "Wooden Coffee Table", "x":  90, "y": 240, "w": 360, "h": 250},
                {"match": "Sculptural Vase",     "x": 510, "y": 200, "w": 200, "h": 290},
                {"match": "Indoor Plant",        "x":  90, "y":  60, "w": 200, "h": 160},
                {"match": "Persian Area Rug",    "x":  90, "y": 540, "w": 620, "h": 170},
                {"match": "Wooden Dining Chair", "x": 330, "y":  60, "w": 200, "h": 160},
                {"match": "Table Lamp",          "x": 560, "y":  60, "w": 160, "h": 160},
            ],
        )

    # ----- Mood-themed interior sets (Phase 2: 6 hand-themed sanctuaries) -----
    # Each mood uses a high-quality Unsplash atmospheric photo as the FIRST item
    # (acts as the room/scene backdrop), then layers 3-4 smaller product photos
    # on top — making the cards feel like human-curated moodboards rather than
    # a tile grid of catalogue cut-outs.
    MOOD_SETS = [
        {
            "title": "Moody Reading Nook",
            "description": "A single armchair, a low lamp, a paperback that's been read twice. The hush of a Sunday afternoon.",
            "tags": ["moody-reading-nook", "cozy", "reading", "quiet"],
            "palette": ["#2B2620", "#5C4A35", "#A0876B", "#D4BFA0", "#E8DECE"],
            "backdrop": "https://images.unsplash.com/photo-1493663284031-b7e3aefcae8e?w=1400&q=85&auto=format&fit=crop",
        },
        {
            "title": "Quiet Luxury Living",
            "description": "Bouclé, brass, plaster. Tonal layers, nothing shouting. A living room that whispers.",
            "tags": ["quiet-luxury-living", "tonal", "neutral", "modern-organic"],
            "palette": ["#F4ECDF", "#DCC9B0", "#A8987F", "#6E6253", "#333333"],
            "backdrop": "https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?w=1400&q=85&auto=format&fit=crop",
        },
        {
            "title": "European Sunday",
            "description": "Tall windows, parquet floors, fresh bread on the table. A long, slow morning in someone's Paris apartment.",
            "tags": ["european-sunday", "parisian", "lived-in", "warm-light"],
            "palette": ["#F0E6D2", "#D6BC92", "#9C8163", "#5C4A35", "#333333"],
            "backdrop": "https://images.unsplash.com/photo-1505691938895-1758d7feb511?w=1400&q=85&auto=format&fit=crop",
        },
        {
            "title": "Earthy Textures",
            "description": "Clay, oak, plaster and weave. Texture as the only ornament — the new modern-organic.",
            "tags": ["earthy-textures", "natural", "tactile", "modern-organic"],
            "palette": ["#EFE5D2", "#D4B58A", "#A07A52", "#5C4A35", "#333333"],
            "backdrop": "https://images.unsplash.com/photo-1567016526105-22da7c13161a?w=1400&q=85&auto=format&fit=crop",
        },
        {
            "title": "Minimalist Bath",
            "description": "Travertine, terrazzo, a single fluted vase. Bath as a quiet ritual.",
            "tags": ["minimalist-bath", "calm", "stone", "ritual"],
            "palette": ["#F0EDE6", "#DAD2C4", "#A89C8B", "#6E6457", "#333333"],
            "backdrop": "https://images.unsplash.com/photo-1552321554-5fefe8c9ef14?w=1400&q=85&auto=format&fit=crop",
        },
        {
            "title": "Sun-drenched Kitchen",
            "description": "Pale oak cabinets, terracotta tiles, a single bowl of lemons. Late morning sun through linen curtains.",
            "tags": ["sun-drenched-kitchen", "warm", "natural-light", "cottage"],
            "palette": ["#F5EBD8", "#E2C997", "#C99060", "#7E5A36", "#333333"],
            "backdrop": "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=1400&q=85&auto=format&fit=crop",
        },
    ]
    # ----- Re-curate mood sets if any of them are missing OR contain legacy
    # tags from earlier phases. Wipe ALL non-featured sets so the re-seed has
    # a clean slate (Phase 2 reset — only featured + new moods should remain).
    LEGACY_MOOD_TAGS = ["rainy-sunday", "coastal-morning", "linen-daydream",
                        "slow-apartment", "warm-concrete", "cozy-corner"]
    NEW_MOOD_TAGS = ["moody-reading-nook", "quiet-luxury-living", "european-sunday",
                     "earthy-textures", "minimalist-bath", "sun-drenched-kitchen"]
    MOOD_TAGS = LEGACY_MOOD_TAGS + NEW_MOOD_TAGS
    await db.sets.delete_many({
        "tags": {"$in": MOOD_TAGS},
        "featured": {"$ne": True},
    })

    if await db.sets.count_documents({"tags": {"$in": NEW_MOOD_TAGS}}) < len(MOOD_SETS):
        # Pull a pool of MOODY home products only. We filter by both
        # subcategory AND image-url path because the upstream seed data
        # (dummyjson) mis-classified a lot of kitchenware as "decor" — the
        # url-path exclusion keeps furnishings, plants, frames, art etc. in
        # the pool while booting the whisks and graters out.
        MOODY_SUBS = ["furniture", "art", "lighting", "bedding", "decor", "rugs"]
        BAD_URL_PATTERNS = [
            "kitchen-accessories", "kitchen_accessories", "kitchenware",
            "/kitchen/", "/dining/", "/bath/", "/cookware",
            # Specific items that read as off-brand in small thumbnails
            # (saturated reds clash with the linen/sage palette):
            "knoll-saarinen-executive-conference-chair",
            # Nike running shoes mis-tagged as interior by test fixtures, etc.
            "1542291026-7eec264c27ff",
        ]
        BAD_TITLE_PATTERNS = ["test_", "admin", "patch", "classifytest", "nike"]
        raw_pool = await db.products.find(
            {
                "category": "interior",
                "subcategory": {"$in": MOODY_SUBS},
                "image_url": {"$nin": ["", None]},
            },
            {"_id": 0},
        ).sort("created_at", -1).limit(300).to_list(300)
        # Dedupe by image_url so we don't end up with a "set" that's the same
        # photo five times, then shuffle so each mood gets a different starting
        # slice on every reseed.
        import random as _rnd
        seen_urls = set()
        interior_pool = []
        for p in raw_pool:
            u = p.get("image_url") or ""
            t = (p.get("title") or "").lower()
            if u in seen_urls:
                continue
            if any(pat in u.lower() for pat in BAD_URL_PATTERNS):
                continue
            if any(pat in t for pat in BAD_TITLE_PATTERNS):
                continue
            seen_urls.add(u)
            interior_pool.append(p)
        _rnd.shuffle(interior_pool)
        if interior_pool:
            curator_user = await db.users.find_one({"email": curator_email})
            # Layout strategy: full-bleed atmospheric backdrop (item 1) + 3
            # smaller product accents composed in the lower corners. Each mood
            # gets a slightly different accent arrangement so cards visually
            # differ at a glance.
            ACCENT_GRIDS = [
                [
                    {"x":  60, "y": 480, "w": 200, "h": 240},
                    {"x": 290, "y": 540, "w": 180, "h": 180},
                    {"x": 540, "y": 500, "w": 200, "h": 220},
                ],
                [
                    {"x":  80, "y": 510, "w": 230, "h": 220},
                    {"x": 360, "y": 480, "w": 200, "h": 240},
                    {"x": 600, "y": 540, "w": 140, "h": 180},
                ],
                [
                    {"x":  60, "y":  60, "w": 180, "h": 200},
                    {"x":  80, "y": 540, "w": 240, "h": 200},
                    {"x": 560, "y": 510, "w": 200, "h": 220},
                ],
            ]
            for i, mood in enumerate(MOOD_SETS):
                if await db.sets.find_one({"title": mood["title"]}):
                    continue
                # Pick 3 distinct accent items from the pool, offset per mood
                start = (i * 4) % max(1, len(interior_pool) - 3)
                accents = interior_pool[start:start + 3]
                if len(accents) < 2:
                    continue
                items = [
                    # The backdrop is the full canvas (800×800) at z=1.
                    # We embed title/source so the View Collection drawer
                    # always has something to display, even if a referenced
                    # product is later deleted from db.products.
                    {
                        "product_id": str(uuid.uuid4()),
                        "image_url": mood["backdrop"],
                        "title": f"{mood['title']} · Backdrop",
                        "brand": "",
                        "price": "",
                        "source_url": "",
                        "x": 0, "y": 0,
                        "width": 800, "height": 800,
                        "rotation": 0, "z_index": 1,
                        "flipped_x": False, "flipped_y": False,
                    },
                ]
                grid = ACCENT_GRIDS[i % len(ACCENT_GRIDS)]
                for j, p in enumerate(accents):
                    g = grid[j % len(grid)]
                    items.append({
                        "product_id": p["id"],
                        "image_url": p["image_url"],
                        "title": p.get("title", "Untitled piece"),
                        "brand": p.get("brand", ""),
                        "price": p.get("price", ""),
                        "source_url": p.get("source_url", ""),
                        "x": g["x"], "y": g["y"],
                        "width": g["w"], "height": g["h"],
                        "rotation": 0,
                        "z_index": j + 2,
                        "flipped_x": False, "flipped_y": False,
                    })
                await db.sets.insert_one({
                    "id": str(uuid.uuid4()),
                    "title": mood["title"],
                    "description": mood["description"],
                    "cover_image": mood["backdrop"],
                    "items": items,
                    "tags": mood["tags"],
                    "category": "interior",
                    "subcategory": "",
                    "palette": mood["palette"],
                    "featured": False,
                    "backdrop_url": mood["backdrop"],
                    "author_id": curator_user["id"],
                    "likes_count": 0,
                    "comments_count": 0,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                })
                await db.users.update_one({"id": curator_user["id"]}, {"$inc": {"sets_count": 1}})


@app.on_event("startup")
async def on_startup():
    await seed()
    init_storage()
    # Pre-warm the rembg models in a background thread so the first user-facing
    # /api/images/remove-bg call doesn't pay the model-load cost (~2-3s for
    # u2netp, ~5-8s for isnet-general-use). This keeps the request itself snappy.
    import asyncio, threading
    def _warm():
        try:
            _get_rembg_session("fast")
            _get_rembg_session("quality")
            logger.info("rembg sessions pre-warmed")
        except Exception as e:
            logger.warning(f"rembg pre-warm failed: {e}")
    threading.Thread(target=_warm, daemon=True).start()
    logger.info("Moodly backend started")


@app.on_event("shutdown")
async def on_shutdown():
    client.close()


# ---------- Mount ----------
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_origin_regex=".*",
    allow_methods=["*"],
    allow_headers=["*"],
)
