#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Common process isolation runner base class
Provides common functionality for process-isolated test execution
"""
import asyncio
import json
import logging
import os
import time
from abc import ABC, abstractmethod
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

import httpx

# redeploy functions are imported locally when needed
from paracache.core.config import get_config
from paracache.core.logging import setup_logging
from .config import get_eval_config
from paracache.utils.network import get_user_url


class ProcessIsolatedRunner(ABC):
    """Process isolation runner base class"""
    
    def __init__(self,
                 database_path: Path,
                 max_parallel: int = 5,
                 log_level: str = "error",
                 timeout: Optional[int] = None,
                 max_test_records: int = 0,
                 test_start_index: int = 0,
                 test_end_index: int = -1,
                 # Pod restart related parameters (if None, use values from config file)
                 cpu_threshold: Optional[float] = None,
                 memory_threshold: Optional[float] = None):
        """
        Initialize runner

        Args:
            database_path: Test data file path
            max_parallel: Maximum parallel processes
            log_level: Log level
            timeout: Timeout duration (seconds)
            max_test_records: Maximum test records (0 means no limit, backward compatible)
            test_start_index: Test start index (starting from 0)
            test_end_index: Test end index (-1 means to the end)
            cpu_threshold: CPU threshold (cores), if None use value from config file
            memory_threshold: Memory threshold (MB), if None use value from config file
        """
        self.database_path = Path(database_path)
        self.max_parallel = max_parallel
        self.log_level = log_level
        self.timeout = timeout or get_config("backend.user.timeout", 300)
        self.max_test_records = max_test_records
        self.test_start_index = test_start_index
        self.test_end_index = test_end_index

        # Pod restart related configuration (get default values from config file)
        config = get_eval_config()
        self.cpu_threshold = cpu_threshold if cpu_threshold is not None else config.cpu_threshold
        self.memory_threshold = memory_threshold if memory_threshold is not None else config.memory_threshold

        # Setup logging
        setup_logging(log_level=log_level)
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def create_graph_instance(self) -> Any:
        """Abstract method to create graph instance, must be implemented by subclasses"""
        pass

    @abstractmethod
    def get_algorithm_name(self) -> str:
        """Abstract method to get algorithm name, must be implemented by subclasses"""
        pass

    def clear_cluster(self) -> None:
        """Clear cluster state"""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{get_user_url()}/clean_cluster")
                response.raise_for_status()
                result = response.json()
                print(f"Cluster cleared: {result}")
        except Exception as e:
            self.logger.error(f"Failed to clear cluster: {e}")
    
    def load_test_records(self) -> List[Dict]:
        """Load test records"""
        try:
            with self.database_path.open(encoding="utf-8") as f:
                records: List[Dict] = json.load(f)

            original_count = len(records)

            # Apply range limits (support new range settings and backward compatibility)
            if self.max_test_records > 0:
                # Backward compatibility mode
                records = records[:self.max_test_records]
                print(f"Limited test records from {original_count} to {len(records)} (max_test_records={self.max_test_records})")
            else:
                # New range mode - use instance parameters instead of global config
                start_index = self.test_start_index
                end_index = self.test_end_index

                # Validate start_index
                if start_index >= original_count:
                    raise ValueError(f"start_index ({start_index}) exceeds data range (total {original_count} records)")

                # Handle end_index
                if end_index == -1:
                    end_index = original_count - 1
                else:
                    end_index = min(end_index, original_count - 1)

                # Final validation
                if start_index > end_index:
                    raise ValueError(f"Invalid adjusted range: start_index ({start_index}) > end_index ({end_index})")

                records = records[start_index:end_index + 1]
                print(f"Selected test records from index {start_index} to {end_index} ({len(records)} records)")

            return records
        except Exception as e:
            self.logger.error(f"Failed to load test records: {e}")
            raise
    
    async def run_batch_async(self,
                             records: List[Dict],
                             pool: ProcessPoolExecutor) -> None:
        """
        Asynchronously execute a batch of test records

        Args:
            records: Test record list
            pool: Process pool executor
        """
        loop = asyncio.get_running_loop()
        tasks = [
            loop.run_in_executor(pool, self._run_record_in_subprocess, rec)
            for rec in records
        ]
        
        for coro in asyncio.as_completed(tasks):
            try:
                result = await coro
                print(f"Task completed: {result}")
            except Exception as exc:
                print(f"Subprocess error: {exc}")
    
    def _run_record_in_subprocess(self, record: Dict) -> str:
        """
        Run single test record in subprocess

        Note: This method executes in subprocess, cannot reference parent process objects

        Args:
            record: Test record

        Returns:
            str: Execution result description
        """
        uid = record.get("uid", "unknown")
        pid = os.getpid()
        start_time = datetime.now().isoformat(timespec="seconds")
        
        # Reset logging in subprocess
        setup_logging(log_level=self.log_level)
        logger = logging.getLogger(f"{self.__class__.__name__}_subprocess")

        print(f"[{uid}] (PID {pid}) started at {start_time}")

        try:
            # Create graph instance and execute test
            graph = self.create_graph_instance()
            graph.full_test_run(data=record)
            
            end_time = datetime.now().isoformat(timespec="seconds")
            print(f"[{uid}] (PID {pid}) finished at {end_time}")
            
            return f"{uid} (PID {pid}) completed successfully"
            
        except Exception as e:
            print(f"[{uid}] (PID {pid}) failed: {e}")
            return f"{uid} (PID {pid}) failed: {str(e)}"
    
    async def run_tests_isolated(self) -> None:
        """Run all tests (process isolation mode)"""
        records = self.load_test_records()
        algorithm_name = self.get_algorithm_name()
        
        self.logger.info(f"===== {algorithm_name} Test Pipeline Started =====")
        self.logger.info(f"Total records: {len(records)}, Max parallel: {self.max_parallel}")
        
        pool = ProcessPoolExecutor(max_workers=self.max_parallel)
        try:
            for i in range(0, len(records), self.max_parallel):
                batch = records[i:i + self.max_parallel]
                batch_num = i // self.max_parallel + 1
                total_batches = (len(records) + self.max_parallel - 1) // self.max_parallel
                
                self.logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch)} records)")
                
                await self.run_batch_async(batch, pool)
                
                # Check for high resource usage pods and restart after batch completion
                self.logger.info("Checking for high resource usage pods...")
                from eval.run_eval.utils.redeploy_pod import simple_restart_high_resource_pods
                deleted_pods = simple_restart_high_resource_pods(
                    cpu_threshold=self.cpu_threshold,
                    memory_threshold=self.memory_threshold
                )
                if deleted_pods:
                    print(f"Deleted {len(deleted_pods)} high-resource pods: {', '.join(deleted_pods)}")
                    # Wait 30 seconds for pods to recreate
                    print("Waiting 45 seconds for pods to restart...")
                    time.sleep(45)
                else:
                    self.logger.info("No pods needed to be restarted")

                self.clear_cluster()
                
                self.logger.info(f"Batch {batch_num}/{total_batches} completed")
                
        finally:
            pool.shutdown(wait=True)
            self.logger.info(f"===== {algorithm_name} Test Pipeline Finished =====")
    
    async def run(self) -> None:
        """Main entry point for running tests"""
        await self.run_tests_isolated()

    def restart_high_resource_pods(self,
                                  cpu_threshold: Optional[float] = None,
                                  memory_threshold: Optional[float] = None) -> List[str]:
        """
        Manually trigger high resource usage pod restart

        Args:
            cpu_threshold: CPU threshold, if None use instance configuration
            memory_threshold: Memory threshold, if None use instance configuration

        Returns:
            List[str]: List of deleted pod names
        """
        effective_cpu_threshold = cpu_threshold if cpu_threshold is not None else self.cpu_threshold
        effective_memory_threshold = memory_threshold if memory_threshold is not None else self.memory_threshold

        self.logger.info(f"Manual pod restart triggered (cpu_threshold={effective_cpu_threshold}, "
                        f"memory_threshold={effective_memory_threshold})")

        from eval.run_eval.utils.redeploy_pod import simple_restart_high_resource_pods
        deleted_pods = simple_restart_high_resource_pods(
            cpu_threshold=effective_cpu_threshold,
            memory_threshold=effective_memory_threshold
        )

        if deleted_pods:
            print(f"Manually deleted {len(deleted_pods)} pods: {', '.join(deleted_pods)}")
            print("Waiting 45 seconds for pods to restart...")
            time.sleep(45)
        else:
            self.logger.info("No pods needed to be restarted")

        return deleted_pods
