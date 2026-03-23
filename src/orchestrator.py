"""
Autonomous Agent Orchestrator — the brain that runs everything.

Manages the session loop:
1. Wake up at configured intervals
2. Check rate limits
3. Always run reply-back first (75x algo boost)
4. Select and execute a weighted-random strategy
5. Log everything for A/B testing
6. Sleep until next cycle
"""

import asyncio
import logging
import random
import signal
import sys
import uuid
from datetime import datetime
from pathlib import Path

import yaml

from src.client.twitter_client import TwitterClient
from src.analytics.tracker import AnalyticsTracker
from src.strategies.base import StrategySelector
from src.strategies.reply_guy import ReplyGuyStrategy
from src.strategies.thought_leadership import ThoughtLeadershipStrategy
from src.strategies.engagement import (
    EngagementFarmingStrategy,
    CommunityBuildingStrategy,
    NewsjackingStrategy,
)
from src.strategies.reply_back import ReplyBackStrategy

logger = logging.getLogger(__name__)


class TwitterGrowthAgent:
    """Autonomous Twitter growth agent."""

    def __init__(self, config_path: str = "config/settings.yaml"):
        with open(config_path) as f:
            self.config = yaml.safe_load(f)

        self.client = TwitterClient(self.config)
        self.analytics = AnalyticsTracker(
            self.config.get("analytics", {}).get("db_path", "data/analytics.db")
        )

        # Initialize strategies
        self.reply_back = ReplyBackStrategy(self.client, self.config, self.analytics)

        strategies = [
            ReplyGuyStrategy(self.client, self.config, self.analytics),
            ThoughtLeadershipStrategy(self.client, self.config, self.analytics),
            EngagementFarmingStrategy(self.client, self.config, self.analytics),
            CommunityBuildingStrategy(self.client, self.config, self.analytics),
            NewsjackingStrategy(self.client, self.config, self.analytics),
        ]
        self.selector = StrategySelector(strategies, self.config)

        self._running = False
        self._session_id = None

    async def start(self):
        """Start the autonomous agent loop."""
        logger.info("=" * 60)
        logger.info("TWITTER GROWTH AGENT STARTING")
        logger.info("=" * 60)

        self._running = True
        self._setup_signal_handlers()

        # Start browser and login
        await self.client.start()
        await self.client.ensure_logged_in()

        logger.info("Agent is live. Entering autonomous loop.")

        while self._running:
            try:
                await self._run_cycle()
            except Exception as e:
                logger.error("Cycle error: %s", e, exc_info=True)

            # Calculate next wake time
            delay = self._get_sleep_duration()
            logger.info("Sleeping for %d minutes until next cycle", delay // 60)
            await asyncio.sleep(delay)

        await self.shutdown()

    async def _run_cycle(self):
        """Execute one full cycle of the agent."""
        self._session_id = str(uuid.uuid4())[:8]
        logger.info("--- Cycle %s started at %s ---", self._session_id, datetime.utcnow().isoformat())

        # Check if we're within active hours
        if not self._is_active_hours():
            logger.info("Outside active hours. Skipping cycle.")
            return

        rate_limits = self.config.get("rate_limits", {})
        today_stats = self.analytics.get_today_stats()

        # Check overall daily limits
        total_today = today_stats.get("total", 0)
        max_daily = (
            rate_limits.get("tweets_per_day", 30) +
            rate_limits.get("replies_per_day", 80) +
            rate_limits.get("likes_per_day", 100)
        )
        if total_today >= max_daily:
            logger.warning("Daily action limit reached (%d). Skipping cycle.", total_today)
            return

        # ALWAYS run reply-back first — 75x is the highest-value action
        logger.info("Step 1: Reply-back sweep (75x algo boost)")
        try:
            rb_result = await self.reply_back.execute()
            self.analytics.log_strategy_result(
                "reply_back", rb_result["actions_taken"], rb_result["details"], self._session_id
            )
            logger.info("Reply-back: %d actions", rb_result["actions_taken"])
        except Exception as e:
            logger.error("Reply-back failed: %s", e)

        # Select and run a main strategy
        logger.info("Step 2: Running main strategy")
        strategy = self.selector.select()

        # Check specific rate limits for this strategy type
        if strategy.name == "reply_guy" and not self.analytics.check_rate_limit(
            "reply", rate_limits.get("replies_per_day", 80)
        ):
            logger.info("Reply limit reached, falling back to thought_leadership")
            strategy = self.selector.get("thought_leadership")

        try:
            result = await strategy.execute()
            self.analytics.log_strategy_result(
                strategy.name, result["actions_taken"], result["details"], self._session_id
            )
            logger.info(
                "Strategy '%s': %d actions taken",
                strategy.name,
                result["actions_taken"],
            )
        except Exception as e:
            logger.error("Strategy '%s' failed: %s", strategy.name, e, exc_info=True)

        # Generate and log report periodically
        if random.random() < 0.2:  # 20% of cycles
            report = self.analytics.generate_report()
            logger.info("\n%s", report)

        logger.info("--- Cycle %s complete ---", self._session_id)

    def _is_active_hours(self) -> bool:
        """Check if current hour is within configured active hours."""
        rate_limits = self.config.get("rate_limits", {})
        start = rate_limits.get("active_hours_start", 8)
        end = rate_limits.get("active_hours_end", 22)
        current_hour = datetime.utcnow().hour
        return start <= current_hour < end

    def _get_sleep_duration(self) -> int:
        """Calculate sleep duration between cycles with randomization."""
        rate_limits = self.config.get("rate_limits", {})
        min_delay = rate_limits.get("min_delay_between_actions_sec", 30)
        max_delay = rate_limits.get("max_delay_between_actions_sec", 120)

        # Base sleep: 10-20 minutes between cycles
        base_sleep = random.randint(600, 1200)

        # Add randomization to avoid pattern detection
        jitter = random.randint(-120, 120)

        return max(min_delay, base_sleep + jitter)

    def _setup_signal_handlers(self):
        """Handle graceful shutdown on SIGINT/SIGTERM."""
        def handle_signal(signum, frame):
            logger.info("Received signal %d, shutting down gracefully...", signum)
            self._running = False

        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)

    async def shutdown(self):
        """Clean shutdown."""
        logger.info("Shutting down agent...")
        report = self.analytics.generate_report()
        logger.info("\nFINAL REPORT:\n%s", report)
        self.analytics.close()
        await self.client.stop()
        logger.info("Agent stopped.")

    async def run_once(self, strategy_name: str = None):
        """Run a single cycle (useful for testing)."""
        await self.client.start()
        await self.client.ensure_logged_in()

        self._session_id = "test"

        if strategy_name:
            strategy = self.selector.get(strategy_name)
            result = await strategy.execute()
        else:
            await self._run_cycle()
            result = None

        await self.client.stop()
        return result
