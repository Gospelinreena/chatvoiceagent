from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv

load_dotenv()

class Database:
    client = None
    db = None
    
    @classmethod
    async def connect(cls):
        mongodb_url = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
        database_name = os.getenv("DATABASE_NAME", "voice_agent")
        
        cls.client = AsyncIOMotorClient(mongodb_url)
        cls.db = cls.client[database_name]
        
        await cls.db.users.create_index("email", unique=True)
        await cls.db.users.create_index("username", unique=True)
        await cls.db.conversations.create_index([("user_id", 1), ("updated_at", -1)])
        
        print("MongoDB connected")
    
    @classmethod
    async def disconnect(cls):
        if cls.client:
            cls.client.close()

db = Database()