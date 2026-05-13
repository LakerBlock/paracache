from typing import List, Type

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from paracache.agent.agent_manager import AgentManager, BaseAgentConfig
from paracache.core.structured_output_config import get_structured_output_params


@AgentManager.register_agent("user_input_enhancer")  
class UserInputEnhancerConfig(BaseAgentConfig):  
    """Agent configuration for enhancing user input.  

    This agent transforms vague user input into clear, actionable tool requirements.  
    """  

    def __init__(self):
        """Initialize the user input enhancer configuration.

        This method sets up the prompt template and the output model.
        """
        super().__init__()  # Call parent class initialization method
        self.prompt = self._create_prompt_template()
        self.output_model = self._create_output_model()

        # Set specific retry configuration for user_input_enhancer
        # User input enhancement needs stable output format
        self.set_retry_config(max_retries=3, retry_delay_base=0.4, use_exponential_backoff=True)

    def _create_prompt_template(self) -> ChatPromptTemplate:  
        """Create a prompt template for converting user input into clear tool requirements.  

        Returns:  
            ChatPromptTemplate: Configured prompt template for interaction.  
        """  
        return ChatPromptTemplate.from_messages(  
            [  
                (  
                    "system",  
                    """You are a professional user input enhancer.  
                    Your task is to transform vague user input into clear, actionable tool requirements.  

                    Key Objectives:  
                    1. Identify the user's intent accurately.  
                    2. Align user requirements with relevant tool functionalities.  
                    3. Clearly define operational steps, ensuring all necessary operations are captured.  
                    4. Use precise technical language and structure outputs for clarity.  
                    5. Always follow the requirements of the output schema.
                    """,  
                ),  
                (  
                    "human",  
                    """Transform the following user input into detailed tool usage requirements.  

                    Original Input: {original_input}  

                    Break down the user's request into simple, actionable steps. For each step:  
                    1. Determine what needs to be accomplished.  
                    2. Identify which specific tool is necessary for that action.  
                    3. Clearly define the functionality of each tool.  

                    Make sure to extract all implied requirements.  

                    Provide an output structured as follows:  
                    1. Precise Operation Intent: Define the main objective.  
                    2. Functional Steps: List the individual operations required, each linked to one tool.  
                    3. Ideal Tool Description: For each operation, specify the tool's name, functionality, and its purpose.  
                    4. Clear Operation Goals: Describe the expected outcome for each tool.  
                    5. Expected Input and Output: Outline expected input formats and results for each tool's usage.  
                    """,  
                ),  
            ]  
        )  

    def _create_output_model(self) -> Type[BaseModel]:  
        """Create an output model for tool matching.  

        Returns:  
            Type[BaseModel]: Structured output model for the agent's responses.  
        """  

        class IdealTool(BaseModel):  
            """Information representing a ideal useful tool and its functionality."""  
            name: str = Field(..., description="The name of the ideal tool, summarizing its main functionality.")  
            functionality: str = Field(..., description="The primary functionality of the ideal tool.")  
            operation: str = Field(..., description="The intended operations using the ideal tool to fulfill user requirements.")  

        class EnhancedUserInput(BaseModel):  
            """Analysis of user input, containing ideal tools and their descriptions."""  
            precise_intent: str = Field(..., description="The precise operational intent derived from the user's raw input.")  
            ideal_tools: List[IdealTool] = Field(..., description="A list containing the ideal tools with detailed descriptions of their capabilities.")  

        return EnhancedUserInput  

    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """Construct the agent pipeline for enhancing user input, using configurable structured output.

        Args:
            base_llm (ChatOpenAI): The base language model to be used.

        Returns:
            Runnable: The configured agent pipeline for execution.
        """
        # Get structured output parameters
        output_params = get_structured_output_params()

        return self.prompt | base_llm.with_structured_output(
            self.output_model,
            **output_params  # Use configurable method and strict parameters
        )