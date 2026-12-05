#!/usr/bin/env python3
"""
SatQuery AI — Empirical Benchmark CLI Runner (SIH 2026 PS 26167)
Delegates directly to scripts.evaluate_benchmarks.run_live_benchmark_evaluation
to guarantee zero hardcoded or fabricated metrics.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.evaluate_benchmarks import run_live_benchmark_evaluation


def main():
    parser = argparse.ArgumentParser(description="SatQuery AI Formal Benchmark Harness")
    parser.add_argument(
        "--suite",
        type=str,
        default="all",
        choices=["rsvqa", "grounding", "levir", "cdvqa", "bigearthnet", "all"],
        help="Benchmark suite to run dynamically"
    )
    args = parser.parse_args()
    suite = "levir" if args.suite == "cdvqa" else args.suite
    run_live_benchmark_evaluation(suite)


if __name__ == "__main__":
    main()
