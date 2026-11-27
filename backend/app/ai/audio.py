import os
from openai import AsyncOpenAI
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

class AudioService:
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        if not self.api_key:
            logger.warning("OPENAI_API_KEY not set. Whisper Service is unavailable.")
            self.client = None
        else:
            self.client = AsyncOpenAI(api_key=self.api_key)

    async def transcribe(self, audio_bytes: bytes, filename: str = "audio.wav") -> str:
        """
        Transcribes audio using OpenAI Whisper.
        """
        if not self.client:
            raise ValueError("Whisper Service is unavailable. Missing API Key.")
            
        try:
            # OpenAI requires a file-like object with a filename
            import io
            file_obj = io.BytesIO(audio_bytes)
            file_obj.name = filename
            
            response = await self.client.audio.transcriptions.create(
                model="whisper-1", 
                file=file_obj
            )
            return response.text
        except Exception as e:
            logger.error(f"Whisper Transcription Error: {str(e)}")
            raise

audio_service = AudioService()
