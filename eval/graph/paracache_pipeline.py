import csv
import json
import logging
import os
import tempfile
import time
import uuid
from typing import Dict, Literal

import httpx
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from paracache.graph.config import USER_URL
from eval.graph.utils import (create_database_conversation,
                              create_paracache_conversation)
from eval.judge.llm_judge import (trajectory_evaluator_with_reference,
                                  trajectory_evaluator_without_reference)
from paracache.core.config import get_config
from paracache.graph.callback import LLMCallback, ToolCallBack
from paracache.graph.edge import should_replan
from paracache.graph.node import (eval_analyst_node, eval_retriever_node,
                                  executor_node, input_process_node,
                                  output_node, planner_node, replanner_node)
from paracache.graph.state import SystemState
from paracache.utils.network import get_user_url

TSET_INPUT_FILE_DIR = "eval/database/input_files"
OUTPUT_FILE = "eval/result/paracache_result.csv"
def get_use_backend() -> bool:
    """Dynamically get backend setting"""
    return os.getenv('USE_BACKEND', 'False').lower() == 'true'


logger = logging.getLogger('paracache_pipeline')


class ParaCacheGraph:
    """ParaCacheGraph class for building state graphs that handle PDF merging and conversion workflows.

    This class allows users to upload files, input queries, and specify output folder paths for workflow processing.

    Attributes:
        workflow (StateGraph): State graph object for managing workflows.
        config (dict): Configuration options including recursion limits.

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
        self.checkpoint = InMemorySaver()
        self.config = {
            "recursion_limit": get_config("langgraph.recursion_limit", 20),
            "configurable": {"thread_id": uuid.uuid4()},
            "callbacks": [ToolCallBack(), LLMCallback()],
        }
        self.end_to_end_time = 0

    def _initialize_graph(self):
        """Initialize workflow nodes and edges."""
        # Add nodes
        self.workflow.add_node("input_process_node", input_process_node)
        self.workflow.add_node("retriever_node", eval_retriever_node)
        self.workflow.add_node("planner_node", planner_node)
        self.workflow.add_node("executor_node", executor_node)
        self.workflow.add_node("analyst_node", eval_analyst_node)
        self.workflow.add_node("replanner_node", replanner_node)
        self.workflow.add_node("output_node", output_node)

        # Add edges
        self.workflow.add_edge(START, "input_process_node")
        self.workflow.add_edge("input_process_node", "retriever_node")
        self.workflow.add_conditional_edges(
            "retriever_node", should_replan, ["replanner_node", "planner_node"]
        )
        self.workflow.add_edge("planner_node", "executor_node")
        self.workflow.add_edge("replanner_node", "executor_node")
        self.workflow.add_edge("executor_node", "analyst_node")
        self.workflow.add_edge("output_node", END)

    def run(self, input_data):
        """Execute workflow, process user input data.

        Args:
            input_data (dict): User input data, including query, uploaded files and output folder path.
                - "user_query" (str): User's query information, must be provided.
                - "upload_files" (list): Uploaded file paths, defaults to empty list.
                - "output_folder_path" (str): Output folder path, defaults to empty string.

        Raises:
            ValueError: If "user_query" is not provided in input data.
        """
        # Check if input data contains required parameters
        if "user_query" not in input_data:
            raise ValueError("input_data must contain 'user_query'.")

        # Compile workflow
        self.app = self.workflow.compile(checkpointer=self.checkpoint)

        start_time = time.perf_counter()
        # Process input data
        try:

            self.app.invoke(input=input_data, config=self.config)

        except Exception as e:
            logger.error(f"Unable to finish the run normally for error {e}.")

        finally:
            state = self.app.get_state(config=self.config).values
            if state.get("final_response"):
                logger.info("The final response is generated successfully.")
            else:
                if not state.get("uid"):
                    logger.warning("Fail to get uid in the state dict.")
                else:
                    uid = state.get("uid")
                    with httpx.Client(timeout = 30) as client:
                        response_end = client.post(f"{USER_URL}/end_session", params={"uid": uid})
                        response_end.raise_for_status()  # Ensure request success
                        logger.info("The session at backend ended successfully.")
            
            end_time = time.perf_counter()
            self.end_to_end_time = end_time - start_time

    def eval_single(
        self,
        task_id: str = None,
        example_conversation: Dict = None,
        difficulty: Literal["easy", "min", "hard"] = "easy",
    ):
        """Single evaluation method, process task and return result.

        The method's function is to get callback statistics and perform one evaluation.

        Args:
            task_id (str): Unique identifier of the task.
            example_conversation (Dict): Reference output of example conversation.
            difficulty (Literal["easy", "min", "hard"]): Difficulty level.

        Returns:
            bool: Execution result, returns True on success, False on failure.

        Raises:
            Exception: Possible exceptions that may be thrown.
        """
        # Initialize merged statistics dictionary and column names
        merged_stats = {}
        column_names = ["uid", "eval_result", "end_to_end_time"]  # Initial column name list

        # Iterate through each callback to get their statistics
        for callback in self.config["callbacks"]:
            # Call each callback's get_stats method
            stats = callback.get_stats()

            # Merge into merged_stats
            for key, value in stats.items():
                # Merge logic
                if key in merged_stats:
                    if isinstance(merged_stats[key], list):
                        merged_stats[key].append(value)
                    else:
                        merged_stats[key] = [merged_stats[key], value]
                else:
                    merged_stats[key] = value
                    column_names.append(key)  # Add new column name to column name list

        try:
            state = self.app.get_state(config=self.config).values

            if not state.get("final_response"):
                logger.warning("Fail to get final response in the state dict.")
                result = False
                logger.info("Because there is no final output, the result is False.")
            else:

                def trajectory_evaluator(outputs, reference_outputs=None):
                    if reference_outputs:
                        return trajectory_evaluator_with_reference(
                            outputs=outputs, reference_outputs=reference_outputs
                        )
                    else:
                        return trajectory_evaluator_without_reference(outputs=outputs)

                # Create conversation
                conversation = create_paracache_conversation(state=state)

                eval_output = trajectory_evaluator(
                    outputs=conversation, reference_outputs=example_conversation
                )
                logger.info(f"The detail of the evaluation is {eval_output}")
                # Get evaluation result
                result = eval_output.get("score")

        except Exception as e:
            logger.error("Fail to get state dict for the run:", str(e))
            result = False

        return result

    def eval(
        self,
        task_id: str = None,
        example_conversation: Dict = None,
        difficulty: Literal["easy", "min", "hard"] = "easy",
        num_evaluations: int = 3,
    ):
        """Optimized evaluation method, perform multiple evaluations and use majority voting.

        The method's function is to perform multiple evaluations, take the most frequent result as the final result, and write it to the specified CSV file.

        Args:
            task_id (str): Unique identifier of the task.
            example_conversation (Dict): Reference output of example conversation.
            difficulty (Literal["easy", "min", "hard"]): Difficulty level.
            num_evaluations (int): Number of evaluations, defaults to 3.

        Returns:
            str: Execution result, returns "true" on success, "false" on failure.

        Raises:
            Exception: Possible exceptions that may be thrown.
        """
        # Initialize merged statistics dictionary and column names
        merged_stats = {}
        column_names = ["uid", "eval_result", "end_to_end_time"]  # Initial column name list

        # Iterate through each callback to get their statistics
        for callback in self.config["callbacks"]:
            # Call each callback's get_stats method
            stats = callback.get_stats()

            # Merge into merged_stats
            for key, value in stats.items():
                # Merge logic
                if key in merged_stats:
                    if isinstance(merged_stats[key], list):
                        merged_stats[key].append(value)
                    else:
                        merged_stats[key] = [merged_stats[key], value]
                else:
                    merged_stats[key] = value
                    column_names.append(key)  # Add new column name to column name list

        # Perform multiple evaluations and collect results
        evaluation_results = []
        for i in range(num_evaluations):
            logger.info(f"Performing evaluation {i+1}/{num_evaluations} for task {task_id}")
            single_result = self.eval_single(task_id, example_conversation, difficulty)
            evaluation_results.append(single_result)
            logger.info(f"Evaluation {i+1} result: {single_result}")

        # Use majority voting to determine final result
        true_count = sum(1 for result in evaluation_results if result)
        false_count = len(evaluation_results) - true_count

        final_result = true_count > false_count
        logger.info(f"Evaluation results: {evaluation_results}")
        logger.info(f"True count: {true_count}, False count: {false_count}")
        logger.info(f"Final result (majority vote): {final_result}")
        print(f"[ Task id : {task_id} ] Evaluation results: {evaluation_results}, Final result: {final_result}")

        # Generate output filename including difficulty
        use_backend = get_use_backend()
        output_file_name = f"{OUTPUT_FILE.split('.')[0]}_{difficulty}{'_backend' if use_backend else ''}.csv"

        # Write results to CSV file
        try:
            with open(
                output_file_name, mode="a", newline="", encoding="utf-8"
            ) as csv_file:
                csv_writer = csv.writer(csv_file)

                # Check if it's a new file, write column names
                if csv_file.tell() == 0:  # Check if file pointer is at the beginning (i.e., file is empty)
                    csv_writer.writerow(column_names)  # Write header row

                # Write one row of data: uid (task_id), evaluation result, merged statistics
                row = [task_id, final_result, self.end_to_end_time] + [
                    merged_stats.get(col, "") for col in column_names[3:]
                ]  # Get values starting from the fourth column
                csv_writer.writerow(row)

        except Exception as e:
            logging.error("Error writing to CSV file:", str(e))
            return "false"

    def full_test_run(self, data):
        # Validate input data
        if data is None:
            raise ValueError("Test data cannot be None")

        input_file_names = data.get("required_input_file_names")
        if input_file_names is None:
            input_file_names = []

        upload_files = [
            f"{TSET_INPUT_FILE_DIR}/{file_name}" for file_name in input_file_names
        ]

        user_query = data.get("request_content")
        if user_query is None:
            raise ValueError("request_content cannot be None in test data")

        target_tool_names = data.get("used_tools")
        with tempfile.TemporaryDirectory() as temp_dir:
            input = {
                "upload_files": upload_files,
                "user_query": user_query,
                "target_tool_names": target_tool_names,
                "output_folder_path": temp_dir,  # Add temporary directory to input data
            }

            self.run(input_data=input)

        example_conversation = create_database_conversation(data)

        uid = data.get("uid")
        difficulty = data.get("difficulty")

        self.eval(
            task_id=uid,
            example_conversation=example_conversation,
            difficulty=difficulty,
        )


def test_run():

    graph = ParaCacheGraph()

    with tempfile.TemporaryDirectory() as temp_dir:
        input_data = {
            "upload_files": [
                "eval/database/input_files/example1.pdf",
                "eval/database/input_files/example2.pdf",
            ],
            "user_query": "I want to rotate these two PDFs each by 90 degrees. Then merge these two rotated PDFs into one.",
            "target_tool_names": ["rotate_pdf", "merge_pdfs"],
            "output_folder_path": temp_dir,  # Add temporary directory to input data
        }

        try:
            graph.run(input_data=input_data)
        finally:
            # Clean cluster
            with httpx.Client(timeout = 30) as client:
                response = client.post(f"{get_user_url()}/clean_cluster")
                response.raise_for_status()  # Ensure request success



if __name__ == "__main__":

    # test_run()
    # exit()
    from paracache.core.logging import setup_logging
    setup_logging(log_level = 'debug')
    
    graph = ParaCacheGraph()

    # File path
    file_path = "eval/database/data/test_data_local.json"

    # Read JSON file
    with open(file_path, "r") as file:
        data = json.load(file)

    # Get the last element of the outermost list
    last_element = data[0]


    test_record = last_element

    try:
        graph.full_test_run(data=test_record)

    finally:
        with httpx.Client(timeout = 30) as client:
            response = client.post(f"{get_user_url()}/clean_cluster")
            response.raise_for_status()  # Ensure request success

