import importlib
import pkgutil
import time
from typing import Any, Dict, List, Optional, Type

from langchain_core.runnables import Runnable
from langchain_core.callbacks import BaseCallbackHandler
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, ValidationError

from paracache.core.config import get_config
from paracache.core.logging import get_logger


class AgentManager:
    """
    Agent manager providing unified interface for agent configuration, creation and management.

    Supports dynamic registration and flexible configuration of different agent types.
    """

    # Store registered agent configuration classes
    _registry: Dict[str, Type['BaseAgentConfig']] = {}

    @classmethod
    def load_agent_configs(cls, base_package: str = 'paracache.agent.config'):
        """
        Automatically load all agent configurations under specified package.

        Args:
            base_package (str): Base package path containing agent configurations.
        """
        try:
            # Dynamically import all modules under package
            package = importlib.import_module(base_package)

            # Iterate through all modules under package
            for _, name, _ in pkgutil.iter_modules(package.__path__):
                try:
                    # Dynamically import module
                    importlib.import_module(f'{base_package}.{name}')
                except ImportError as e:
                    print(f"Error importing {name}: {e}")
        except ImportError as e:
            print(f"Failed to load agent configs: {e}")


    def __init__(self, agent_type: str):
        """
        Initialize Agent manager.

        Args:
            agent_type (str): Agent type identifier to create.

        Raises:
            ValueError: If agent type is not registered.
        """
        if not self._registry:
            self.load_agent_configs()

        self.logger = get_logger(self.__class__.__name__)
        self.agent_type = agent_type

        # Validate if agent type is registered
        if agent_type not in self._registry:
            raise ValueError(f"No agent configuration registered for type: {agent_type}")

        # Instantiate agent configuration
        self.agent_config = self._registry[agent_type]()

        # Create base language model
        self.base_llm = self._create_base_llm()

        # Create agent pipeline
        self.pipeline = self._build_pipeline()
    
    @classmethod
    def register_agent(cls, agent_type: str):
        """
        Decorator for registering agent configurations.

        Args:
            agent_type (str): Agent type identifier.

        Returns:
            Callable: Decorator function.

        Example:
            >>> @AgentManager.register_agent('tool_description_enhancer')
            >>> class ToolDescriptionEnhancerConfig(BaseAgentConfig):
            ...     pass
        """
        def decorator(config_class: Type['BaseAgentConfig']):
            cls._registry[agent_type] = config_class
            return config_class
        return decorator

    def _create_base_llm(self) -> ChatOpenAI:
        """
        Create base language model according to configuration.

        Returns:
            ChatOpenAI: Configured language model instance.

        Raises:
            RuntimeError: If LLM configuration loading fails.
        """
        try:
            llm_config = get_config("llm")

            return ChatOpenAI(
                model_name=llm_config.get("model_name"),
                openai_api_base=llm_config.get("openai_api_base"),
                openai_api_key=llm_config.get("openai_api_key"),
                temperature=llm_config.get("temperature"),
                max_retries = llm_config.get("max_retries", 10),
                timeout = llm_config.get("timeout", 5),
            )
        except Exception as e:
            self.logger.error(f"Failed to create base LLM: {e}")
            raise RuntimeError(f"LLM configuration error for {self.agent_type}")
    
    def _build_pipeline(self) -> Runnable:
        """
        Build agent pipeline.

        Returns:
            Runnable: Configured agent pipeline.

        Raises:
            RuntimeError: If pipeline construction fails.
        """
        try:
            return self.agent_config.build_pipeline(self.base_llm)
        except Exception as e:
            self.logger.error(f"Failed to build agent pipeline: {e}")
            raise RuntimeError(f"Pipeline construction error for {self.agent_type}")

    def invoke(self, input_data: Dict[str, Any], config: Optional[Dict[str, Any]] = None, max_retries: Optional[int] = None) -> Any:
        """
        Invoke agent to process input data with retry mechanism for structured output failures.

        Args:
            input_data (Dict[str, Any]): Input data.
            config (Optional[Dict[str, Any]]): Configuration parameters.
            max_retries (Optional[int]): Maximum retry attempts, uses agent_config setting if None.

        Returns:
            Agent processed result.

        Raises:
            RuntimeError: If all retries fail.
        """
        # Use passed retry count, otherwise use default from configuration
        effective_max_retries = max_retries if max_retries is not None else getattr(self.agent_config, 'max_retries', 3)
        last_exception = None

        for attempt in range(effective_max_retries + 1):  # +1 because first attempt doesn't count as retry
            try:
                result = self.pipeline.invoke(input=input_data, config=config)

                # If successful result obtained, return directly
                if result is not None:
                    if attempt > 0:
                        self.logger.info(f"Agent {self.agent_type} succeeded on attempt {attempt + 1}")
                    return result

            except ValidationError as e:
                # Pydantic validation error, usually structured output format issue
                last_exception = e
                self.logger.warning(f"Agent {self.agent_type} Pydantic validation failed on attempt {attempt + 1}: {e}")
                self._log_structured_output_debug_info(e, attempt + 1)

            except Exception as e:
                # Other types of errors
                if self._is_structured_output_error(e):
                    last_exception = e
                    self.logger.warning(f"Agent {self.agent_type} structured output error on attempt {attempt + 1}: {type(e).__name__}: {e}")
                    self._log_structured_output_debug_info(e, attempt + 1)
                else:
                    # Non-structured output related errors, throw directly
                    self.logger.error(f"Agent {self.agent_type} pipeline invocation error: {type(e).__name__}: {e}")
                    raise RuntimeError(f"Failed to process input for {self.agent_type}: {e}")

            # If not the last attempt, wait briefly before retry
            if attempt < effective_max_retries:
                # Use retry delay strategy from configuration
                retry_delay_base = getattr(self.agent_config, 'retry_delay_base', 0.5)
                use_exponential_backoff = getattr(self.agent_config, 'use_exponential_backoff', True)

                if use_exponential_backoff:
                    retry_delay = retry_delay_base * (2 ** attempt)  # Exponential backoff
                else:
                    retry_delay = retry_delay_base  # Fixed delay

                self.logger.info(f"Retrying agent {self.agent_type} in {retry_delay} seconds...")
                time.sleep(retry_delay)

        # All retries failed
        self.logger.error(f"Agent {self.agent_type} failed after {effective_max_retries + 1} attempts.")
        self.logger.error(f"Final error type: {type(last_exception).__name__}")
        self.logger.error(f"Final error message: {last_exception}")

        # Provide some possible solution suggestions
        self._log_retry_failure_suggestions(last_exception, effective_max_retries + 1)

        raise RuntimeError(f"Failed to process input for {self.agent_type} after {effective_max_retries + 1} attempts: {last_exception}")

    def _is_structured_output_error(self, exception: Exception) -> bool:
        """
        Determine if exception is related to structured output.

        Args:
            exception (Exception): Exception to check.

        Returns:
            bool: Returns True if it's a structured output related error.
        """
        error_message = str(exception).lower()
        exception_type = type(exception).__name__.lower()

        # Common structured output related error keywords
        structured_output_keywords = [
            'function_calling',
            'structured output',
            'json schema',
            'invalid json',
            'parsing error',
            'schema validation',
            'function call',
            'tool call',
            'pydantic',
            'validation error',
            'model_dump',
            'field required',
            'extra fields not permitted',
            'invalid literal',
            'type_error',
            'value_error',
            'missing required field',
            'unexpected field',
            'json decode',
            'malformed json',
            'schema mismatch',
            'output parsing',
            'format error',
            'serialization error',
            'deserialization error'
        ]

        # Check exception types
        structured_output_exception_types = [
            'validationerror',
            'jsondecodeerror',
            'typeerror',
            'valueerror',
            'keyerror'
        ]

        # Check keywords in error message
        message_match = any(keyword in error_message for keyword in structured_output_keywords)

        # Check exception type
        type_match = any(exc_type in exception_type for exc_type in structured_output_exception_types)

        return message_match or type_match

    def _log_structured_output_debug_info(self, exception: Exception, attempt: int) -> None:
        """
        Log debug information for structured output errors.

        Args:
            exception (Exception): Exception that occurred.
            attempt (int): Current retry attempt number.
        """
        try:
            self.logger.debug(f"Structured output error details for {self.agent_type} (attempt {attempt}):")
            self.logger.debug(f"  Exception type: {type(exception).__name__}")
            self.logger.debug(f"  Exception message: {str(exception)}")

            # If it's ValidationError, log more detailed information
            if hasattr(exception, 'errors'):
                self.logger.debug(f"  Validation errors: {exception.errors()}")

            # Log current structured output configuration
            from paracache.core.structured_output_config import get_structured_output_params
            params = get_structured_output_params()
            self.logger.debug(f"  Current structured output config: {params}")

        except Exception as debug_error:
            self.logger.warning(f"Failed to log debug info: {debug_error}")

    def _log_retry_failure_suggestions(self, exception: Exception, total_attempts: int) -> None:
        """
        Log suggestions after retry failures.

        Args:
            exception (Exception): Exception from last failure.
            total_attempts (int): Total number of attempts.
        """
        try:
            self.logger.info("Suggestions for resolving structured output failures:")

            # Provide different suggestions based on exception type
            if "ValidationError" in str(type(exception)):
                self.logger.info("  - Check if the output schema matches the expected format")
                self.logger.info("  - Verify that all required fields are present in the model")
                self.logger.info("  - Consider simplifying the output schema")

            elif "json" in str(exception).lower():
                self.logger.info("  - The LLM may be producing malformed JSON")
                self.logger.info("  - Consider using function_calling method instead of json_schema")
                self.logger.info("  - Check if the prompt is clear about output format requirements")

            elif "timeout" in str(exception).lower():
                self.logger.info("  - Consider increasing the LLM timeout setting")
                self.logger.info("  - The model may need more time for complex structured outputs")

            else:
                self.logger.info("  - Try increasing max_retries in agent configuration")
                self.logger.info("  - Consider switching structured output method (json_schema <-> function_calling)")
                self.logger.info("  - Review the prompt template for clarity")
                self.logger.info("  - Check if the model supports the current structured output method")

            self.logger.info(f"  - Total attempts made: {total_attempts}")
            self.logger.info(f"  - Agent type: {self.agent_type}")

        except Exception as suggestion_error:
            self.logger.warning(f"Failed to log suggestions: {suggestion_error}")

class BaseAgentConfig:
    """
    Abstract base class for agent configuration, defining standard interface for agent configurations.
    """

    def __init__(self):
        """Initialize agent configuration."""
        # Default retry configuration
        self.max_retries = 3
        self.retry_delay_base = 0.5  # Base delay time (seconds)
        self.use_exponential_backoff = True  # Whether to use exponential backoff

    def build_pipeline(self, base_llm: ChatOpenAI) -> Runnable:
        """
        Build agent pipeline based on base language model.

        Args:
            base_llm (ChatOpenAI): Base language model.

        Returns:
            Runnable: Built agent pipeline.

        Raises:
            NotImplementedError: Subclasses must implement this method.
        """
        raise NotImplementedError("Subclasses must implement build_pipeline method")

    def set_retry_config(self, max_retries: int = 3, retry_delay_base: float = 0.5, use_exponential_backoff: bool = True):
        """
        Set retry configuration.

        Args:
            max_retries (int): Maximum retry attempts.
            retry_delay_base (float): Base delay time (seconds).
            use_exponential_backoff (bool): Whether to use exponential backoff.
        """
        self.max_retries = max_retries
        self.retry_delay_base = retry_delay_base
        self.use_exponential_backoff = use_exponential_backoff