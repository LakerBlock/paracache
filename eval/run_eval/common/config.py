#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified configuration management module
Provides common configuration for all run_eval scripts
"""
from pathlib import Path
from typing import Dict, Any
from dataclasses import dataclass

from paracache.core.config import get_config


@dataclass
class EvalConfig:
    """Evaluation configuration class"""
    # Database path configuration - supports 4 difficulty levels
    database_path_easy: Path = Path("eval/database/data/test_data_easy.json")
    database_path_local_easy: Path = Path("eval/database/data/test_data_local_easy.json")
    database_path_medium: Path = Path("eval/database/data/test_data_medium.json")
    database_path_hard: Path = Path("eval/database/data/test_data_hard.json")
    database_path_expert: Path = Path("eval/database/data/test_data_expert.json")

    # Concurrency configuration
    max_parallel: int = 10

    # Test data range configuration
    max_test_records: int = 0  # 0 means no limit, test all data; >0 means test only first N records (backward compatible)
    test_start_index: int = 0  # Test start index (starting from 0)
    test_end_index: int = -1   # Test end index (-1 means to the end, inclusive)

    # Backend configuration
    use_backend: bool = True

    # Input file directory
    input_file_dir: Path = Path("eval/database/input_files")

    # Result output files
    paracache_output: Path = Path("eval/result/paracache_result.csv")
    react_output: Path = Path("eval/result/react_result.csv")
    rewoo_output: Path = Path("eval/result/rewoo_result.csv")

    # Timeout configuration
    @property
    def timeout(self) -> int:
        """Get unified timeout configuration"""
        return get_config("backend.user.timeout", 300)

    # Log level
    log_level: str = "error"

    # Pod restart related configuration
    cpu_threshold: float = 2  # CPU threshold (cores)
    memory_threshold: float = 2048  # Memory threshold (MB)


# Global configuration instance
eval_config = EvalConfig()


def get_eval_config() -> EvalConfig:
    """Get evaluation configuration instance"""
    return eval_config


def update_eval_config(**kwargs) -> None:
    """Update evaluation configuration"""
    global eval_config
    for key, value in kwargs.items():
        if hasattr(eval_config, key):
            setattr(eval_config, key, value)
        else:
            raise ValueError(f"Unknown config key: {key}")


def set_max_test_records(count: int) -> None:
    """Convenience function to set maximum test record count

    Args:
        count: Maximum test record count, 0 means no limit
    """
    update_eval_config(max_test_records=count)
    print(f"✅ Set maximum test records to: {count} {'(no limit)' if count == 0 else ''}")


def set_use_backend(use_backend: bool) -> None:
    """Convenience function to set whether to use backend

    Args:
        use_backend: Whether to use backend
    """
    update_eval_config(use_backend=use_backend)
    print(f"✅ Set use backend to: {use_backend}")


def set_test_range(start_index: int = 0, end_index: int = -1, max_records: int = 0) -> None:
    """Convenience function to set test data range

    Args:
        start_index: Test start index (starting from 0)
        end_index: Test end index (-1 means to the end, inclusive)
        max_records: Maximum test record count (0 means no limit, for backward compatibility)
    """
    # Data validation
    if start_index < 0:
        raise ValueError("start_index must be >= 0")

    if end_index != -1 and end_index < start_index:
        raise ValueError("end_index must be >= start_index or -1")

    if max_records < 0:
        raise ValueError("max_records must be >= 0")

    # If max_records is set, prioritize old logic (backward compatibility)
    if max_records > 0:
        update_eval_config(
            max_test_records=max_records,
            test_start_index=0,
            test_end_index=max_records - 1
        )
        print(f"✅ Set to test first {max_records} records (backward compatibility mode)")
    else:
        update_eval_config(
            max_test_records=0,
            test_start_index=start_index,
            test_end_index=end_index
        )
        end_desc = "end" if end_index == -1 else str(end_index)
        print(f"✅ Set test range: from {start_index} to {end_desc}")


def validate_test_range(total_records: int) -> tuple[int, int]:
    """Validate and adjust test range

    Args:
        total_records: Total number of records

    Returns:
        tuple[int, int]: Adjusted (start_index, end_index)
    """
    config = get_eval_config()

    # Backward compatibility: if max_test_records is set, use it first
    if config.max_test_records > 0:
        start_index = 0
        end_index = min(config.max_test_records - 1, total_records - 1)
        print(f"📊 Using backward compatibility mode: testing first {config.max_test_records} records")
        return start_index, end_index

    start_index = config.test_start_index
    end_index = config.test_end_index

    # Validate start_index
    if start_index >= total_records:
        raise ValueError(f"start_index ({start_index}) exceeds data range (total {total_records} records)")

    # Handle end_index
    if end_index == -1:
        end_index = total_records - 1
    else:
        end_index = min(end_index, total_records - 1)

    # Final validation
    if start_index > end_index:
        raise ValueError(f"Invalid adjusted range: start_index ({start_index}) > end_index ({end_index})")

    test_count = end_index - start_index + 1
    print(f"📊 Test range: from {start_index} to {end_index}, total {test_count} records")

    return start_index, end_index


# Predefined configuration combinations
ALGORITHM_CONFIGS = {
    "paracache": {
        "database_path": eval_config.database_path_medium,
        "output_file": eval_config.paracache_output,
    },
    "react": {
        "database_path": eval_config.database_path_easy,
        "output_file": eval_config.react_output,
        "use_parallel_function_calling": False,
    },
    "react_parallel": {
        "database_path": eval_config.database_path_easy,
        "output_file": eval_config.react_output,
        "use_parallel_function_calling": True,
    },
    "rewoo": {
        "database_path": eval_config.database_path_easy,
        "output_file": eval_config.rewoo_output,
    },
}


def get_algorithm_config(algorithm: str) -> Dict[str, Any]:
    """Get configuration for specific algorithm"""
    if algorithm not in ALGORITHM_CONFIGS:
        raise ValueError(f"Unknown algorithm: {algorithm}. Available: {list(ALGORITHM_CONFIGS.keys())}")

    base_config = {
        "max_parallel": eval_config.max_parallel,
        "max_test_records": eval_config.max_test_records,
        "test_start_index": eval_config.test_start_index,
        "test_end_index": eval_config.test_end_index,
        "use_backend": eval_config.use_backend,
        "log_level": eval_config.log_level,
        "timeout": eval_config.timeout,
        # Pod restart related configuration
        "cpu_threshold": eval_config.cpu_threshold,
        "memory_threshold": eval_config.memory_threshold,
    }

    # Merge algorithm-specific configuration
    algorithm_config = ALGORITHM_CONFIGS[algorithm].copy()
    base_config.update(algorithm_config)

    return base_config


def set_pod_restart_config(cpu_threshold: float = None,
                          memory_threshold: float = None) -> None:
    """Convenience function to set Pod restart related configuration

    Args:
        cpu_threshold: CPU threshold (cores)
        memory_threshold: Memory threshold (MB)
    """
    config_updates = {}

    if cpu_threshold is not None:
        config_updates["cpu_threshold"] = cpu_threshold
        print(f"✅ Set CPU threshold: {cpu_threshold} cores")

    if memory_threshold is not None:
        config_updates["memory_threshold"] = memory_threshold
        print(f"✅ Set memory threshold: {memory_threshold} MB")

    if config_updates:
        update_eval_config(**config_updates)


def get_pod_restart_config() -> dict:
    """Get current Pod restart related configuration

    Returns:
        dict: Pod restart configuration dictionary
    """
    config = get_eval_config()
    return {
        "cpu_threshold": config.cpu_threshold,
        "memory_threshold": config.memory_threshold,
    }


def print_pod_restart_config() -> None:
    """Print current Pod restart configuration"""
    config = get_pod_restart_config()
    print("📋 Current Pod restart configuration:")
    print(f"  - CPU threshold: {config['cpu_threshold']} cores")
    print(f"  - Memory threshold: {config['memory_threshold']} MB")
    print("  - Restart method: Delete Pod directly, wait 30 seconds")
