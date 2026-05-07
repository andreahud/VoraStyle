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

from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, UploadFile, File, Depends, Header, Query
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
    password: str
    username: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ProductIn(BaseModel):
    title: str
    image_url: str
    source_url: Optional[str] = ""
    price: Optional[str] = ""
    brand: Optional[str] = ""
    category: Optional[str] = "fashion"


class ClipUrlIn(BaseModel):
    url: str


class CanvasItem(BaseModel):
    product_id: str
    image_url: str
    x: float
    y: float
    width: float
    height: float
    rotation: float = 0
    z_index: int = 1


class SetIn(BaseModel):
    title: str
    description: Optional[str] = ""
    cover_image: Optional[str] = ""
    items: List[CanvasItem] = []
    tags: List[str] = []
    category: str = "fashion"


class CommentIn(BaseModel):
    text: str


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
        "followers_count": u.get("followers_count", 0),
        "following_count": u.get("following_count", 0),
        "sets_count": u.get("sets_count", 0),
    }


async def get_current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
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
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    uname = await db.users.find_one({"username": body.username})
    if uname:
        raise HTTPException(status_code=400, detail="Username taken")
    user_doc = {
        "id": str(uuid.uuid4()),
        "email": email,
        "username": body.username,
        "password_hash": hash_password(body.password),
        "bio": "",
        "avatar_url": "",
        "plan": "free",
        "followers_count": 0,
        "following_count": 0,
        "sets_count": 0,
        "role": "user",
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
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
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


# ---------- Products ----------
@api_router.get("/products")
async def list_products(q: Optional[str] = None, category: Optional[str] = None, limit: int = 60):
    query = {}
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"brand": {"$regex": q, "$options": "i"}},
        ]
    if category and category != "all":
        query["category"] = category
    items = await db.products.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return items


@api_router.post("/products")
async def create_product(body: ProductIn, user: dict = Depends(get_current_user)):
    doc = {
        "id": str(uuid.uuid4()),
        "title": body.title,
        "image_url": body.image_url,
        "source_url": body.source_url,
        "price": body.price,
        "brand": body.brand,
        "category": body.category,
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.post("/products/clip")
async def clip_url(body: ClipUrlIn, user: dict = Depends(get_current_user)):
    """Simple web clipper: extracts og:image, og:title, og:price from any URL."""
    try:
        r = requests.get(body.url, timeout=15,
                         headers={"User-Agent": "Mozilla/5.0 (Moodly Clipper)"})
        html = r.text
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch URL: {e}")

    import re
    def og(prop):
        m = re.search(rf'<meta[^>]*property=["\']{prop}["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        if m:
            return m.group(1)
        m = re.search(rf'<meta[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']{prop}["\']', html, re.I)
        return m.group(1) if m else ""

    image = og("og:image") or og("twitter:image")
    title = og("og:title") or og("twitter:title")
    if not title:
        m = re.search(r"<title>([^<]+)</title>", html, re.I)
        title = m.group(1) if m else "Untitled"
    price = og("product:price:amount") or og("og:price:amount") or ""
    site = og("og:site_name") or ""

    if not image:
        raise HTTPException(status_code=400, detail="No image found at this URL")

    doc = {
        "id": str(uuid.uuid4()),
        "title": title.strip()[:120],
        "image_url": image,
        "source_url": body.url,
        "price": price,
        "brand": site,
        "category": "fashion",
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.post("/products/upload")
async def upload_product(file: UploadFile = File(...),
                         title: str = "Uploaded Product",
                         brand: str = "",
                         price: str = "",
                         category: str = "fashion",
                         user: dict = Depends(get_current_user)):
    ext = (file.filename or "img.png").rsplit(".", 1)[-1].lower()
    path = f"{APP_NAME}/products/{user['id']}/{uuid.uuid4()}.{ext}"
    data = await file.read()
    result = put_object(path, data, file.content_type or "image/png")
    img_url = f"/api/files/{result['path']}"
    doc = {
        "id": str(uuid.uuid4()),
        "title": title,
        "image_url": img_url,
        "source_url": "",
        "price": price,
        "brand": brand,
        "category": category,
        "added_by": user["id"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.products.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api_router.get("/files/{path:path}")
async def serve_file(path: str):
    try:
        data, ctype = get_object(path)
        return FastAPIResponse(content=data, media_type=ctype)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Not found: {e}")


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
        "author_id": user["id"],
        "likes_count": 0,
        "comments_count": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.sets.insert_one(doc)
    await db.users.update_one({"id": user["id"]}, {"$inc": {"sets_count": 1}})
    doc.pop("_id", None)
    return await _enrich_set(doc, user)


@api_router.get("/sets")
async def list_sets(request: Request, category: Optional[str] = None,
                    author_id: Optional[str] = None, q: Optional[str] = None,
                    limit: int = 30):
    query = {}
    if category and category != "all":
        query["category"] = category
    if author_id:
        query["author_id"] = author_id
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
            {"tags": {"$regex": q, "$options": "i"}},
        ]
    items = await db.sets.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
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
        {"id": "free", "name": "Free", "price": 0, "period": "month",
         "features": ["Up to 5 sets", "Browse community", "Basic editor"]},
        {"id": "plus", "name": "Plus", "price": 4.99, "period": "month",
         "features": ["Unlimited sets", "Advanced editor tools", "Priority web clipper", "No ads"]},
        {"id": "pro", "name": "Pro", "price": 9.99, "period": "month",
         "features": ["Everything in Plus", "Custom domains", "Analytics", "Early access features", "Brand collabs"]},
    ]


@api_router.post("/subscription/upgrade")
async def upgrade(plan_id: str, user: dict = Depends(get_current_user)):
    if plan_id not in ("free", "plus", "pro"):
        raise HTTPException(status_code=400, detail="Invalid plan")
    await db.users.update_one({"id": user["id"]}, {"$set": {"plan": plan_id}})
    return {"plan": plan_id, "ok": True, "mock": True}


# ---------- Health ----------
@api_router.get("/")
async def root():
    return {"ok": True, "service": "moodly"}


# ---------- Seed ----------
SAMPLE_PRODUCTS = [
    {"title": "Minimalist White Chair", "image_url": "https://images.unsplash.com/photo-1547587091-f883cf8f0c12?w=600", "brand": "MUJI", "price": "$249", "category": "interior"},
    {"title": "Modern Living Room", "image_url": "https://images.unsplash.com/photo-1760072513442-9872656c1b07?w=600", "brand": "Studio", "price": "$1,890", "category": "interior"},
    {"title": "Editorial White Dress", "image_url": "https://images.unsplash.com/photo-1766299233598-76fee044482e?w=600", "brand": "Atelier", "price": "$420", "category": "fashion"},
    {"title": "Black Dress Look", "image_url": "https://images.unsplash.com/photo-1771591393474-1c32da40db7d?w=600", "brand": "Noir", "price": "$380", "category": "fashion"},
    {"title": "Leather Handbag", "image_url": "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600", "brand": "Maison", "price": "$890", "category": "fashion"},
    {"title": "Gold Hoop Earrings", "image_url": "https://images.unsplash.com/photo-1535632787350-4e68ef0ac584?w=600", "brand": "Aurora", "price": "$120", "category": "fashion"},
    {"title": "White Sneakers", "image_url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600", "brand": "Common Projects", "price": "$410", "category": "fashion"},
    {"title": "Vintage Sunglasses", "image_url": "https://images.unsplash.com/photo-1572635196237-14b3f281503f?w=600", "brand": "Ray-Ban", "price": "$180", "category": "fashion"},
    {"title": "Silk Scarf", "image_url": "https://images.unsplash.com/photo-1601924994987-69e26d50dc26?w=600", "brand": "Hermès", "price": "$340", "category": "fashion"},
    {"title": "Ceramic Vase", "image_url": "https://images.unsplash.com/photo-1493663284031-b7e3aefcae8e?w=600", "brand": "HAY", "price": "$78", "category": "interior"},
    {"title": "Linen Sofa", "image_url": "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?w=600", "brand": "Article", "price": "$1,299", "category": "interior"},
    {"title": "Brass Floor Lamp", "image_url": "https://images.unsplash.com/photo-1513506003901-1e6a229e2d15?w=600", "brand": "Flos", "price": "$580", "category": "interior"},
    {"title": "Wool Throw Blanket", "image_url": "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=600", "brand": "Tekla", "price": "$210", "category": "interior"},
    {"title": "Wooden Coffee Table", "image_url": "https://images.unsplash.com/photo-1532372576444-dda954194ad0?w=600", "brand": "Muji", "price": "$640", "category": "interior"},
    {"title": "Pleated Trousers", "image_url": "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=600", "brand": "COS", "price": "$135", "category": "fashion"},
    {"title": "Cashmere Sweater", "image_url": "https://images.unsplash.com/photo-1576566588028-4147f3842f27?w=600", "brand": "Acne Studios", "price": "$520", "category": "fashion"},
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

    # products
    if await db.products.count_documents({}) == 0:
        admin_user = await db.users.find_one({"email": admin_email})
        for p in SAMPLE_PRODUCTS:
            await db.products.insert_one({
                "id": str(uuid.uuid4()),
                **p,
                "source_url": "",
                "added_by": admin_user["id"],
                "created_at": datetime.now(timezone.utc).isoformat(),
            })

    # sample sets
    if await db.sets.count_documents({}) == 0:
        demo_user = await db.users.find_one({"email": demo_email})
        prods = await db.products.find({"category": "fashion"}, {"_id": 0}).limit(4).to_list(4)
        items = []
        for i, p in enumerate(prods):
            items.append({
                "product_id": p["id"], "image_url": p["image_url"],
                "x": 80 + (i % 2) * 220, "y": 60 + (i // 2) * 240,
                "width": 200, "height": 200, "rotation": 0, "z_index": i + 1,
            })
        await db.sets.insert_one({
            "id": str(uuid.uuid4()),
            "title": "Minimal Editorial Look",
            "description": "Soft neutrals, editorial styling.",
            "cover_image": prods[0]["image_url"] if prods else "",
            "items": items,
            "tags": ["minimal", "editorial", "neutrals"],
            "category": "fashion",
            "author_id": demo_user["id"],
            "likes_count": 12,
            "comments_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

        prods2 = await db.products.find({"category": "interior"}, {"_id": 0}).limit(4).to_list(4)
        items2 = []
        for i, p in enumerate(prods2):
            items2.append({
                "product_id": p["id"], "image_url": p["image_url"],
                "x": 40 + (i % 2) * 240, "y": 40 + (i // 2) * 240,
                "width": 220, "height": 220, "rotation": 0, "z_index": i + 1,
            })
        await db.sets.insert_one({
            "id": str(uuid.uuid4()),
            "title": "Quiet Living Room",
            "description": "Warm light, calm tones.",
            "cover_image": prods2[0]["image_url"] if prods2 else "",
            "items": items2,
            "tags": ["interior", "minimal", "warm"],
            "category": "interior",
            "author_id": demo_user["id"],
            "likes_count": 8,
            "comments_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        await db.users.update_one({"id": demo_user["id"]}, {"$set": {"sets_count": 2}})


@app.on_event("startup")
async def on_startup():
    await seed()
    init_storage()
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
