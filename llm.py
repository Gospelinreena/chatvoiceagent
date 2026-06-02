import os
from groq import AsyncGroq
from dotenv import load_dotenv

load_dotenv()

# Read configuration from .env
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")
GROQ_LLM_MODEL = os.getenv("GROQ_LLM_MODEL", "llama-3.1-8b-instant")
GROQ_TTS_MODEL = os.getenv("GROQ_TTS_MODEL", "canopylabs/orpheus-v1-english")
GROQ_TTS_VOICE = os.getenv("GROQ_TTS_VOICE", "troy")
SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "You are a helpful, friendly personal assistant. Keep responses short.")

# Initialize Groq client
groq_client = AsyncGroq(api_key=GROQ_API_KEY)

class LLMHandler:
    def __init__(self):
        self.groq = groq_client
        self.stt_model = GROQ_STT_MODEL
        self.llm_model = GROQ_LLM_MODEL
        self.tts_model = GROQ_TTS_MODEL
        self.tts_voice = GROQ_TTS_VOICE
        self.system_prompt = SYSTEM_PROMPT
        print(f"LLM Handler Ready - STT: {self.stt_model}, LLM: {self.llm_model}, TTS: {self.tts_model}")
    
    async def speech_to_text(self, audio_bytes: bytes) -> str:
        """Convert speech to text using Groq's Whisper API"""
        temp_file = "temp_audio.wav"
        try:
            with open(temp_file, "wb") as f:
                f.write(audio_bytes)
            
            with open(temp_file, "rb") as f:
                transcript = await self.groq.audio.transcriptions.create(
                    model=self.stt_model,
                    file=f,
                    language="en",
                    response_format="text"
                )
            
            os.remove(temp_file)
            return transcript if isinstance(transcript, str) else transcript.text
        except Exception as e:
            print(f" STT Error: {e}")
            if os.path.exists(temp_file):
                os.remove(temp_file)
            return "I couldn't understand that. Please try again."
    
    async def get_response(self, user_message: str, conversation_history: list = None) -> str:
        """Get AI response using Groq's LLMs"""
        messages = [{"role": "system", "content": self.system_prompt}]
        
        if conversation_history:
            recent_history = conversation_history[-10:] if len(conversation_history) > 10 else conversation_history
            messages.extend(recent_history)
        
        messages.append({"role": "user", "content": user_message})
        
        try:
            response = await self.groq.chat.completions.create(
                model=self.llm_model,
                messages=messages,
                max_tokens=150,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f" LLM Error: {e}")
            return "I'm having trouble thinking right now. Could you please try again?"
    
    async def text_to_speech(self, text: str) -> bytes:
        """Convert text to speech using Groq TTS (Orpheus - WAV format only)"""
        try:
            print(f"Generating TTS for: {text[:50]}...")
            
            # Groq TTS only supports WAV format (not MP3)
            response = await self.groq.audio.speech.create(
                model=self.tts_model,
                voice=self.tts_voice,
                input=text,
                response_format="wav"  # IMPORTANT: Must be "wav", not "mp3"
            )
            
            # Collect audio data
            audio_bytes = b""
            async for chunk in response.iter_bytes():
                audio_bytes += chunk
            
            print(f" TTS generated: {len(audio_bytes)} bytes (WAV)")
            return audio_bytes
            
        except Exception as e:
            print(f" Groq TTS Error: {e}")
            return b""
    
    async def process_voice_message(self, audio_bytes: bytes, conversation_history: list = None) -> dict:
        """Complete voice pipeline: STT -> LLM -> TTS"""
        try:
            # Step 1: Speech to Text
            user_text = await self.speech_to_text(audio_bytes)
            print(f" User: {user_text}")
            
            # Step 2: Get LLM Response
            assistant_text = await self.get_response(user_text, conversation_history)
            print(f"Assistant: {assistant_text}")
            
            # Step 3: Text to Speech
            audio_response = await self.text_to_speech(assistant_text)
            
            return {
                "user_text": user_text,
                "assistant_text": assistant_text,
                "audio": audio_response
            }
        except Exception as e:
            print(f" Process error: {e}")
            return {
                "user_text": "",
                "assistant_text": "Sorry, I encountered an error. Please try again.",
                "audio": b""
            }

# Create singleton instance
llm_handler = LLMHandler()