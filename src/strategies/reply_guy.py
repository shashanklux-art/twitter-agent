"""
Reply Guy Strategy — highest-value growth tactic per Twitter's algorithm.

Algorithm insight: Replies have 13.5x weight, and author replying back = 75x boost.
This strategy finds relevant tweets and adds valuable, engaging replies
designed to trigger conversation (and get the author to reply back).
"""

import logging
import random

from src.strategies.base import BaseStrategy

logger = logging.getLogger(__name__)


class ReplyGuyStrategy(BaseStrategy):
    """Find relevant tweets in our niche and add high-value replies."""

    name = "reply_guy"

    async def execute(self) -> dict:
        cfg = self.get_strategy_config()
        targets = cfg.get("targets", [])
        max_replies = cfg.get("max_replies_per_session", 15)

        actions = []
        replies_sent = 0

        # Shuffle targets for variety
        search_terms = random.sample(targets, min(len(targets), 5))

        for term in search_terms:
            if replies_sent >= max_replies:
                break

            tweets = await self.client.search_tweets(term, count=10)

            for tweet in tweets:
                if replies_sent >= max_replies:
                    break

                # Skip our own tweets
                if tweet.handle == self.config["account"]["username"]:
                    continue

                # Skip tweets with very low engagement (likely bots)
                if tweet.likes == 0 and tweet.replies == 0:
                    continue

                # Skip tweets that are too short to reply meaningfully
                if len(tweet.text) < 30:
                    continue

                # Generate a reply
                reply = await self._craft_reply(tweet)
                if not reply:
                    continue

                try:
                    success = await self.client.reply_to_tweet(tweet.url, reply)
                    if success:
                        replies_sent += 1
                        actions.append({
                            "action": "reply",
                            "target_tweet": tweet.url,
                            "target_author": tweet.handle,
                            "reply_text": reply,
                            "search_term": term,
                        })
                        self.analytics.log_action("reply", {
                            "strategy": self.name,
                            "target": tweet.handle,
                            "tweet_id": tweet.tweet_id,
                        })
                        logger.info("Replied to @%s: %s", tweet.handle, reply[:60])
                except Exception as e:
                    logger.error("Failed to reply to %s: %s", tweet.url, e)

        return {
            "strategy": self.name,
            "actions_taken": replies_sent,
            "details": actions,
        }

    async def _craft_reply(self, tweet) -> str:
        """
        Craft a contextual reply designed to:
        1. Add genuine value (algo rewards quality engagement)
        2. Ask a question or invite response (triggers 75x author-reply-back boost)
        3. Stay professional and on-topic
        """
        text = tweet.text.lower()

        # Match tweet content to our expertise areas and craft relevant replies
        reply_templates = self._get_relevant_templates(text)
        if not reply_templates:
            return None

        return random.choice(reply_templates)

    def _get_relevant_templates(self, tweet_text: str) -> list[str]:
        """Return relevant reply templates based on tweet content."""
        templates = []

        # UCITS / fund regulation
        if any(kw in tweet_text for kw in ["ucits", "fund regulation", "fund law", "directive"]):
            templates = [
                "Great point. Luxembourg's UCITS framework has been evolving significantly — the CSSF's recent FAQ updates clarify several grey areas around delegation and substance requirements. What's your take on the substance thresholds?",
                "This is key for cross-border distribution. The revised UCITS regime under the CBD framework actually simplifies pre-marketing — but the devil's in the national transposition details. Have you seen divergence across EU jurisdictions?",
                "Interesting perspective. One often-overlooked aspect is how the CSSF's circular 18/698 on governance interacts with this. The board oversight requirements create real operational challenges for smaller managers.",
            ]

        # AIFMD
        elif any(kw in tweet_text for kw in ["aifmd", "alternative fund", "aif", "private equity fund"]):
            templates = [
                "The AIFMD II revisions are going to reshape how third-country AIFMs access the EU market. Luxembourg's existing infrastructure gives it a first-mover advantage here. What aspects do you think will have the biggest impact?",
                "Spot on. The loan origination provisions in AIFMD II are particularly interesting for Luxembourg — the SCSp/SCA structures are well-positioned for credit fund strategies. How are you seeing managers prepare?",
                "This is a critical development. Luxembourg's CSSF has historically taken a pragmatic approach to AIFMD supervision, which is why ~60% of EU AIFs are domiciled there. Curious how this will shift the landscape.",
            ]

        # Crypto / MiCAR
        elif any(kw in tweet_text for kw in ["micar", "crypto regulation", "digital asset", "token", "defi regulation"]):
            templates = [
                "MiCAR implementation is fascinating to watch from Luxembourg's perspective — the CSSF is positioning itself as a hub for compliant crypto-asset service providers. The licensing timeline is ambitious though. How realistic do you think the deadlines are?",
                "This is going to be transformative. Luxembourg already has the blockchain-friendly legal framework (2019 Blockchain Law) — MiCAR adds the EU-wide passport. Curious which CASP services you see growing fastest?",
            ]

        # ESG / sustainable finance
        elif any(kw in tweet_text for kw in ["esg", "sfdr", "taxonomy", "sustainable finance", "green bond"]):
            templates = [
                "SFDR compliance has been a major pain point for Luxembourg fund managers. The level 2 RTS reporting requirements are particularly challenging for Art. 8/9 funds. What's been your experience with the data availability?",
                "Important topic. Luxembourg has positioned itself strongly here — LuxSE's green bond segment and the LSFI are driving standards. But the taxonomy alignment reporting still needs work. What metrics do you focus on?",
            ]

        # Compliance / regulatory
        elif any(kw in tweet_text for kw in ["compliance", "regulatory", "cssf", "regulator", "supervision"]):
            templates = [
                "Regulatory compliance keeps getting more complex. Luxembourg's approach of proportionality helps, but the CSSF's recent enforcement actions signal a tightening trend. Are you seeing similar patterns in your jurisdiction?",
                "This resonates. The challenge is always balancing robust compliance with operational efficiency. Luxembourg's regulatory sandbox initiatives are interesting in this context. What tools are you using to manage the burden?",
            ]

        # Fintech
        elif any(kw in tweet_text for kw in ["fintech", "regtech", "wealthtech", "insurtech"]):
            templates = [
                "Fintech regulation is at an inflection point. Luxembourg's approach — regulated sandbox + EU passport — creates a unique proposition. What's your view on the regulatory-innovation balance?",
                "Great insight. The intersection of fintech and fund services is where Luxembourg really shines — automated fund administration, tokenized fund shares, digital reporting. Which innovation excites you most?",
            ]

        # Tax
        elif any(kw in tweet_text for kw in ["tax", "transfer pricing", "beps", "pillar two", "substance"]):
            templates = [
                "Tax transparency continues to reshape Luxembourg's fund industry. The ATAD implementation and Pillar Two rules are creating real structural decisions for fund managers. How are you seeing structures adapt?",
                "Important point. Luxembourg's participation exemption and extensive treaty network remain competitive, but substance requirements keep increasing. What's the minimum viable substance you're advising?",
            ]

        # General finance
        elif any(kw in tweet_text for kw in ["finance", "banking", "investment", "capital market"]):
            templates = [
                "Interesting take. From a Luxembourg perspective, this connects to the broader EU capital markets union agenda. The regulatory harmonization benefits are clear, but implementation complexity is real. What's your biggest concern?",
                "This is an important development for the industry. Luxembourg's financial center has been adapting quickly — curious to hear how this is playing out in your market?",
            ]

        return templates
