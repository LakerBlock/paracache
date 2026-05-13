# tool_warehouse/config.py
"""Configuration file for unified path and settings management"""
import os
from pathlib import Path
from paracache.core.config import get_config

# ===== Import main configuration =====
# Import URL configuration from main config file
# Note: This is the key part of configuration bridging - after importing from main config, tool system uses the same values
WAREHOUSE_DIR = os.path.dirname(os.path.abspath(__file__))
# Base paths
ROOT_DIR = Path(__file__).parent.parent.resolve()
TOOLS_DIR = os.path.join(ROOT_DIR, "tools")
DB_DIR = os.path.join(ROOT_DIR, "tool_warehouse", "tools_db")

RAW_TOOL_DB_PATH = os.path.join(DB_DIR, get_config("tool_warehouse.raw_tool_db"))
ENHANCED_TOOL_DB_PATH = os.path.join(DB_DIR, get_config("tool_warehouse.enhanced_tool_db"))
VECTOR_DB_PATH = os.path.join(DB_DIR, get_config("tool_warehouse.vector_db"))


# # Ensure model cache directory exists
# os.makedirs(MODEL_CACHE_DIR, exist_ok=True)
# # Ensure directory exists
# os.makedirs(DB_DIR, exist_ok=True)

# Use API service
EMBEDDING_MODEL_BASE_URL = get_config("tool_warehouse.embedding_model_base_url")
EMBEDDING_MODEL_API_KEY = get_config("tool_warehouse.embedding_model_api_key")
EMBEDDING_MODEL_NAME = get_config("tool_warehouse.embedding_model_name")

# Local embedding model path
EMBEDDING_MODEL_CACHE_DIR = os.path.join(WAREHOUSE_DIR, "models", get_config("tool_warehouse.embedding_model_name"))
# Embedding model configuration
EMBEDDING_PARAMS = get_config("tool_warehouse.embedding_model_params")

# Retrieval configuration
DEFAULT_TOP_K = get_config("tool_warehouse.top_k")