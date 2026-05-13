#!/usr/bin/env python3
"""
Automated Test Runner

Supports complete automated testing and individual test execution
"""

# ================================
# 🔧 Configuration Area - Modifiable Settings
# ================================
# recursion_limit configuration
RECURSION_LIMIT_LOW = 7      # Low recursion_limit value
RECURSION_LIMIT_HIGH = 22    # High recursion_limit value

# Multi-difficulty test configuration dictionary
# Format: "difficulty_name": {"start": start_index, "end": end_index, "enabled": whether_enabled}
DIFFICULTY_TEST_CONFIG = {
    "easy": {
        "start": 0,
        "end": 149,
        "enabled": True
    },
    "medium": {
        "start": 0,
        "end": 149,
        "enabled": True
    },
    "hard": {
        "start": 0,
        "end": 149,
        "enabled": True
    },
    "expert": {
        "start": 0,
        "end": 149,
        "enabled": True  # Expert difficulty not enabled by default
    }
}

# Single test configuration (backward compatible)
TEST_DIFFICULTY = "hard"     # Options: easy, medium, hard, expert
SINGLE_TEST_START_INDEX = 0  # Single test start index
SINGLE_TEST_END_INDEX = 9    # Single test end index

# Multi-difficulty test command configuration
def get_multi_difficulty_test_commands():
    """Generate multi-difficulty test command dictionary"""
    commands = {}

    for difficulty, config in DIFFICULTY_TEST_CONFIG.items():
        if config["enabled"]:
            commands[difficulty] = {
                "paracache": f"python -m eval.run_eval.isolated.paracache_isolated {difficulty} --test-start-index {config['start']} --test-end-index {config['end']}",
                "rewoo": f"python -m eval.run_eval.isolated.rewoo_isolated {difficulty} --test-start-index {config['start']} --test-end-index {config['end']}",
                "react": f"python -m eval.run_eval.isolated.react_isolated {difficulty} --test-start-index {config['start']} --test-end-index {config['end']}"
            }

    return commands

# Single difficulty test command configuration (backward compatible)
def get_test_commands(difficulty=None, start_index=None, end_index=None):
    """Generate single difficulty test commands"""
    if difficulty is None:
        difficulty = TEST_DIFFICULTY
    if start_index is None:
        start_index = SINGLE_TEST_START_INDEX
    if end_index is None:
        end_index = SINGLE_TEST_END_INDEX

    return {
        "paracache": f"python -m eval.run_eval.isolated.paracache_isolated {difficulty} --test-start-index {start_index} --test-end-index {end_index}",
        "rewoo": f"python -m eval.run_eval.isolated.rewoo_isolated {difficulty} --test-start-index {start_index} --test-end-index {end_index}",
        "react": f"python -m eval.run_eval.isolated.react_isolated {difficulty} --test-start-index {start_index} --test-end-index {end_index}"
    }

# Single test configuration - list all 8 possible configuration combinations
def get_single_test_configs():
    """Generate all possible test configuration combinations"""
    base_commands = {
        "paracache": f"python -m eval.run_eval.isolated.paracache_isolated {TEST_DIFFICULTY} --test-start-index {SINGLE_TEST_START_INDEX} --test-end-index {SINGLE_TEST_END_INDEX}",
        "rewoo": f"python -m eval.run_eval.isolated.rewoo_isolated {TEST_DIFFICULTY} --test-start-index {SINGLE_TEST_START_INDEX} --test-end-index {SINGLE_TEST_END_INDEX}",
        "react": f"python -m eval.run_eval.isolated.react_isolated {TEST_DIFFICULTY} --test-start-index {SINGLE_TEST_START_INDEX} --test-end-index {SINGLE_TEST_END_INDEX}"
    }

    configs = {}
    config_id = 1

    # Generate all combinations: 2 backends × 2 limits × 2 algorithm combinations
    for backend in ["pod", "direct"]:
        for limit in [RECURSION_LIMIT_LOW, RECURSION_LIMIT_HIGH]:
            if limit == RECURSION_LIMIT_LOW:
                # Run paracache and rewoo when limit is low
                algorithms = ["paracache", "rewoo"]
            else:
                # Run react's two modes when limit is high
                algorithms = [("react", False), ("react", True)]

            for alg_info in algorithms:
                if isinstance(alg_info, tuple):
                    alg_name, use_parallel = alg_info
                else:
                    alg_name = alg_info
                    use_parallel = False

                # Build configuration description
                backend_text = "Pod" if backend == "pod" else "Direct"
                parallel_text = " (Parallel)" if use_parallel else ""

                configs[str(config_id)] = {
                    "backend": backend,
                    "limit": limit,
                    "algorithm": alg_name,
                    "parallel": use_parallel,
                    "command": base_commands[alg_name],
                    "description": f"{backend_text} backend, limit={limit}, {alg_name}{parallel_text}"
                }
                config_id += 1

    return configs

# Algorithm to recursion_limit mapping
ALGORITHM_LIMIT_MAPPING = {
    "paracache": RECURSION_LIMIT_LOW,
    "rewoo": RECURSION_LIMIT_LOW,
    "react": RECURSION_LIMIT_HIGH
}

# Complete automation test configuration
def get_full_automation_config():
    return [
        # Pod backend tests
        {
            "backend": "pod",
            "algorithms": [
                "paracache",           # Use RECURSION_LIMIT_LOW
                "rewoo",              # Use RECURSION_LIMIT_LOW
                ("react", False),     # Use RECURSION_LIMIT_HIGH, non-parallel
                ("react", True)       # Use RECURSION_LIMIT_HIGH, parallel
            ]
        },
        # Direct backend tests
        {
            "backend": "direct",
            "algorithms": [
                "paracache",           # Use RECURSION_LIMIT_LOW
                "rewoo",              # Use RECURSION_LIMIT_LOW
                ("react", False),     # Use RECURSION_LIMIT_HIGH, non-parallel
                ("react", True)       # Use RECURSION_LIMIT_HIGH, parallel
            ]
        }
    ]

# Time configuration (seconds)
SLEEP_BETWEEN_TESTS = 5      # Wait time after individual test completion
SLEEP_BETWEEN_BACKENDS = 10  # Wait time when switching backend types
BACKEND_STARTUP_WAIT = 15    # Backend startup wait time



# Backend service configuration
BACKEND_LOG_LEVEL = "info"   # Backend service log level
POD_BACKEND_LOG_FILE = "pod_backend.log"      # Pod backend log file name
DIRECT_BACKEND_LOG_FILE = "direct_backend.log"  # Direct backend log file name

# Algorithms supporting parallel parameter (-p)
# Note: Only these algorithms' isolated scripts support -p parameter
PARALLEL_SUPPORTED_ALGORITHMS = ["react"]

# Helper functions
def get_enabled_difficulties():
    """Get list of enabled difficulties"""
    return [diff for diff, config in DIFFICULTY_TEST_CONFIG.items() if config["enabled"]]



def print_test_summary():
    """Print test summary information"""
    enabled_difficulties = get_enabled_difficulties()

    print(f"\n📊 Test Summary:")
    print(f"  Enabled difficulty count: {len(enabled_difficulties)}")
    print(f"  Enabled difficulties: {', '.join(enabled_difficulties)}")

    for difficulty in enabled_difficulties:
        config = DIFFICULTY_TEST_CONFIG[difficulty]
        test_count = config["end"] - config["start"] + 1
        print(f"    - {difficulty}: {test_count} data points (index {config['start']}-{config['end']})")

    print("\n📋 Commands to be executed:")
    print("=" * 50)

    # Display all commands to be run
    multi_difficulty_commands = get_multi_difficulty_test_commands()
    automation_config = get_full_automation_config()

    for difficulty in enabled_difficulties:
        config = DIFFICULTY_TEST_CONFIG[difficulty]
        difficulty_commands = multi_difficulty_commands[difficulty]

        print(f"\n🎯 {difficulty.upper()} Difficulty (index {config['start']}-{config['end']}):")

        for backend_config in automation_config:
            backend_type = backend_config["backend"]
            print(f"\n  📦 {backend_type.upper()} Backend:")

            for algorithm_info in backend_config["algorithms"]:
                # Process algorithm information
                if isinstance(algorithm_info, tuple):
                    algorithm, use_parallel = algorithm_info
                else:
                    algorithm = algorithm_info
                    use_parallel = False

                # Get base command
                cmd = difficulty_commands[algorithm]

                # Add backend parameter
                if backend_type == "pod":
                    cmd += " -b"

                # Add parallel parameter
                if use_parallel and algorithm in PARALLEL_SUPPORTED_ALGORITHMS:
                    cmd += " -p"

                # Display recursion_limit information
                limit = ALGORITHM_LIMIT_MAPPING[algorithm]
                parallel_text = " (Parallel)" if use_parallel else ""

                print(f"    • {algorithm}{parallel_text} (limit={limit}): {cmd}")

    print("=" * 50)

# Parameter descriptions:
# -b, --backend: Use Pod backend mode (without this flag uses Direct backend)
# -p, --parallel: Use parallel function call mode (only supported by react algorithm)
#
# Algorithm and recursion_limit mapping:
# - recursion_limit=7:  Run paracache and rewoo
# - recursion_limit=15: Run react (4 configurations)
#
# React algorithm's 4 running modes (all run with recursion_limit=15):
# 1. react          (Direct backend, non-parallel)
# 2. react -b       (Pod backend, non-parallel)
# 3. react -p       (Direct backend, parallel)
# 4. react -p -b    (Pod backend, parallel)

# ================================
# 📦 Imports and Class Definitions
# ================================

import json
import os
import subprocess
import time
import signal
import sys
from pathlib import Path
from typing import Optional

class TestRunner:
    def __init__(self, base_dir: Optional[str] = None):
        # Auto-detect project root directory
        if base_dir is None:
            # Find project root directory from current script location
            current_file = Path(__file__).resolve()
            # Script is located at eval/run_eval/test_runner.py, need to go up two levels to reach project root
            project_root = current_file.parent.parent.parent
            self.base_dir = project_root
        else:
            self.base_dir = Path(base_dir)

        self.config_file = self.base_dir / "paracache/config/local.json"
        self.backend_process: Optional[subprocess.Popen] = None

        # Verify if project root directory is correct
        if not self.config_file.exists():
            raise FileNotFoundError(f"Configuration file does not exist: {self.config_file}\nPlease ensure running this script in the correct project directory")

        print(f"📁 Detected project root directory: {self.base_dir}")
        print(f"⚙️ Configuration file path: {self.config_file}")

    def clear_all_logs(self) -> None:
        """Clear all backend log files"""
        print("🧹 Clearing backend log files...")

        log_files = [
            (POD_BACKEND_LOG_FILE, "Pod Backend"),
            (DIRECT_BACKEND_LOG_FILE, "Direct Backend")
        ]

        for log_file_name, backend_name in log_files:
            log_file_path = self.base_dir / log_file_name
            try:
                with open(log_file_path, 'w') as f:
                    f.write(f"=== {backend_name} Service Log ===\n")
                    f.write("=" * 50 + "\n\n")
                print(f"✅ Cleared: {log_file_path}")
            except Exception as e:
                print(f"⚠️ Failed to clear log file {log_file_path}: {e}")
        
    def update_recursion_limit(self, limit: int) -> None:
        """Update recursion_limit configuration"""
        print(f"🔧 Updating recursion_limit to {limit}")
        with self.config_file.open('r', encoding='utf-8') as f:
            config = json.load(f)

        config["langgraph"]["recursion_limit"] = limit

        with self.config_file.open('w', encoding='utf-8') as f:
            json.dump(config, f, indent=4, ensure_ascii=False)

        print(f"✅ recursion_limit updated to {limit}")
    
    def start_backend(self, mode: str = "pod") -> None:
        """Start backend service in background, output logs to file"""
        print(f"🚀 Starting {mode} backend service...")

        env = os.environ.copy()
        if mode == "direct":
            env["PARACACHE_API_MODE"] = "direct"
            print("📡 Updating direct service configuration...")
            subprocess.run(
                ["python", "setting_scripts/config/update_direct_services.py"],
                cwd=self.base_dir, check=True, env=env
            )

        # Set log level
        env["LOG_LEVEL"] = BACKEND_LOG_LEVEL

        # Build startup command
        backend_cmd = ["python", "-u", "paracache/test/service/start_user_service.py", "--log-level", BACKEND_LOG_LEVEL]

        # Select log file based on backend type
        if mode == "pod":
            log_file_name = POD_BACKEND_LOG_FILE
        else:  # direct
            log_file_name = DIRECT_BACKEND_LOG_FILE

        log_file_path = self.base_dir / log_file_name

        # Don't clear log file here, clear at the beginning of entire test
        print(f"📄 Log file: {log_file_path}")

        # Start backend service in background
        print(f"📁 Working directory: {self.base_dir}")
        print(f"📝 Command: {' '.join(backend_cmd)}")
        print(f"📄 Log file: {log_file_path}")

        self.backend_process = subprocess.Popen(
            backend_cmd,
            cwd=self.base_dir,
            env=env,
            stdout=open(log_file_path, 'a'),
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1
        )

        print(f"✅ {mode} backend service started in background (PID: {self.backend_process.pid})")
        print(f"💡 Use 'tail -f {log_file_path}' to view real-time logs")
        print("⏳ Waiting for backend service to start...")
        time.sleep(BACKEND_STARTUP_WAIT)


    
    def stop_backend(self) -> None:
        """Stop backend service"""
        print("🛑 Stopping backend service...")

        # If there's a process reference, try normal termination first
        if hasattr(self, 'backend_process') and self.backend_process:
            try:
                self.backend_process.terminate()
                self.backend_process.wait(timeout=5)
                print("✅ Backend service stopped normally")
            except subprocess.TimeoutExpired:
                print("⚠️ Normal stop timeout, force terminating...")
                self.backend_process.kill()
                self.backend_process.wait()
                print("✅ Backend service force stopped")
            except Exception as e:
                print(f"⚠️ Error stopping process: {e}")

        # Additional cleanup: kill possible remaining processes by process name
        try:
            subprocess.run([
                "pkill", "-f", "start_user_service.py"
            ], check=False)  # Don't check return code, as there might be no running processes
        except Exception:
            pass  # Ignore cleanup errors

        # Clean up process reference
        self.backend_process = None
        time.sleep(3)
    
    def run_test(self, cmd: str) -> bool:
        """Run single test"""
        print(f"🧪 Running test: {cmd}")
        try:
            subprocess.run(cmd.split(), cwd=self.base_dir, check=True)
            print(f"✅ Test completed")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Test failed: {e}")
            return False
    
    def run_multi_difficulty_automation(self) -> None:
        """Run multi-difficulty automated testing"""
        print("🚀 Starting multi-difficulty automated testing process")
        print("=" * 80)

        # Display detailed test summary
        print_test_summary()

        enabled_difficulties = get_enabled_difficulties()
        if not enabled_difficulties:
            print("❌ No enabled difficulty configurations")
            return

        # Clear all log files
        self.clear_all_logs()

        # Get multi-difficulty test commands
        multi_difficulty_commands = get_multi_difficulty_test_commands()
        test_sequences = get_full_automation_config()

        try:
            # Iterate through each difficulty
            for difficulty in enabled_difficulties:
                print(f"\n🎯 Starting {difficulty.upper()} difficulty tests")
                print("=" * 60)

                difficulty_commands = multi_difficulty_commands[difficulty]

                # Iterate through each backend configuration
                for config in test_sequences:
                    backend_type = config["backend"]

                    print(f"\n🔧 {difficulty.upper()} - {backend_type.upper()} backend tests")
                    print("=" * 50)

                    # Group algorithms by limit, run algorithms with same limit together
                    current_limit = None

                    for algorithm_info in config["algorithms"]:
                        # Process algorithm information: can be string or tuple
                        if isinstance(algorithm_info, tuple):
                            algorithm, use_parallel = algorithm_info
                        else:
                            algorithm = algorithm_info
                            use_parallel = False

                        # Get the limit corresponding to this algorithm
                        required_limit = ALGORITHM_LIMIT_MAPPING[algorithm]

                        # If need to switch limit, stop backend first, update config, then start
                        if current_limit != required_limit:
                            if current_limit is not None:
                                print(f"🛑 Stopping {backend_type} backend service...")
                                self.stop_backend()
                                time.sleep(SLEEP_BETWEEN_BACKENDS)

                            print(f"\n📊 Setting recursion_limit = {required_limit}")
                            self.update_recursion_limit(required_limit)

                            print(f"🚀 Starting {backend_type} backend service...")
                            self.start_backend(backend_type)
                            current_limit = required_limit

                        try:
                            parallel_text = " (Parallel)" if use_parallel else ""
                            print(f"\n🧪 Running test: {difficulty} - {algorithm}{parallel_text} (limit={required_limit})")

                            # Get base command
                            cmd = difficulty_commands[algorithm]

                            # Add backend parameter: Pod backend needs -b, Direct backend doesn't
                            if backend_type == "pod":
                                cmd += " -b"

                            # Add parallel parameter: based on configuration
                            if use_parallel and algorithm in PARALLEL_SUPPORTED_ALGORITHMS:
                                cmd += " -p"

                            print(f"📝 Executing command: {cmd}")

                            # Execute test
                            result = subprocess.run(cmd, shell=True, cwd=self.base_dir)

                            if result.returncode == 0:
                                print(f"✅ {difficulty} - {algorithm}{parallel_text} test completed")
                            else:
                                print(f"❌ {difficulty} - {algorithm}{parallel_text} test failed (return code: {result.returncode})")

                        except Exception as e:
                            print(f"❌ {difficulty} - {algorithm} test exception: {e}")

                        # Test interval
                        time.sleep(SLEEP_BETWEEN_TESTS)

                    # Stop service after completing all tests for this backend
                    print(f"🛑 Stopping {backend_type} backend service...")
                    self.stop_backend()
                    time.sleep(SLEEP_BETWEEN_BACKENDS)

                    print(f"✅ {difficulty} - {backend_type} backend tests completed")

                print(f"🎉 {difficulty.upper()} difficulty tests completed!")

            print("\n🎉 All multi-difficulty automated tests completed!")

        except KeyboardInterrupt:
            print("\n⚠️ Tests interrupted by user")
        except Exception as e:
            print(f"\n❌ Error occurred during testing: {e}")
        finally:
            self.stop_backend()





    def cleanup(self) -> None:
        """Clean up resources"""
        self.stop_backend()

def main():
    """Main function - provides interactive selection"""
    runner = TestRunner()

    def signal_handler(signum, frame):
        """Signal handler function"""
        _ = signum, frame  # Avoid unused parameter warning
        print("\n⚠️ Received interrupt signal, cleaning up...")
        runner.cleanup()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        print("🎯 Automated Test Runner")
        print("=" * 50)

        # Select running mode
        print("\nSelect running mode:")
        print("  1) Multi-difficulty automated testing (run multiple difficulties based on DIFFICULTY_TEST_CONFIG)")
        print("  2) Single test (custom configuration)")

        mode_choice = input("Please select (1-2): ").strip()

        if mode_choice == "1":
            # Multi-difficulty automated testing
            print_test_summary()

            enabled_difficulties = get_enabled_difficulties()
            if not enabled_difficulties:
                print("❌ No enabled difficulty configurations, please modify DIFFICULTY_TEST_CONFIG in the script")
                return

            confirm = input(f"\nConfirm running multi-difficulty automated tests? Will run tests for {len(enabled_difficulties)} difficulties (y/N): ").strip().lower()
            if confirm in ['y', 'yes']:
                runner.run_multi_difficulty_automation()
            else:
                print("❌ Tests cancelled")
            return

        elif mode_choice == "2":
            # Single test mode
            pass  # Continue with single test logic below
        else:
            print("❌ Invalid selection")
            return

        # Single test mode - show all 8 configurations
        print("\n📋 All possible test configurations:")
        print(f"Test difficulty: {TEST_DIFFICULTY}")
        print(f"Test range: {SINGLE_TEST_START_INDEX}-{SINGLE_TEST_END_INDEX}")
        print()

        configs = get_single_test_configs()

        # Display all configurations
        for key, config in configs.items():
            print(f"  {key}) {config['description']}")

        # Select configurations to run (supports multiple selection)
        print(f"\nSelect configurations to run (supports multiple selection, separated by commas, e.g.: 1,3,5):")
        config_choices = input("Please select configurations: ").strip()

        # Parse multiple selections
        selected_configs = []
        for choice in config_choices.split(','):
            choice = choice.strip()
            if choice in configs:
                selected_configs.append(choice)
            else:
                print(f"❌ Invalid selection: {choice}")
                return

        if not selected_configs:
            print("❌ No configurations selected")
            return

        # Confirm configurations
        print(f"\n📋 Tests to be executed:")
        for choice in selected_configs:
            config = configs[choice]
            print(f"  {choice}) {config['description']}")

        confirm = input("\nConfirm execution? (y/N): ").strip().lower()
        if confirm not in ['y', 'yes']:
            print("❌ Tests cancelled")
            return

        # Execute tests
        print(f"\n🚀 Starting execution of selected test configurations...")

        # 0. Clear log files
        runner.clear_all_logs()

        # Group configurations for execution (same backend and limit together)
        config_groups = {}
        for choice in selected_configs:
            config = configs[choice]
            key = (config['backend'], config['limit'])
            if key not in config_groups:
                config_groups[key] = []
            config_groups[key].append((choice, config))

        all_success = True
        total_configs = len(selected_configs)
        current_config = 0

        for (backend, limit), group_configs in config_groups.items():
            print(f"\n🎯 Executing {backend.upper()} backend, recursion_limit={limit} tests")
            print("=" * 60)

            # 1. Update configuration
            runner.update_recursion_limit(limit)

            # 2. Start backend
            runner.start_backend(backend)

            # 3. Run all tests in this group
            for choice, config in group_configs:
                current_config += 1

                # Build complete command
                test_cmd = config['command']

                # Add backend parameter: Pod backend needs -b, Direct backend doesn't
                if backend == "pod":
                    test_cmd += " -b"

                # Add parallel parameter: based on test configuration
                if config['parallel']:
                    test_cmd += " -p"

                print(f"\n🧪 Running configuration {current_config}/{total_configs}: {config['description']}")
                print(f"📝 Command: {test_cmd}")

                success = runner.run_test(test_cmd)
                if not success:
                    all_success = False
                    print(f"❌ Configuration {choice} failed")
                else:
                    print(f"✅ Configuration {choice} completed")

                # Test interval
                if current_config < total_configs:
                    print(f"⏳ Waiting {SLEEP_BETWEEN_TESTS} seconds...")
                    time.sleep(SLEEP_BETWEEN_TESTS)

            # 4. Stop current backend
            runner.stop_backend()

            # Configuration group interval
            if len(config_groups) > 1:
                print(f"⏳ Configuration switch waiting {SLEEP_BETWEEN_BACKENDS} seconds...")
                time.sleep(SLEEP_BETWEEN_BACKENDS)

        if all_success:
            print("\n🎉 All test configurations executed successfully!")
        else:
            print("\n⚠️ Some test configurations failed")

    except Exception as e:
        print(f"❌ Program execution failed: {e}")
    finally:
        runner.cleanup()

if __name__ == "__main__":
    main()
