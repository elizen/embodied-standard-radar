"""Unit tests for feedback persistence, adaptive downweighting, and scoring."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.feedback import FeedbackEngine, apply_feedback_to_items, is_protected_term, score_item


class TestFeedbackEngine(unittest.TestCase):
    def test_protected_core_terms_never_penalized(self) -> None:
        for term in ("人形机器人", "具身智能", "国家标准", "强标", "人形", "具身", "humanoid", "vla"):
            self.assertTrue(is_protected_term(term), f"Expected protected: {term}")
        for term in ("春晚", "舞台花絮", "搞笑", "clickbait"):
            self.assertFalse(is_protected_term(term), f"Expected non-protected: {term}")

    def test_vote_persistence_source_tag_and_pattern_summarization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fb_path = root / "feedback.json"
            prof_path = root / "feedback_profile.json"
            engine = FeedbackEngine(feedback_path=fb_path, profile_path=prof_path)

            # 2 downvotes on noisy source with repeated CJK fluff phrase + core tags
            engine.record_vote(
                "title:d1",
                "down",
                reason="偏花边水文",
                title="某人形机器人登春晚舞台大跳秧歌引热议",
                source_id="noisy-media",
                track="industry",
                tags=["人形机器人", "国家标准", "娱乐八卦"],
            )
            engine.record_vote(
                "title:d2",
                "down",
                reason="偏花边水文",
                title="机器人春晚舞台花絮曝光：搞笑彩排全记录",
                source_id="noisy-media",
                track="industry",
                tags=["人形机器人", "具身智能", "娱乐八卦"],
            )
            # 1 downvote with English fluff token and explicit reason
            engine.record_vote(
                "title:d3",
                "down",
                reason="非关注领域",
                title="Robotic vacuum cleaner clickbait giveaway contest",
                source_id="other-src",
                track="industry",
                tags=["家电"],
            )
            # 2 upvotes on high-signal standard source
            engine.record_vote(
                "std:GB/T 48316-2026",
                "up",
                title="人形机器人通用安全规范",
                source_id="samr-gb-plans",
                track="standard",
                tags=["人形机器人", "国家标准"],
            )
            _, profile = engine.record_vote(
                "std:GB/T 48317-2026",
                "up",
                title="具身智能测评数据集技术要求",
                source_id="samr-gb-plans",
                track="standard",
                tags=["具身智能", "国家标准"],
            )

            # Reload from disk to verify atomic persistence
            reloaded = FeedbackEngine(feedback_path=fb_path, profile_path=prof_path)
            self.assertEqual(len(reloaded.votes), 5)
            self.assertTrue(prof_path.is_file())

            # Stats
            self.assertEqual(profile["stats"]["up_count"], 2)
            self.assertEqual(profile["stats"]["down_count"], 3)

            # Source weights
            sw = profile["source_weights"]
            self.assertEqual(sw["noisy-media"]["status"], "downweighted")
            self.assertLessEqual(sw["noisy-media"]["weight_delta"], -15)
            self.assertGreaterEqual(sw["noisy-media"]["weight_delta"], -30)
            self.assertEqual(sw["samr-gb-plans"]["status"], "boosted")
            self.assertEqual(sw["samr-gb-plans"]["weight_delta"], 8)

            # Tag weights: protected core tags MUST NOT be downweighted; non-core tag IS downweighted
            tw = profile["tag_weights"]
            self.assertIn("娱乐八卦", tw)
            self.assertEqual(tw["娱乐八卦"]["status"], "downweighted")
            self.assertLess(tw["娱乐八卦"]["weight_delta"], 0)
            if "人形机器人" in tw:
                self.assertGreaterEqual(tw["人形机器人"]["weight_delta"], 0)
            if "国家标准" in tw:
                self.assertGreaterEqual(tw["国家标准"]["weight_delta"], 0)

            # Patterns: repeated "春晚舞台" detected, English "clickbait" / "giveaway" detected, NO protected core term
            pats = {p["pattern"]: p for p in profile["downweighted_patterns"]}
            self.assertTrue(
                any("春晚" in p or "舞台" in p for p in pats),
                f"Expected 春晚/舞台 pattern in {list(pats.keys())}",
            )
            self.assertTrue(
                "clickbait" in pats or "giveaway" in pats,
                f"Expected clickbait/giveaway in {list(pats.keys())}",
            )
            for p_str in pats:
                self.assertFalse(is_protected_term(p_str), f"Core term leaked into patterns: {p_str}")

            # Human-readable summary lines
            summary_blob = "\n".join(profile["summary_lines"])
            self.assertIn("noisy-media", summary_blob)
            self.assertIn("👍 2", summary_blob)
            self.assertIn("👎 3", summary_blob)

            # Scoring applies source + tag + pattern downweights to unseen similar item
            unseen_fluff = {
                "project_key": "title:new-fluff",
                "title": "盘点今年春晚舞台上的机器人搞笑瞬间",
                "source_id": "noisy-media",
                "track": "industry",
                "relevance": "related",
                "tags": ["娱乐八卦"],
                "published_at": "2026-12-23",
            }
            scored_fluff = score_item(unseen_fluff, profile, reloaded.votes, reference_date=date(2026, 12, 24))
            self.assertLess(scored_fluff["weight_delta"], -25)
            self.assertGreaterEqual(len(scored_fluff["downweight_reasons"]), 2)
            self.assertIsNone(scored_fluff["feedback"])

            # High-signal official standard stays high score
            unseen_std = {
                "project_key": "std:GB/T 99999-2026",
                "title": "人形机器人核心关节接口规范",
                "source_id": "samr-gb-plans",
                "track": "standard",
                "relevance": "core",
                "std_code": "GB/T 99999-2026",
                "status": "征求意见",
                "tags": ["人形机器人", "国家标准"],
                "published_at": "2026-12-23",
            }
            scored_std = score_item(unseen_std, profile, reloaded.votes, reference_date=date(2026, 12, 24))
            self.assertGreater(scored_std["score"], 90)
            self.assertEqual(scored_std["downweight_reasons"], [])

    def test_import_merge_and_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fb_path = root / "feedback.json"
            engine = FeedbackEngine(feedback_path=fb_path)
            engine.record_vote("k1", "up", title="Keep item", source_id="s1", voted_at="2026-12-20T10:00:00+08:00")

            browser_export = root / "browser.json"
            browser_export.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "votes": {
                            "k1": {
                                "vote": "down",
                                "reason": "重复转载",
                                "title": "Keep item",
                                "source_id": "s1",
                                "voted_at": "2026-12-24T09:00:00+08:00",
                            },
                            "k2": {
                                "vote": "up",
                                "title": "Another item",
                                "source_id": "s2",
                                "voted_at": "2026-12-24T09:05:00+08:00",
                            },
                        },
                    }
                ),
                encoding="utf-8",
            )
            merged, votes, profile = engine.import_votes(browser_export)
            self.assertEqual(merged, 2)
            self.assertEqual(votes["k1"]["vote"], "down")
            self.assertEqual(votes["k2"]["vote"], "up")
            self.assertEqual(profile["stats"]["total_votes"], 2)

            # Clear k1
            votes2, profile2 = engine.record_vote("k1", "clear")
            self.assertNotIn("k1", votes2)
            self.assertEqual(profile2["stats"]["down_count"], 0)
            self.assertEqual(profile2["stats"]["up_count"], 1)

            enriched = apply_feedback_to_items(
                [{"project_key": "k2", "title": "Another item", "source_id": "s2", "relevance": "core"}],
                profile2,
                votes2,
            )
            self.assertEqual(enriched[0]["feedback"]["vote"], "up")


if __name__ == "__main__":
    unittest.main()
