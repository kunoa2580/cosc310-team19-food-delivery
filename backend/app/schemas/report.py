"""Read-only report response models."""
from pydantic import BaseModel, Field

from app.schemas.order import OrderStatus


class RestaurantRevenue(BaseModel):
    """Total revenue for one restaurant from delivered orders."""
    restaurant_id: int
    revenue: float = Field(ge=0)


class ItemPopularity(BaseModel):
    """How many units of one menu item have been ordered."""
    restaurant_id: int
    item_id: int
    name: str
    quantity_ordered: int = Field(ge=0)


class StatusCount(BaseModel):
    """How many orders are currently in one status."""
    status: OrderStatus
    count: int = Field(ge=0)