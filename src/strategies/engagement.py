"""
Engagement Farming & Community Building strategies.

Algorithm insights:
- Quote tweets with commentary get more distribution than plain RTs (1.0x)
- Engaging with target accounts builds your SimClusters association
- Consistent engagement with niche accounts boosts TweepCred
"""

import logging
import random

from src.strategies.base import BaseStrategy

logger = logging.getLogger(__name__)


class EngagementFarmingStrategy(BaseStrategy):
    """Quote-tweet and comment on trending finance news."""

    name = "engagement_farming"

    async def execute(self) -> dict:
        cfg = self.get_strategy_config()
        topics = cfg.get("topics", [])
        max_quotes = cfg.get("max_quotes_per_session", 5)

        actions = []
        quotes_made = 0

        search_terms = random.sample(topics, min(len(topics), 3))

        for term in search_terms:
            if quotes_made >= max_quotes:
                break

            tweets = await self.client.search_tweets(term, count=10)

            for tweet in tweets:
                if quotes_made >= max_quotes:
                    break

                # Only quote tweets with decent engagement (worth amplifying)
                if tweet.likes < 5 or tweet.retweets < 2:
                    continue

                # Skip our own tweets
                if tweet.handle == self.config["account"]["username"]:
                    continue

                comment = self._generate_quote_comment(tweet)
                if not comment:
                    continue

                try:
                    success = await self.client.quote_tweet(tweet.url, comment)
                    if success:
                        quotes_made += 1
                        actions.append({
                            "action": "quote_tweet",
                            "original": tweet.url,
                            "comment": comment,
                        })
                        self.analytics.log_action("quote_tweet", {
                            "strategy": self.name,
                            "target": tweet.handle,
                        })
                except Exception as e:
                    logger.error("Failed to quote tweet: %s", e)

        return {
            "strategy": self.name,
            "actions_taken": quotes_made,
            "details": actions,
        }

    def _generate_quote_comment(self, tweet) -> str | None:
        """Generate a quote-tweet comment that adds value."""
        text = tweet.text.lower()

        comments = []

        if any(kw in text for kw in ["regulation", "compliance", "regulatory"]):
            comments = [
                f"This is exactly why regulatory intelligence matters. @{tweet.handle} highlights a critical point that many overlook in the rush to comply.",
                f"Important signal for the industry. The regulatory landscape is shifting faster than most realize — this is worth watching closely.",
                f"Spot on analysis. From a Luxembourg perspective, this connects to broader EU harmonization trends that will reshape fund management.",
            ]
        elif any(kw in text for kw in ["fund", "asset management", "investment"]):
            comments = [
                f"Key insight for fund managers. The intersection of regulation and product innovation is where the next competitive advantages will emerge.",
                f"This is the kind of development that separates proactive managers from reactive ones. Worth a close read.",
            ]
        elif any(kw in text for kw in ["fintech", "crypto", "digital", "blockchain"]):
            comments = [
                f"The digital transformation of finance isn't slowing down. The jurisdictions that get regulation right will attract the most innovation.",
                f"This is why I'm bullish on regulated digital finance hubs. The compliance-first approach will win in the long run.",
            ]
        elif any(kw in text for kw in ["tax", "beps", "pillar"]):
            comments = [
                f"Tax transparency is reshaping global fund structures. The smart money is already adapting — this is a leading indicator.",
            ]

        if not comments:
            comments = [
                f"Important development worth following. This has implications across EU financial services.",
                f"Interesting perspective. The ripple effects of this will be felt across the industry.",
            ]

        return random.choice(comments)


class CommunityBuildingStrategy(BaseStrategy):
    """Engage with target accounts to build relationships and SimClusters authority."""

    name = "community_building"

    async def execute(self) -> dict:
        cfg = self.get_strategy_config()
        target_accounts = cfg.get("target_accounts", [])
        max_engagements = cfg.get("max_engagements_per_session", 10)

        actions = []
        engagements = 0

        random.shuffle(target_accounts)

        for handle in target_accounts:
            if engagements >= max_engagements:
                break

            handle_clean = handle.lstrip("@")

            try:
                # Search for recent tweets from this account
                tweets = await self.client.search_tweets(f"from:{handle_clean}", count=5)

                for tweet in tweets:
                    if engagements >= max_engagements:
                        break

                    # Like the tweet
                    liked = await self.client.like_tweet(tweet.url)
                    if liked:
                        engagements += 1
                        actions.append({
                            "action": "like",
                            "target": handle_clean,
                            "tweet": tweet.url,
                        })

                    # Sometimes reply too (higher value than just liking)
                    if random.random() < 0.4 and tweet.text and len(tweet.text) > 30:
                        reply = self._generate_community_reply(tweet)
                        if reply:
                            await self.client.reply_to_tweet(tweet.url, reply)
                            engagements += 1
                            actions.append({
                                "action": "reply",
                                "target": handle_clean,
                                "tweet": tweet.url,
                                "reply": reply,
                            })

                self.analytics.log_action("community_engage", {
                    "strategy": self.name,
                    "target": handle_clean,
                })

            except Exception as e:
                logger.error("Failed to engage with @%s: %s", handle_clean, e)

        return {
            "strategy": self.name,
            "actions_taken": engagements,
            "details": actions,
        }

    def _generate_community_reply(self, tweet) -> str | None:
        """Generate a supportive, relationship-building reply."""
        replies = [
            "Great insight — thanks for sharing this. Really valuable for the community.",
            "This is an important point that doesn't get enough attention. Appreciate you highlighting it.",
            "Excellent breakdown. Would love to hear more about how you see this evolving.",
            "Very timely. This is exactly the kind of analysis the industry needs right now.",
            "Spot on. This aligns with what we're seeing from the regulatory side as well.",
        ]
        return random.choice(replies)


class NewsjackingStrategy(BaseStrategy):
    """Monitor breaking news and be first to comment with expert analysis."""

    name = "newsjacking"

    async def execute(self) -> dict:
        cfg = self.get_strategy_config()
        keywords = cfg.get("keywords", [])

        actions = []
        comments = 0

        for kw in keywords:
            tweets = await self.client.search_tweets(kw, count=5)

            for tweet in tweets:
                # Look for tweets from official/news accounts with fresh engagement
                if tweet.likes < 3:
                    continue
                if tweet.handle == self.config["account"]["username"]:
                    continue

                reply = self._generate_news_comment(tweet)
                if reply:
                    try:
                        success = await self.client.reply_to_tweet(tweet.url, reply)
                        if success:
                            comments += 1
                            actions.append({
                                "action": "news_reply",
                                "tweet": tweet.url,
                                "reply": reply,
                            })
                            self.analytics.log_action("newsjack", {
                                "strategy": self.name,
                                "keyword": kw,
                            })
                    except Exception as e:
                        logger.error("Newsjack reply failed: %s", e)

                    # Only one reply per keyword to avoid spam
                    break

        return {
            "strategy": self.name,
            "actions_taken": comments,
            "details": actions,
        }

    def _generate_news_comment(self, tweet) -> str:
        text = tweet.text.lower()

        if "cssf" in text:
            return "This is significant. The CSSF has been increasingly active — this signals the direction of travel for Luxembourg's financial supervision. Key implications for fund managers and their compliance frameworks."
        elif "circular" in text or "regulation" in text:
            return "Important regulatory development. The implementation timeline and scope will be critical to watch. Early movers who adapt their compliance frameworks now will have a significant advantage."
        elif "tax" in text:
            return "This will reshape structuring decisions across the industry. The substance and economic rationale requirements continue to tighten — pure tax optimization is no longer sufficient."
        else:
            return "Noteworthy development for the financial services industry. The regulatory trajectory here has been clear — this formalizes what many expected. Worth monitoring the implementation details closely."
