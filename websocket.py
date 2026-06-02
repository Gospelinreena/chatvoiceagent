import base64
import os
import json
from datetime import datetime
from bson import ObjectId
from database import db
from auth import decode_token
from llm import llm_handler

class ConnectionManager:
    def __init__(self):
        self.active_connections = {}
    
    async def connect(self, user_id, websocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        print(f"User {user_id} connected")
    
    def disconnect(self, user_id):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
    
    async def send_json(self, user_id, data):
        if user_id in self.active_connections:
            await self.active_connections[user_id].send_json(data)

manager = ConnectionManager()

async def handle_websocket(websocket, token):
    # Authenticate
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=1008)
            return
        user = await db.db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            await websocket.close(code=1008)
            return
        username = user.get("username", "User")
    except Exception as e:
        print(f"Auth error: {e}")
        await websocket.close(code=1008)
        return
    
    await manager.connect(user_id, websocket)
    
    # Get or create conversation
    current_conv = await db.db.conversations.find_one({"user_id": user_id}, sort=[("updated_at", -1)])
    if not current_conv:
        result = await db.db.conversations.insert_one({
            "user_id": user_id,
            "title": f"Chat {datetime.utcnow().strftime('%Y-%m-%d')}",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })
        conv_id = str(result.inserted_id)
    else:
        conv_id = str(current_conv["_id"])
    
    # Send welcome
    welcome_text = f"Hi {username}! I'm your voice assistant. How can I help you today?"
    await manager.send_json(user_id, {"type": "text", "content": welcome_text, "sender": "assistant"})
    
    try:
        welcome_audio = await llm_handler.text_to_speech(welcome_text)
        if welcome_audio:
            audio_b64 = base64.b64encode(welcome_audio).decode('utf-8')
            await manager.send_json(user_id, {"type": "audio", "audio": audio_b64})
    except:
        pass
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "audio":
                audio_data = base64.b64decode(message["audio"])
                
                # Get conversation history
                conversation_history = []
                cursor = db.db.messages.find({"conversation_id": conv_id}).sort("timestamp", -1).limit(10)
                async for msg in cursor:
                    conversation_history.insert(0, {"role": msg["role"], "content": msg["content"]})
                
                # Process voice
                result = await llm_handler.process_voice_message(audio_data, conversation_history)
                
                # Send user text
                await manager.send_json(user_id, {"type": "text", "content": result["user_text"], "sender": "user"})
                
                # Save user message
                await db.db.messages.insert_one({
                    "conversation_id": conv_id,
                    "role": "user",
                    "content": result["user_text"],
                    "timestamp": datetime.utcnow()
                })
                
                # Send assistant text
                await manager.send_json(user_id, {"type": "text", "content": result["assistant_text"], "sender": "assistant"})
                
                # Save assistant message
                await db.db.messages.insert_one({
                    "conversation_id": conv_id,
                    "role": "assistant",
                    "content": result["assistant_text"],
                    "timestamp": datetime.utcnow()
                })
                
                # Send audio
                if result["audio"]:
                    audio_b64 = base64.b64encode(result["audio"]).decode('utf-8')
                    await manager.send_json(user_id, {"type": "audio", "audio": audio_b64})
                
                # Update conversation
                await db.db.conversations.update_one({"_id": ObjectId(conv_id)}, {"$set": {"updated_at": datetime.utcnow()}})
                
                # Set title on first message
                msg_count = await db.db.messages.count_documents({"conversation_id": conv_id})
                if msg_count == 2:
                    title = result["user_text"][:50] + ("..." if len(result["user_text"]) > 50 else "")
                    await db.db.conversations.update_one({"_id": ObjectId(conv_id)}, {"$set": {"title": title}})
            
            elif message.get("type") == "text":
                user_text = message.get("content", "")
                
                conversation_history = []
                cursor = db.db.messages.find({"conversation_id": conv_id}).sort("timestamp", -1).limit(10)
                async for msg in cursor:
                    conversation_history.insert(0, {"role": msg["role"], "content": msg["content"]})
                
                assistant_text = await llm_handler.get_response(user_text, conversation_history)
                
                await manager.send_json(user_id, {"type": "text", "content": user_text, "sender": "user"})
                await db.db.messages.insert_one({"conversation_id": conv_id, "role": "user", "content": user_text, "timestamp": datetime.utcnow()})
                
                await manager.send_json(user_id, {"type": "text", "content": assistant_text, "sender": "assistant"})
                await db.db.messages.insert_one({"conversation_id": conv_id, "role": "assistant", "content": assistant_text, "timestamp": datetime.utcnow()})
                
                audio_response = await llm_handler.text_to_speech(assistant_text)
                if audio_response:
                    audio_b64 = base64.b64encode(audio_response).decode('utf-8')
                    await manager.send_json(user_id, {"type": "audio", "audio": audio_b64})
                
                await db.db.conversations.update_one({"_id": ObjectId(conv_id)}, {"$set": {"updated_at": datetime.utcnow()}})
            
            elif message.get("type") == "new_conversation":
                result = await db.db.conversations.insert_one({
                    "user_id": user_id,
                    "title": f"Chat {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                })
                conv_id = str(result.inserted_id)
                await manager.send_json(user_id, {"type": "info", "message": "New conversation started!", "conversation_id": conv_id})
            
            elif message.get("type") == "ping":
                await manager.send_json(user_id, {"type": "pong"})
    
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(user_id)