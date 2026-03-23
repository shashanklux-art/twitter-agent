# Twitter/X Growth Agent

Autonomous Twitter/X growth bot powered by Playwright browser automation, with strategies reverse-engineered from Twitter's open-sourced recommendation algorithm.

## Algorithm-Informed Strategy

Built around the actual engagement weights from Twitter's open-sourced algorithm:

| Signal | Algo Weight | How We Use It |
|--------|------------|---------------|
| Author replies back | **75x** | Reply-back strategy runs EVERY cycle |
| Replies | **13.5x** | Reply Guy is the highest-weighted strategy |
| Profile clicks | **12x** | Strong hooks in tweets to drive profile visits |
| Retweets | **1.0x** | Quote tweets > plain RTs (adds value) |
| Likes | **0.5x** | Used for community building, not primary |
| "Not interested" | **-74x** | Quality-first — never spam |
| Report | **-369x** | Stay professional, avoid controversy |

## Strategies

1. **Reply Guy** (40% weight) — Find relevant tweets and add expert replies
2. **Thought Leadership** (25%) — Post original insights, threads, explainers
3. **Engagement Farming** (15%) — Quote-tweet trending finance news
4. **Community Building** (15%) — Engage target accounts consistently
5. **Newsjacking** (5%) — First-mover on breaking regulatory news
6. **Reply-Back** (always) — Reply to every reply on our tweets (75x boost)

## Setup

```bash
# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Configure credentials
# Edit config/settings.yaml with your Twitter username/password/email

# Run autonomous mode
python run.py

# Run single cycle
python run.py --once

# Run specific strategy
python run.py --once --strategy reply_guy

# View performance report
python run.py --report
```

## Architecture

```
twitter-agent/
├── run.py                          # Entry point
├── config/settings.yaml            # All configuration
├── src/
│   ├── client/twitter_client.py    # Playwright browser automation
│   ├── strategies/
│   │   ├── base.py                 # Strategy interface + weighted selector
│   │   ├── reply_guy.py            # Find & reply to relevant tweets
│   │   ├── thought_leadership.py   # Original content + threads
│   │   ├── engagement.py           # Quote tweets + community building
│   │   └── reply_back.py           # Reply to all replies (75x boost)
│   ├── analytics/tracker.py        # SQLite metrics + A/B testing
│   └── orchestrator.py             # Autonomous agent loop
├── data/                           # Session cookies, analytics DB
└── logs/                           # Agent logs
```

## Key Features

- **Session persistence** — login once, cookies saved for future runs
- **Human-like behavior** — random delays, typing speed variation, scroll patterns
- **Rate limiting** — configurable daily limits per action type
- **Active hours** — only runs during configured UTC hours
- **A/B testing** — tracks strategy performance for data-driven optimization
- **Graceful shutdown** — SIGINT/SIGTERM handlers, final report on exit

## Risk Warning

Browser automation violates Twitter/X Terms of Service. Accounts may be suspended. Use at your own risk. Start with conservative rate limits and increase gradually.
