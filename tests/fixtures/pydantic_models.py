"""Pydantic model fixtures for testing schema extraction."""

from datetime import datetime
from typing import Optional, list, Literal
from enum import Enum


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class Address:
    """Customer shipping address."""
    street: str
    city: str
    state: str
    zip_code: str
    country: str = "US"


class OrderItem:
    """An individual item within an order."""
    product_id: int
    name: str
    quantity: int
    unit_price: float


class CreateOrderRequest:
    """Request payload for creating a new order."""
    items: list[OrderItem]
    shipping_address: Address
    notes: Optional[str] = None
    coupon_code: Optional[str] = None


class OrderResponse:
    """Response model for an order."""
    id: int
    items: list[OrderItem]
    shipping_address: Address
    status: OrderStatus
    total_amount: float
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
