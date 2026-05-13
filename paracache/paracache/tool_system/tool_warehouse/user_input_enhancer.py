from paracache.agent import AgentManager  
from paracache.core.logging import get_logger  

# Initialize the user input enhancer agent  
user_input_enhancer = AgentManager('user_input_enhancer')   

logger = get_logger(__name__)  

def enhance_user_input(original_input: str) -> str:
    """Enhance user input request and return enhanced version.

    This function receives original user input string, uses language model to enhance input,
    and returns enhanced result in natural language description.

    Args:
        original_input (str): Original user input.

    Returns:
        str: Enhanced user input described in natural language.

    Raises:
        Exception: Unexpected errors during user input enhancement process.

    Example:
        >>> result = enhance_user_input("How can I improve my code?")
        >>> print(result)
        Enhanced explanation of the input
    """
    try:
        # Use language model to enhance user input
        logger.info(f"Enhanced user input: {original_input}")

        result = user_input_enhancer.invoke({
            "original_input": original_input
        })

        print(result.model_dump())

        return result.model_dump()

    except Exception as e:
        logger.error(f"Failed to enhance user input '{original_input}': {e}")
        raise

# Example usage  
if __name__ == '__main__':  
    example_input = "I want to compress this pdf file under 3 MB."  
    enhanced_output = enhance_user_input(example_input)  
    print(enhanced_output)  