from unittest.mock import MagicMock, patch

from app.services.twitter_summarizer import build_tweet_summary_prompt, summarize_tweets


def test_build_prompt_includes_username_and_tweets():
    tweets_text = [
        {"timestamp": "Sat Mar 28 11:00:00 +0000 2026", "metrics": "♥10 RT2", "text": "Test tweet about semiconductors"},
        {"timestamp": "Sat Mar 28 10:00:00 +0000 2026", "metrics": "♥5 RT1", "text": "Another tweet about AI"},
    ]
    prompt = build_tweet_summary_prompt("paurooteri", tweets_text)
    assert "@paurooteri" in prompt
    assert "semiconductors" in prompt
    assert "AI" in prompt


def test_summarize_tweets_calls_claude_api():
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="- Semiconductor trends\n- AI developments")]

    with patch("app.services.twitter_summarizer.get_client") as mock_client:
        mock_client.return_value.messages.create.return_value = mock_response
        result = summarize_tweets("testuser", [
            {"timestamp": "Sat Mar 28", "metrics": "♥10", "text": "Test tweet"},
        ])
        assert len(result) > 0
        mock_client.return_value.messages.create.assert_called_once()


def test_summarize_tweets_empty_list():
    result = summarize_tweets("testuser", [])
    assert result == ""
