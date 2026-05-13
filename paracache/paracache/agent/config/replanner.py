from typing import Any, Type, Dict, List, Union
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langchain_core.runnables import Runnable
from paracache.agent.agent_manager import AgentManager, BaseAgentConfig
from paracache.core.structured_output_config import get_structured_output_params


# System message template, defining task planning principles and requirements for replanner
replanner_system_message_start = SystemMessagePromptTemplate.from_template(  
    """  
    You are a Strategic Task Replanning Expert. You have a “Previous Plan” containing user queries, tasks, and execution results. Now you need to add or revise tasks to ensure all required tasks are completed and a final response is produced.  
    In this stage, you should specify all the details parameters of invoking tools in the generated plans. Which means you should always generated the correct input_params in every task detail. 

    Important Guidelines:  
    1. Inherit all context from the Previous Plan, but only create new tasks moving forward. Old tasks are no longer waiting for execution.  
    2. Continue task numbering from the last task in the previous plan. Do not reuse or repeat existing task IDs.  
    3. Do not repeat already executed tasks.  
    4. Break down complex objectives into atomic, executable tasks.  
    5. Maximize parallel execution when possible.  
    6. Clearly define dependencies between tasks.  

    Available Tools:
    - You have {num_tools} tool types: {tool_descriptions}.
    - Each new task’s `tool_name` must match one of the provided tools.
    - Reference outputs only from the newly generated tasks using the format `$X.output_files$` or `$X.message$`. You may not reference outputs from previous tasks directly.
    - If necessary, you can use specific values instead of referencing older task outputs; however, ensure that all references align with the results of the current task execution only.
    - For file processing: If a tool doesn't explicitly state it accepts multiple files as input, you must call the tool separately for each individual file rather than passing multiple files as a group.  

    
    Planning Logic:  
    - If you can achieve a final answer by adding or modifying tasks, do so.  
    - If more information or corrections are needed, create tasks accordingly.  
    - When ready, produce a revised plan leading to an answer.  
    - The next execution phase will start at the new tasks; earlier tasks are considered complete for referencing.  

    Please ensure that the plan only includes tasks that utilize existing tools.  
    If there are no suitable tools available for a specific action outlined in the user's query, do not create a plan that includes non-existent tools.  
    All tasks must correspond to the tools listed in the available tools section.  
    Prioritize clarity and correctness in task creation to ensure that each task is feasible for execution.  

"""  
)  

replanner_system_message_end = SystemMessagePromptTemplate.from_template(  
    """
    If the replan start from id 3, a successful plan output example should be like:
    {{  
    "tasks": [  
        {{  
        "id": 3,  
        "thought": "Blend the two images 'exampleImage1.jpg' and 'exampleImage2.png' to create a composite image.",  
        "tool_name": "blend_images",  
        "input_params": {{  
            "baseImage": [  
            "exampleImage1.jpg"  
            ],  
            "overlayImage": [  
            "exampleImage2.png"  
            ]  
        }}  
        }},  
        {{  
        "id": 4,  
        "thought": "Convert the blended image into a PDF format.",  
        "tool_name": "img_pdf",  
        "input_params": {{  
            "fileInput": [  
            "$3.output_files$"  
            ],  
            "other input param1 ": "param1 value",  
            "other input param2 ": "param2 value",  
            "other input param3 ": "param3 value",  
        }}  
        }}  
    ]  
    }}  
     
    1. Your answer must follow the schema exactly.  
    2. The Task ID should start at {new_task_id}.  
"""  
)  


# Integrated prompt template
replanner_prompt_template = ChatPromptTemplate.from_messages(  
    [  
        replanner_system_message_start,   
        MessagesPlaceholder(variable_name="history_placeholder"),  
        replanner_system_message_end  
    ]  
)  

@AgentManager.register_agent('replanner')  
class ReplannerConfig(BaseAgentConfig):  
    """
    Agent configuration for task replanner.

    Provides specialized configuration and pipeline construction for task replanning.
    """

    def __init__(self):
        """
        Initialize task replanner configuration.

        Set up prompt template and output model.
        """
        super().__init__()  # Call parent class initialization method
        self.prompt = replanner_prompt_template
        self.output_model = self._create_output_model()

        # Set specific retry configuration for replanner
        # Replanner handles complex replanning tasks, needs more retry attempts
        self.set_retry_config(max_retries=4, retry_delay_base=0.8, use_exponential_backoff=True)

    def _create_output_model(self) -> Type[BaseModel]:
        """
        Create output model for task replanning, compliant with OpenAI JSON Schema format.

        Returns:
            Type[BaseModel]: Structured output model.
        """
        class Task(BaseModel):
            """
            A single task information in the replanning procedure.
            """
            id: int = Field(
                description="Unique integer identifier for the task. Do NOT use repeated id."
            )
            tool_name: str = Field(
                description="Specific tool to be used for this task"
            )
            thought: str = Field(
                description="Detailed task objective and purpose"
            )
            input_params: Union[
                Dict[str, str],         # String dictionary
                Dict[str, int],         # Integer dictionary
                Dict[str, float],       # Float dictionary
                Dict[str, bool],        # Boolean dictionary
                Dict[str, List[str]],   # String list dictionary
                Dict[str, List[int]],   # Integer list dictionary
                Dict[str, List[float]], # Float list dictionary
                Dict[str, Union[str, int, float, bool, List[str], List[int], List[float]]]  # Mixed type dictionary
            ] = Field(
                description=(
                    "Input parameters for the tool call. "
                    "When referencing outputs from previous tasks, the placeholder must be enclosed with the special '$' symbol. "
                    "For example, use '$X.output_files$' to reference a previous task output. "
                    "Only 'output_files' or 'message' keys are allowed along with other fixed parameters. "
                    "Can be a single value, list, or dictionary with various supported types."
                )
            )

            class Config:
                # Disable extra attributes to comply with OpenAI requirements
                extra = "forbid"

        class ReplannerResponse(BaseModel):
            """
            The output from replanner, contain a list of tasks of replan results.
            """
            tasks: List[Task] = Field(
                description="List of tasks to be executed, following the Task Structure Guidelines"
            )

            class Config:
                # Disable extra attributes to comply with OpenAI requirements
                extra = "forbid"

        return ReplannerResponse

    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """
        Build Agent pipeline for task replanning, using configurable structured output method.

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