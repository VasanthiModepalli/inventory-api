from fastapi import APIRouter, HTTPException, status
from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId
from app.database import get_db
from app.schemas import CategoryCreate, CategoryUpdate, CategoryResponse

router = APIRouter()


def serialize_category(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    return doc


def parse_object_id(id: str):
    try:
        return ObjectId(id)
    except (InvalidId, Exception):
        raise HTTPException(status_code=400, detail=f"Invalid ID: {id}")


# ── GET all categories ────────────────────────────────────────────────────────

@router.get("/", response_model=list[CategoryResponse])
async def list_categories():
    db = get_db()
    cursor = db.categories.find().sort("created_at", -1)
    return [serialize_category(c) async for c in cursor]


# ── GET single category ───────────────────────────────────────────────────────

@router.get("/{category_id}", response_model=CategoryResponse)
async def get_category(category_id: str):
    db = get_db()
    oid = parse_object_id(category_id)
    category = await db.categories.find_one({"_id": oid})
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return serialize_category(category)


# ── POST create category ──────────────────────────────────────────────────────

@router.post("/", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryCreate):
    db = get_db()

    existing = await db.categories.find_one({"name": payload.name})
    if existing:
        raise HTTPException(status_code=409, detail=f"Category '{payload.name}' already exists")

    doc = payload.model_dump()
    doc["created_at"] = datetime.now(timezone.utc)

    result = await db.categories.insert_one(doc)
    created = await db.categories.find_one({"_id": result.inserted_id})
    return serialize_category(created)


# ── PATCH update category ─────────────────────────────────────────────────────

@router.patch("/{category_id}", response_model=CategoryResponse)
async def update_category(category_id: str, payload: CategoryUpdate):
    db = get_db()
    oid = parse_object_id(category_id)

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided for update")

    result = await db.categories.update_one({"_id": oid}, {"$set": updates})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Category not found")

    updated = await db.categories.find_one({"_id": oid})
    return serialize_category(updated)


# ── DELETE category ───────────────────────────────────────────────────────────

@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: str):
    db = get_db()
    oid = parse_object_id(category_id)
    result = await db.categories.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Category not found")