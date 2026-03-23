"""
Analytics tracker — SQLite-backed metrics for A/B testing strategies.

Tracks: actions taken, engagement received, follower growth, strategy performance.
Enables data-driven strategy selection over time.
"""

import json
import logging
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)


class AnalyticsTracker:
    """Track all bot actions and outcomes for strategy optimization."""

    def __init__(self, db_path: str = "data/analytics.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                action_type TEXT NOT NULL,
                strategy TEXT,
                metadata TEXT,
                session_id TEXT
            );

            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                metric_name TEXT NOT NULL,
                metric_value REAL NOT NULL,
                metadata TEXT
            );

            CREATE TABLE IF NOT EXISTS strategy_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                strategy TEXT NOT NULL,
                actions_taken INTEGER,
                session_id TEXT,
                details TEXT
            );

            CREATE TABLE IF NOT EXISTS daily_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT UNIQUE NOT NULL,
                followers INTEGER,
                following INTEGER,
                tweets_posted INTEGER,
                replies_sent INTEGER,
                likes_given INTEGER,
                total_actions INTEGER
            );

            CREATE INDEX IF NOT EXISTS idx_actions_strategy ON actions(strategy);
            CREATE INDEX IF NOT EXISTS idx_actions_timestamp ON actions(timestamp);
            CREATE INDEX IF NOT EXISTS idx_metrics_name ON metrics(metric_name);
        """)
        self.conn.commit()

    def log_action(self, action_type: str, metadata: dict = None, session_id: str = None):
        """Log a single action (tweet, reply, like, etc.)."""
        self.conn.execute(
            "INSERT INTO actions (timestamp, action_type, strategy, metadata, session_id) VALUES (?, ?, ?, ?, ?)",
            (
                datetime.utcnow().isoformat(),
                action_type,
                metadata.get("strategy", "") if metadata else "",
                json.dumps(metadata) if metadata else "{}",
                session_id or "",
            ),
        )
        self.conn.commit()

    def log_strategy_result(self, strategy: str, actions_taken: int, details: list, session_id: str = None):
        """Log the result of a strategy execution."""
        self.conn.execute(
            "INSERT INTO strategy_results (timestamp, strategy, actions_taken, session_id, details) VALUES (?, ?, ?, ?, ?)",
            (
                datetime.utcnow().isoformat(),
                strategy,
                actions_taken,
                session_id or "",
                json.dumps(details),
            ),
        )
        self.conn.commit()

    def log_metric(self, name: str, value: float, metadata: dict = None):
        """Log a metric (follower count, engagement rate, etc.)."""
        self.conn.execute(
            "INSERT INTO metrics (timestamp, metric_name, metric_value, metadata) VALUES (?, ?, ?, ?)",
            (
                datetime.utcnow().isoformat(),
                name,
                value,
                json.dumps(metadata) if metadata else "{}",
            ),
        )
        self.conn.commit()

    def save_daily_snapshot(self, followers: int, following: int):
        """Save daily account snapshot."""
        today = datetime.utcnow().strftime("%Y-%m-%d")
        stats = self.get_today_stats()

        self.conn.execute(
            """INSERT OR REPLACE INTO daily_snapshots
               (date, followers, following, tweets_posted, replies_sent, likes_given, total_actions)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                today,
                followers,
                following,
                stats.get("tweets", 0),
                stats.get("replies", 0),
                stats.get("likes", 0),
                stats.get("total", 0),
            ),
        )
        self.conn.commit()

    def get_today_stats(self) -> dict:
        """Get action counts for today."""
        today = datetime.utcnow().strftime("%Y-%m-%d")
        rows = self.conn.execute(
            "SELECT action_type, COUNT(*) FROM actions WHERE timestamp LIKE ? GROUP BY action_type",
            (f"{today}%",),
        ).fetchall()

        stats = {row[0]: row[1] for row in rows}
        stats["total"] = sum(stats.values())
        return stats

    def get_strategy_performance(self, days: int = 7) -> list[dict]:
        """Get strategy performance over the last N days for A/B comparison."""
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        rows = self.conn.execute(
            """SELECT strategy, COUNT(*) as executions, SUM(actions_taken) as total_actions,
                      AVG(actions_taken) as avg_actions
               FROM strategy_results
               WHERE timestamp > ?
               GROUP BY strategy
               ORDER BY total_actions DESC""",
            (cutoff,),
        ).fetchall()

        return [
            {
                "strategy": row[0],
                "executions": row[1],
                "total_actions": row[2],
                "avg_actions": round(row[3], 1),
            }
            for row in rows
        ]

    def get_follower_growth(self, days: int = 30) -> list[dict]:
        """Get follower growth over time."""
        cutoff = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")
        rows = self.conn.execute(
            "SELECT date, followers FROM daily_snapshots WHERE date > ? ORDER BY date",
            (cutoff,),
        ).fetchall()
        return [{"date": row[0], "followers": row[1]} for row in rows]

    def check_rate_limit(self, action_type: str, daily_limit: int) -> bool:
        """Check if we've hit the daily rate limit for an action type."""
        stats = self.get_today_stats()
        current = stats.get(action_type, 0)
        if current >= daily_limit:
            logger.warning("Rate limit reached for %s: %d/%d", action_type, current, daily_limit)
            return False
        return True

    def generate_report(self) -> str:
        """Generate a human-readable performance report."""
        stats = self.get_today_stats()
        perf = self.get_strategy_performance(days=7)
        growth = self.get_follower_growth(days=7)

        report = ["=" * 50, "TWITTER GROWTH AGENT — DAILY REPORT", "=" * 50, ""]

        report.append("TODAY'S ACTIONS:")
        for action, count in sorted(stats.items()):
            if action != "total":
                report.append(f"  {action}: {count}")
        report.append(f"  TOTAL: {stats.get('total', 0)}")
        report.append("")

        report.append("STRATEGY PERFORMANCE (7-day):")
        for p in perf:
            report.append(f"  {p['strategy']}: {p['executions']} runs, {p['total_actions']} actions (avg {p['avg_actions']}/run)")
        report.append("")

        if growth:
            first = growth[0]["followers"] if growth else 0
            last = growth[-1]["followers"] if growth else 0
            report.append(f"FOLLOWER GROWTH: {first} → {last} ({last - first:+d} in 7 days)")

        return "\n".join(report)

    def close(self):
        self.conn.close()
