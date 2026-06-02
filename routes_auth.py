from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime
from bson import ObjectId
from database import db
from models import UserCreate, UserLogin, Token
from auth import get_password_hash, verify_password, create_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/register", response_model=Token)
async def register(user: UserCreate):
    existing = await db.db.users.find_one({
        "$or": [{"email": user.email}, {"username": user.username}]
    })
    if existing:
        raise HTTPException(status_code=400, detail="Email or username already exists")
    
    user_dict = {
        "username": user.username,
        "email": user.email,
        "hashed_password": get_password_hash(user.password),
        "full_name": user.full_name if hasattr(user, 'full_name') else None,
        "created_at": datetime.utcnow(),
        "last_login": datetime.utcnow()
    }
    result = await db.db.users.insert_one(user_dict)
    token = create_token({"sub": str(result.inserted_id), "email": user.email})
    return {"access_token": token, "token_type": "bearer"}

@router.post("/login", response_model=Token)
async def login(user: UserLogin):
    db_user = await db.db.users.find_one({"email": user.email})
    if not db_user or not verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Update last login
    await db.db.users.update_one({"_id": db_user["_id"]}, {"$set": {"last_login": datetime.utcnow()}})
    
    # Create new token with expiration
    token = create_token({"sub": str(db_user["_id"]), "email": user.email})
    return {"access_token": token, "token_type": "bearer"}

@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    user = await db.db.users.find_one({"_id": ObjectId(current_user["user_id"])})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": str(user["_id"]),
        "username": user["username"],
        "email": user["email"],
        "full_name": user.get("full_name")
    }