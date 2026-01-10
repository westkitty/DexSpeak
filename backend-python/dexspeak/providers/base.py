from abc import ABC, abstractmethod
from typing import List, Dict, Any, Generator, Optional
from pathlib import Path

class BaseProvider(ABC):
    """
    Abstract base class for all TTS providers in DexSpeak.
    """
    
    @abstractmethod
    async def list_capabilities(self) -> Dict[str, Any]:
        """
        Return a dictionary of provider capabilities and availability.
        e.g., {"streaming": True, "voice_cloning": True, "local": True}
        """
        pass
    
    @abstractmethod
    async def validate_reference_audio(self, file_path: Path) -> Dict[str, Any]:
        """
        Validate reference audio for voice cloning and return diagnostics.
        """
        pass
    
    @abstractmethod
    async def synthesize(
        self, 
        text: str, 
        voice_profile: Dict[str, Any], 
        params: Dict[str, Any], 
        out_path: Path
    ) -> Dict[str, Any]:
        """
        Synthesize text to an audio file.
        """
        pass
    
    @abstractmethod
    async def stream(
        self, 
        text: str, 
        voice_profile: Dict[str, Any], 
        params: Dict[str, Any]
    ) -> Generator[bytes, None, None]:
        """
        Stream synthesized audio chunks.
        """
        pass

    @abstractmethod
    def load_model(self) -> bool:
        """
        Load the provider's model into memory.
        """
        pass
    
    @abstractmethod
    def unload_model(self):
        """
        Unload the model to free memory.
        """
        pass
