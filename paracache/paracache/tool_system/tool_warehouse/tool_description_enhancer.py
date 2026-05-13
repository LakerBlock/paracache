
import json  
import os
from typing import Any, Dict
from .config import RAW_TOOL_DB_PATH, ENHANCED_TOOL_DB_PATH  
from paracache.agent import AgentManager  
from paracache.core.logging import get_logger

description_enhancer = AgentManager('tool_description_enhancer')   

logger = get_logger(__name__)

def enhance_tools_description(
    input_path: str = RAW_TOOL_DB_PATH,
    output_path: str = ENHANCED_TOOL_DB_PATH
) -> Dict[str, Dict[str, Any]]:
    """Batch enhance tool descriptions based on raw tool database.

    This function reads raw tool descriptions as the authoritative source,
    incrementally enhances missing tools in the enhanced database,
    removes obsolete tools, and ensures both databases stay synchronized.

    Logic:
    1. Raw tool database is the authoritative source
    2. Only enhance tools that don't exist in enhanced database
    3. Remove tools from enhanced database that no longer exist in raw database
    4. Ensure enhanced and raw databases have the same number of tools
    5. Avoid re-enhancing already processed tools

    Args:
        input_path (str): Path to raw tool description JSON file (authoritative source).
        output_path (str): Path to enhanced tool description JSON file.

    Returns:
        Dict[str, Dict[str, Any]]: Enhanced tool description dictionary, keyed by tool name.

    Raises:
        IOError: If problems occur when reading or writing files.
        Exception: Unexpected errors encountered during description enhancement process.

    Example:
        >>> enhanced_tools = enhance_tools_description()
        >>> print(f"Enhanced {len(enhanced_tools)} tools")
    """
    try:
        # Step 1: Load raw tool data (authoritative source)
        logger.info(f"Loading raw tool database from: {input_path}")
        with open(input_path, 'r', encoding='utf-8') as file:
            raw_tools_data = json.load(file)
        logger.info(f"Loaded {len(raw_tools_data)} tools from raw database")

        # Step 2: Load existing enhanced tool data (if exists)
        enhanced_tools_data = {}
        if os.path.exists(output_path):
            try:
                logger.info(f"Loading existing enhanced database from: {output_path}")
                with open(output_path, 'r', encoding='utf-8') as file:
                    enhanced_tools_data = json.load(file)
                logger.info(f"Loaded {len(enhanced_tools_data)} tools from enhanced database")
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Failed to load existing enhanced tools data: {e}")
                enhanced_tools_data = {}
        else:
            logger.info("No existing enhanced database found, will create new one")

        # Step 3: Identify tools that need to be added (in raw but not in enhanced)
        tools_to_add = {}
        for tool_name, tool_data in raw_tools_data.items():
            if tool_name not in enhanced_tools_data:
                tools_to_add[tool_name] = tool_data

        # Step 4: Identify tools that need to be removed (in enhanced but not in raw)
        tools_to_remove = []
        for tool_name in enhanced_tools_data.keys():
            if tool_name not in raw_tools_data:
                tools_to_remove.append(tool_name)

        logger.info(f"Analysis complete:")
        logger.info(f"  - Tools to add (enhance): {len(tools_to_add)}")
        logger.info(f"  - Tools to remove (obsolete): {len(tools_to_remove)}")
        logger.info(f"  - Tools to keep unchanged: {len(enhanced_tools_data) - len(tools_to_remove)}")

        # Step 5: Remove obsolete tools from enhanced database
        for tool_name in tools_to_remove:
            del enhanced_tools_data[tool_name]
            logger.info(f"Removed obsolete tool: {tool_name}")

        # Step 6: Enhance and add new tools
        if tools_to_add:
            logger.info(f"Starting enhancement of {len(tools_to_add)} new tools...")

        for i, (tool_name, tool_data) in enumerate(tools_to_add.items(), 1):
            try:
                logger.info(f"Enhancing tool {i}/{len(tools_to_add)}: {tool_name}")

                # Create enhanced description using the agent
                enhanced_description = description_enhancer.invoke({
                    "tool_name": tool_data.get("tool_name", tool_name),
                    "description": tool_data.get("description", ""),
                    "args": tool_data.get("args", {}),
                    "app_name": tool_data.get("app_name", ""),
                    "category_path": tool_data.get("category_path", "")
                })

                # Create enhanced tool data by copying raw data and adding enhancement
                enhanced_tool = tool_data.copy()

                # Handle different response types from the agent
                if hasattr(enhanced_description, 'model_dump'):
                    enhanced_tool["enhanced_description"] = enhanced_description.model_dump()
                elif isinstance(enhanced_description, dict):
                    enhanced_tool["enhanced_description"] = enhanced_description
                else:
                    enhanced_tool["enhanced_description"] = {
                        "name": tool_data.get("tool_name", tool_name),
                        "purpose": str(enhanced_description)
                    }

                # Add to enhanced database
                enhanced_tools_data[tool_name] = enhanced_tool
                logger.info(f"Successfully enhanced tool: {tool_name}")

            except Exception as e:
                logger.error(f"Failed to enhance tool {tool_name}: {e}")
                # Keep original tool data if enhancement fails
                enhanced_tool = tool_data.copy()
                enhanced_tool["enhanced_description"] = {
                    "name": tool_data.get("tool_name", tool_name),
                    "purpose": tool_data.get("description", "No description available"),
                    "enhancement_error": str(e)
                }
                enhanced_tools_data[tool_name] = enhanced_tool
                logger.warning(f"Added tool {tool_name} with fallback description due to enhancement failure")

        # Step 7: Verify synchronization
        if len(enhanced_tools_data) != len(raw_tools_data):
            logger.error(f"Database synchronization failed!")
            logger.error(f"Raw database has {len(raw_tools_data)} tools")
            logger.error(f"Enhanced database has {len(enhanced_tools_data)} tools")
            raise ValueError("Enhanced and raw databases must have the same number of tools")

        # Step 8: Save enhanced tool descriptions
        logger.info(f"Saving enhanced database to: {output_path}")
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as file:
            json.dump(enhanced_tools_data, file, ensure_ascii=False, indent=2)

        logger.info(f"✅ Enhancement complete!")
        logger.info(f"  - Total tools in both databases: {len(enhanced_tools_data)}")
        logger.info(f"  - New tools enhanced: {len(tools_to_add)}")
        logger.info(f"  - Obsolete tools removed: {len(tools_to_remove)}")
        logger.info(f"  - Databases are synchronized ✓")

        return enhanced_tools_data

    except Exception as e:
        logger.error(f"Enhancement process failed: {e}")
        raise