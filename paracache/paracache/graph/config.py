from paracache.utils.network import get_user_url
from paracache.core.config import get_config

USER_URL = get_user_url()

# executor node
EXECUTOR_MAX_LOOP = get_config("langgraph.executor_node.max_loop")
EXECUTOR_SLEEP_TIME = get_config("langgraph.executor_node.sleep_time")
EXECUTOR_FAILURE_WAIT_TIME = get_config("langgraph.executor_node.failure_wait_time")
EXECUTOR_TOTAL_TIME = get_config("langgraph.executor_node.total_time")

# retriever node
RETRIEVER_TOOLS_TOP_K = get_config("langgraph.retriever_node.top_k")
# RETRIEVER_TOOLS_TOP_K = 1