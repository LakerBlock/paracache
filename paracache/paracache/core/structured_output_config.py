#!/usr/bin/env python3
"""
Structured Output Configuration Tool

Automatically selects the best structured output method based on configuration files and model support.
Supports json_schema and function_calling methods, and provides automatic fallback mechanism.
"""

from typing import Dict, Any, Literal, Optional
from paracache.core.config import get_config
from paracache.core.logging import get_logger

logger = get_logger(__name__)

# Supported structured output method types
StructuredOutputMethod = Literal["json_schema", "function_calling", "json_mode"]

class StructuredOutputConfig:
    """Structured output configuration manager"""

    def __init__(self):
        """Initialize configuration manager"""
        self._config = None
        self._load_config()
    
    def _load_config(self) -> None:
        """Load structured output configuration"""
        try:
            # Get LLM configuration
            llm_config = get_config("llm", {})

            # Get structured output configuration, use default values if not exists
            self._config = llm_config.get("structured_output", {
                "method": "function_calling",  # Temporarily use function_calling to avoid Dict[str, Any] additionalProperties issue
                "fallback_method": "function_calling",
                "strict": True,
                "supported_models": [
                    "gpt-4o-mini",
                    "gpt-4o-mini-2024-07-18",
                    "gpt-4o-2024-08-06",
                    "gpt-4o-2024-11-20",
                    "gpt-4o",
                    "gpt-4-turbo",
                    "gpt-4-turbo-2024-04-09"
                ]
            })
            
            # Get current model name
            self._current_model = llm_config.get("model_name", "gpt-3.5-turbo")

            logger.info(f"Loaded structured output config: method={self._config.get('method')}, "
                       f"model={self._current_model}")

        except Exception as e:
            logger.error(f"Failed to load structured output config: {e}")
            # Use safe default configuration
            self._config = {
                "method": "function_calling",
                "fallback_method": "function_calling",
                "strict": True,
                "supported_models": []
            }
            self._current_model = "gpt-3.5-turbo"
    
    def get_method(self) -> StructuredOutputMethod:
        """
        Get the structured output method that the current model should use

        Returns:
            StructuredOutputMethod: Recommended structured output method
        """
        preferred_method = self._config.get("method", "function_calling")
        fallback_method = self._config.get("fallback_method", "function_calling")
        supported_models = self._config.get("supported_models", [])
        
        # Check if current model supports preferred method
        if preferred_method == "json_schema":
            if self._is_model_supported(supported_models):
                logger.debug(f"Using json_schema method for model {self._current_model}")
                return "json_schema"
            else:
                logger.warning(f"Model {self._current_model} does not support json_schema, "
                             f"falling back to {fallback_method}")
                return fallback_method
        
        logger.debug(f"Using {preferred_method} method for model {self._current_model}")
        return preferred_method
    
    def get_strict_mode(self) -> bool:
        """
        Get whether strict mode is enabled

        Returns:
            bool: Whether strict mode is enabled
        """
        return self._config.get("strict", True)
    
    def get_structured_output_params(self) -> Dict[str, Any]:
        """
        Get complete structured output parameters

        Returns:
            Dict[str, Any]: Dictionary containing method and strict parameters
        """
        return {
            "method": self.get_method(),
            "strict": self.get_strict_mode()
        }
    
    def _is_model_supported(self, supported_models: list) -> bool:
        """
        Check if current model is in the supported list

        Args:
            supported_models: List of supported models

        Returns:
            bool: Whether current model is supported
        """
        if not supported_models:
            return False
            
        # Exact match
        if self._current_model in supported_models:
            return True

        # Fuzzy match (handle version number changes)
        for supported_model in supported_models:
            if (supported_model in self._current_model or 
                self._current_model.startswith(supported_model.split('-')[0])):
                return True
                
        return False
    
    def log_config_info(self) -> None:
        """Log current configuration information"""
        method = self.get_method()
        strict = self.get_strict_mode()
        
        logger.info(f"Structured Output Configuration:")
        logger.info(f"  Model: {self._current_model}")
        logger.info(f"  Method: {method}")
        logger.info(f"  Strict Mode: {strict}")
        logger.info(f"  Preferred Method: {self._config.get('method')}")
        logger.info(f"  Fallback Method: {self._config.get('fallback_method')}")

# Create global singleton instance
_structured_output_config = StructuredOutputConfig()

def get_structured_output_method() -> StructuredOutputMethod:
    """
    Get currently recommended structured output method

    Returns:
        StructuredOutputMethod: Recommended method
    """
    return _structured_output_config.get_method()

def get_structured_output_strict() -> bool:
    """
    Get whether strict mode is enabled

    Returns:
        bool: Whether strict mode is enabled
    """
    return _structured_output_config.get_strict_mode()

def get_structured_output_params() -> Dict[str, Any]:
    """
    Get complete structured output parameters

    Returns:
        Dict[str, Any]: Dictionary containing method and strict parameters
    """
    return _structured_output_config.get_structured_output_params()

def log_structured_output_config() -> None:
    """Log current structured output configuration information"""
    _structured_output_config.log_config_info()

def reload_structured_output_config() -> None:
    """Reload structured output configuration"""
    global _structured_output_config
    _structured_output_config = StructuredOutputConfig()
    logger.info("Structured output configuration reloaded")

# Immediately reload configuration to apply changes
reload_structured_output_config()
