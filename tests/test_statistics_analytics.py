import unittest
from datetime import date, timedelta

from wellbeing_journal_analytics import WellbeingAPI
from wellbeing_journal_analytics import statistics as stats
from wellbeing_journal_analytics.sentiment import analyze_sentiment, keywords


def seeded_api(days=30):
    api = WellbeingAPI()
    start = date(2026, 11, 1)
    for i in range(days):
        sleep = 6.0 + (i % 5) * 0.5          # 6.0 .. 8.0
        mood = 4.0 + (sleep - 6.0) * 2.0     # mood tracks sleep exactly
        api.create_entry({
            "date": (start + timedelta(days=i)).isoformat(),
            "mood": mood, "energy": mood, "stress": 11 - mood,
            "sleep_hours": sleep, "sleep_quality": sleep,
            "activities": ["walk"] if i % 2 == 0 else ["reading"],
            "tags": ["calm"] if mood >= 7 else ["busy"],
            "notes": "Calm happy day" if mood >= 7 else "Tired stressed day",
        })
    return api


class StatisticsTests(unittest.TestCase):
    def test_mean_median_mode(self):
        self.assertEqual(stats.mean([1, 2, 3]), 2.0)
        self.assertEqual(stats.median([1, 3, 2]), 2.0)
        self.assertEqual(stats.median([1, 2, 3, 4]), 2.5)
        self.assertEqual(stats.mode([1, 2, 2, 3]), 2.0)
        self.assertIsNone(stats.mean([]))
        self.assertIsNone(stats.mean([None, None]))

    def test_percentile_and_describe(self):
        self.assertEqual(stats.percentile([0, 10], 50), 5.0)
        described = stats.describe([1, 2, 3, 4, 5])
        self.assertEqual(described["count"], 5)
        self.assertEqual(described["min"], 1.0)
        self.assertEqual(described["max"], 5.0)
        self.assertEqual(stats.describe([])["count"], 0)

    def test_rolling_average(self):
        self.assertEqual(stats.rolling_average([1, 2, 3, 4], 2),
                         [None, 1.5, 2.5, 3.5])
        with self.assertRaises(ValueError):
            stats.rolling_average([1], 0)

    def test_exponential_smoothing(self):
        result = stats.exponential_smoothing([10, 0], alpha=0.5)
        self.assertEqual(result, [10.0, 5.0])

    def test_linear_regression(self):
        fit = stats.linear_regression([0, 1, 2, 3], [1, 3, 5, 7])
        self.assertEqual(fit["slope"], 2.0)
        self.assertEqual(fit["intercept"], 1.0)
        self.assertEqual(fit["r_squared"], 1.0)

    def test_pearson_and_spearman(self):
        self.assertEqual(stats.pearson([1, 2, 3, 4], [2, 4, 6, 8]), 1.0)
        self.assertEqual(stats.pearson([1, 2, 3, 4], [8, 6, 4, 2]), -1.0)
        self.assertIsNone(stats.pearson([1, 2], [1, 2]))
        self.assertEqual(stats.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertIn("strong", stats.correlation_strength(0.9))

    def test_outliers(self):
        values = [5.0] * 20 + [50.0]
        self.assertIn(20, stats.outliers(values))


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.api = seeded_api()

    def test_summary(self):
        summary = self.api.summary()
        self.assertEqual(summary["entries"], 30)
        self.assertEqual(summary["longest_streak"], 30)
        self.assertEqual(summary["consistency"], 1.0)
        self.assertIsNotNone(summary["best_day"])

    def test_empty_summary(self):
        summary = WellbeingAPI().summary()
        self.assertEqual(summary["entries"], 0)
        self.assertEqual(summary["averages"], {})

    def test_correlation_sleep_mood(self):
        result = self.api.correlation("sleep_hours", "mood")
        self.assertGreater(result["pearson"], 0.99)
        self.assertEqual(result["pairs"], 30)

    def test_correlation_lag(self):
        result = self.api.correlation("sleep_hours", "mood", lag_days=1)
        self.assertEqual(result["pairs"], 29)

    def test_correlation_matrix(self):
        matrix = self.api.correlation_matrix()
        self.assertEqual(matrix["mood"]["mood"], 1.0)
        self.assertLess(matrix["mood"]["stress"], -0.9)

    def test_trends(self):
        trend = self.api.trends("mood", window=7)
        self.assertEqual(len(trend["points"]), 30)
        self.assertIsNone(trend["points"][0]["rolling_average"])
        self.assertIsNotNone(trend["points"][6]["rolling_average"])
        self.assertIn(trend["direction"],
                      {"improving", "declining", "stable"})

    def test_weekday_and_period_patterns(self):
        pattern = self.api.weekday_pattern("mood")
        self.assertEqual(len(pattern), 7)
        monthly = self.api.period_averages("mood", "monthly")
        self.assertEqual(monthly[0]["period"], "2026-11")
        weekly = self.api.period_averages("mood", "weekly")
        self.assertTrue(all("-W" in row["period"] for row in weekly))

    def test_label_impact_and_top_labels(self):
        impact = self.api.label_impact("tags", "mood", min_count=2)
        calm = next(r for r in impact if r["label"] == "calm")
        self.assertGreater(calm["delta"], 0)
        top = self.api.top_labels("activities", limit=2)
        self.assertEqual({r["label"] for r in top}, {"walk", "reading"})

    def test_insights_and_missing_days(self):
        self.assertTrue(self.api.insights())
        self.assertEqual(self.api.missing_days(), [])

    def test_field_statistics(self):
        result = self.api.field_statistics("mood")
        self.assertEqual(result["count"], 30)
        self.assertGreater(result["mean"], 4)


class SentimentTests(unittest.TestCase):
    def test_positive_text(self):
        result = analyze_sentiment("I feel happy, calm and grateful today")
        self.assertEqual(result["label"], "positive")
        self.assertGreater(result["normalized"], 0)

    def test_negative_text(self):
        result = analyze_sentiment("Tired, stressed and overwhelmed")
        self.assertEqual(result["label"], "negative")

    def test_negation_flips(self):
        plain = analyze_sentiment("happy")
        negated = analyze_sentiment("not happy at all")
        self.assertGreater(plain["score"], 0)
        self.assertLess(negated["score"], 0)

    def test_intensifier_scales(self):
        self.assertGreater(analyze_sentiment("very happy")["score"],
                           analyze_sentiment("happy")["score"])

    def test_empty_and_keywords(self):
        self.assertEqual(analyze_sentiment("")["label"], "neutral")
        words = keywords(["walk in the park", "walk and read"], limit=2)
        self.assertEqual(words[0], {"word": "walk", "count": 2})


if __name__ == "__main__":
    unittest.main()
