#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Run simplified evaluation result analysis
Group by difficulty, compare 4 methods' backend/non-backend modes within each difficulty
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent / "scripts"))

from scripts.simplified_analyzer import SimplifiedAnalyzer


def main():
    """Main function"""
    print("📊 Simplified Evaluation Result Analysis Tool")
    print("=" * 60)
    print("🎯 Analysis Goals:")
    print("  - Group by difficulty (easy/medium/hard/expert)")
    print("  - Compare 4 methods within each difficulty")
    print("  - Compare backend vs no-backend for each method")
    print("  - Generate clear comparison charts and summary tables")
    print()

    try:
        confirm = input("Start analysis? (y/n): ").strip().lower()
        if confirm not in ['y', 'yes', '']:
            print("❌ Analysis cancelled")
            return

        analyzer = SimplifiedAnalyzer()
        analyzer.run_analysis()

        print("\n🎉 Analysis completed!")
        print("\n📁 Output files:")
        print("  - comparison_easy.png    - Easy difficulty comparison chart")
        print("  - comparison_medium.png  - Medium difficulty comparison chart")
        print("  - comparison_hard.png    - Hard difficulty comparison chart")
        print("  - comparison_expert.png  - Expert difficulty comparison chart")
        print("  - summary_comparison.csv - Summary comparison table")

        print("\n💡 Chart description:")
        print("  - X-axis: 4 methods (paracache, react, react_parallel, rewoo)")
        print("  - Each method has 2 bars: No Backend (light blue) vs Backend (orange)")
        print("  - 3 subplots show key metrics: accuracy, end-to-end time, LLM cost")

    except KeyboardInterrupt:
        print("\n❌ Analysis interrupted by user")
    except Exception as e:
        print(f"\n❌ Analysis failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
