from langgraph.graph import END, START, StateGraph  
from paracache.graph.edge import should_replan  
from paracache.graph.node import (analyst_node, executor_node,  
                                  input_process_node, output_node,  
                                  planner_node, replanner_node, retriever_node)  
from paracache.graph.state import SystemState  
from paracache.core.config import get_config


class ParaCacheGraph:  
    """ParaCacheGraph class for building state graphs that handle PDF merging and conversion workflows.

    This class allows users to upload files, input queries, and specify output folder paths for final workflow processing.

    Attributes:
        workflow (StateGraph): State graph object for managing workflows.
        config (dict): Configuration options containing recursion limits.

    Methods:
        run(input_data): Execute workflow and process input data.

    Example:  
        >>> graph = ParaCacheGraph()  
        >>> input_data = {  
        ...     "user_query": "Merge and rotate files.",  
        ...     "upload_files": [],  # Optional parameter, defaults to empty
        ...     "output_folder_path": ""  # Optional parameter, defaults to empty
        ... }  
        >>> graph.run(input_data)  
    """  
    def __init__(self):  
        """Initialize ParaCacheGraph instance, build workflow nodes and edges."""
        self.workflow = StateGraph(SystemState)  
        self._initialize_graph()  

        self.config = {"recursion_limit": get_config("langgraph.recursion_limit", 20)}  

    def _initialize_graph(self):  
        """Initialize workflow nodes and edges."""
        # Add nodes
        self.workflow.add_node("input_process_node", input_process_node)  
        self.workflow.add_node("retriever_node", retriever_node)  
        self.workflow.add_node("planner_node", planner_node)  
        self.workflow.add_node("executor_node", executor_node)  
        self.workflow.add_node("analyst_node", analyst_node)  
        self.workflow.add_node("replanner_node", replanner_node)  
        self.workflow.add_node("output_node", output_node)  

        # Add edges
        self.workflow.add_edge(START, "input_process_node")  
        self.workflow.add_edge("input_process_node", "retriever_node")  
        self.workflow.add_conditional_edges("retriever_node", should_replan, ["replanner_node", "planner_node"])  
        self.workflow.add_edge("planner_node", "executor_node")  
        self.workflow.add_edge("replanner_node", "executor_node")  
        self.workflow.add_edge("executor_node", "analyst_node")  
        self.workflow.add_edge("output_node", END)  

    def run(self, input_data):  
        """Execute workflow and process user input data.

        Args:
            input_data (dict): User input data including query, uploaded files and output folder path.
                - "user_query" (str): User's query information, must be provided.
                - "upload_files" (list): Uploaded file paths, defaults to empty list.
                - "output_folder_path" (str): Output folder path, defaults to empty string.

        Raises:
            ValueError: If "user_query" in input data is not provided.
        """
        # Check if input data is None or does not contain required parameters
        if input_data is None:
            raise ValueError("input_data cannot be None.")
        if not isinstance(input_data, dict):
            raise ValueError("input_data must be a dictionary.")
        if "user_query" not in input_data:
            raise ValueError("input_data must contain 'user_query'.")
        if input_data["user_query"] is None:
            raise ValueError("user_query cannot be None.")

        # Default value handling
        upload_files = input_data.get("upload_files", [])
        output_folder_path = input_data.get("output_folder_path", "")

        # Compile workflow
        app = self.workflow.compile()  

        # Prepare input data
        app_input = {  
            "upload_files": upload_files,  
            "user_query": input_data["user_query"],  
            "output_folder_path": output_folder_path,  
        }  

        # Process input data
        for event in app.stream(input=app_input, config=self.config, stream_mode="updates"):  
            # Iterate through each node and value pair in the event
            for node, values in event.items():  
                # Print node name
                print(f"Receiving update from node: '{node}'")  
                # Print node's related values
                print(values)  
                print("\n\n")  

# Example usage
# graph = ParaCacheGraph()  
# input_data = {  
#     "user_query": "I want to merge these two pdf into one pdf and rotate it by 90 degrees.",  
#     "upload_files": [],  # Optional parameter
#     "output_folder_path": "",  # Optional parameter
# }  
# graph.run(input_data)  