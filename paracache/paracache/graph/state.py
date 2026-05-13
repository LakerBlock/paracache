from typing import Dict, List, TypedDict

from langchain_core.tools import Tool

class SystemState(TypedDict):
    
    user_query: str
    upload_files: List[str]
    
    uid: str
    
    """
    Format description (enhanced_user_input)
    ------------------------------------------------
    {
        'precise_intent': 'Specific intent the user wants to accomplish, e.g.:“Compress a PDF file to ensure its size is under 3 MB.”',
        'ideal_tools': [
            {
                'name': 'Tool name, e.g.:“PDF Compressor”',
                'functionality': 'Main functionality of the tool, e.g.:“Compresses PDF files to reduce their size while maintaining quality.”',
                'operation': 'Usage method or operation steps, e.g.:“Upload the PDF file and set the target size to under 3 MB.”'
            },
            ...
        ]
    }

    Example code for converting to natural language
    ------------------------------------------------
    # Convert structured results to natural language description
    enhanced_description = (
        f"The user wants to: {result.precise_intent} Ideal tools include: "
        + "\n ".join(
            [
                f"{tool.name} — {tool.functionality} Used for {tool.operation}"
                for tool in result.ideal_tools
            ]
        )
    )

    return enhanced_description
    """
    # enhanced_user_input: str
    
    available_tools: List[Tool]
    target_tool_names: List[str]
    tools_descriptions : Dict
    
    session_files: List[str]

    tasks: List[Dict]

    analyst_output: Dict
    replan_thoughts: List[Dict]

    final_response: str
    output_folder_path: str
    
