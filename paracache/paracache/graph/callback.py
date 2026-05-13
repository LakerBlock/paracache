import asyncio
import time
from typing import Annotated, Any, Dict, List, Tuple
from uuid import UUID

from langchain.tools import tool
from langchain_core.callbacks import AsyncCallbackHandler, BaseCallbackHandler

from paracache.core.config import get_config
from paracache.core.logging import get_logger


COST_MAP = get_config("llm.cost_map")

class ToolCallBack(AsyncCallbackHandler):
    """Thread-safe statistics for *any* LangChain tool."""

    def __init__(self) -> None:
        # internal
        self._starts: Dict[UUID, float] = {}  # run_id -> start time
        self._all_intervals: List[Tuple[float, float]] = []  # Store all call intervals as (start, end) tuples
        self.calls_ok: int = 0
        self.calls_err: int = 0
        self.times_ok: List[float] = []
        self.times_err: List[float] = []
        self.logger = get_logger('tool_callback')

    # ------------ helpers ------------
    def reset(self) -> None:
        self.__init__()

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of current counters with merged durations calculated."""
        total_covered_time = self.calculate_total_time(self._all_intervals)  # Calculate merged time for all calls

        return {
            "tool_success_calls": self.calls_ok,
            "tool_error_calls": self.calls_err,
            "total_covered_durations": total_covered_time,  # Return total covered duration
        }

    def calculate_total_time(self, intervals: List[Tuple[float, float]]) -> float:
        """Calculate the total time covered by the given intervals, merging overlaps."""
        if not intervals:
            return 0.0

        # Step 1: Sort intervals by the start time
        intervals.sort(key=lambda x: x[0])

        # Step 2: Merge overlapping intervals
        merged_intervals = []
        if intervals:
            current_start, current_end = intervals[0]
            for start, end in intervals[1:]:
                if start <= current_end:  # Overlap
                    current_end = max(current_end, end)  # Merge
                else:
                    merged_intervals.append((current_start, current_end))
                    current_start, current_end = start, end
            merged_intervals.append((current_start, current_end))

        # Step 3: Calculate the total covered time
        total_covered_time = sum(end - start for start, end in merged_intervals)

        return total_covered_time

    # ------------ callbacks ------------
    async def on_tool_start(
        self,
        serialized: dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        self._starts[run_id] = time.perf_counter()
        self.logger.info(f"[START {run_id.hex[:8]}] → {input_str}")

    async def on_tool_end(
        self,
        output: Any,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        end_time = time.perf_counter()
        start_time = self._starts.pop(run_id, None)
        if start_time is None:
            self.logger.info(f"Warning: start_time not found for run_id {run_id}")
            return  # Exit if start_time not found
        elapsed = end_time - start_time
        self.calls_ok += 1
        
        # Store the interval for successful calls
        self._all_intervals.append((start_time, end_time))
        self.times_ok.append(elapsed)
        
        self.logger.info(f"[END   {run_id.hex[:8]}] ← {output} . Elapsed {elapsed:.3f}s")

    async def on_tool_error(
        self,
        error: BaseException,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        end_time = time.perf_counter()
        start_time = self._starts.pop(run_id, None)
        if start_time is None:
            self.logger.error(f"Warning: start_time not found for run_id {run_id}")
            return  # Exit if start_time not found
        elapsed = end_time - start_time
        self.calls_err += 1
        
        # Store the interval for failed calls
        self._all_intervals.append((start_time, end_time))
        self.times_err.append(elapsed)
        
        self.logger.error(f"[ERROR {run_id.hex[:8]}] {error!r} . Elapsed {elapsed:.3f}s")

class LLMCallback(BaseCallbackHandler):
    
    def __init__(self) -> None:
        super().__init__()
        self.cnt = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.all_times = []
        self.start_time = 0
        self.cost = 0
        self.logger = get_logger('llm_callback')

    def on_chat_model_start(self, serialized, messages, **kwargs):
        self.start_time = time.time()

    def on_llm_end(self, response, *args, **kwargs):
        token_usage = response.llm_output["token_usage"]
        self.cnt += 1
        self.all_times.append(round(time.time() - self.start_time, 2))
        
        
        model_name = response.llm_output["model_name"]
        prompt_price = COST_MAP[model_name]["prompt_price"]
        completion_price = COST_MAP[model_name]["completion_price"]
        self.input_tokens += token_usage["prompt_tokens"]
        self.output_tokens += token_usage["completion_tokens"]
        self.cost += float(prompt_price) * token_usage["prompt_tokens"] / 1000000
        self.cost += float(completion_price) * token_usage["completion_tokens"] / 1000000


    def reset(self) -> None:
        self.cnt = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.all_times = []

    def get_stats(self) -> dict[str, int]:
        
        return {
            "llm_calls": self.cnt,
            "llm_input_tokens": self.input_tokens,
            "llm_output_tokens": self.output_tokens,
            "llm_all_times": self.all_times,
            "llm_cost": self.cost,
        }


if __name__ == "__main__":
    def calculate_covered_time(intervals):
        if not intervals:
            return 0

        # Step 1: Sort intervals by the start time
        intervals.sort(key=lambda x: x[0])

        # Step 2: Merge overlapping intervals
        merged_intervals = []
        current_start, current_end = intervals[0]

        for start, end in intervals[1:]:
            if start <= current_end:  # Overlap
                current_end = max(current_end, end)  # Merge
            else:
                merged_intervals.append((current_start, current_end))
                current_start, current_end = start, end

        # Don't forget to add the last interval
        merged_intervals.append((current_start, current_end))

        # Step 3: Calculate the total covered time
        total_covered_time = sum(end - start for start, end in merged_intervals)
        
        return total_covered_time

    # Example usage
    time_slots = [(1, 3), (2, 5), (6, 8), (7, 9)]
    result = calculate_covered_time(time_slots)
    print(f"Total covered time length: {result}")  # Output: Total covered time length: 8