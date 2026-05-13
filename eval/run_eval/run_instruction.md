# Run Eval Usage Instructions

## Directory Structure

```
eval/run_eval/
├── common/                     # Common components
│   ├── config.py              # Unified configuration management
│   ├── base_runner.py         # Base runner class
│   └── utils.py               # Common utility functions
├── isolated/                   # Process isolation version (recommended)
│   ├── paracache_isolated.py  # Paracache process isolation version
│   ├── react_isolated.py      # React process isolation version
│   └── rewoo_isolated.py      # ReWOO process isolation version
└── utils/                      # Runtime related tools
    ├── redeploy_pod.py        # Pod redeployment tool
    └── replace_setting_json.py # Configuration replacement tool
```

## Usage Steps

### 0. Start User Backend
```bash
python -u "paracache/test/service/start_user_service.py"
```

### 1. Navigate to Top-level Directory
Ensure commands are executed from the directory above `eval`.

### 2. Single Pipeline Test (for debugging)
```bash
python -m eval.graph.paracache_pipeline
python -m eval.graph.react_pipeline
python -m eval.graph.rewoo_pipeline
```

### 3. Batch Testing - Process Isolation Version (Recommended)

**Paracache Process Isolation Version:**
```bash
python -m eval.run_eval.isolated.paracache_isolated
```

**React Process Isolation Version:**
```bash
# React non-parallel version
python -m eval.run_eval.isolated.react_isolated

# React parallel version
python -m eval.run_eval.isolated.react_isolated parallel
```

**ReWOO Process Isolation Version:**
```bash
python -m eval.run_eval.isolated.rewoo_isolated
```


### 4. Utility Commands

**Test prometheus:**
```bash
python -m eval.run_eval.utils.redeploy_pod
```

### 5. Cleanup Commands

**If errors occur, clear staging space:**
```bash
python paracache/test/service/test_free_cluster.py
```

## Configuration Description

All configurations are managed in `eval/run_eval/common/config.py`:

- `max_parallel`: Maximum parallel processes for process isolation version (default 5)
- `concurrency`: Concurrency for async version (default 5)
- `database_path`: Test data file path
- `log_level`: Log level (default "error")
- `timeout`: Timeout duration (read from backend.user.timeout configuration)