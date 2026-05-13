import csv
import json
import logging
import os
import tempfile
import time
import uuid
import zipfile
from typing import Dict, List, Literal, Optional, Tuple

import httpx
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

from eval.graph.utils import create_database_conversation
from eval.judge.llm_judge import (trajectory_evaluator_with_reference,
                                  trajectory_evaluator_without_reference)
from paracache.core.config import get_config
# from langgraph.prebuilt import create_react_agent
from paracache.graph.baseline.react.modified_react_model import \
    create_react_agent
from paracache.graph.callback import LLMCallback, ToolCallBack
from paracache.graph.config import USER_URL
from paracache.tool_system.tool_warehouse import load_tools
from paracache.utils.network import get_user_url
from paracache.utils.user_uid import get_user_uid, set_user_uid

# Dynamic environment variable reading functions to avoid timing issues during module import
def get_use_backend() -> bool:
    """Dynamically get backend setting"""
    return os.getenv('USE_BACKEND', 'False').lower() == 'true'

def get_use_parallel_function_calling() -> bool:
    """Dynamically get parallel setting"""
    return os.getenv('USE_PARALLEL_FUNCTION_CALLING', 'False').lower() == 'true'

TSET_INPUT_FILE_DIR = "eval/database/input_files"
OUTPUT_FILE = 'eval/result/react_result.csv'

MODEL_NAME = get_config("llm.model_name")
API_KEY = get_config("llm.openai_api_key")
API_BASE = get_config("llm.openai_api_base")
TEMPERATURE = get_config("llm.temperature")
MAX_RETRIES = get_config("llm.max_retries")
TIMEOUT = get_config("llm.timeout")


# Set logging format
logging.basicConfig(
    format='%(asctime)s %(levelname)s %(filename)s:%(lineno)d - %(message)s'
)

logger = logging.getLogger('react_pipeline')

class React:

    def __init__(self):

        self.memory_saver = MemorySaver()
        
        self.config = {
            "recursion_limit": get_config("langgraph.recursion_limit", 20),
            "configurable": {"thread_id": uuid.uuid4()},
            "callbacks":[ToolCallBack(), LLMCallback()]
        }
        
        self.llm = ChatOpenAI(
            model_name=MODEL_NAME,
            openai_api_base=API_BASE,
            openai_api_key=API_KEY,
            temperature=TEMPERATURE,
            model_kwargs={"parallel_tool_calls": get_use_parallel_function_calling()},
        )
        
        self.structure_model = ChatOpenAI(
            model_name=MODEL_NAME,
            openai_api_base=API_BASE,
            openai_api_key=API_KEY,
            temperature=TEMPERATURE,
        ) 

    def process_input(self, input_dict: dict) -> Tuple[str, List]:
        """Process user input and upload files.

        This method is used to create user session, upload input files, and retrieve user session information.

        Args:
            input_dict (dict): State information containing uploaded files and user query, example:
                {
                    "upload_files": ["path/to/file1.txt", "path/to/file2.txt"],
                    "user_query": "What tools should I use?",
                    "target_tool_names": ["tool1", "tool2"]
                }

        Returns:
            Tuple[str, List]: Returns tuple containing user input and loaded tools.
            user_input: Updated user query.
            tools: List of loaded tools.

        Raises:
            RuntimeError: Raised when session creation or file upload fails.
        """

        user_url = USER_URL

        # Use single httpx.Client to handle all requests
        try:
            with httpx.Client(timeout=30) as client:
                # Create new user session
                response = client.post(f"{user_url}/create_session")
                response.raise_for_status()  # Ensure request success
                uid = response.json().get("uid")
                set_user_uid(uid=uid)
                logger.info(f"Session created with uid: {uid}.")

                # Upload files
                upload_files = input_dict.get("upload_files", [])
                for upload_file in upload_files:
                    try:
                        with open(upload_file, "rb") as file:  # Open each file individually for upload
                            files = {"file": file}
                            params = {"uid": uid}
                            response = client.post(
                                f"{user_url}/upload", files=files, params=params
                            )
                            response.raise_for_status()  # Ensure request success
                            logger.info(
                                f"File '{upload_file}' uploaded successfully: {response.json()}."
                            )
                    except (IOError, httpx.RequestError) as e:
                        logger.error(
                            f"Failed to upload file '{upload_file}': {e}"
                        )  # Log upload failure error information
                        continue  # Continue uploading next file

                # Get user session information
                session_info = client.get(f"{user_url}/user_session_info/{uid}")
                session_info.raise_for_status()  # Ensure request success
                file_map = session_info.json().get("file_map", {})
                logger.info(
                    f"Session info retrieved: {session_info.json()}"
                )  # Log session information

        except httpx.RequestError as e:
            logger.error(f"Failed to process session operations: {e}")
            raise RuntimeError("Failed to process session operations.")  # Raise exception for caller to handle

        # Extract uploaded file names
        session_files = list(set(file_map.keys()))  # Deduplicate, keep only file names

        user_input = input_dict.get("user_query", "")
        if session_files:  # Check if session_files is not empty
            files_description = f" Input files include: {', '.join(session_files)}."  # Generate file description string
            user_input += files_description

        # step 2: load the relevant tools
        tool_names = input_dict.get("target_tool_names", [])
        tools = load_tools(tool_names=tool_names)

        return user_input, tools

    def run_agent(self, user_input, tools, output_folder_path=None):
        class FinalResponse(BaseModel):  
            """
            The final response of the entire task execution.
            Use it when all the user's requirements are meeted.
            Including the response message and the output files if needed. 
            """  
            response: str = Field(description="The final response.")  
            output_files: Optional[List[str]] = Field(  
                default=None,   
                description="Optional list of file names produced or output by the final response."  
            )  
       
        self.react_agent = create_react_agent(
            model=self.llm, tools=tools, checkpointer=self.memory_saver, 
            response_format = FinalResponse, structure_output_model= self.structure_model
            ) 
        
        
        
        try:
            # Call agent to get agent state
            agent_state = self.react_agent.invoke(
                {"messages": [{"role": "user", "content": user_input}]}, config=self.config
            )

            # Get structured response
            final_message = agent_state["structured_response"].model_dump()
            logger.info(final_message)

            if final_message.get('output_files') and output_folder_path:
                user_url = USER_URL
                uid = get_user_uid()

                # Create httpx client and get result files
                with httpx.Client(timeout = 300) as client:  # Use with statement to manage client
                    response = client.post(
                        f"{user_url}/result",
                        json={"uid": uid, "filenames": final_message['output_files']}
                    )
                    response.raise_for_status()  # Ensure request success
                    logger.info(f"Successfully got result file, header is {response.headers}")

                    # Write returned byte content to local file
                    zip_path = os.path.join(output_folder_path, 'results.zip')
                    with open(zip_path, 'wb') as f:
                        f.write(response.content)

                    # Extract files and delete compressed file
                    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                        zip_ref.extractall(output_folder_path)

                    os.remove(zip_path)  # Delete compressed file
                    
                    
            
        except Exception as e:
            logger.error(f"Unable to finish the react agent run normally for error {e}.")
        
        finally:
            user_url = USER_URL
            uid = get_user_uid()
            
            try:
                with httpx.Client(timeout = 30) as client:
                    response_end = client.post(f"{user_url}/end_session", params={"uid": uid})
                    response_end.raise_for_status()  # Ensure request success
                    logger.info("The session at backend ended successfully.")
            except httpx.RequestError as e:
                raise Exception(f"Failed to end session for user {uid}, error: {e}")
        

    def eval_single(self,task_id: str = None, example_conversation: Dict = None, difficulty: Literal["easy", "min", "hard"] = "easy"):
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
        column_names = ['uid', 'eval_result', 'end_to_end_time']  # Initial column name list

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
            state = self.react_agent.get_state(config=self.config).values
            # print(state)
            messages = state.get('messages', [])
            # for message in messages:
            #     message.pretty_print()
            
            def trajectory_evaluator(outputs, reference_outputs=None):
                if reference_outputs:
                    return trajectory_evaluator_with_reference(
                        outputs=outputs, reference_outputs=reference_outputs
                    )
                else:
                    return trajectory_evaluator_without_reference(outputs=outputs)

            eval_output = trajectory_evaluator(
                outputs=messages, reference_outputs=example_conversation
            )

            logger.info(f"The detail of the evaluation is {eval_output}")
            # Get evaluation result
            result = eval_output.get("score")


        except Exception as e:
            logger.error("Fail to get state dict for the run:", str(e))
            result = False

        return result

    def eval(self, task_id: str = None, example_conversation: Dict = None, difficulty: Literal["easy", "min", "hard"] = "easy", num_evaluations: int = 3):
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
        column_names = ['uid', 'eval_result', 'end_to_end_time']  # Initial column name list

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
        # output_file_name = f"{OUTPUT_FILE.split('.')[0]}_{difficulty}.csv"
        use_backend = get_use_backend()
        use_parallel = get_use_parallel_function_calling()
        stem = OUTPUT_FILE[:-4].replace('_result', '_parallel_result') if use_parallel else OUTPUT_FILE[:-4]
        output_file_name = f"{stem}_{difficulty}{'_backend' if use_backend else ''}.csv"

        # Write results to CSV file
        try:
            with open(output_file_name, mode='a', newline='', encoding='utf-8') as csv_file:
                csv_writer = csv.writer(csv_file)
                
                # Check if it's a new file, write column names
                if csv_file.tell() == 0:  # Check if file pointer is at the beginning (i.e., file is empty)
                    csv_writer.writerow(column_names)  # Write header row

                # Write one row of data: uid (task_id), evaluation result, merged statistics
                row = [task_id, final_result, self.end_to_end_time] + [merged_stats.get(col, '') for col in column_names[3:]]  # Get values starting from the third column
                csv_writer.writerow(row)
        except Exception as e:
            logger.error("Error writing to CSV file:", str(e))
            return "false"

    def full_test_run(self, data):
        # Validate input data
        if data is None:
            raise ValueError("Test data cannot be None")

        user_query = data.get("request_content")
        if user_query is None:
            raise ValueError("request_content cannot be None in test data")

        target_tool_names = data.get("used_tools")
        input_file_names = data.get("required_input_file_names")
        if input_file_names is None:
            input_file_names = []

        upload_files = [
            f"{TSET_INPUT_FILE_DIR}/{file_name}" for file_name in input_file_names
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            input_dict = {
                "upload_files": upload_files,
                "user_query": user_query,
                "target_tool_names": target_tool_names,
                "output_folder_path": temp_dir  # Add temporary directory to input data
            }
            
            start_time = time.perf_counter()
            
            user_input, tools = self.process_input(input_dict)        

            self.run_agent(user_input=user_input,tools= tools, output_folder_path = temp_dir)

            end_time = time.perf_counter()

        self.end_to_end_time = end_time - start_time

        uid = data.get("uid")
        difficulty = data.get("difficulty")

        example_conversation = create_database_conversation(data)

        self.eval(task_id= uid,example_conversation=example_conversation, difficulty= difficulty)


def test_run():

    graph = React()

    with tempfile.TemporaryDirectory() as temp_dir:
        input_data = {
            "upload_files": [
                "eval/database/input_files/example1.pdf",
                "eval/database/input_files/example2.pdf",
            ],
            "user_query": "I want to rotate these two PDFs each by 90 degrees. Then merge these two rotated PDFs into one.",
            "target_tool_names": ["rotate_pdf", "merge_pdfs"],
            "output_folder_path": temp_dir  # Add temporary directory to input data
        }

        try:
            user_input, tools = graph.process_input(input_data)        
            graph.run_agent(user_input=user_input,tools= tools, output_folder_path= temp_dir)

        finally:
            with httpx.Client(timeout = 30) as client:
                response = client.post(f"{get_user_url()}/clean_cluster")
                response.raise_for_status()  # Ensure request success

    # Get state information (inside function)
    state = graph.react_agent.get_state(config=graph.config).values
    messages = state.get('messages', [])
    # for message in messages:
    #     message.pretty_print()


if __name__ == "__main__":
    
    from paracache.core.logging import setup_logging
    setup_logging(log_level = 'info')
    
    # test_run()
    # exit()

    react_agent = React()
    
    # File path
    file_path = 'eval/database/data/structured_output_async.json'

    # Read JSON file
    with open(file_path, 'r') as file:
        data = json.load(file)

    # Get the last element of the outermost list
    last_element = data[-1]

    # Output the last element
    # print(last_element)

    test_record = last_element

    try:
        react_agent.full_test_run(data=test_record)

    finally:
        with httpx.Client(timeout = 30) as client:
            response = client.post(f"{get_user_url()}/clean_cluster")
            response.raise_for_status()  # Ensure request success

