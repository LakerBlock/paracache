# Quick Usage Guide

## 🚀 Quick Start

### 1. Run Real Data Analysis
```bash
cd eval/analyse_result
python run_simplified_analysis.py
```


## 📁 File Description

### Core Files
- `run_simplified_analysis.py` - Main execution script
- `demo_simplified_analysis.py` - Demo script (includes data generation)
- `scripts/simplified_analyzer.py` - Core analyzer

### Output Files
- `output/comparison_easy.png` - Easy difficulty comparison chart
- `output/comparison_medium.png` - Medium difficulty comparison chart
- `output/comparison_hard.png` - Hard difficulty comparison chart
- `output/comparison_expert.png` - Expert difficulty comparison chart
- `output/summary_comparison.csv` - Summary data table

### Documentation
- `README.md` - Detailed documentation
- `USAGE.md` - This quick usage guide

## 📊 Input Data Requirements

The analyzer automatically searches for CSV files in the `eval/result/` directory:

### File Naming Convention
- `{method}_result_{difficulty}.csv` - Without backend
- `{method}_result_{difficulty}_backend.csv` - With backend

### Supported Methods
- `paracache`
- `react`
- `react_parallel`
- `rewoo`

### Supported Difficulties
- `easy`
- `medium`
- `hard`
- `expert`

### Required CSV Fields
- `eval_result` - Evaluation result (0=failure, 1=success)
- `end_to_end_time` - End-to-end time (seconds)
- `total_covered_durations` - Tool execution time (seconds)
- `llm_cost` - LLM cost (USD)

## 🎯 Analysis Results

### Chart Features
- One comparison chart per difficulty level (20x7 inches)
- X-axis shows 4 methods
- Each method has 2 bars: No Backend vs Backend
- 3 subplots showing key metrics (1 row, 3 columns layout)
- Optimized font sizes and aesthetic styling
- Professional color scheme and visual effects

### Key Metrics
1. **Accuracy (%)** - Accuracy rate
2. **Avg End-to-End Time (s)** - Average end-to-end time
3. **Avg LLM Cost ($)** - Average LLM cost

## ⚠️ Notes

1. Ensure CSV file naming is correct
2. Ensure all required fields are included
3. Only successful samples will be used for time and cost metrics calculation
4. Accuracy is calculated based on all samples

## 🔧 Troubleshooting

If you encounter issues:
1. Check if file naming follows the convention
2. Confirm CSV file format is correct
3. Check console output for debug information
4. Use demo mode to verify functionality
