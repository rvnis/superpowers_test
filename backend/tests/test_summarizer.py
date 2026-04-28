from unittest.mock import patch, MagicMock

from app.services.summarizer import summarize_disclosure, build_prompt


def test_build_prompt_kessan():
    prompt = build_prompt(
        category="決算短信",
        title="2026年3月期 決算短信",
        text="売上高 1,000億円 前年比+5% 営業利益 100億円 前年比+10%",
    )
    assert "決算短信" in prompt
    assert "売上高" in prompt


def test_build_prompt_forecast():
    prompt = build_prompt(
        category="業績予想",
        title="業績予想の修正",
        text="修正前 100億 修正後 120億",
    )
    assert "業績予想" in prompt


def test_summarize_disclosure_calls_llm():
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text='{"revenue": "1000億円", "yoy": "+5%"}')]

    with patch("app.services.summarizer.get_client") as mock_client_fn:
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        mock_client_fn.return_value = mock_client

        result = summarize_disclosure(
            category="決算短信",
            title="決算短信",
            text="売上高 1000億円",
        )

    assert result is not None
    mock_client.messages.create.assert_called_once()
