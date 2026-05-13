"""
Tool warehouse package initialization
Export all required components, simplify import paths
"""
import os
import sys

from .loader import ToolLoader, load_tool, load_tools
from .scanner import ToolScanner, scan_tools
from .tool_description_enhancer import enhance_tools_description
from .tool_reranker import rerank_tools
from .user_input_enhancer import enhance_user_input
from .vector_store_manager import (VectorStoreManager, create_tool_embeddings,
                                   semantic_tool_search, embed_query)

# Get tool_warehouse directory
# Need this path to load tools
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
sys.path.insert(0, project_root)

# Explicitly list all public APIs
__all__ = [
    'ToolLoader',  # Imported class for loading tools
    'load_tool',   # Imported function for loading single tool
    'load_tools',  # Imported function for loading multiple tools
    'ToolScanner',  # Imported class for scanning tools
    'scan_tools',   # Imported function for scanning tools
    'enhance_tools_description',  # Function for enhancing tool descriptions
    'rerank_tools',  # Function for reranking tools
    'enhance_user_input',  # Function for enhancing user input
    'VectorStoreManager',  # Vector storage management class
    'create_tool_embeddings',  # Function for creating tool embeddings
    'semantic_tool_search',  # Function for semantic tool search
    'embed_query',
]

