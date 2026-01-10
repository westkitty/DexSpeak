from typing import Dict, Type, Optional, Any
from loguru import logger

from .base import BaseProvider
from .xtts_provider import XTTSProvider
from .sopro_provider import SoproProvider

class ProviderRegistry:
    """
    Registry for all TTS providers.
    Handles selection and lifecycle of provider instances.
    """
    
    def __init__(self, settings):
        self.settings = settings
        self.providers: Dict[str, BaseProvider] = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Register all available providers."""
        # Always register XTTS
        self.providers["xtts"] = XTTSProvider(self.settings)
        
        # Register Sopro
        self.providers["sopro"] = SoproProvider(self.settings)
        
        # System provider placeholder
        # In a real implementation, this might route to a SystemProvider class
        # or handle it differently.
        
        logger.info(f"ProviderRegistry initialized with {list(self.providers.keys())}")
    
    def get_provider(self, name: str) -> Optional[BaseProvider]:
        """Get a provider by name."""
        return self.providers.get(name)
    
    def list_providers(self) -> Dict[str, Dict[str, Any]]:
        """List all providers and their status."""
        # Note: This is a synchronous wrapper for what might be an async check
        # In a real app, you might want to async this.
        return {name: {} for name in self.providers}

    async def get_all_capabilities(self) -> Dict[str, Dict[str, Any]]:
        """Return capabilities for all registered providers."""
        caps = {}
        for name, provider in self.providers.items():
            caps[name] = await provider.list_capabilities()
        return caps
