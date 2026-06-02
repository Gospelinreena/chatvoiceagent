from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from database import db
from routes_auth import router as auth_router
from routes_convo import router as conv_router
from websocket import handle_websocket

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    yield
    await db.disconnect()

app = FastAPI(lifespan=lifespan)

# CORS - Allow all for testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(conv_router)

@app.websocket("/api/voice/{token}")
async def websocket_endpoint(websocket: WebSocket, token: str):
    await handle_websocket(websocket, token)

@app.get("/")
async def root():
    return {"message": "Voice Agent API Running", "status": "online"}

if __name__ == "__main__":
    import uvicorn
    print("\n Starting Voice Agent Server...")
    print(" API: http://localhost:8000")
    print(" WebSocket: ws://localhost:8000/api/voice/{token}")
    print(" Login: http://localhost:3000/templates/index.html\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)