from fastapi import APIRouter, HTTPException, Query, status
from typing import Optional
from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId
from app.database import get_db
from app.schemas import (
    ProductCreate, ProductUpdate, ProductResponse,
    StockAdjustment, PaginatedProducts
)

router = APIRouter()


def serialize_product(doc: dict) -> dict:
    doc["id"] = str(doc.pop("_id"))
    if doc.get("category_id"):
        doc["category_id"] = str(doc["category_id"])
    return doc


def parse_object_id(id: str, label: str = "ID"):
    try:
        return ObjectId(id)
    except (InvalidId, Exception):
        raise HTTPException(status_code=400, detail=f"Invalid {label}: {id}")


# ── GET all products ──────────────────────────────────────────────────────────

@router.get("/", response_model=PaginatedProducts)
async def list_products(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    category_id: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    low_stock: Optional[int] = Query(None, ge=0),
):
    db = get_db()
    query = {}

    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"sku": {"$regex": search, "$options": "i"}},
            {"tags": {"$in": [search.lower()]}},
        ]
    if category_id:
        query["category_id"] = parse_object_id(category_id, "category_id")
    if min_price is not None or max_price is not None:
        query["price"] = {}
        if min_price is not None:
            query["price"]["$gte"] = min_price
        if max_price is not None:
            query["price"]["$lte"] = max_price
    if low_stock is not None:
        query["quantity"] = {"$lte": low_stock}

    total = await db.products.count_documents(query)
    skip = (page - 1) * per_page
    cursor = db.products.find(query).skip(skip).limit(per_page).sort("created_at", -1)
    products = [serialize_product(p) async for p in cursor]

    return PaginatedProducts(total=total, page=page, per_page=per_page, results=products)


# ── GET single product ────────────────────────────────────────────────────────

@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str):
    db = get_db()
    oid = parse_object_id(product_id)
    product = await db.products.find_one({"_id": oid})
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return serialize_product(product)


# ── POST create product ───────────────────────────────────────────────────────

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(payload: ProductCreate):
    db = get_db()

    existing = await db.products.find_one({"sku": payload.sku})
    if existing:
        raise HTTPException(status_code=409, detail=f"SKU '{payload.sku}' already exists")

    now = datetime.now(timezone.utc)
    doc = payload.model_dump()
    doc["created_at"] = now
    doc["updated_at"] = now

    if doc.get("category_id"):
        cat_oid = parse_object_id(doc["category_id"], "category_id")
        cat = await db.categories.find_one({"_id": cat_oid})
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        doc["category_id"] = cat_oid

    result = await db.products.insert_one(doc)
    created = await db.products.find_one({"_id": result.inserted_id})
    return serialize_product(created)


# ── PATCH update product ──────────────────────────────────────────────────────

@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(product_id: str, payload: ProductUpdate):
    db = get_db()
    oid = parse_object_id(product_id)

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided for update")

    if "category_id" in updates:
        cat_oid = parse_object_id(updates["category_id"], "category_id")
        cat = await db.categories.find_one({"_id": cat_oid})
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        updates["category_id"] = cat_oid

    updates["updated_at"] = datetime.now(timezone.utc)
    result = await db.products.update_one({"_id": oid}, {"$set": updates})

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Product not found")

    updated = await db.products.find_one({"_id": oid})
    return serialize_product(updated)


# ── DELETE product ────────────────────────────────────────────────────────────

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: str):
    db = get_db()
    oid = parse_object_id(product_id)
    result = await db.products.delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Product not found")


# ── POST adjust stock ─────────────────────────────────────────────────────────

@router.post("/{product_id}/stock", response_model=ProductResponse)
async def adjust_stock(product_id: str, adjustment: StockAdjustment):
    db = get_db()
    oid = parse_object_id(product_id)

    product = await db.products.find_one({"_id": oid})
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    new_qty = product["quantity"] + adjustment.quantity
    if new_qty < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock. Current: {product['quantity']}, adjustment: {adjustment.quantity}"
        )