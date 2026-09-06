#!/usr/bin/env python3
"""Helper to run benchmark in deterministic fallback mode (bypasses LLM rate limits)."""
import os
import sys
os.environ["AGENT_MODE"] = "fallback"

# Now import and run the benchmark
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import asyncio

# Patch settings before importing agent modules
from backend.core.config import settings
settings.AGENT_MODE = "fallback"

from scratch.benchmark_100_scenarios import run_benchmark

if __name__ == "__main__":
    pct = asyncio.run(run_benchmark())
    sys.exit(0 if pct >= 80.0 else 1)
