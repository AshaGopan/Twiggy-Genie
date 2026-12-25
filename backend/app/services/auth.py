import os
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from passlib.context import CryptContext
from backend.app.db.session import get_db
from backend.app.db.models import User
import uuid
import datetime

JWT_SECRET = os.getenv("JWT_SECRET", "twiggy_genie_super_secret_key_2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24 * 7

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: datetime.timedelta = None) -> str:
    to_encode = data.copy()
    expire = datetime.datetime.utcnow() + (expires_delta or datetime.timedelta(hours=JWT_EXPIRATION_HOURS))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
        
    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()
    if user is None:
        raise credentials_exception
    return user

async def ensure_demo_accounts(db: AsyncSession):
    """
    Ensure 2 seeded demo accounts exist:
    1. Vegetarian with peanut allergy in Bengaluru
    2. Jain in Mumbai
    """
    demo_users = [
        {
            "username": "demo_veg_blr",
            "email": "veg.blr@twiggy.test",
            "password": "password123",
            "diet": "veg",
            "allergens": ["peanut"],
            "city": "Bengaluru",
            "lat": 13.04221,
            "lng": 77.61355
        },
        {
            "username": "demo_jain_mum",
            "email": "jain.mum@twiggy.test",
            "password": "password123",
            "diet": "jain",
            "allergens": [],
            "city": "Mumbai",
            "lat": 19.11535,
            "lng": 72.94640
        }
    ]
    
    for u in demo_users:
        res = await db.execute(select(User).where(User.username == u["username"]))
        existing = res.scalar_one_or_none()
        if not existing:
            user = User(
                id=str(uuid.uuid4()),
                username=u["username"],
                email=u["email"],
                hashed_password=get_password_hash(u["password"]),
                diet=u["diet"],
                allergens=u["allergens"],
                city=u["city"],
                latitude=u["lat"],
                longitude=u["lng"]
            )
            db.add(user)
    await db.commit()
