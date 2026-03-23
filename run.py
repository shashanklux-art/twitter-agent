#!/usr/bin/env python3
"""
Twitter Growth Agent — Launcher

Usage:
    # Run autonomous mode (default)
    python run.py

    # Run a single cycle then exit
    python run.py --once

    # Run a specific strategy once
    python run.py --once --strategy reply_guy

    # Show performance report
    python run.py --report

    # Custom config file
    python run.py --config config/settings.yaml
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.orchestrator import TwitterGrowthAgent
from src.analytics.tracker import AnalyticsTracker


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("logs/agent.log", mode="a"),
        ],
    )


def main():
    parser = argparse.ArgumentParser(description="Twitter Growth Agent")
    parser.add_argument("--config", default="config/settings.yaml", help="Config file path")
    parser.add_argument("--once", action="store_true", help="Run one cycle then exit")
    parser.add_argument("--strategy", type=str, help="Run a specific strategy (with --once)")
    parser.add_argument("--report", action="store_true", help="Show performance report")
    parser.add_argument("--verbose", "-v", action="store_true", help="Debug logging")
    args = parser.parse_args()

    # Ensure logs directory exists
    Path("logs").mkdir(exist_ok=True)
    setup_logging(args.verbose)

    if args.report:
        analytics = AnalyticsTracker()
        print(analytics.generate_report())
        analytics.close()
        return

    agent = TwitterGrowthAgent(config_path=args.config)

    if args.once:
        asyncio.run(agent.run_once(strategy_name=args.strategy))
    else:
        asyncio.run(agent.start())


if __name__ == "__main__":
    main()
