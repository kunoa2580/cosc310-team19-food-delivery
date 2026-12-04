from pydantic import BaseModel, Field


class ItemInCartCreate(BaseModel):
    item_id: int
    restaurant_id: int
    name: str
    price: float
    availability: bool = Field(default=True)
    quantity: int = Field(gt=0, description="Quantity must be greater than 0")


class ItemInCartRead(BaseModel):
    item_id: int
    restaurant_id: int
    name: str
    price: float
    availability: bool
    quantity: int


class ShoppingCartRead(BaseModel):
    cart_id: int
    customer_id: int
    checkout_status: bool
    items: list[ItemInCartRead] = []
    subtotal: float = 0.0
    total: float = 0.0
