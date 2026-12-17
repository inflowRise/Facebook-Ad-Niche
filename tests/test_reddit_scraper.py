import unittest
from unittest.mock import MagicMock, patch

from src.scrapers.reddit import RedditScraper


class TestRedditScraperPriority(unittest.TestCase):
    def test_oauth_is_dormant_and_public_json_is_primary(self):
        scraper = RedditScraper(subreddits=["FacebookAds"], limit_per_sub=2)
        json_response = MagicMock()
        json_response.status_code = 200
        json_response.json.return_value = {
            "data": {
                "children": [
                    {
                        "data": {
                            "id": "abc123",
                            "title": "Best creative testing structure",
                            "selftext": "Looking for advice on CBO vs ABO.",
                            "permalink": "/r/FacebookAds/comments/abc123/best_creative/",
                            "score": 15,
                            "num_comments": 4,
                            "upvote_ratio": 0.92,
                            "stickied": False,
                        }
                    }
                ]
            }
        }

        with patch("src.scrapers.reddit.settings") as mock_settings, patch(
            "src.scrapers.reddit.requests.post"
        ) as mock_post, patch(
            "src.scrapers.reddit.requests.get", return_value=json_response
        ) as mock_get:
            mock_settings.reddit_client_id = "configured-id"
            mock_settings.reddit_client_secret = "configured-secret"
            mock_settings.reddit_user_agent = "OpportunityRadar/1.0"

            signals = scraper.fetch_signals()

        mock_post.assert_not_called()
        mock_get.assert_called_once()
        called_url = mock_get.call_args[0][0]
        self.assertIn("www.reddit.com/r/FacebookAds/hot.json", called_url)
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0].id, "reddit_FacebookAds_abc123")

    def test_public_json_403_falls_back_to_rss_without_oauth(self):
        scraper = RedditScraper(subreddits=["FacebookAds"], limit_per_sub=2)
        blocked_response = MagicMock()
        blocked_response.status_code = 403

        rss_response = MagicMock()
        rss_response.status_code = 200
        rss_response.content = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<feed xmlns="http://www.w3.org/2005/Atom">'
            b"<entry>"
            b"<title>CPM spike on broad targeting</title>"
            b'<link href="https://www.reddit.com/r/FacebookAds/comments/rss1/cpm_spike/"/>'
            b"<id>t3_rss1</id>"
            b"<content>Anyone else seeing CPMs jump?</content>"
            b"</entry>"
            b"</feed>"
        )

        with patch("src.scrapers.reddit.settings") as mock_settings, patch(
            "src.scrapers.reddit.requests.post"
        ) as mock_post, patch(
            "src.scrapers.reddit.requests.get",
            side_effect=[blocked_response, rss_response],
        ) as mock_get:
            mock_settings.reddit_client_id = "configured-id"
            mock_settings.reddit_client_secret = "configured-secret"
            mock_settings.reddit_user_agent = "OpportunityRadar/1.0"

            signals = scraper.fetch_signals()

        mock_post.assert_not_called()
        self.assertEqual(mock_get.call_count, 2)
        self.assertIn("hot.json", mock_get.call_args_list[0][0][0])
        self.assertIn("hot/.rss", mock_get.call_args_list[1][0][0])
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0].source, "r/FacebookAds (RSS)")


if __name__ == "__main__":
    unittest.main()
