#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Common utility functions
"""
import json
import logging
from pathlib import Path
from typing import Dict, List, Any

from paracache.core.logging import setup_logging


def load_test_records(file_path: Path) -> List[Dict]:
    """
    Load test records from JSON file

    Args:
        file_path: JSON file path

    Returns:
        List[Dict]: Test record list
    """
    try:
        with file_path.open(encoding="utf-8") as f:
            records: List[Dict] = json.load(f)
        return records
    except Exception as e:
        logging.error(f"Failed to load test records from {file_path}: {e}")
        raise


def setup_eval_logging(log_level: str = "error") -> logging.Logger:
    """
    Setup evaluation logging

    Args:
        log_level: Log level

    Returns:
        logging.Logger: Configured logger
    """
    setup_logging(log_level=log_level)
    return logging.getLogger("eval_runner")


def validate_test_record(record: Dict) -> bool:
    """
    Validate test record format

    Args:
        record: Test record

    Returns:
        bool: Whether valid
    """
    required_fields = ["uid"]
    return all(field in record for field in required_fields)


def filter_valid_records(records: List[Dict]) -> List[Dict]:
    """
    Filter valid test records

    Args:
        records: Original record list

    Returns:
        List[Dict]: Valid record list
    """
    valid_records = [record for record in records if validate_test_record(record)]
    
    if len(valid_records) != len(records):
        logging.warning(f"Filtered out {len(records) - len(valid_records)} invalid records")
    
    return valid_records


def get_batch_info(current_index: int, batch_size: int, total_count: int) -> Dict[str, Any]:
    """
    Get batch information

    Args:
        current_index: Current index
        batch_size: Batch size
        total_count: Total count

    Returns:
        Dict[str, Any]: Batch information
    """
    batch_num = current_index // batch_size + 1
    total_batches = (total_count + batch_size - 1) // batch_size
    start_idx = current_index
    end_idx = min(current_index + batch_size, total_count)
    
    return {
        "batch_num": batch_num,
        "total_batches": total_batches,
        "start_idx": start_idx,
        "end_idx": end_idx,
        "batch_size": end_idx - start_idx
    }
