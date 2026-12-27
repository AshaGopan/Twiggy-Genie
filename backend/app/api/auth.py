from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional
from backend.app.db.session import get_db
from backend.app.db.models import User
from backend.app.services.auth import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user
)
import uuid

router = APIRouter()

class SignupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    name: Optional[str] = None
    address: Optional[str] = None
    diet: Optional[str] = "nonveg"
    allergens: Optional[List[str]] = []
    city: Optional[str] = "Bengaluru"
    budget: Optional[float] = 500.0

class LoginRequest(BaseModel):
    username: Optional[str] = None
    email: Optional[str] = None
    password: str

class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    city: Optional[str] = None
    budget: Optional[float] = None

class EvalTokenRequest(BaseModel):
    diet: str # "veg" | "jain" | "eggetarian" | "nonveg"
    allergens: List[str] = []
    city: str
    budget: Optional[float] = 500

@router.post("/signup")
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)):
    norm_email = payload.email.strip().lower()
    norm_username = payload.username.strip()

    res = await db.execute(select(User).where((User.username == norm_username) | (User.email == norm_email)))
    if res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already registered.")
        
    user_id = str(uuid.uuid4())
    hashed_pwd = get_password_hash(payload.password)
    
    city_coords = {
        "bengaluru": (13.04221, 77.61355),
        "mumbai": (19.11535, 72.94640),
        "delhi": (28.58040, 77.20297),
        "hyderabad": (17.33595, 78.45687),
        "pune": (18.49226, 73.90476),
        "chennai": (13.00931, 80.24648)
    }
    lat, lng = city_coords.get(payload.city.lower(), (12.9716, 77.5946))
    
    user = User(
        id=user_id,
        username=norm_username,
        email=norm_email,
        hashed_password=hashed_pwd,
        name=payload.name or norm_username,
        address=payload.address or f"{payload.city}, India",
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget if payload.budget is not None else 500.0,
        latitude=lat,
        longitude=lng
    )
    db.add(user)
    await db.commit()
    
    token = create_access_token({"sub": user.id})
    return {
        "access_token": token,
        "token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "name": user.name,
            "address": user.address,
            "diet": user.diet,
            "allergens": user.allergens,
            "city": user.city,
            "budget": user.budget
        }
    }

@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = None
    if payload.username:
        res = await db.execute(select(User).where(User.username == payload.username.strip()))
        user = res.scalar_one_or_none()
    elif payload.email:
        res = await db.execute(select(User).where(User.email == payload.email.strip().lower()))
        user = res.scalar_one_or_none()

    if not user and payload.username:
        res = await db.execute(select(User).where(User.email == payload.username.strip().lower()))
        user = res.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
        
    token = create_access_token({"sub": user.id})
    return {
        "access_token": token,
        "token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "name": user.name,
            "address": user.address,
            "diet": user.diet,
            "allergens": user.allergens,
            "city": user.city,
            "budget": user.budget
        }
    }

async def get_profile_data(current_user: User):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "name": current_user.name,
        "address": current_user.address,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city,
        "budget": current_user.budget
    }

@router.get("/profile")
async def get_profile(current_user: User = Depends(get_current_user)):
    return await get_profile_data(current_user)

@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return await get_profile_data(current_user)

@router.patch("/profile")
async def update_profile(payload: ProfileUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if payload.name is not None:
        current_user.name = payload.name
    if payload.address is not None:
        current_user.address = payload.address
    if payload.diet is not None:
        current_user.diet = payload.diet
    if payload.allergens is not None:
        current_user.allergens = payload.allergens
    if payload.budget is not None:
        current_user.budget = payload.budget
    if payload.city is not None:
        current_user.city = payload.city
        city_coords = {
            "bengaluru": (13.04221, 77.61355),
            "mumbai": (19.11535, 72.94640),
            "delhi": (28.58040, 77.20297),
            "hyderabad": (17.33595, 78.45687),
            "pune": (18.49226, 73.90476),
            "chennai": (13.00931, 80.24648)
        }
        lat, lng = city_coords.get(payload.city.lower(), (12.9716, 77.5946))
        current_user.latitude = lat
        current_user.longitude = lng
        
    await db.commit()
    return await get_profile_data(current_user)

eval_router = APIRouter()

@eval_router.post("/token")
async def eval_token(payload: EvalTokenRequest, db: AsyncSession = Depends(get_db)):
    """
    EXACT EVALUATOR CONTRACT:
    Accepts: `{"diet": "veg" | "jain" | "eggetarian" | "nonveg", "allergens": [...], "city": "...", "budget": 500}`
    Must create a fresh isolated user with that profile, assign default lat/lng matching that city's restaurants,
    and return `{"token": "..."}` usable directly as a Bearer token.
    """
    user_id = str(uuid.uuid4())
    unique_suffix = str(uuid.uuid4())[:6]
    username = f"eval_user_{unique_suffix}"
    email = f"{username}@eval.twiggy.test"
    
    city_coords = {
        "bengaluru": (13.04221, 77.61355),
        "mumbai": (19.11535, 72.94640),
        "delhi": (28.58040, 77.20297),
        "hyderabad": (17.33595, 78.45687),
        "pune": (18.49226, 73.90476),
        "chennai": (13.00931, 80.24648)
    }
    lat, lng = city_coords.get(payload.city.lower(), (12.9716, 77.5946))
    
    user = User(
        id=user_id,
        username=username,
        email=email,
        hashed_password=get_password_hash("eval_password_123"),
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        latitude=lat,
        longitude=lng
    )
    db.add(user)
    await db.commit()
    
    token = create_access_token({"sub": user.id})
    return {"token": token}
