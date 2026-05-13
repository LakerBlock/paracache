import os  
import json  
import importlib  
import logging  
from typing import Optional, Dict, Any, List, Type  

from langchain.tools.base import BaseTool  
from langchain.tools import Tool  
from paracache.core.logging import get_logger

from .config import RAW_TOOL_DB_PATH


class ToolLoader:
    """
    Langchain tool loader providing functionality to dynamically load tools from JSON database.

    Supports loading specific tools from predefined tool database with flexible import mechanism.
    """

    def __init__(
        self,
        database_path: Optional[str] = None
    ):
        """
        Initialize tool loader.

        Args:
            database_path (Optional[str]): Tool database JSON file path.
                                           Defaults to RAW_TOOL_DB_PATH in same directory.

        Example:
            >>> loader = ToolLoader()
            >>> tools = loader.load_all_tools()
        """
        # Default database path is raw_tool_info.json in current directory
        self.database_path = database_path or RAW_TOOL_DB_PATH
        self.logger = get_logger(__name__)

    def _read_tool_database(self) -> List[Dict[str, Any]]:
        """
        Read tool database JSON file.

        Returns:
            List[Dict[str, Any]]: Parsed tool information list.

        Raises:
            FileNotFoundError: Database file does not exist.
            json.JSONDecodeError: JSON parsing error.
        """
        try:  
            with open(self.database_path, 'r', encoding='utf-8') as file:  
                return json.load(file)  
        except FileNotFoundError:  
            self.logger.error(f"Tool database not found: {self.database_path}")  
            raise  
        except json.JSONDecodeError:  
            self.logger.error(f"Invalid JSON in tool database: {self.database_path}")  
            raise  

    def load_tool_by_name(self, tool_name: str) -> Optional[BaseTool]:
        """Load specific tool from database by tool name.

        Args:
            tool_name (str): Name of tool to load.

        Returns:
            Optional[BaseTool]: Successfully loaded Langchain tool, returns None if failed.

        Example:
            >>> tool = loader.load_tool_by_name('merge_pdfs')
        """
        try:
            # Read tool database
            tools_data = self._read_tool_database()

            # Find matching tool information
            tool_info = tools_data.get(tool_name, None)

            if not tool_info:
                self.logger.warning(f"Tool not found: {tool_name}")
                return None

            # Dynamically import module
            module_path = tool_info['module_path'].replace('/', '.')

            try:
                # Try to import complete module path
                module = importlib.import_module(module_path)

                # Find matching tool class
                tool_class = getattr(module, tool_info['tool_name'], None)

                if self._is_valid_tool(tool_class):
                    self.logger.info(f"Successfully loaded tool: {tool_name}")
                    return tool_class

                self.logger.warning(f"No valid tool found in module: {module_path}")
                return None

            except ImportError as e:
                self.logger.error(f"Failed to import tool module {module_path}: {e}")
                return None

        except Exception as e:
            self.logger.error(f"Unexpected error loading tool {tool_name}: {e}")
            return None

    def load_all_tools(self) -> Dict[str, BaseTool]:
        """
        Load all tools from database.

        Returns:
            Dict[str, BaseTool]: Mapping from tool names to tool objects.

        Example:
            >>> all_tools = loader.load_all_tools()
            >>> pdf_tool = all_tools['merge_pdfs']
        """
        tools = {}
        try:
            tools_data = self._read_tool_database()

            for tool_info in tools_data:
                tool_name = tool_info['tool_name']
                tool = self.load_tool_by_name(tool_name)

                if tool:
                    tools[tool_name] = tool
                    self.logger.info(f"Loaded tool: {tool_name}")

        except Exception as e:
            self.logger.error(f"Error loading all tools: {e}")

        return tools

    @staticmethod
    def _is_valid_tool(tool_class: Type) -> bool:
        """
        Validate if it's a valid Langchain tool class.

        Args:
            tool_class (Type): Class to validate.

        Returns:
            bool: Whether it's a valid tool.
        """
        return (
            isinstance(tool_class, (BaseTool, Tool)) or
            (hasattr(tool_class, '_type') and tool_class._type == 'tool')
        )

# Module-level convenience functions
def load_tool(
    tool_name: str,
    database_path: Optional[str] = None
) -> Optional[BaseTool]:
    """
    Shortcut function to load single tool.

    Args:
        tool_name (str): Tool name.
        database_path (Optional[str]): Tool database path.

    Returns:
        Optional[BaseTool]: Loaded tool.

    Example:
        >>> tool = load_tool('merge_pdfs')
    """
    loader = ToolLoader(database_path)
    return loader.load_tool_by_name(tool_name)


# Module-level convenience functions
def load_tools(
    tool_names: List[str],
    database_path: Optional[str] = None
) -> List[Optional[BaseTool]]:
    """
    Shortcut function to load multiple tools.

    Args:
        tool_names (List[str]): List of tool names.
        database_path (Optional[str]): Tool database path.

    Returns:
        List[Optional[BaseTool]]: List of loaded tools.

    Example:
        >>> tools = load_tools(['merge_pdfs', 'compress_pdf'])
    """
    loader = ToolLoader(database_path)
    loaded_tools = []
    for tool_name in tool_names:
        tool = loader.load_tool_by_name(tool_name)
        loaded_tools.append(tool)
    return loaded_tools

# Script execution entry point
if __name__ == '__main__':
    # Demonstrate tool loading
    tool_loader = ToolLoader()

    # Load all tools
    all_tools = tool_loader.load_all_tools()
    print(f"Loaded {len(all_tools)} tools")

    # Load specific tool
    merge_pdf_tool = tool_loader.load_tool_by_name('compress_pdf')
    if merge_pdf_tool:
        print(f"Loaded tool: {merge_pdf_tool}")