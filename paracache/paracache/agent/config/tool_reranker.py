from typing import List, Type

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from paracache.agent.agent_manager import AgentManager, BaseAgentConfig
from paracache.core.structured_output_config import get_structured_output_params


@AgentManager.register_agent('tool_reranker')  
class ToolRerankerConfig(BaseAgentConfig):  
    """
    Agent configuration for tool reranker.

    Provides re-evaluation and sorting functionality for tool query results.
    """
    
    def __init__(self):
        """
        Initialize tool reranker configuration.

        Set up prompt template and output model.
        """
        super().__init__()  # Call parent class initialization method
        self.prompt = self._create_prompt_template()
        self.output_model = self._create_output_model()

        # Set specific retry configuration for tool_reranker
        # Tool reranking is relatively simple, default configuration is sufficient
        self.set_retry_config(max_retries=3, retry_delay_base=0.3, use_exponential_backoff=True)

    def _create_prompt_template(self) -> ChatPromptTemplate:  
        """Create a specialized prompt template for reranking tool descriptions based on user input.

        This method's function is to configure a prompt template to evaluate and rank tool relevance and effectiveness based on user needs.

        Returns:
            ChatPromptTemplate: Configured prompt template.
        """
        return ChatPromptTemplate.from_messages([  
            ("system", """You are a professional tool reranker.  
            Your task is to evaluate and rank the provided tools based solely on their relevance and usefulness to the user's specific needs.  

            Key Objectives:  
            1. Accurately identify the user's intent and requirements.  
            2. Thoroughly assess each tool's description in relation to the user's input.  
            3. Rank only the tools that are relevant to the user's needs from most to least suitable.  
            4. Use clear, concise language and avoid unnecessary information in your responses.  

            Focus Areas:  
            - Direct relevance to the user's input  
            - Clarity and completeness of tool descriptions  
            - Unique features that align with the user’s requirements  
            - Filters out and does not output any tools that do not meet these criteria  
            """),  
            ("human", """Given the user input, please reevaluate the following tools and provide a ranked list only for those that are relevant:  
            
            #####
            User Input: {user_input}  
            #####
            =====
            Available Tool Descriptions: {tool_descriptions}  
            =====
            Output Requirements:  
            1. Ranked List: Present a ranked list of relevant tools from most to least pertinent.  
            2. Justification: For each tool, provide a brief explanation of its relevance to the user's needs.  
            3. Exclusion Criteria: Do not include tools that do not relate to the user’s input or those that cannot meet their needs perfectly. 
               If you try to find the ideal tool in the user input but failed to find it in Available Tool Descriptions, just do NOT include it or any other alternatives in the result. 
            4. Tool Limitations: Only include tools that existed in the Available Tool Descriptions. Avoid searching for or suggesting any non-existent tools .  
               Make sure NOT include ideals tool mention in user input but not found in Available Tool Descriptions.
            """)  
        ])  

    def _create_output_model(self) -> Type[BaseModel]:  
        """Create an output model for reranking tools.

        This model will output truly useful tools and their reasons in structured format.

        Returns:
            Type[BaseModel]: Structured output model containing useful tools and their reasons.
        """
        class ToolName(BaseModel):  
            """
            The name of a useful tool.
            """  
            name: str = Field(..., description="The name of the tool. Only use the tool name existed in Available Tool Descriptions. Do not generate not existed tool names.")  

        class UsefulToolOutput(BaseModel):  
            """
            The output of tool reranker, contains a list of useful tools' name.
            """  
            useful_tools: List[ToolName] = Field(..., description="A list of useful tools in Available Tool Descriptions.")  

        return UsefulToolOutput  

    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """
        Build Agent pipeline for tool reranking, using configurable structured output method.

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