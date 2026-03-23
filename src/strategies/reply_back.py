"""
Reply-Back Strategy — THE highest-value action in Twitter's algorithm.

Algorithm insight: Author replying back to a replier = 75x engagement weight.
This strategy monitors our own tweets for replies and responds to every one,
maximizing the most powerful algorithmic signal available.

This should run EVERY session regardless of which main strategy is selected.
"""

import logging

from src.strategies.base import BaseStrategy

logger = logging.getLogger(__name__)


REPLY_BACK_TEMPLATES = [
    "Thanks for the great point! {personalized}",
    "Appreciate the insight! {personalized}",
    "Great question — {personalized}",
    "Exactly right. {personalized}",
    "That's a really thoughtful take. {personalized}",
    "You raise an important point. {personalized}",
    "Thanks for engaging with this! {personalized}",
    "Interesting perspective — {personalized}",
]

PERSONALIZED_RESPONSES = {
    "question": [
        "From my experience in Luxembourg fund regulation, the key factor is the proportionality principle the CSSF applies.",
        "The short answer is it depends on the fund structure, but I'd be happy to break it down further.",
        "Great question — this is one of the most common misconceptions in EU fund regulation.",
        "Let me give you the practitioner's perspective on this.",
    ],
    "agreement": [
        "And it's only going to become more important as the regulatory landscape evolves.",
        "The trend is clearly accelerating — especially in the post-AIFMD II world.",
        "Glad to see others in the industry recognizing this shift.",
    ],
    "challenge": [
        "Fair pushback — the nuance here is important and I should have been clearer.",
        "You're right to challenge that — the reality is more nuanced than a tweet can capture.",
        "Good counterpoint. I'd argue the data supports my view but your angle is worth exploring.",
    ],
    "general": [
        "Would love to connect further on this topic — there's so much more to unpack.",
        "This is exactly the kind of discourse the industry needs more of.",
        "Appreciate you taking the time to engage — conversations like this drive better outcomes.",
    ],
}


class ReplyBackStrategy(BaseStrategy):
    """Monitor and reply to every reply on our tweets (75x algo boost)."""

    name = "reply_back"

    async def execute(self) -> dict:
        actions = []
        replies_sent = 0

        # Get our recent tweets
        my_tweets = await self.client.get_my_recent_tweets(count=10)

        for tweet in my_tweets:
            if not tweet.url:
                continue

            # Get replies to this tweet
            replies = await self.client.get_replies_to_tweet(tweet.url)

            for reply in replies:
                # Don't reply to ourselves
                if reply.handle == self.config["account"]["username"]:
                    continue

                # Craft a personalized reply-back
                reply_text = self._craft_reply_back(reply)

                try:
                    success = await self.client.reply_to_tweet(reply.url, reply_text)
                    if success:
                        replies_sent += 1
                        actions.append({
                            "action": "reply_back",
                            "to_user": reply.handle,
                            "original_tweet": tweet.url,
                            "reply_text": reply_text,
                        })
                        self.analytics.log_action("reply_back", {
                            "strategy": self.name,
                            "target": reply.handle,
                            "algo_boost": "75x",
                        })
                        logger.info("Replied back to @%s (75x boost!)", reply.handle)
                except Exception as e:
                    logger.error("Failed to reply back to @%s: %s", reply.handle, e)

        # Also check notifications for mentions
        notifications = await self.client.get_notifications()
        for notif in notifications:
            if notif["type"] == "mention":
                mention_tweet = notif["tweet"]
                if mention_tweet.handle == self.config["account"]["username"]:
                    continue

                reply_text = self._craft_reply_back(mention_tweet)
                try:
                    success = await self.client.reply_to_tweet(mention_tweet.url, reply_text)
                    if success:
                        replies_sent += 1
                        actions.append({
                            "action": "reply_to_mention",
                            "to_user": mention_tweet.handle,
                            "reply_text": reply_text,
                        })
                except Exception as e:
                    logger.error("Failed to reply to mention: %s", e)

        return {
            "strategy": self.name,
            "actions_taken": replies_sent,
            "details": actions,
        }

    def _craft_reply_back(self, reply_tweet) -> str:
        """Craft a contextual reply-back."""
        import random

        text = reply_tweet.text.lower()

        # Detect reply type
        if "?" in reply_tweet.text:
            category = "question"
        elif any(w in text for w in ["agree", "exactly", "true", "right", "yes", "great"]):
            category = "agreement"
        elif any(w in text for w in ["but", "however", "disagree", "not sure", "actually"]):
            category = "challenge"
        else:
            category = "general"

        personalized = random.choice(PERSONALIZED_RESPONSES[category])
        template = random.choice(REPLY_BACK_TEMPLATES)

        return template.format(personalized=personalized)
