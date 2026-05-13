
import os
import json
import hashlib
from typing import List, Dict, Any, Optional, Union
from datetime import datetime

import chromadb  
from chromadb.config import Settings  
from chromadb.api.types import Embedding
from langchain_openai import OpenAIEmbeddings 
from paracache.core.logging import get_logger  
from .config import (
    VECTOR_DB_PATH,
    ENHANCED_TOOL_DB_PATH,
    DEFAULT_TOP_K,

    EMBEDDING_MODEL_BASE_URL,
    EMBEDDING_MODEL_API_KEY,
    EMBEDDING_MODEL_NAME,
)
class VectorStoreManager:
    """
    Advanced vector storage manager for tool descriptions and user queries.

    Provides comprehensive functionality for embedding, storing and semantic searching of tool descriptions and user queries.
    """

    def __init__(
        self
    ):
        """
        Initialize vector storage with comprehensive configuration.

        Args:
            model_path (str): Path to embedding model.
            vector_db_path (str): Path to vector database storage.
            embedding_params (Dict[str, Any]): Embedding parameters.

        Example:
            >>> vector_manager = VectorStoreManager()
        """
        # Configure logging
        self.logger = get_logger(__name__)

        # Database path
        self.vector_db_path = VECTOR_DB_PATH

        # Initialize model and vector database
        self._init_embedding_model()
        self._init_vector_store()

    def _init_embedding_model(self) -> None:
        """
        Initialize embedding model with robust error handling.
        """
        try:
            # Try to create embedding model using API key, name and base URL
            self.embedding_model = OpenAIEmbeddings(
                openai_api_key=EMBEDDING_MODEL_API_KEY,
                model=EMBEDDING_MODEL_NAME,
                openai_api_base=EMBEDDING_MODEL_BASE_URL
            )
            self.logger.info("Embedding model loaded successfully using OpenAIEmbedding")

        except Exception as e:
            self.logger.warning(f"Failed to load embedding model using LangChain: {e}")

    def _init_vector_store(self) -> None:
        """
        Initialize ChromaDB persistent client with optimized settings.
        """
        try:
            # Ensure vector database directory exists
            os.makedirs(self.vector_db_path, exist_ok=True)

            # Use persistent client with optimized configuration
            self.chroma_client = chromadb.PersistentClient(
                path=self.vector_db_path,
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )

            # Create or get collections
            self.tool_collection = self.chroma_client.get_or_create_collection(
                name="tool_descriptions",
                metadata={"hnsw:space": "cosine"}  # Cosine similarity index
            )

            self.query_collection = self.chroma_client.get_or_create_collection(
                name="user_queries",
                metadata={"hnsw:space": "cosine"}
            )

            self.logger.info("Vector storage initialized successfully")

        except Exception as e:
            self.logger.error(f"Failed to initialize vector storage: {e}")
            raise

    def _ensure_embeddings_exist(self):
        """
        Ensure tool embeddings exist in vector storage.
        If they don't exist, create them from enhanced tool database.
        """
        if self.tool_collection.count() == 0:
            self.logger.info("Tool collection is empty. Attempting to create embeddings.")
            try:
                self.create_tool_embeddings(ENHANCED_TOOL_DB_PATH)
            except Exception as e:
                self.logger.error(f"Automatic tool embedding failed: {e}")

    def create_tool_embeddings(self, enhanced_db_path: str) -> List[Dict[str, Any]]:
        """Intelligently embed tool descriptions into Chroma vector database.

        This method automatically detects which tools need to be embedded:
        - Creates embeddings for new tools that don't exist in vector store
        - Updates embeddings for tools that have been modified
        - Skips tools that are already embedded and unchanged
        - Removes embeddings for tools that no longer exist in enhanced database

        Args:
            enhanced_db_path (str): Path to enhanced tool database JSON file.

        Returns:
            List[Dict[str, Any]]: List of processed tool descriptions.
        """
        try:
            # Step 1: Load enhanced tool database
            self.logger.info(f"Loading enhanced tool database from: {enhanced_db_path}")
            with open(enhanced_db_path, 'r', encoding='utf-8') as file:
                enhanced_tools = json.load(file)
            self.logger.info(f"Loaded {len(enhanced_tools)} tools from enhanced database")

            # Step 2: Get existing embeddings from vector store
            self.logger.info("Analyzing existing vector store...")
            existing_data = self.tool_collection.get(include=['metadatas', 'documents'])
            existing_tools = {}

            # Build a map of existing tools with their metadata
            if existing_data.get('ids'):
                for i, tool_id in enumerate(existing_data['ids']):
                    metadata = existing_data.get('metadatas', [{}])[i] if i < len(existing_data.get('metadatas', [])) else {}
                    existing_tools[tool_id] = {
                        'metadata': metadata,
                        'document': existing_data.get('documents', [''])[i] if i < len(existing_data.get('documents', [])) else ''
                    }
                    # Debug: log existing hash for first few tools
                    if i < 5:
                        existing_hash = metadata.get('content_hash', 'NO_HASH')
                        self.logger.info(f"Existing tool {tool_id} has hash: {existing_hash}")

            self.logger.info(f"Found {len(existing_tools)} existing tool embeddings")

            # Step 3: Analyze what needs to be done
            tools_to_add = []      # New tools not in vector store
            tools_to_update = []   # Tools that have changed
            tools_to_skip = []     # Tools that are unchanged
            tools_to_remove = []   # Tools in vector store but not in enhanced db

            # Check each tool in enhanced database
            for tool_name, tool_data in enhanced_tools.items():
                if tool_name not in existing_tools:
                    tools_to_add.append(tool_name)
                else:
                    # Check if tool has changed by comparing content hash
                    existing_metadata = existing_tools[tool_name]['metadata']

                    # Create stable hash of tool content for comparison
                    current_content_hash = self._create_content_hash(tool_data)
                    existing_content_hash = existing_metadata.get('content_hash', None)

                    # Debug for first few tools
                    if len(tools_to_add) + len(tools_to_update) + len(tools_to_skip) < 5:
                        self.logger.info(f"Analyzing tool: {tool_name}")
                        self.logger.info(f"  Current hash: {current_content_hash}")
                        self.logger.info(f"  Existing hash: {existing_content_hash}")
                        self.logger.info(f"  Hash is None: {existing_content_hash is None}")
                        self.logger.info(f"  Hashes equal: {current_content_hash == existing_content_hash}")

                    # Check hash compatibility and decide action
                    if existing_content_hash is None:
                        # No existing hash, needs update
                        tools_to_update.append(tool_name)
                        if len(tools_to_update) <= 5:
                            self.logger.info(f"Tool {tool_name} has no content hash, needs update")
                    elif self._is_old_hash_format(existing_content_hash):
                        # Old hash format (numeric), needs update to new format
                        tools_to_update.append(tool_name)
                        if len(tools_to_update) <= 5:
                            self.logger.info(f"Tool {tool_name} has old hash format, updating to new format")
                    elif current_content_hash != existing_content_hash:
                        # Different hash, content changed
                        tools_to_update.append(tool_name)
                        if len(tools_to_update) <= 5:
                            self.logger.info(f"Tool {tool_name} content changed (hash: {existing_content_hash} -> {current_content_hash})")
                    else:
                        # Hash matches, skip
                        tools_to_skip.append(tool_name)
                        if len(tools_to_skip) <= 5:
                            self.logger.info(f"Tool {tool_name} unchanged (hash: {current_content_hash})")

            # Check for tools to remove (in vector store but not in enhanced db)
            for existing_tool_id in existing_tools.keys():
                if existing_tool_id not in enhanced_tools:
                    tools_to_remove.append(existing_tool_id)

            self.logger.info(f"Analysis complete:")
            self.logger.info(f"  - Tools to add: {len(tools_to_add)}")
            self.logger.info(f"  - Tools to update: {len(tools_to_update)}")
            self.logger.info(f"  - Tools to skip (unchanged): {len(tools_to_skip)}")
            self.logger.info(f"  - Tools to remove (obsolete): {len(tools_to_remove)}")

            # Step 4: Remove obsolete tools
            if tools_to_remove:
                self.logger.info(f"Removing {len(tools_to_remove)} obsolete tools...")
                self.tool_collection.delete(ids=tools_to_remove)
                for tool_id in tools_to_remove:
                    self.logger.info(f"Removed obsolete tool: {tool_id}")

            # Step 5: Process tools that need embedding (new + updated)
            tools_to_process = tools_to_add + tools_to_update

            if not tools_to_process:
                self.logger.info("✅ All tools are up to date, no embedding needed")
                return list(enhanced_tools.values())

            self.logger.info(f"Processing {len(tools_to_process)} tools for embedding...")

            # Initialize containers for batch processing
            embeddings: List[Embedding] = []
            documents: List[str] = []
            tool_ids: List[str] = []
            tool_metadatas: List[Dict[str, Any]] = []

            # Step 6: Process each tool that needs embedding
            for i, tool_name in enumerate(tools_to_process, 1):
                tool_data = enhanced_tools[tool_name]
                self.logger.info(f"Processing tool {i}/{len(tools_to_process)}: {tool_name}")

                # Generate tool description text for embedding
                enhanced_desc = tool_data.get('enhanced_description', {})

                # Build comprehensive text for embedding
                text_parts = [
                    tool_data.get('tool_name', ''),
                    tool_data.get('description', ''),
                ]

                # Add enhanced description parts if available
                if isinstance(enhanced_desc, dict):
                    text_parts.extend([
                        enhanced_desc.get('name', ''),
                        enhanced_desc.get('purpose', ''),
                        enhanced_desc.get('detailed_description', ''),
                        " ".join(enhanced_desc.get('use_cases', [])) if enhanced_desc.get('use_cases') else ''
                    ])

                full_text = " ".join(filter(None, text_parts))  # Remove empty strings

                # Generate embedding
                embedding = self.embedding_model.embed_query(full_text)

                # Create stable content hash for change detection
                content_hash = self._create_content_hash(tool_data)

                # Prepare data for batch processing
                embeddings.append(embedding)
                documents.append(full_text)
                tool_ids.append(tool_name)
                tool_metadatas.append({
                    "app_name": tool_data.get('app_name', ''),
                    "tool_name": tool_name,
                    "source_file": tool_data.get('source_file', ''),
                    "category_path": tool_data.get('category_path', ''),
                    "content_hash": content_hash,  # Stable hash for change detection
                    "last_updated": datetime.now().isoformat()  # Timestamp for debugging
                })

            # Step 7: Batch upsert to vector store
            if tool_ids:
                # Remove existing embeddings for tools being updated
                if tools_to_update:
                    self.logger.info(f"Removing old embeddings for {len(tools_to_update)} updated tools...")
                    self.tool_collection.delete(ids=tools_to_update)

                # Add new/updated embeddings
                self.logger.info(f"Adding embeddings for {len(tool_ids)} tools...")
                self.tool_collection.upsert(
                    embeddings=embeddings,
                    documents=documents,
                    metadatas=tool_metadatas,
                    ids=tool_ids
                )
                self.logger.info(f"✅ Successfully processed {len(tool_ids)} tool embeddings")

            # Step 8: Final verification
            final_count = self.tool_collection.count()
            expected_count = len(enhanced_tools)

            if final_count != expected_count:
                self.logger.warning(f"Vector store count ({final_count}) doesn't match enhanced DB count ({expected_count})")
            else:
                self.logger.info(f"✅ Vector store synchronized: {final_count} tools")

            self.logger.info(f"✅ Embedding process complete!")
            self.logger.info(f"  - Added: {len(tools_to_add)} tools")
            self.logger.info(f"  - Updated: {len(tools_to_update)} tools")
            self.logger.info(f"  - Skipped: {len(tools_to_skip)} tools")
            self.logger.info(f"  - Removed: {len(tools_to_remove)} tools")

            return list(enhanced_tools.values())

        except FileNotFoundError:  
            self.logger.error(f"JSON file not found: {enhanced_db_path}")  
            raise  
        except json.JSONDecodeError:  
            self.logger.error(f"Invalid JSON format in file: {enhanced_db_path}")  
            raise  
        except Exception as e:  
            self.logger.error(f"Tool embedding process failed: {str(e)}")  
            raise  

    def embed_user_query(self, query: str, query_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Embed and store user query to vector database.

        Args:
            query (str): User input query.
            query_id (Optional[str]): Optional unique identifier for the query.

        Returns:
            Dict[str, Any]: Embedding result containing query details.

        Example:
            >>> result = vector_manager.embed_user_query("How to merge PDFs?")
        """
        try:
            # Generate query embedding
            query_embedding = self.embedding_model.embed_query(query)

            # Generate query ID if not provided
            if query_id is None:
                query_id = f"query_{hash(query)}"

            # Store to user query collection
            self.query_collection.add(
                embeddings=[query_embedding],
                documents=[query],
                ids=[query_id],
                metadatas=[{"timestamp": str(datetime.now())}]
            )

            return {
                "query": query,
                "query_id": query_id,
                "embedding": query_embedding
            }

        except Exception as e:
            self.logger.error(f"User query embedding failed: {e}")
            raise

    def semantic_search(
        self,
        query: Union[str, List[float]],
        collection_name: str = "tool_descriptions",
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic search across different collections.

        Args:
            query (Union[str, List[float]]): Search query text or pre-computed embedding.
            collection_name (str, optional): Collection to search. Defaults to tool descriptions.
            top_k (int, optional): Number of top results to return. Defaults to 5.

        Returns:
            List[Dict[str, Any]]: List of best matching descriptions.
        """
        try:
            # Detailed logging start
            self.logger.info(f"Starting semantic search with parameters:")
            self.logger.info(f"Query type: {type(query)}")
            self.logger.info(f"Collection name: {collection_name}")
            self.logger.info(f"Top K results: {top_k}")

            # Determine embedding based on input type
            if isinstance(query, str):
                query_embedding = self.embedding_model.embed_query(query)
            else:
                query_embedding = query

            # Select collection, ensure using correct collection
            if collection_name == "tool_descriptions":
                collection = self.tool_collection
            elif collection_name == "user_queries":
                collection = self.query_collection
            else:
                self.logger.warning(f"Invalid collection name: {collection_name}. Defaulting to tool_descriptions.")
                collection = self.tool_collection

            # Check total document count
            total_docs = collection.count()
            self.logger.info(f"Total documents in '{collection.name}' collection: {total_docs}")

            # If collection is empty, try to create embeddings first
            if total_docs == 0:
                self.logger.warning(f"No documents in '{collection.name}' collection. Attempting to create embeddings.")
                if collection.name == "tool_descriptions":
                    self._ensure_embeddings_exist()
                    total_docs = collection.count()

            # If still no documents, return empty list
            if total_docs == 0:
                self.logger.warning(f"Still no documents in '{collection.name}' collection after embedding attempt.")
                return []

            # Adjust n_results
            if top_k > total_docs:
                self.logger.warning(f"n_results ({top_k}) exceed available documents ({total_docs}). Adjusting n_results.")
                top_k = total_docs

            # Execute semantic search
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )

            # Detailed logging of raw results
            self.logger.info("Raw query results structure:")
            self.logger.info(f"IDs: {results.get('ids', [])}")
            self.logger.info(f"Distances: {results.get('distances', [])}")

            # Process results
            processed_results = []
            for i in range(len(results.get('ids', [[]])[0])):
                processed_results.append({
                    'id': results['ids'][0][i] if results['ids'] and results['ids'][0] else None,
                    'description': results['documents'][0][i] if results['documents'] and results['documents'][0] else '',
                    'metadata': results['metadatas'][0][i] if results['metadatas'] and results['metadatas'][0] else {},
                    'similarity': results['distances'][0][i] if results['distances'] and results['distances'][0] else 0.0
                })

            return processed_results

        except Exception as e:
            self.logger.error(f"Semantic search failed: {e}", exc_info=True)
            raise

    def _create_content_hash(self, tool_data: Dict[str, Any]) -> str:
        """Create a stable hash of tool content for change detection.

        Args:
            tool_data: Tool data dictionary

        Returns:
            str: Stable hash string
        """
        # Extract key content that affects embeddings
        content_parts = [
            tool_data.get('tool_name', ''),
            tool_data.get('description', ''),
            tool_data.get('app_name', ''),
            tool_data.get('category_path', ''),
        ]

        # Handle enhanced description
        enhanced_desc = tool_data.get('enhanced_description', {})
        if isinstance(enhanced_desc, dict):
            content_parts.extend([
                enhanced_desc.get('name', ''),
                enhanced_desc.get('purpose', ''),
                enhanced_desc.get('detailed_description', ''),
                str(enhanced_desc.get('use_cases', [])),
            ])
        else:
            content_parts.append(str(enhanced_desc))

        # Create stable hash using MD5
        content_string = '|'.join(str(part) for part in content_parts)
        return hashlib.md5(content_string.encode('utf-8')).hexdigest()

    def _is_old_hash_format(self, hash_value: Any) -> bool:
        """Check if the hash is in old format (numeric) vs new format (MD5 hex).

        Args:
            hash_value: Hash value to check

        Returns:
            bool: True if it's old format, False if new format
        """
        if hash_value is None:
            return False

        # Convert to string for checking
        hash_str = str(hash_value)

        # Old format: numeric string (from Python hash() function)
        # New format: 32-character hexadecimal string (MD5)
        if len(hash_str) == 32 and all(c in '0123456789abcdef' for c in hash_str.lower()):
            return False  # New MD5 format
        else:
            return True   # Old numeric format or other


# Convenience functions
def create_tool_embeddings(enhanced_db_path: str = ENHANCED_TOOL_DB_PATH) -> List[Dict[str, Any]]:
    """
    Convenience function for creating tool embeddings.

    This function initializes vector manager and intelligently creates tool embeddings
    by automatically detecting which tools need to be added, updated, or removed.

    Args:
        enhanced_db_path (str): Path to enhanced tool database.

    Returns:
        List[Dict[str, Any]]: List of processed tools.
    """
    # Initialize vector manager
    vector_manager = VectorStoreManager()
    # Create tool embeddings and return results
    return vector_manager.create_tool_embeddings(enhanced_db_path=enhanced_db_path)

def semantic_tool_search(
    query: str,
    top_k: int = DEFAULT_TOP_K,
) -> List[Dict[str, Any]]:
    """
    Perform semantic search on tool descriptions.

    This function returns tool descriptions that match the user input query.

    Args:
        query (str): Search query text.
        top_k (int, optional): Number of top results to return, defaults to 5.
        model_path (str): Path to embedding model.
        vector_db_path (str): Path to vector database.

    Returns:
        List[Dict[str, Any]]: List of best matching tool descriptions.
    """
    # Get logger
    logger = get_logger(__name__)

    try:
        logger.info(f"Initiating semantic search for query: {query}")

        # Initialize vector manager
        vector_manager = VectorStoreManager()

        # Check tool collection count and ensure embeddings exist
        tool_count = vector_manager.tool_collection.count()
        logger.info(f"Total tools in collection: {tool_count}")

        # If collection is empty, try to create embeddings
        if tool_count == 0:
            vector_manager._ensure_embeddings_exist()
            tool_count = vector_manager.tool_collection.count()
            logger.info(f"Total tools after embedding: {tool_count}")

        # Execute semantic search, explicitly specify collection name
        results = vector_manager.semantic_search(
            query,
            collection_name="tool_descriptions",
            top_k=top_k
        )

        logger.info(f"Found {len(results)} matching tools")

        return results

    except Exception as e:
        logger.error(f"Semantic search failed: {e}", exc_info=True)
        raise

def embed_query(query: str) -> Dict[str, Any]:
    """
    Embed and store user query.

    This function embeds user query and stores the result in vector database.

    Args:
        query (str): User input query.
        model_path (str): Path to embedding model.
        vector_db_path (str): Path to vector database.

    Returns:
        Dict[str, Any]: Embedding result containing query details.
    """
    # Initialize vector manager
    vector_manager = VectorStoreManager( )
    # Embed user query and return result
    return vector_manager.embed_user_query(query)
