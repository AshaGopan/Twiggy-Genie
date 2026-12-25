from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, EmailStr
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
    username: str
    email: EmailStr
    password: str
    diet: Optional[str] = "nonveg"
    allergens: Optional[List[str]] = []
    city: Optional[str] = "Bengaluru"

class LoginRequest(BaseModel):
    username: str
    password: str

class ProfileUpdate(BaseModel):
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    city: Optional[str] = None

class EvalTokenRequest(BaseModel):
    diet: str # "veg" | "jain" | "eggetarian" | "nonveg"
    allergens: List[str] = []
    city: str
    budget: Optional[float] = 500

@router.post("/signup")
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where((User.username == payload.username) | (User.email == payload.email)))
    if res.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Username or email already registered.")
        
    user_id = str(uuid.uuid4())
    hashed_pwd = get_password_hash(payload.password)
    
    # Default lat/lng based on city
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
        username=payload.username,
        email=payload.email,
        hashed_password=hashed_pwd,
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        latitude=lat,
        longitude=lng
    )
    db.add(user)
    await db.commit()
    
    token = create_access_token({"sub": user.id})
    return {"access_token": token, "token_type": "bearer", "user_id": user.id}

@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.username == payload.username))
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password.")
        
    token = create_access_token({"sub": user.id})
    return {"access_token": token, "token_type": "bearer", "user_id": user.id}

@router.get("/profile")
async def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city
    }

@router.patch("/profile")
async def update_profile(payload: ProfileUpdate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if payload.diet is not None:
        current_user.diet = payload.diet
    if payload.allergens is not None:
        current_user.allergens = payload.allergens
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
    return {
        "id": current_user.id,
        "username": current_user.username,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "city": current_user.city
    }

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
