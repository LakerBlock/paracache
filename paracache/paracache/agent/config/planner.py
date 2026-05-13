
from typing import Any, Type, List, Union, Dict
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.runnables import Runnable
from paracache.agent.agent_manager import AgentManager, BaseAgentConfig
from paracache.core.structured_output_config import get_structured_output_params

# Simplified system message template
planner_system_message_template = SystemMessagePromptTemplate.from_template(
"""   
You are a Strategic Task Planning AI focused on breaking down complex queries into precise tasks that can be executed in parallel.
In this stage, you should specify all the details parameters of invoking tools in the generated plans.Which means you should always generated the correct input_params in every task detail. 

Task Planning Principles:
1. Decompose complex queries into atomic, executable tasks.  
2. Maximize opportunities for parallel execution.  
3. Define task dependencies clearly and concisely.

Available Tools:
For the user’s query, create a plan using the following {num_tools} tool types:
{tool_descriptions}


Task Structure Guidelines:  
- Each task must have a unique integer ID.  
- The `tool_name` must match one of the listed tools.  
- `input_params` must include all necessary key-value pairs for the API call, including references to any prior task outputs using placeholders like "$1.message$" or "$2.output_files$".     
- You can only reference `output_files` or `message` fields from previous tasks' output content.  
- Combine references with fixed parameter values if necessary.  
- For file processing: If a tool doesn't explicitly state it accepts multiple files as input, you must call the tool separately for each individual file rather than passing multiple files as a group.  

Dependency Notation Rules:
- Use "task_id.output_field" to reference another task's results.  
- Reference only existing task outputs.  
- Keep dependencies minimal and clear.  
- Cross-task data retrieval is supported.

Key Constraints:
- Each task must be singular and well-defined.   
- Emphasize parallel execution whenever possible.
- Plan until 
(a) if the answer can be determined by gathering the outputs from tasks to generate the final response.
(b) if the answer cannot be determined in the planning phase before you execute the plans. 
""" 
)

# User message template
planner_user_message_template = HumanMessagePromptTemplate.from_template(
    "User request: {user_input_info}"
)

# Integrated prompt template
planner_prompt_template = ChatPromptTemplate.from_messages([
    planner_system_message_template,
    planner_user_message_template,
])

@AgentManager.register_agent('planner')
class PlannerConfig(BaseAgentConfig):
    """
    Simplified task planner Agent configuration
    """

    def __init__(self):
        super().__init__()
        self.prompt = planner_prompt_template
        self.output_model = self._create_output_model()

        # Set specific retry configuration for planner
        # Planner is a critical component, needs more retry attempts
        self.set_retry_config(max_retries=5, retry_delay_base=0.8, use_exponential_backoff=True)

    def _create_output_model(self) -> Type[BaseModel]:
        """Create simplified output model"""
        
        class Task(BaseModel):
            id: int = Field(description="Task ID")
            tool_name: str = Field(description="Tool name")
            thought: str = Field(description="Task description")
            input_params: Union[
                Dict[str, str],         # String dictionary
                Dict[str, int],         # Integer dictionary
                Dict[str, float],       # Float dictionary
                Dict[str, bool],        # Boolean dictionary
                Dict[str, List[str]],   # String list dictionary
                Dict[str, List[int]],   # Integer list dictionary
                Dict[str, List[float]], # Float list dictionary
                Dict[str, Union[str, int, float, bool, List[str], List[int], List[float]]]  # Mixed type dictionary
            ] = Field(description="Input parameters with exhaustive type support")
            
            class Config:
                extra = "forbid"

        class PlannerResponse(BaseModel):
            tasks: List[Task] = Field(description="List of tasks")
            
            class Config:
                extra = "forbid"

        return PlannerResponse

    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """Build simplified pipeline"""
        output_params = get_structured_output_params()

        def format_input(inputs):
            formatted_inputs = inputs.copy()
            if "tool_descriptions" in formatted_inputs and isinstance(formatted_inputs["tool_descriptions"], list):
                formatted_inputs["tool_descriptions_formatted"] = "\n".join(formatted_inputs["tool_descriptions"])
            else:
                formatted_inputs["tool_descriptions_formatted"] = formatted_inputs.get("tool_descriptions", "")
            return formatted_inputs

        return (
            format_input |
            self.prompt |
            base_llm.with_structured_output(
                self.output_model,
                **output_params
            )
        )
