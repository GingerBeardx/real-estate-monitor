from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl
from typing import Optional

import database

router = APIRouter(prefix="/api/properties", tags=["properties"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class PropertyUpdate(BaseModel):
    status: Optional[str] = None
    address: Optional[str] = None
    location: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    sqft: Optional[int] = None
    price: Optional[float] = None
    draws: Optional[str] = None
    detractors: Optional[str] = None
    hoa_amount: Optional[float] = None
    viewed: Optional[int] = None
    favorite: Optional[int] = None
    visit_date: Optional[str] = None
    overall_impressions: Optional[str] = None


class PropertyCreate(BaseModel):
    listing_url: str
    # All other fields are optional — scraper fills them in
    status: Optional[str] = None
    address: Optional[str] = None
    location: Optional[str] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    sqft: Optional[int] = None
    price: Optional[float] = None
    draws: Optional[str] = None
    detractors: Optional[str] = None
    hoa_amount: Optional[float] = None
    viewed: Optional[int] = 0
    visit_date: Optional[str] = None
    overall_impressions: Optional[str] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/")
def list_properties(viewed: Optional[int] = None):
    """Return all properties. Pass ?viewed=0 or ?viewed=1 to filter."""
    props = database.get_all_properties()
    if viewed is not None:
        props = [p for p in props if p["viewed"] == viewed]
    return props


@router.get("/{property_id}")
def get_property(property_id: int):
    prop = database.get_property(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return prop


@router.post("/", status_code=201)
def create_property(body: PropertyCreate):
    existing = database.get_property_by_url(body.listing_url)
    if existing:
        raise HTTPException(status_code=409, detail="A property with this URL already exists")
    property_id = database.insert_property(body.model_dump())
    return database.get_property(property_id)


@router.patch("/{property_id}")
def update_property(property_id: int, body: PropertyUpdate):
    prop = database.get_property(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    database.update_property(property_id, body.model_dump(exclude_none=True))
    return database.get_property(property_id)


@router.delete("/{property_id}", status_code=204)
def delete_property(property_id: int):
    prop = database.get_property(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    database.delete_property(property_id)
