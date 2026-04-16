from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime

# ── Category Schemas ──────────────────────────────────────────────────────────

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)

class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)

class CategoryResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    created_at: datetime

# ── Product Schemas ───────────────────────────────────────────────────────────

class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    sku: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = Field(None, max_length=1000)
    price: float = Field(..., gt=0)
    quantity: int = Field(..., ge=0)
    category_id: Optional[str] = None
    tags: list[str] = Field(default_factory=list)

    @field_validator("price")
    @classmethod
    def round_price(cls, v):
        return round(v, 2)

class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    price: Optional[float] = Field(None, gt=0)
    quantity: Optional[int] = Field(None, ge=0)
    category_id: Optional[str] = None
    tags: Optional[list[str]] = None

class ProductResponse(BaseModel):
    id: str
    name: str
    sku: str
    description: Optional[str] = None
    price: float
    quantity: int
    category_id: Optional[str] = None
    tags: list[str] = []
    created_at: datetime
    updated_at: datetime

class StockAdjustment(BaseModel):
    quantity: int = Field(..., description="Positive to add, negative to remove")
    reason: Optional[str] = Field(None, max_length=200)

class PaginatedProducts(BaseModel):
    total: int
    page: int
    per_page: int
    results: list[ProductResponse]