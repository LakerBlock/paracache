from typing import Type
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.runnables import Runnable

from paracache.agent.agent_manager import AgentManager, BaseAgentConfig
from paracache.core.structured_output_config import get_structured_output_params

@AgentManager.register_agent('tool_description_enhancer')  
class ToolDescriptionEnhancerConfig(BaseAgentConfig):  
    """
    Agent configuration for tool description enhancer.

    Provides specialized configuration and pipeline construction for tool description enhancement.
    """
    
    def __init__(self):
        """
        Initialize tool description enhancer configuration.

        Set up prompt template and output model.
        """
        super().__init__()  # Call parent class initialization method
        self.prompt = self._create_prompt_template()
        self.output_model = self._create_output_model()

        # Set specific retry configuration for tool_description_enhancer
        # Tool description enhancement needs accurate output format
        self.set_retry_config(max_retries=3, retry_delay_base=0.4, use_exponential_backoff=True)
    
    def _create_prompt_template(self) -> ChatPromptTemplate:  
        """Create comprehensive prompt template for tool description enhancement.

        This method's function is to configure a prompt template for enhancing tool descriptions, ensuring explanations are concise and highlight key points.

        Returns:
            ChatPromptTemplate: Configured prompt template.
        """
        return ChatPromptTemplate.from_messages([  
            ("system", """
            You are a skilled tool description enhancer. Your task is to create a clear, concise, and enhanced description for a given tool, ensuring that all essential functionality, unique features, and supported options are effectively communicated to potential users.

            Key Objectives:
            1. Define the core functionality and purpose of the tool.  
            2. Highlight unique benefits and key features.  
            3. Integrate specific details about supported parameters and filter types from the provided "args" JSON.  
            4. Provide brief examples of common use cases, incorporating any special functional options.  
            5. Use clear, accessible language and ensure the presentation is logically structured.

            Focus Areas:
            - Core functionality: what the tool does.  
            - Unique benefits: why users would choose this tool.  
            - Target audience: who can benefit most from it.  
            - Common scenarios: typical applications, including filtering or operation options mentioned in "args".            
            """),  
            ("human", """ 
            Enhance the description of the following tool:
            Original Description:
            {original_description}

            Real Tool Input Parameters (args JSON):
            {args}

            Output Requirements:
            1. Tool Name: Clearly state the name of the tool.  
            2. Purpose: Succinctly explain the tool’s core purpose.  
            3. Description: Provide an in-depth overview of the tool's features, emphasizing how each parameter in "args" enhances usage.  
            4. Use Cases: List common scenarios where the tool can be effectively utilized, referencing the "args" options where applicable.            
            """)  
        ])  
    
    def _create_output_model(self) -> Type[BaseModel]:  
        """
        Create output model for tool description enhancement.

        Returns:
            Type[BaseModel]: Structured output model.
        """
        class EnhancedToolDescription(BaseModel):  
            """  
            Enhanced tool description contains more information of the tools. 
            """  
            name: str = Field(..., description="Tool name")  
            purpose: str = Field(..., description="Core purpose of the tool")  
            detailed_description: str = Field(..., description="Comprehensive tool description. Should be more specific.")  
            use_cases: list[str] = Field(default_factory=list, description="Typical use cases. At most two.")  
        
        return EnhancedToolDescription  
    
    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """
        Build Agent pipeline for tool description enhancement, using configurable structured output method.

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