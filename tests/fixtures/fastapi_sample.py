"""Sample FastAPI application for testing the API doc agent."""

from datetime import datetime
from typing import Optional, Literal
from enum import Enum

# Simulated FastAPI-like decorators (not actually importing FastAPI for testing)
# In real usage, the AST parser would find @app.get() etc.


class ItemStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING = "pending"


# Simulated Pydantic models
class ItemCreate:
    """Request body for creating a new item."""
    name: str
    description: Optional[str] = None
    price: float
    quantity: int = 1
    status: ItemStatus = ItemStatus.PENDING
    tags: list[str] = []


class ItemResponse:
    """Response model for an item."""
    id: int
    name: str
    description: Optional[str] = None
    price: float
    quantity: int
    status: ItemStatus
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class UserResponse:
    """Response model for a user."""
    id: int
    email: str
    username: str
    full_name: Optional[str] = None
    is_active: bool = True
    role: Literal["admin", "user", "viewer"] = "user"


# Routes (simulated via AST-decorator patterns)
# The AST parser will detect these patterns

# @app.get("/items")
def list_items(
    page: int = 1,
    limit: int = 20,
    status: Optional[str] = None,
    q: Optional[str] = None,
):
    """List all items with optional pagination and filtering.

    Args:
        page: Page number for pagination.
        limit: Number of items per page.
        status: Filter by item status.
        q: Search query string for name/description.

    Returns:
        List of items matching the criteria.
    """
    pass


# @app.post("/items")
def create_item(body: ItemCreate):
    """Create a new item.

    Args:
        body: The item creation payload.

    Returns:
        The newly created item.
    """
    pass


# @app.get("/items/{item_id}")
def get_item(item_id: int):
    """Retrieve a single item by its ID.

    Args:
        item_id: The unique identifier of the item.

    Returns:
        The item if found.

    Raises:
        HTTPException: 404 if the item does not exist.
    """
    pass


# @app.put("/items/{item_id}")
def update_item(item_id: int, body: ItemCreate):
    """Update an existing item.

    .. deprecated::
        Use PATCH /items/{item_id} instead.

    Args:
        item_id: The unique identifier of the item.
        body: The updated item payload.

    Returns:
        The updated item.
    """
    pass


# @app.delete("/items/{item_id}")
def delete_item(item_id: int):
    """Delete an item by ID.

    Args:
        item_id: The unique identifier of the item.
    """
    pass


# @app.get("/users")
def list_users(page: int = 1, limit: int = 50):
    """List all users."""
    pass


# @app.get("/users/{user_id}")
def get_user(user_id: int):
    """Get user by ID."""
    pass


# @app.get("/health")
def health_check():
    """Health check endpoint."""
    pass
