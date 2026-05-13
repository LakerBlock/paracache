from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from typing import List, Dict, Any

from paracache.core.config import get_config
from paracache.core.structured_output_config import get_structured_output_params

# Output model
class TrajectoryEvaluationResult(BaseModel):
    """Trajectory evaluation result"""
    score: bool = Field(description="True if trajectory succeeds, false if it fails")
    reasoning: str = Field(description="Brief explanation of the decision")
    
    class Config:
        extra = "forbid"

# Chat template - with reference
TEMPLATE_WITH_REFERENCE = ChatPromptTemplate.from_messages([
    ("system", """You are an expert evaluator. Determine if the agent's trajectory successfully completes the user's request.

Evaluation Rules:
- File naming variations are IRRELEVANT (example1.pdf vs output.pdf)
- Intermediate errors are ACCEPTABLE if ultimately resolved
- Focus on END RESULT, not execution smoothness
- Success = User's goal achieved, regardless of path taken

Compare the agent's trajectory against the reference trajectory to determine success."""),
    ("user", "Agent Trajectory:\n{agent_trajectory}\n\nReference Trajectory:\n{reference_trajectory}")
])

# Chat template - without reference
TEMPLATE_WITHOUT_REFERENCE = ChatPromptTemplate.from_messages([
    ("system", """You are an expert evaluator. Determine if the agent's trajectory successfully completes the user's request.

Evaluation Rules:
- File naming variations are IRRELEVANT (example1.pdf vs output.pdf)
- Intermediate errors are ACCEPTABLE if ultimately resolved
- Focus on END RESULT, not execution smoothness
- Success = User's goal achieved, regardless of path taken

Evaluate based on the agent's trajectory alone."""),
    ("user", "Agent Trajectory:\n{agent_trajectory}")
])

# LLM instance
MODEL_NAME = "gpt-4.1-mini-2025-04-14"
judge_llm = ChatOpenAI(
    model_name=MODEL_NAME,
    openai_api_base=get_config("llm.openai_api_base"),
    openai_api_key=get_config("llm.openai_api_key"),
    temperature=get_config("llm.temperature"),
    max_retries=get_config("llm.max_retries"),
    timeout=get_config("llm.timeout"),
)

# Get structured output parameters
output_params = get_structured_output_params()

# Build pipeline - with reference
evaluator_with_reference = (
    TEMPLATE_WITH_REFERENCE | 
    judge_llm.with_structured_output(TrajectoryEvaluationResult, **output_params)
)

# Build pipeline - without reference
evaluator_without_reference = (
    TEMPLATE_WITHOUT_REFERENCE | 
    judge_llm.with_structured_output(TrajectoryEvaluationResult, **output_params)
)


# Evaluation function - with reference
def trajectory_evaluator_with_reference(outputs: List[Dict[str, Any]], reference_outputs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluate trajectory (with reference)"""
    try:
        result = evaluator_with_reference.invoke({
            "agent_trajectory": outputs,
            "reference_trajectory": reference_outputs
        })
        
        return result.model_dump()
    except Exception as e:
        print(f"Warning: Trajectory evaluation failed: {e}")
        return {
            "score": False,
            "reasoning": f"Evaluation failed: {str(e)[:100]}..."
        }

# Evaluation function - without reference
def trajectory_evaluator_without_reference(outputs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Evaluate trajectory (without reference)"""
    try:
        
        result = evaluator_without_reference.invoke({
            "agent_trajectory": outputs
        })
        
        return result.model_dump()
    except Exception as e:
        print(f"Warning: Trajectory evaluation failed: {e}")
        return {
            "score": False,
            "reasoning": f"Evaluation failed: {str(e)[:100]}..."
        }
