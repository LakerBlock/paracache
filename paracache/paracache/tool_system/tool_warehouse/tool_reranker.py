from typing import Dict, List

from paracache.agent.agent_manager import AgentManager
from paracache.core.logging import get_logger

tool_reranker = AgentManager("tool_reranker")

logger = get_logger(__name__)  

def rerank_tools(user_input: str, tool_descriptions: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Rerank provided tool descriptions based on user input.

    This function takes a user input string and a list of tool description dictionaries,
    and uses a reranking agent to evaluate and sort tools by relevance.

    Args:
        user_input (str): Detailed requirement input provided by the user.
        tool_descriptions (List[Dict[str, str]]): List of tool description dictionaries to evaluate.

    Returns:
        List[Dict[str, str]]: List of useful tools containing tool names, descriptions and ranking rationale.

    Raises:
        Exception: Unexpected errors encountered during reranking process.

    Example:
        >>> tools = [
        ...     {'id': 'compress_pdf', 'name': 'PDF Compressor', 'description': 'A tool that compresses PDF files.'},
        ...     {'id': 'merge_pdfs', 'name': 'PDF Merger', 'description': 'A tool that merges PDF files.'}
        ... ]
        >>> ranked_tools = rerank_tools("I need to compress a PDF file.", tools)
        >>> print(ranked_tools)
    """
    try:

        logger.info(f"The number of candidate tools is {len(tool_descriptions)}")

        # Use LLM to rerank tools based on user input
        formatted_tool_descriptions = format_tool_descriptions(tool_descriptions)

        # Call tool reranking agent
        result = tool_reranker.invoke({
            "user_input": user_input,
            "tool_descriptions": formatted_tool_descriptions
        })

        # Process structured output according to new model format
        ranked_tools_info = []
        for tool_info in result.useful_tools:
            # Extract tool description
            tool_description = next(
                (tool['description'] for tool in tool_descriptions if tool['id'] == tool_info.name),
                "No description available"
            )
            ranked_tools_info.append({
                'name': tool_info.name,
                'description': tool_description
            })

        logger.info(f"Reranked tools based on user input: {user_input}")
        logger.info(f"The number of output tools is {len(ranked_tools_info)}")
        logger.info("Ranked Tools Information:")

        for index, tool in enumerate(ranked_tools_info, start=1):
            logger.info("Tool %d:\n  Name: %s\n  Description: %s",
                        index, tool['name'], tool['description'])

        return ranked_tools_info

    except Exception as e:
        logger.error(f"Failed to rerank tools for input '{user_input}': {e}")
        raise

def format_tool_descriptions(tool_descriptions):
    """Format tool descriptions into more readable text.

    Args:
        tool_descriptions (list): List of original tool description dictionaries.

    Returns:
        str: Formatted tool description string suitable for insertion into prompt templates.
    """
    formatted_descriptions = []

    for tool in tool_descriptions:
        tool_id = tool['id']
        description = tool['description']

        formatted_description = (
            f"Tool Name: {tool_id}\n"
            f"Description: {description}\n"
            f"---"
        )

        formatted_descriptions.append(formatted_description)

    # Combine all formatted descriptions into a single string
    return "\n".join(formatted_descriptions)

if __name__ == "__main__":
    # Example usage
    tool_descriptions = [
        {'id': 'compress_pdf', 'description': 'compress_pdf Compresses PDF files. \nIt can receive one pdf file and compress it. User can control the optimize level and the expected output file size. PDF Compressor is a powerful tool designed to reduce the size of PDF files without compromising on quality. Users can control the compression level and set an expected output file size, making it ideal for optimizing files for email, web, or storage. The tool ensures that the content remains intact and readable, even after significant compression. Compress large PDF files for faster email sending and web uploads. Optimize PDFs for cloud storage to save space and reduce costs.', 'metadata': {'app_name': 'stirling_pdf', 'source_file': 'compress_pdf.py', 'tool_name': 'compress_pdf'}, 'similarity': 0.1587971820441807},
        {'id': 'rotate_pdf', 'description': 'rotate_pdf Compresses PDF files. \nIt can receive one pdf file and compress it. User can control the optimize level and the expected output file size. PDF Compressor is a powerful tool designed to minimize the size of PDF files, making them easier to share and store. Users have full control over the compression level, allowing them to balance between file size and document quality. The tool supports a wide range of optimization settings, ensuring that the output file meets specific size requirements. Reducing the size of large PDF files for email attachments. Optimizing PDFs for web publishing to improve load times.', 'metadata': {'app_name': 'stirling_pdf', 'source_file': 'rotate_pdf.py', 'tool_name': 'rotate_pdf'}, 'similarity': 0.2091173264720807},
        {'id': 'merge_pdfs', 'description': 'merge_pdfs Merge multiple PDF files into a single PDF document. PDF Merger is a powerful and user-friendly tool designed to help users combine multiple PDF files into a single, cohesive document. It supports a wide range of PDF files, ensuring that all your documents are merged seamlessly without losing any formatting or content. The tool provides an intuitive interface, making it easy for anyone to use, regardless of their technical expertise. Merging multiple chapters of a book into one complete PDF for easy distribution. Combining various project documents into a single file for presentation or submission.', 'metadata': {'app_name': 'stirling_pdf', 'source_file': 'merge_pdfs.py', 'tool_name': 'merge_pdfs'}, 'similarity': 0.34423264657789054}
    ]

    formatted_output = format_tool_descriptions(tool_descriptions)

    # Format for Rerank
    prompt_template = f"Tool Descriptions:\n{formatted_output}"

    print(prompt_template)