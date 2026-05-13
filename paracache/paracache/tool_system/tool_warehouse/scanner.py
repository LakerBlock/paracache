import os  
import json  
import importlib.util  
import logging  
from typing import Optional, List, Dict, Any  
from paracache.core.logging import get_logger
from langchain.tools.base import BaseTool, Tool  
from .config import TOOLS_DIR , RAW_TOOL_DB_PATH

class ToolScanner:
    """
    Tool scanner responsible for scanning and saving Langchain tool information from specified directory to JSON file.

    Provides functionality to dynamically discover tools from file system and save their information as JSON.
    """

    def __init__(
        self,
        parent_folder: Optional[str] = None,
        output_path: Optional[str] = None,
    ):
        """
        Initialize tool scanner.

        Args:
            parent_folder (Optional[str]): Tool parent directory, defaults to directory in configuration.
            output_path (Optional[str]): JSON file path for tool information output.

        Example:
            >>> scanner = ToolScanner()
            >>> scanner.scan_tools()
        """
        self.parent_folder = parent_folder or TOOLS_DIR  
        self.current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  
        self.output_path = output_path or RAW_TOOL_DB_PATH
        
        self.logger = get_logger(self.__class__.__name__)  

    def _is_langchain_tool(self, tool_obj: Any) -> bool:
        """
        Check if object is a Langchain tool.

        Args:
            tool_obj (Any): Object to check.

        Returns:
            bool: Whether it is a Langchain tool.
        """
        return (  
            isinstance(tool_obj, BaseTool) or   
            isinstance(tool_obj, Tool) or   
            (hasattr(tool_obj, '_type') and tool_obj._type == 'tool')  
        )  

    def scan_tools(self) -> Dict[str, Dict[str, Any]]:
        """Scan tool directory and collect tool information.

        Returns:
            Dict[str, Dict[str, Any]]: Tool information dictionary keyed by tool name.
        """
        tools_info = {}  
        
        try:  
            # Get all subdirectories in parent_folder (application directories)
            app_dirs = [d for d in os.listdir(self.parent_folder)   
                       if os.path.isdir(os.path.join(self.parent_folder, d))]  
            
            for app_name in app_dirs:  
                app_path = os.path.join(self.parent_folder, app_name)  
                self._scan_app_directory(app_path, app_name, tools_info)  
            
            # Save to JSON file
            self._save_tools_to_json(tools_info)  
            self.logger.info(f"Tool scanning complete. Found {len(tools_info)} tools.")  
            return tools_info  
            
        except Exception as e:  
            self.logger.critical(f"Critical error during tool scanning: {e}")  
            raise  
    
    def _scan_app_directory(self, app_path: str, app_name: str, tools_info: dict):
        """Scan application directory."""
        # Scan Python files in application root directory
        self._process_py_files_in_dir(app_path, app_name, "", tools_info)

        # Scan all subdirectories under application (category directories)
        for category_name in [d for d in os.listdir(app_path)   
                             if os.path.isdir(os.path.join(app_path, d))]:  
            category_path = os.path.join(app_path, category_name)  
            self._scan_category_directory(category_path, app_name, category_name, tools_info)  
    
    def _scan_category_directory(self, category_path: str, app_name: str, category_name: str, tools_info: dict):
        """Scan category directory."""
        # Process Python files in this category directory
        self._process_py_files_in_dir(category_path, app_name, category_name, tools_info)

        # Recursively process subcategory directories
        for subdir in [d for d in os.listdir(category_path)
                      if os.path.isdir(os.path.join(category_path, d))]:
            subdir_path = os.path.join(category_path, subdir)
            # Subcategory path is "main_category/subcategory"
            full_category = f"{category_name}/{subdir}"  
            self._process_py_files_in_dir(subdir_path, app_name, full_category, tools_info)  
    
    def _process_py_files_in_dir(self, dir_path: str, app_name: str, category_path: str, tools_info: dict):
        """Process Python files in directory."""
        for file in [f for f in os.listdir(dir_path)   
                    if os.path.isfile(os.path.join(dir_path, f))   
                    and f.endswith('.py')   
                    and f not in ["__init__.py", "const.py", "imports.py"]]:  
            
            file_path = os.path.join(dir_path, file)  
            
            # Calculate module import path - relative to current_dir
            relative_path = os.path.relpath(file_path, self.current_dir)
            module_path = relative_path.replace(os.sep, ".")[:-3]  # Remove .py suffix

            try:
                # Dynamically import module
                spec = importlib.util.spec_from_file_location(module_path, file_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)

                # Process tools in module
                self._extract_tools_from_module(module, app_name, category_path, module_path, file, tools_info)  
                
            except Exception as e:  
                self.logger.error(f"Failed to load module {module_path}: {e}")  
    
    def _extract_tools_from_module(self, module, app_name: str, category_path: str,
                                  module_path: str, file: str, tools_info: dict):
        """Extract tool information from module."""
        for attr_name in dir(module):  
            # Skip private attributes and module internal attributes
            if attr_name.startswith('_') or attr_name in ['func', 'typing', 'tool']:  
                continue  
                
            try:  
                # Get attribute object
                tool_obj = getattr(module, attr_name)

                # Check if it's a Langchain tool
                if hasattr(tool_obj, 'args_schema'):  
                    # Extract tool metadata
                    tool_name = getattr(tool_obj, 'name', attr_name)  
                    
                    # Build tool description, including source information
                    if category_path:  
                        description = getattr(  
                            tool_obj,   
                            'description',  
                            f"Tool {tool_name} from {app_name}/{category_path}"  
                        )  
                    else:  
                        description = getattr(  
                            tool_obj,  
                            'description',  
                            f"Tool {tool_name} from {app_name}"  
                        )  
                    
                    # Get parameter information
                    try:
                        args_schema = tool_obj.args_schema
                        json_schema = args_schema.model_json_schema()

                        # Extract parameter details
                        args_info = {}  
                        for param_name, param_details in json_schema.get('properties', {}).items():  
                            args_info[param_name] = {  
                                'description': param_details.get('description', ''),  
                                'type': param_details.get('type', '')  
                            }  
                            
                            # Only add default field when default value exists
                            if 'default' in param_details:
                                args_info[param_name]['default'] = param_details['default']

                        # Get required parameters
                        required_params = json_schema.get('required', [])

                        # Build tool information
                        tool_info = {  
                            'tool_name': tool_name,  
                            'app_name': app_name,  
                            'module_path': module_path,  
                            'description': description,  
                            'args': args_info,  
                            'required_args': required_params,  
                            'source_file': file  
                        }  
                        
                        # Only add category_path field when category path exists
                        if category_path:
                            tool_info['category_path'] = category_path

                        # Save tool information
                        tools_info[tool_name] = tool_info

                        # Log record
                        log_path = app_name  
                        if category_path:  
                            log_path += f"/{category_path}"  
                        log_path += f"/{tool_name}"  
                        
                        self.logger.info(f"Discovered tool: {log_path} from {module_path}")  
                        
                    except Exception as schema_error:  
                        self.logger.warning(  
                            f"Could not extract args schema for tool {tool_name}: {schema_error}"  
                        )  
                        
            except Exception as e:  
                self.logger.error(  
                    f"Error processing attribute {attr_name} in {module_path}: {e}"  
                )  
        
    def _save_tools_to_json(self, tools_info: List[Dict[str, Any]]) -> None:
        """
        Save tool information to JSON file.

        Args:
            tools_info (List[Dict[str, Any]]): Tool information list.
        """
        try:  
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.output_path), exist_ok=True)  
            
            with open(self.output_path, 'w', encoding='utf-8') as f:  
                json.dump(tools_info, f, ensure_ascii=False, indent=2)  
            
            self.logger.info(f"Tools information saved to {self.output_path}")  
        
        except IOError as e:  
            self.logger.error(f"Failed to save tools info to {self.output_path}: {e}")  
            raise  

def scan_tools(  
    parent_folder: Optional[str] = None,   
    output_path: Optional[str] = None  
) -> List[Dict[str, Any]]:
    """
    Shortcut function for tool scanning.

    Args:
        parent_folder (Optional[str]): Tool parent directory.
        output_path (Optional[str]): Output JSON file path.

    Returns:
        List[Dict[str, Any]]: Tool information list.
    """
    scanner = ToolScanner(parent_folder, output_path)  
    return scanner.scan_tools()  

# Maintain original module-level function call method
if __name__ == '__main__':  
    scan_tools()  