"""
Core Playwright-based Twitter/X client.
Handles browser automation: login, session management, reading, posting, replying.
"""

import asyncio
import json
import logging
import random
import time
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page

logger = logging.getLogger(__name__)


class Tweet:
    """Represents a tweet scraped from the timeline."""

    def __init__(self, tweet_id: str, author: str, handle: str, text: str,
                 likes: int = 0, retweets: int = 0, replies: int = 0,
                 timestamp: str = "", url: str = "", has_media: bool = False):
        self.tweet_id = tweet_id
        self.author = author
        self.handle = handle
        self.text = text
        self.likes = likes
        self.retweets = retweets
        self.replies = replies
        self.timestamp = timestamp
        self.url = url
        self.has_media = has_media

    def __repr__(self):
        return f"Tweet(@{self.handle}: {self.text[:60]}...)"


class TwitterClient:
    """Playwright-based Twitter/X browser automation client."""

    BASE_URL = "https://x.com"

    def __init__(self, config: dict):
        self.config = config
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._playwright = None
        self.session_file = Path(config.get("browser", {}).get("session_file", "data/session.json"))

    async def start(self):
        """Launch browser and restore session if available."""
        self._playwright = await async_playwright().start()

        browser_cfg = self.config.get("browser", {})
        self.browser = await self._playwright.chromium.launch(
            headless=browser_cfg.get("headless", True),
            slow_mo=browser_cfg.get("slow_mo", 50),
        )

        # Restore cookies if session exists
        storage_state = None
        if self.session_file.exists():
            try:
                storage_state = str(self.session_file)
                logger.info("Restoring session from %s", self.session_file)
            except Exception:
                storage_state = None

        self.context = await self.browser.new_context(
            viewport={
                "width": browser_cfg.get("viewport_width", 1280),
                "height": browser_cfg.get("viewport_height", 900),
            },
            user_agent=browser_cfg.get("user_agent", ""),
            storage_state=storage_state,
        )
        self.page = await self.context.new_page()
        logger.info("Browser started")

    async def stop(self):
        """Save session and close browser."""
        if self.context:
            self.session_file.parent.mkdir(parents=True, exist_ok=True)
            await self.context.storage_state(path=str(self.session_file))
            logger.info("Session saved to %s", self.session_file)
        if self.browser:
            await self.browser.close()
        if self._playwright:
            await self._playwright.stop()
        logger.info("Browser stopped")

    async def login(self):
        """Log in to Twitter/X with username/password."""
        account = self.config.get("account", {})
        username = account.get("username")
        password = account.get("password")
        email = account.get("email", "")

        if not username or not password:
            raise ValueError("Twitter username and password required in config")

        logger.info("Logging in as @%s", username)
        await self.page.goto(f"{self.BASE_URL}/i/flow/login", wait_until="networkidle")
        await self._human_delay(1, 2)

        # Enter username
        username_input = self.page.locator('input[autocomplete="username"]')
        await username_input.wait_for(state="visible", timeout=15000)
        await username_input.fill(username)
        await self._human_delay(0.5, 1)
        await self.page.locator('text="Next"').click()
        await self._human_delay(1, 2)

        # Handle possible email verification step
        try:
            email_input = self.page.locator('input[data-testid="ocfEnterTextTextInput"]')
            await email_input.wait_for(state="visible", timeout=5000)
            logger.info("Email verification required")
            await email_input.fill(email or username)
            await self.page.locator('text="Next"').click()
            await self._human_delay(1, 2)
        except Exception:
            pass  # No email verification needed

        # Enter password
        password_input = self.page.locator('input[type="password"]')
        await password_input.wait_for(state="visible", timeout=10000)
        await password_input.fill(password)
        await self._human_delay(0.5, 1)
        await self.page.locator('[data-testid="LoginForm_Login_Button"]').click()
        await self._human_delay(2, 4)

        # Verify login succeeded
        try:
            await self.page.wait_for_url(f"{self.BASE_URL}/home", timeout=15000)
            logger.info("Login successful")
        except Exception:
            # Check for 2FA or other challenges
            current_url = self.page.url
            logger.warning("Login may have hit a challenge. Current URL: %s", current_url)
            raise RuntimeError(f"Login did not reach home. Stuck at: {current_url}")

        # Save session immediately after login
        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        await self.context.storage_state(path=str(self.session_file))

    async def is_logged_in(self) -> bool:
        """Check if current session is authenticated."""
        try:
            await self.page.goto(f"{self.BASE_URL}/home", wait_until="networkidle", timeout=15000)
            await self._human_delay(2, 3)
            return "/login" not in self.page.url and "/i/flow" not in self.page.url
        except Exception:
            return False

    async def ensure_logged_in(self):
        """Restore session or log in fresh."""
        if await self.is_logged_in():
            logger.info("Session is valid, already logged in")
            return
        logger.info("Session expired, logging in fresh")
        await self.login()

    # ---- POSTING ----

    async def post_tweet(self, text: str) -> bool:
        """Post a new tweet."""
        logger.info("Posting tweet: %s", text[:60])
        await self.page.goto(f"{self.BASE_URL}/compose/post", wait_until="networkidle")
        await self._human_delay(1, 2)

        # Type into compose box
        compose_box = self.page.locator('[data-testid="tweetTextarea_0"]')
        await compose_box.wait_for(state="visible", timeout=10000)
        await self._type_human(compose_box, text)
        await self._human_delay(1, 2)

        # Click post button
        post_btn = self.page.locator('[data-testid="tweetButtonInline"]')
        await post_btn.click()
        await self._human_delay(2, 3)

        logger.info("Tweet posted successfully")
        return True

    async def post_thread(self, tweets: list[str]) -> bool:
        """Post a thread of multiple tweets."""
        logger.info("Posting thread with %d tweets", len(tweets))
        await self.page.goto(f"{self.BASE_URL}/compose/post", wait_until="networkidle")
        await self._human_delay(1, 2)

        for i, tweet_text in enumerate(tweets):
            if i == 0:
                compose_box = self.page.locator('[data-testid="tweetTextarea_0"]')
            else:
                # Click "Add another tweet" button
                add_btn = self.page.locator('[data-testid="addButton"]')
                await add_btn.click()
                await self._human_delay(0.5, 1)
                compose_box = self.page.locator(f'[data-testid="tweetTextarea_{i}"]')

            await compose_box.wait_for(state="visible", timeout=10000)
            await self._type_human(compose_box, tweet_text)
            await self._human_delay(0.5, 1.5)

        # Post all
        post_btn = self.page.locator('[data-testid="tweetButtonInline"]')
        await post_btn.click()
        await self._human_delay(2, 4)

        logger.info("Thread posted successfully")
        return True

    async def reply_to_tweet(self, tweet_url: str, reply_text: str) -> bool:
        """Navigate to a tweet and post a reply."""
        logger.info("Replying to %s", tweet_url)
        await self.page.goto(tweet_url, wait_until="networkidle")
        await self._human_delay(1, 3)

        # Click reply box
        reply_box = self.page.locator('[data-testid="tweetTextarea_0"]')
        await reply_box.wait_for(state="visible", timeout=10000)
        await self._type_human(reply_box, reply_text)
        await self._human_delay(0.5, 1.5)

        # Click reply button
        reply_btn = self.page.locator('[data-testid="tweetButtonInline"]')
        await reply_btn.click()
        await self._human_delay(2, 3)

        logger.info("Reply posted")
        return True

    async def like_tweet(self, tweet_url: str) -> bool:
        """Navigate to a tweet and like it."""
        await self.page.goto(tweet_url, wait_until="networkidle")
        await self._human_delay(1, 2)

        like_btn = self.page.locator('[data-testid="like"]')
        if await like_btn.count() > 0:
            await like_btn.first.click()
            await self._human_delay(0.5, 1)
            logger.info("Liked tweet: %s", tweet_url)
            return True
        logger.info("Tweet already liked or button not found: %s", tweet_url)
        return False

    async def retweet(self, tweet_url: str) -> bool:
        """Navigate to a tweet and retweet it."""
        await self.page.goto(tweet_url, wait_until="networkidle")
        await self._human_delay(1, 2)

        rt_btn = self.page.locator('[data-testid="retweet"]')
        if await rt_btn.count() > 0:
            await rt_btn.first.click()
            await self._human_delay(0.5, 1)
            # Confirm retweet in dropdown
            confirm = self.page.locator('[data-testid="retweetConfirm"]')
            await confirm.click()
            await self._human_delay(0.5, 1)
            logger.info("Retweeted: %s", tweet_url)
            return True
        return False

    async def quote_tweet(self, tweet_url: str, comment: str) -> bool:
        """Quote-tweet with a comment."""
        await self.page.goto(tweet_url, wait_until="networkidle")
        await self._human_delay(1, 2)

        rt_btn = self.page.locator('[data-testid="retweet"]')
        await rt_btn.first.click()
        await self._human_delay(0.5, 1)

        quote_btn = self.page.get_by_text("Quote")
        await quote_btn.click()
        await self._human_delay(1, 2)

        compose_box = self.page.locator('[data-testid="tweetTextarea_0"]')
        await compose_box.wait_for(state="visible", timeout=10000)
        await self._type_human(compose_box, comment)
        await self._human_delay(0.5, 1.5)

        post_btn = self.page.locator('[data-testid="tweetButtonInline"]')
        await post_btn.click()
        await self._human_delay(2, 3)

        logger.info("Quote-tweeted: %s", tweet_url)
        return True

    # ---- READING / SCRAPING ----

    async def get_timeline_tweets(self, count: int = 20) -> list[Tweet]:
        """Scrape tweets from the home timeline."""
        await self.page.goto(f"{self.BASE_URL}/home", wait_until="networkidle")
        await self._human_delay(2, 3)

        tweets = []
        seen_ids = set()
        scroll_attempts = 0
        max_scrolls = count // 3 + 5

        while len(tweets) < count and scroll_attempts < max_scrolls:
            articles = await self.page.locator('article[data-testid="tweet"]').all()

            for article in articles:
                tweet = await self._parse_tweet_article(article)
                if tweet and tweet.tweet_id not in seen_ids:
                    seen_ids.add(tweet.tweet_id)
                    tweets.append(tweet)

            await self.page.evaluate("window.scrollBy(0, 800)")
            await self._human_delay(1, 2)
            scroll_attempts += 1

        logger.info("Scraped %d tweets from timeline", len(tweets))
        return tweets[:count]

    async def search_tweets(self, query: str, count: int = 20) -> list[Tweet]:
        """Search for tweets matching a query."""
        import urllib.parse
        encoded = urllib.parse.quote(query)
        url = f"{self.BASE_URL}/search?q={encoded}&src=typed_query&f=live"
        await self.page.goto(url, wait_until="networkidle")
        await self._human_delay(2, 3)

        tweets = []
        seen_ids = set()
        scroll_attempts = 0
        max_scrolls = count // 3 + 5

        while len(tweets) < count and scroll_attempts < max_scrolls:
            articles = await self.page.locator('article[data-testid="tweet"]').all()

            for article in articles:
                tweet = await self._parse_tweet_article(article)
                if tweet and tweet.tweet_id not in seen_ids:
                    seen_ids.add(tweet.tweet_id)
                    tweets.append(tweet)

            await self.page.evaluate("window.scrollBy(0, 800)")
            await self._human_delay(1, 2)
            scroll_attempts += 1

        logger.info("Search '%s': found %d tweets", query, len(tweets))
        return tweets[:count]

    async def get_my_recent_tweets(self, count: int = 10) -> list[Tweet]:
        """Get our own recent tweets to check for replies."""
        username = self.config["account"]["username"]
        await self.page.goto(f"{self.BASE_URL}/{username}", wait_until="networkidle")
        await self._human_delay(2, 3)

        tweets = []
        articles = await self.page.locator('article[data-testid="tweet"]').all()
        for article in articles[:count]:
            tweet = await self._parse_tweet_article(article)
            if tweet:
                tweets.append(tweet)

        logger.info("Found %d of our recent tweets", len(tweets))
        return tweets

    async def get_replies_to_tweet(self, tweet_url: str) -> list[Tweet]:
        """Get replies to a specific tweet."""
        await self.page.goto(tweet_url, wait_until="networkidle")
        await self._human_delay(2, 3)

        # Scroll a bit to load replies
        for _ in range(3):
            await self.page.evaluate("window.scrollBy(0, 600)")
            await self._human_delay(1, 1.5)

        tweets = []
        articles = await self.page.locator('article[data-testid="tweet"]').all()
        # Skip first article (the original tweet)
        for article in articles[1:]:
            tweet = await self._parse_tweet_article(article)
            if tweet:
                tweets.append(tweet)

        logger.info("Found %d replies to %s", len(tweets), tweet_url)
        return tweets

    async def get_notifications(self) -> list[dict]:
        """Check notifications for mentions and replies."""
        await self.page.goto(f"{self.BASE_URL}/notifications/mentions", wait_until="networkidle")
        await self._human_delay(2, 3)

        notifications = []
        articles = await self.page.locator('article[data-testid="tweet"]').all()
        for article in articles[:20]:
            tweet = await self._parse_tweet_article(article)
            if tweet:
                notifications.append({
                    "type": "mention",
                    "tweet": tweet,
                })

        logger.info("Found %d notifications", len(notifications))
        return notifications

    async def follow_user(self, handle: str) -> bool:
        """Follow a user by handle."""
        await self.page.goto(f"{self.BASE_URL}/{handle.lstrip('@')}", wait_until="networkidle")
        await self._human_delay(1, 2)

        follow_btn = self.page.locator('[data-testid="placementTracking"] [role="button"]')
        btn_text = await follow_btn.inner_text()
        if "Follow" in btn_text and "Following" not in btn_text:
            await follow_btn.click()
            await self._human_delay(0.5, 1)
            logger.info("Followed @%s", handle)
            return True
        logger.info("Already following @%s", handle)
        return False

    # ---- INTERNAL HELPERS ----

    async def _parse_tweet_article(self, article) -> Optional[Tweet]:
        """Parse a tweet article element into a Tweet object."""
        try:
            # Get tweet link to extract ID
            links = await article.locator('a[href*="/status/"]').all()
            tweet_url = ""
            tweet_id = ""
            for link in links:
                href = await link.get_attribute("href")
                if href and "/status/" in href:
                    tweet_url = f"{self.BASE_URL}{href}" if not href.startswith("http") else href
                    tweet_id = href.split("/status/")[-1].split("/")[0].split("?")[0]
                    break

            if not tweet_id:
                return None

            # Author info
            author_el = article.locator('[data-testid="User-Name"]')
            author_text = await author_el.inner_text() if await author_el.count() > 0 else ""
            parts = author_text.split("\n") if author_text else ["", ""]
            author = parts[0] if len(parts) > 0 else ""
            handle = ""
            for p in parts:
                if p.startswith("@"):
                    handle = p.lstrip("@")
                    break

            # Tweet text
            text_el = article.locator('[data-testid="tweetText"]')
            text = await text_el.inner_text() if await text_el.count() > 0 else ""

            # Engagement counts
            likes = await self._get_metric(article, "like")
            retweets = await self._get_metric(article, "retweet")
            replies = await self._get_metric(article, "reply")

            # Media check
            has_media = await article.locator('[data-testid="tweetPhoto"], video').count() > 0

            return Tweet(
                tweet_id=tweet_id,
                author=author,
                handle=handle,
                text=text,
                likes=likes,
                retweets=retweets,
                replies=replies,
                url=tweet_url,
                has_media=has_media,
            )
        except Exception as e:
            logger.debug("Failed to parse tweet: %s", e)
            return None

    async def _get_metric(self, article, testid: str) -> int:
        """Extract engagement count from a tweet article."""
        try:
            el = article.locator(f'[data-testid="{testid}"]')
            if await el.count() > 0:
                text = await el.inner_text()
                text = text.strip().replace(",", "")
                if not text:
                    return 0
                if "K" in text:
                    return int(float(text.replace("K", "")) * 1000)
                if "M" in text:
                    return int(float(text.replace("M", "")) * 1000000)
                return int(text)
        except (ValueError, Exception):
            pass
        return 0

    async def _type_human(self, element, text: str):
        """Type text with human-like delays between keystrokes."""
        for char in text:
            await element.press_sequentially(char, delay=random.randint(30, 80))
            if random.random() < 0.05:  # 5% chance of micro-pause
                await asyncio.sleep(random.uniform(0.1, 0.3))

    async def _human_delay(self, min_sec: float = 0.5, max_sec: float = 2.0):
        """Random delay to mimic human behavior."""
        await asyncio.sleep(random.uniform(min_sec, max_sec))
