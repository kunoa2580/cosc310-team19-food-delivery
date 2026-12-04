from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.account import Name


DeliveryProgress = Literal["out_for_delivery", "completed"]


class DeliveryStatusRead(BaseModel):
    delivery_id: int
    order_id: int
    status: Literal["pending"] | DeliveryProgress


class DeliveryRead(DeliveryStatusRead):
    # Older orders may have been saved before checkout captured an address.
    delivery_address: str | None
    driver_name: Name | None = Field(default=None, exclude_if=lambda name: name is None)


class DeliveryDriverAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    driver_name: Name


class DeliveryStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: DeliveryProgress
