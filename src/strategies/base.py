"""
Base strategy interface and strategy selector with weighted random selection.
"""

import logging
import random
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    """Base class for all growth strategies."""

    name: str = "base"

    def __init__(self, client, config: dict, analytics):
        self.client = client
        self.config = config
        self.analytics = analytics

    @abstractmethod
    async def execute(self) -> dict:
        """
        Execute the strategy.
        Returns a dict with:
            - actions_taken: int
            - details: list of action descriptions
            - strategy: str name
        """
        pass

    def get_strategy_config(self) -> dict:
        return self.config.get("strategies", {}).get(self.name, {})


class StrategySelector:
    """Weighted random strategy selector for A/B testing."""

    def __init__(self, strategies: list[BaseStrategy], config: dict):
        self.strategies = {s.name: s for s in strategies}
        self.config = config

    def select(self) -> BaseStrategy:
        """Select a strategy based on configured weights."""
        strategy_configs = self.config.get("strategies", {})
        names = []
        weights = []

        for s in self.strategies.values():
            cfg = strategy_configs.get(s.name, {})
            w = cfg.get("weight", 10)
            names.append(s.name)
            weights.append(w)

        chosen = random.choices(names, weights=weights, k=1)[0]
        logger.info("Selected strategy: %s", chosen)
        return self.strategies[chosen]

    def get(self, name: str) -> BaseStrategy:
        return self.strategies[name]
