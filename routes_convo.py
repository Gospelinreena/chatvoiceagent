from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime
from bson import ObjectId
from database import db
from auth import get_current_user

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

@router.post("/")
async def create_conversation(current_user: dict = Depends(get_current_user)):
    conv = {
        "user_id": current_user["user_id"],
        "title": f"Chat {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    result = await db.db.conversations.insert_one(conv)
    return {"id": str(result.inserted_id), "title": conv["title"]}

@router.get("/")
async def get_conversations(current_user: dict = Depends(get_current_user)):
    conversations = []
    cursor = db.db.conversations.find({"user_id": current_user["user_id"]}).sort("updated_at", -1)
    async for conv in cursor:
        conversations.append({
            "id": str(conv["_id"]),
            "title": conv["title"],
            "updated_at": conv["updated_at"]
        })
    return conversations

@router.get("/{conv_id}/messages")
async def get_messages(conv_id: str, current_user: dict = Depends(get_current_user)):
    conv = await db.db.conversations.find_one({"_id": ObjectId(conv_id), "user_id": current_user["user_id"]})
    if not conv:
        raise HTTPException(status_code=404, detail="Not found")
    
    messages = []
    cursor = db.db.messages.find({"conversation_id": conv_id}).sort("timestamp", 1)
    async for msg in cursor:
        messages.append({"role": msg["role"], "content": msg["content"]})
    return {"id": conv_id, "title": conv["title"], "messages": messages}

@router.delete("/{conv_id}")
async def delete_conversation(conv_id: str, current_user: dict = Depends(get_current_user)):
    await db.db.conversations.delete_one({"_id": ObjectId(conv_id), "user_id": current_user["user_id"]})
    await db.db.messages.delete_many({"conversation_id": conv_id})
    return {"message": "Deleted"}