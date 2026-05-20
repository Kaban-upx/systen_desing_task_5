from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


# --- User ---
class UserCreate(BaseModel):
    login: str
    first_name: str
    last_name: str
    email: EmailStr


class UserResponse(BaseModel):
    id: str
    login: str
    first_name: str
    last_name: str
    email: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Product ---
class ProductCreate(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    stock: int = 0
    category: Optional[str] = None


class ProductResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    price: float
    stock: int
    category: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Cart ---
class CartItemAdd(BaseModel):
    product_id: str
    quantity: int = 1


class CartItemResponse(BaseModel):
    id: str
    product_id: str
    product_name: str
    price: float
    quantity: int
    subtotal: float

    model_config = {"from_attributes": True}


class CartResponse(BaseModel):
    user_id: str
    items: list[CartItemResponse]
    total: float
