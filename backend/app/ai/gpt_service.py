import logging
import asyncio
from google import genai
from app.core.config import settings

logger = logging.getLogger(__name__)

class GPTService:
    """AI Service using Google Gemini API with retry logic."""

    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        if not self.api_key:
            logger.warning("GEMINI_API_KEY not set. AI Service is unavailable.")
            self.client = None
        else:
            self.client = genai.Client(api_key=self.api_key)

    async def generate_completion(self, system_prompt: str, user_prompt: str, model: str = "gemini-3.6-flash") -> str:
        """
        Executes a prompt against Google Gemini with automatic retry on 503.
        """
        if not self.client:
            raise ValueError("AI Service is unavailable. Missing GEMINI_API_KEY.")

        combined_prompt = f"{system_prompt}\n\nUser Query: {user_prompt}"
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = self.client.models.generate_content(
                    model=model,
                    contents=combined_prompt,
                )
                return response.text
            except Exception as e:
                error_str = str(e)
                if "503" in error_str and attempt < max_retries - 1:
                    wait_time = 2 ** (attempt + 1)  # 2s, 4s backoff
                    logger.warning(f"Gemini 503 - retrying in {wait_time}s (attempt {attempt+1}/{max_retries})")
                    await asyncio.sleep(wait_time)
                    continue
                logger.error(f"Gemini Service Error: {error_str}")
                raise

gpt_service = GPTService()
