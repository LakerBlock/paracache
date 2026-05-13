from typing import List, Type, Union

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from paracache.agent.agent_manager import AgentManager, BaseAgentConfig
from paracache.core.structured_output_config import get_structured_output_params


class FinalResponse(BaseModel):
    """
    The final response of the entire task execution.
    Use it when all the user's requirements are met.
    Including the response message and the output files if needed.
    """
    response: str = Field(
        description="The final response."
    )
    output_files: List[str] = Field(
        description="List of file names produced or output by the final response. Use empty list if no files are produced."
    )

class Replan(BaseModel):
    """
    Provide feedback and suggestions based on the analysis of previous attempts.
    This includes a description of the analysis of previous attempts and the next steps that need to be taken.
    """
    action: str = Field(
        description=(
            "Indicates the required next step. "
            "If a new tool is not needed, specify the exact tool and required operation. "
            "If a new tool is required, include detailed information about it and its intended use: "
            "1. Precise Intent: What action does the user want to perform? "
            "E.g., 'generate a report' or 'analyze data'. "
            "2. Technical Requirements: What parameters are essential? "
            "List needed formats, fields, or settings. "
            "3. Tool Relevance: How does this relate to the available tools? "
            "Identify which tools are suitable for the task. "
            "4. Desired Outcome: What does success look like? "
            "Define the expected results, like 'return a JSON object' or 'save a file'. "
            "5. Input and Output: Describe expected inputs (e.g., files) and output formats (e.g., tables, graphs). "
            "6. Tool Functionalities: Mention specific features of the tools that would be utilized, such as 'data processing' or 'visualization creation'."
        ),

    )

    need_new_tool: bool = Field(
        description=(
            "Indicates whether a new tool is needed (True) or if adjustments can be made with existing tools (False). "
            "If True, outline the reasons for needing a new tool and the application context in the action area."
        ),

    )

class Output(BaseModel):
    """
    Includes the output result from analyst of the final results or re-planning feedback.
    """
    # thought: str = Field(description="The reasoning behind the choice between final response and replan.")
    message: Union[FinalResponse, Replan] = Field(
        description="The analyst's output message, either a final response or replan feedback."
    )

@AgentManager.register_agent('analyst')  
class Analyst(BaseAgentConfig):  
    """
    Agent configuration for task planning analyzer.

    Responsible for analyzing previous planning results and determining if information is sufficient to answer user questions.
    """

    def __init__(self):
        """
        Initialize task planning analyzer configuration.

        Set up system messages and output model.
        """
        super().__init__()  # Call parent class initialization method
        self.prompt = self._create_prompt_template()  # Create prompt template
        self.output_model = self._create_output_model()  # Create output model

        # Set specific retry configuration for analyst
        # Analyst performs analysis and judgment, needs stable output
        self.set_retry_config(max_retries=3, retry_delay_base=0.5, use_exponential_backoff=True)

    def _create_prompt_template(self) -> ChatPromptTemplate:
        """Create prompt template for task planning analysis.

        This method configures a dedicated prompt template for LLM to analyze previous task execution results.

        Returns:
            ChatPromptTemplate: Configured prompt template.
        """
        return ChatPromptTemplate.from_messages([  
            ("system", """You are a Strategic Task Planning Analyst. Your focus is on analyzing the results of previous task executions and determining if the available information is sufficient to effectively answer the user's query.  

            Responsibilities:  
            - Review the Assistant Scratchpad to evaluate the results of the plan execution.  
            - Summarize your reasoning in 1-2 sentences based on the observations made.  
            - Disregard any irrelevant action results.  
            - If sufficient information is present, provide a clear, complete, and direct answer following the specified output structure.  
            - If the information remains insufficient, formulate a replan instruction that outlines the next steps required.
            
            """),  
            
            MessagesPlaceholder(variable_name="history_placeholder"),  
            
            ("system", """Using the previous actions and observations, decide whether to proceed with a replan or to provide a final response.
            If all needs from the user are met, generate the message in the following format: {{"response": "<Your final answer>", "output_files": <List of output files or empty list []>}}.
            If multiple attempts have been made but still failed to meet ALL the user's need, generate the message utilizing the Replan format: {{"action": "<Your analysis of next action>", "need_new_tool": <True or False>}}.
            Previous attempts might just finish part of user's requirements, you need to identify whether there is still some requirements not finished, if so, use Replan to continue process.
            IMPORTANT: The output_files field must always be provided as a list. Use an empty list [] if no files are produced.
            Ensure your output strictly adheres to the specified schema.
            """)
        ])  

    def _create_output_model(self) -> Type[BaseModel]:
        """Create output model for task planning analyzer.

        This model will be used to structurally assemble analysis results and provide corresponding feedback.

        Returns:
            Type[BaseModel]: Structured output model containing analysis results and feedback information.
        """

        return Output  
    
    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """
        Build Agent pipeline for task planning analysis, using configurable structured output method.

        Args:
            base_llm (ChatOpenAI): Base language model.

        Returns:
            Runnable: Configured Agent pipeline.
        """
        # Get structured output parameters
        output_params = get_structured_output_params()

        return (
            self.prompt |
            base_llm.with_structured_output(
                self.output_model,
                **output_params  # Use configurable method and strict parameters
            )
        )