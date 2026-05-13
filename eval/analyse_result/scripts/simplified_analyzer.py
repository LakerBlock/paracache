#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simplified evaluation result analyzer
Group by difficulty, compare 4 methods' backend/non-backend modes within each difficulty
"""
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np

plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.size'] = 12
plt.rcParams['axes.titlesize'] = 14
plt.rcParams['axes.labelsize'] = 13
plt.rcParams['xtick.labelsize'] = 11
plt.rcParams['ytick.labelsize'] = 11
plt.rcParams['legend.fontsize'] = 12

class SimplifiedAnalyzer:
    """Simplified analyzer"""

    def __init__(self):
        current_dir = Path.cwd()
        if current_dir.name == "analyse_result":
            self.result_dir = current_dir.parent / "result"
        else:
            self.result_dir = Path("eval/result")

        self.output_dir = Path("output")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.methods = ['paracache', 'react', 'react_parallel', 'rewoo']
        self.difficulties = ['easy', 'medium', 'hard', 'expert']

        self.metrics = {
            'accuracy': {'name': 'Accuracy (%)', 'format': '.1f'},
            'avg_end_to_end_time': {'name': 'Avg End-to-End Time (s)', 'format': '.1f'},
            'avg_llm_cost': {'name': 'Avg LLM Cost ($)', 'format': '.4f'}
        }

        self.data = {}
    
    def find_result_files(self) -> Dict[str, List[Path]]:
        """Find result files"""
        files_by_difficulty = {diff: [] for diff in self.difficulties}

        print(f"🔍 Searching for CSV files in directory: {self.result_dir}")
        all_files = list(self.result_dir.glob("*.csv"))
        print(f"📁 Found {len(all_files)} CSV files:")

        for file_path in all_files:
            filename = file_path.name.lower()
            print(f"  - {file_path.name}")

            difficulty = None
            for diff in self.difficulties:
                if diff in filename:
                    difficulty = diff
                    break

            if difficulty:
                files_by_difficulty[difficulty].append(file_path)
                print(f"    → Classified as: {difficulty}")
            else:
                print(f"    → Difficulty not recognized")

        print(f"\n📊 Files grouped by difficulty:")
        for diff, files in files_by_difficulty.items():
            print(f"  {diff}: {len(files)} files")
            for file in files:
                print(f"    - {file.name}")

        return files_by_difficulty
    
    def parse_filename(self, filename: str) -> Tuple[str, bool]:
        """Parse filename to get method and backend information"""
        filename = filename.lower()

        method = None
        if 'paracache' in filename:
            method = 'paracache'
        elif 'react_parallel' in filename:
            method = 'react_parallel'
        elif 'react' in filename:
            method = 'react'
        elif 'rewoo' in filename:
            method = 'rewoo'

        use_backend = 'backend' in filename

        return method, use_backend
    
    def load_and_process_data(self):
        """Load and process data"""
        files_by_difficulty = self.find_result_files()
        
        for difficulty in self.difficulties:
            print(f"\n📊 Processing {difficulty.upper()} difficulty data...")
            self.data[difficulty] = {}
            
            for file_path in files_by_difficulty[difficulty]:
                method, use_backend = self.parse_filename(file_path.name)
                
                if method:
                    try:
                        df = pd.read_csv(file_path)
                        
                        success_df = df
                        metrics = {
                            'accuracy': (df['eval_result'].sum() / len(df)) * 100,
                            'avg_end_to_end_time': success_df['end_to_end_time'].mean() if len(success_df) > 0 else 0.0,
                            'avg_total_covered_durations': success_df['total_covered_durations'].mean() if len(success_df) > 0 else 0.0,
                            'avg_llm_cost': success_df['llm_cost'].mean() if len(success_df) > 0 else 0.0,
                            'avg_input_tokens': success_df['llm_input_tokens'].mean() if len(success_df) > 0 else 0.0,
                            'avg_output_tokens': success_df['llm_output_tokens'].mean() if len(success_df) > 0 else 0.0,
                            'total_input_tokens': success_df['llm_input_tokens'].sum() if len(success_df) > 0 else 0,
                            'total_output_tokens': success_df['llm_output_tokens'].sum() if len(success_df) > 0 else 0,
                            'total_samples': len(df),
                            'success_samples': df['eval_result'].sum()
                        }
                        

                        backend_key = 'backend' if use_backend else 'no_backend'
                        if method not in self.data[difficulty]:
                            self.data[difficulty][method] = {}
                        
                        self.data[difficulty][method][backend_key] = metrics
                        
                        print(f"  ✅ {method} ({'backend' if use_backend else 'no_backend'}): {metrics['total_samples']} samples")
                        
                    except Exception as e:
                        print(f"  ❌ Failed to process file {file_path.name}: {e}")
    
    def create_comparison_charts(self):
        """Create comparison charts"""
        for difficulty in self.difficulties:
            if difficulty not in self.data or not self.data[difficulty]:
                continue
                
            self._create_difficulty_chart(difficulty)
    
    def _create_difficulty_chart(self, difficulty: str):
        """Create chart for specific difficulty"""
        fig, axes = plt.subplots(1, 3, figsize=(20, 7))
        fig.suptitle(f'{difficulty.upper()} Difficulty - Method Comparison', fontsize=18, fontweight='bold', y=0.95)
        
        for idx, (metric_key, metric_info) in enumerate(self.metrics.items()):
            ax = axes[idx]
            

            methods_data = []
            backend_data = []
            no_backend_data = []
            method_labels = []
            
            for method in self.methods:
                if method in self.data[difficulty]:
                    method_data = self.data[difficulty][method]
                    
                    backend_value = method_data.get('backend', {}).get(metric_key, 0)
                    no_backend_value = method_data.get('no_backend', {}).get(metric_key, 0)
                    
                    method_labels.append(method.replace('_', '\n'))
                    backend_data.append(backend_value)
                    no_backend_data.append(no_backend_value)
            
            if method_labels:
                x = np.arange(len(method_labels))
                width = 0.35
                

                bars1 = ax.bar(x - width/2, no_backend_data, width, label='No Backend',
                              color='#5B9BD5', alpha=0.8, edgecolor='white', linewidth=1)
                bars2 = ax.bar(x + width/2, backend_data, width, label='Backend',
                              color='#FF7F50', alpha=0.8, edgecolor='white', linewidth=1)
                

                for bars in [bars1, bars2]:
                    for bar in bars:
                        height = bar.get_height()
                        if height > 0:
                            ax.text(bar.get_x() + bar.get_width()/2., height,
                                   f'{height:{metric_info["format"]}}',
                                   ha='center', va='bottom', fontsize=11, fontweight='bold')
                
                ax.set_xlabel('Methods', fontsize=14, fontweight='bold')
                ax.set_ylabel(metric_info['name'], fontsize=14, fontweight='bold')
                ax.set_title(metric_info['name'], fontsize=15, fontweight='bold', pad=15)
                ax.set_xticks(x)
                ax.set_xticklabels(method_labels, fontsize=12)
                ax.legend(fontsize=12, loc='upper right', frameon=True, fancybox=True, shadow=True)
                ax.grid(True, alpha=0.3, linestyle='--', color='gray')
                ax.set_facecolor('#FAFAFA')  # Set background color

                # Set Y-axis tick label font size and style
                ax.tick_params(axis='y', labelsize=11)
                ax.tick_params(axis='x', labelsize=12)

                # Set axis line style
                for spine in ax.spines.values():
                    spine.set_linewidth(1.2)
                    spine.set_color('#CCCCCC')

        plt.tight_layout(pad=3.0)  # Increase spacing between subplots

        # Save chart
        chart_path = self.output_dir / f'comparison_{difficulty}.png'
        plt.savefig(chart_path, dpi=300, bbox_inches='tight', facecolor='white', edgecolor='none')
        plt.close()

        print(f"  📊 Chart saved: {chart_path}")
    
    def create_summary_table(self):
        """Create summary table"""
        summary_data = []
        
        for difficulty in self.difficulties:
            if difficulty not in self.data:
                continue
                
            for method in self.methods:
                if method not in self.data[difficulty]:
                    continue
                    
                method_data = self.data[difficulty][method]
                
                for backend_type in ['no_backend', 'backend']:
                    if backend_type in method_data:
                        metrics = method_data[backend_type]
                        
                        row = {
                            'Difficulty': difficulty,
                            'Method': method,
                            'Backend': 'Yes' if backend_type == 'backend' else 'No',
                            'Accuracy(%)': f"{metrics['accuracy']:.1f}",
                            'End-to-End Time(s)': f"{metrics['avg_end_to_end_time']:.1f}",
                            'LLM Cost($)': f"{metrics['avg_llm_cost']:.4f}",
                            'Avg Input Tokens': f"{metrics['avg_input_tokens']:.0f}",
                            'Avg Output Tokens': f"{metrics['avg_output_tokens']:.0f}",
                            'Total Input Tokens': f"{metrics['total_input_tokens']:.0f}",
                            'Total Output Tokens': f"{metrics['total_output_tokens']:.0f}",
                            'Total Samples': metrics['total_samples'],
                            'Success Samples': metrics['success_samples']
                        }
                        summary_data.append(row)
        
        if summary_data:
            df_summary = pd.DataFrame(summary_data)
            
            # Save CSV
            csv_path = self.output_dir / 'summary_comparison.csv'
            df_summary.to_csv(csv_path, index=False, encoding='utf-8-sig')

            # Print table
            print(f"\n📋 Summary Table:")
            print(df_summary.to_string(index=False))
            print(f"\n💾 Saved CSV: {csv_path}")
    
    def run_analysis(self):
        """Run complete analysis"""
        print("🚀 Starting simplified analysis...")
        print("=" * 60)

        self.load_and_process_data()

        print(f"\n📊 Creating comparison charts...")
        self.create_comparison_charts()

        print(f"\n📋 Creating summary table...")
        self.create_summary_table()

        print(f"\n✅ Analysis completed!")
        print(f"📁 Output directory: {self.output_dir}")


def main():
    """Main function"""
    analyzer = SimplifiedAnalyzer()
    analyzer.run_analysis()


if __name__ == "__main__":
    main()
