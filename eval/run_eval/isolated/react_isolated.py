#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
React process isolation version
Supports both parallel and non-parallel modes, each test record executes in an independent process
"""
import argparse
import asyncio
import os
from pathlib import Path
from typing import Any

from eval.graph.react_pipeline import React
from eval.run_eval.common.base_runner import ProcessIsolatedRunner
from eval.run_eval.common.config import get_algorithm_config, get_eval_config


class ReactIsolatedRunner(ProcessIsolatedRunner):
    """React process isolation runner"""

    def __init__(self, use_parallel_function_calling: bool = False, use_backend: bool = False, **kwargs):
        """
        Initialize React runner

        Args:
            use_parallel_function_calling: Whether to use parallel function calling
            use_backend: Whether to use backend
            **kwargs: Other parameters passed to base class
        """
        super().__init__(**kwargs)
        self.use_parallel_function_calling = use_parallel_function_calling
        self.use_backend = use_backend
    
    def create_graph_instance(self) -> Any:
        """Create React graph instance"""
        # Set environment variables in subprocess
        if hasattr(self, 'use_parallel_function_calling'):
            os.environ['USE_PARALLEL_FUNCTION_CALLING'] = str(self.use_parallel_function_calling)
        if hasattr(self, 'use_backend'):
            os.environ['USE_BACKEND'] = str(self.use_backend)
        return React()

    def get_algorithm_name(self) -> str:
        """Get algorithm name"""
        mode = "Parallel" if self.use_parallel_function_calling else "Sequential"
        return f"React ({mode})"


def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='React evaluation runner')

    parser.add_argument(
        'difficulty',
        choices=['easy', 'medium', 'hard', 'expert'],
        help='Select difficulty database (easy/medium/hard/expert)'
    )

    parser.add_argument(
        '-b', '--backend',
        action='store_true',
        help='Use backend mode'
    )

    parser.add_argument(
        '-p', '--parallel',
        action='store_true',
        help='Use parallel function calling mode'
    )

    # Concurrency configuration
    parser.add_argument(
        '--max-parallel',
        type=int,
        default=None,
        help='Maximum parallel processes (default: 20)'
    )

    # Test data range configuration
    parser.add_argument(
        '--max-test-records',
        type=int,
        default=None,
        help='Maximum test records (0 means no limit, default: 0)'
    )

    parser.add_argument(
        '--test-start-index',
        type=int,
        default=None,
        help='Test start index (starting from 0, default: 60)'
    )

    parser.add_argument(
        '--test-end-index',
        type=int,
        default=None,
        help='Test end index (-1 means to the end, default: -1)'
    )

    # Other configuration
    parser.add_argument(
        '--timeout',
        type=int,
        default=None,
        help='Timeout duration (seconds)'
    )

    parser.add_argument(
        '--log-level',
        choices=['debug', 'info', 'warning', 'error'],
        default=None,
        help='Log level'
    )

    return parser.parse_args()


def get_database_path(difficulty: str) -> Path:
    """Get database path based on difficulty"""
    eval_config = get_eval_config()

    database_paths = {
        'easy': eval_config.database_path_easy,
        'medium': eval_config.database_path_medium,
        'hard': eval_config.database_path_hard,
        'expert': eval_config.database_path_expert
    }

    return database_paths[difficulty]


async def main() -> None:
    """Main entry function"""
    # Parse command line arguments
    args = parse_arguments()

    # Select configuration based on whether parallel mode is used
    config_key = "react_parallel" if args.parallel else "react"
    config = get_algorithm_config(config_key)

    # Override configuration based on command line arguments
    database_path = get_database_path(args.difficulty)
    use_backend = args.backend
    use_parallel_function_calling = args.parallel

    # Optional parameter override (command line arguments take priority)
    max_parallel = args.max_parallel if args.max_parallel is not None else config["max_parallel"]
    max_test_records = args.max_test_records if args.max_test_records is not None else config["max_test_records"]
    test_start_index = args.test_start_index if args.test_start_index is not None else config["test_start_index"]
    test_end_index = args.test_end_index if args.test_end_index is not None else config["test_end_index"]
    timeout = args.timeout if args.timeout is not None else config["timeout"]
    log_level = args.log_level if args.log_level is not None else config["log_level"]

    # Display configuration information
    print(f"🎯 React Evaluation Configuration:")
    print(f"  Difficulty: {args.difficulty}")
    print(f"  Database: {database_path}")
    print(f"  Backend: {'Enabled' if use_backend else 'Disabled'}")
    print(f"  Parallel Function Calling: {'Enabled' if use_parallel_function_calling else 'Disabled'}")
    print(f"  Max Parallel: {max_parallel}")
    print(f"  Max Test Records: {max_test_records}")
    print(f"  Test Range: {test_start_index} - {test_end_index if test_end_index != -1 else 'End'}")
    print(f"  Timeout: {timeout} seconds")
    print(f"  Log Level: {log_level}")
    print()

    # Create runner
    runner = ReactIsolatedRunner(
        database_path=database_path,
        max_parallel=max_parallel,
        log_level=log_level,
        timeout=timeout,
        max_test_records=max_test_records,
        test_start_index=test_start_index,
        test_end_index=test_end_index,
        use_parallel_function_calling=use_parallel_function_calling,
        use_backend=use_backend
    )

    # Run tests
    await runner.run()


if __name__ == "__main__":
    asyncio.run(main())
