import os
import logging
from .base import AIImageProvider
from .gemini import GeminiProvider
from .openai_provider import OpenAIProvider
from .stable_diffusion import StableDiffusionProvider

logger = logging.getLogger(__name__)

def get_provider(config: dict = None) -> AIImageProvider:
    from app.core.config import settings
    
    provider_name = getattr(settings, "GENAI_PROVIDER", "gemini").lower()
    if config and "provider" in config:
        provider_name = config["provider"].lower()
        
    logger.info(f"Requested GenAI Provider: {provider_name}")
    
    if provider_name == "openai":
        provider = OpenAIProvider(api_key=getattr(settings, "OPENAI_API_KEY", ""))
        if provider.is_available():
            return provider
            
    elif provider_name == "stable_diffusion":
        provider = StableDiffusionProvider()
        if provider.is_available():
            return provider
            
    # Default/Fallback to Gemini — explicitly pass API key from settings
    google_key = getattr(settings, "GOOGLE_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
    provider = GeminiProvider(api_key=google_key)
    if provider.is_available():
        logger.info("GeminiProvider is available and ready.")
        return provider
        
    logger.warning("No requested provider is fully configured/available. Returning unconfigured GeminiProvider as fallback.")
    return GeminiProvider()
