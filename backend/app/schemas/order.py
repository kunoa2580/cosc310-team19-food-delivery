from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.delivery import DeliveryProgress

class OrderItemRead(BaseModel):
    item_id: int
    name: str
    unit_price: float = Field(ge=0)
    quantity: int = Field(gt=0)


class OrderRead(BaseModel):
    order_id: int
    customer_id: int
    restaurant_id: int
    restaurant_name: str | None = None  
    customer_name: str | None = None
    delivery_address: str | None = None 
    items: list[OrderItemRead]
    total: float = Field(ge=0)
    status: str
    created_at: str

class CheckoutCartItem(BaseModel):
    item_id: int
    quantity: int


class CheckoutCart(BaseModel):
    restaurant_id: int
    items: list[CheckoutCartItem]



OrderStatus = Literal[
    "placed", "confirmed", "preparing", "ready", "out_for_delivery", "delivered", "cancelled"
]


class RestaurantOrderRead(BaseModel):
    order_id: int
    status: OrderStatus
    delivery_status: Literal["pending"] | DeliveryProgress | None = None
    driver_name: str | None = None


class OrderStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: OrderStatus
