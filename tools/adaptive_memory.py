import os
import sys
import sqlite3
import json
import time
from typing import Dict, Any, Optional
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'bot_memory.db')

def _init_db():
    """Initialize the SQLite memory database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT UNIQUE,
            answer TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS platform_states (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT UNIQUE,
            state JSON,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS selector_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ats_platform TEXT NOT NULL,
            field_type TEXT NOT NULL,
            selector TEXT NOT NULL,
            success_count INTEGER DEFAULT 1,
            last_used DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(ats_platform, field_type, selector)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS apply_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            ats_name TEXT DEFAULT 'direct',
            apply_type TEXT DEFAULT 'easy_apply',
            success INTEGER DEFAULT 0,
            fields_filled INTEGER DEFAULT 0,
            pages_navigated INTEGER DEFAULT 0,
            error TEXT DEFAULT '',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Initialize immediately on import
_init_db()


class AdaptiveMemory:
    """Persistent SQLite memory bank for the Universal Job Bot.
    Uses basic exact/fuzzy matching to return previously answered questions instantly,
    reducing LLM token usage and latency.
    """

    def __init__(self):
        self.db_path = DB_PATH
        
    def _normalize(self, text: str) -> str:
        """Simple normalization: lowercase, strip punctuation and extra spaces."""
        if not text:
            return ""
        return "".join(c for c in text.lower() if c.isalnum() or c.isspace()).strip()

    def get_answer(self, question: str) -> Optional[str]:
        """Retrieve answer from memory using fuzzy token matching."""
        norm_q = self._normalize(question)
        if not norm_q:
            return None

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT question, answer FROM answers")
        rows = cursor.fetchall()
        conn.close()

        # Exact match first
        for db_q, db_ans in rows:
            if self._normalize(db_q) == norm_q:
                return db_ans

        # Fuzzy token match (>= 60% token overlap — catches synonym variations)
        q_tokens = set(norm_q.split())
        if len(q_tokens) < 3:
            return None  # Too short for fuzzy matching

        best_match = None
        best_score = 0.0
        for db_q, db_ans in rows:
            db_tokens = set(self._normalize(db_q).split())
            if not db_tokens:
                continue
            # Jaccard similarity
            intersection = q_tokens & db_tokens
            union = q_tokens | db_tokens
            score = len(intersection) / len(union) if union else 0
            if score > best_score and score >= 0.60:
                best_score = score
                best_match = db_ans

        if best_match:
            print(f"   ⚡ Memory Bank Fuzzy Hit ({best_score:.0%} match)")
        return best_match

    def save_answer(self, question: str, answer: str):
        """Save a new question-answer pair to memory."""
        if not question or not answer:
            return
            
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO answers (question, answer) VALUES (?, ?)",
                (question.strip(), answer.strip())
            )
            conn.commit()
        except sqlite3.IntegrityError:
            # Update existing if it exists
            cursor.execute(
                "UPDATE answers SET answer = ?, timestamp = CURRENT_TIMESTAMP WHERE question = ?",
                (answer.strip(), question.strip())
            )
            conn.commit()
        finally:
            conn.close()

    def get_platform_state(self, platform: str) -> dict:
        """Get saved state (e.g., dynamic selectors) for a platform."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT state FROM platform_states WHERE platform = ?", (platform,))
        row = cursor.fetchone()
        conn.close()
        
        if row and row[0]:
            try:
                return json.loads(row[0])
            except:
                return {}
        return {}

    def save_platform_state(self, platform: str, state_dict: dict):
        """Save dynamic state for a platform."""
        state_json = json.dumps(state_dict)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
             cursor.execute(
                "INSERT INTO platform_states (platform, state) VALUES (?, ?)",
                (platform, state_json)
            )
        except sqlite3.IntegrityError:
             cursor.execute(
                "UPDATE platform_states SET state = ?, timestamp = CURRENT_TIMESTAMP WHERE platform = ?",
                (state_json, platform)
            )
        conn.commit()
        conn.close()

    # ── Selector Cache (Self-Healing) ─────────────────────────────────────

    def cache_selector(self, ats_platform: str, field_type: str, selector: str):
        """Cache a working selector for an ATS platform."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO selector_cache (ats_platform, field_type, selector) VALUES (?, ?, ?)",
                (ats_platform, field_type, selector)
            )
        except sqlite3.IntegrityError:
            cursor.execute(
                "UPDATE selector_cache SET success_count = success_count + 1, "
                "last_used = CURRENT_TIMESTAMP WHERE ats_platform = ? AND field_type = ? AND selector = ?",
                (ats_platform, field_type, selector)
            )
        conn.commit()
        conn.close()

    def get_cached_selectors(self, ats_platform: str, field_type: str) -> list[str]:
        """Get cached selectors for an ATS platform, ordered by success count."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT selector FROM selector_cache WHERE ats_platform = ? AND field_type = ? "
            "ORDER BY success_count DESC LIMIT 5",
            (ats_platform, field_type)
        )
        rows = cursor.fetchall()
        conn.close()
        return [r[0] for r in rows]

    # ── Application Analytics ─────────────────────────────────────────────

    def log_apply_attempt(self, platform: str, ats_name: str = "direct",
                          apply_type: str = "easy_apply", success: bool = False,
                          fields_filled: int = 0, pages_navigated: int = 0,
                          error: str = ""):
        """Log an application attempt for analytics."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO apply_analytics "
            "(platform, ats_name, apply_type, success, fields_filled, pages_navigated, error) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (platform, ats_name, apply_type, 1 if success else 0,
             fields_filled, pages_navigated, error[:500])
        )
        conn.commit()
        conn.close()

    def get_analytics_summary(self) -> dict:
        """Get analytics summary for application performance."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Overall stats
        cursor.execute("SELECT COUNT(*), SUM(success) FROM apply_analytics")
        row = cursor.fetchone()
        total = row[0] or 0
        successes = row[1] or 0

        # Per ATS stats
        cursor.execute(
            "SELECT ats_name, COUNT(*), SUM(success) FROM apply_analytics "
            "GROUP BY ats_name ORDER BY COUNT(*) DESC"
        )
        ats_stats = {}
        for ats_name, count, succ in cursor.fetchall():
            ats_stats[ats_name] = {
                "total": count,
                "success": succ or 0,
                "rate": f"{((succ or 0) / count * 100):.0f}%" if count > 0 else "0%",
            }

        conn.close()

        return {
            "total_attempts": total,
            "total_success": successes,
            "overall_rate": f"{(successes / total * 100):.0f}%" if total > 0 else "0%",
            "by_ats": ats_stats,
        }


# Singleton instance
memory_bank = AdaptiveMemory()
