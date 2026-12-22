import asyncio
from datetime import datetime
from unittest.mock import MagicMock, patch

from feedparser import FeedParserDict

from app.pipelines.agents import collector
from app.pipelines.agents.collector import KOREA_PARAMS, RSSCollectorAgent
from app.pipelines.states import RawNewsState

PERSONA_ID = "persona-1"
CATEGORY = "economy"
ENTRY_LINK = "https://news.google.com/rss/articles/CBMiFIXED?oc=5"
GOOGLE_NEWS_URL = f"{ENTRY_LINK}&{KOREA_PARAMS}"
FIXED_NOW = datetime(2026, 1, 2, 3, 4, 5)
FIXED_PUBLISHED_KST = "2026-01-02 03:04:05"
NEWS_URL = "https://example.com/news/1"


class FixedDatetime(datetime):
    @classmethod
    def today(cls):
        return FIXED_NOW


def make_entry() -> FeedParserDict:
    return FeedParserDict(
        link=ENTRY_LINK,
        published="Fri, 01 Jan 2026 00:00:00 GMT",
        title="제목",
        source=FeedParserDict(title="출처"),
    )


def run_parse_entry(agent: RSSCollectorAgent) -> RawNewsState | None:
    async def _run():
        return await agent.parse_entry(PERSONA_ID, CATEGORY, make_entry())

    return asyncio.run(_run())


def assert_placeholder(result: RawNewsState | None) -> None:
    assert isinstance(result, RawNewsState)
    assert result.persona_id == PERSONA_ID
    assert result.category == CATEGORY
    assert result.google_news_url == GOOGLE_NEWS_URL
    assert result.published_kst == FIXED_PUBLISHED_KST
    assert result.title == ""
    assert result.source == ""
    assert result.news_url == ""
    assert result.content == ""


def test_parse_entry_returns_placeholder_when_news_url_resolution_fails():
    agent = RSSCollectorAgent()
    get_news_url = MagicMock(return_value=None)
    fetch_url = MagicMock()
    get_content = MagicMock()

    with patch.object(collector, "datetime", FixedDatetime), \
         patch.object(agent, "get_news_url", get_news_url), \
         patch.object(collector.trafilatura, "fetch_url", fetch_url), \
         patch.object(agent, "get_content", get_content):
        result = run_parse_entry(agent)

    assert_placeholder(result)
    get_news_url.assert_called_once_with(GOOGLE_NEWS_URL)
    fetch_url.assert_not_called()
    get_content.assert_not_called()


def test_parse_entry_returns_placeholder_when_html_download_fails():
    agent = RSSCollectorAgent()
    get_news_url = MagicMock(return_value=NEWS_URL)
    fetch_url = MagicMock(return_value=None)
    get_content = MagicMock()

    with patch.object(collector, "datetime", FixedDatetime), \
         patch.object(agent, "get_news_url", get_news_url), \
         patch.object(collector.trafilatura, "fetch_url", fetch_url), \
         patch.object(agent, "get_content", get_content):
        result = run_parse_entry(agent)

    assert_placeholder(result)
    get_news_url.assert_called_once_with(GOOGLE_NEWS_URL)
    fetch_url.assert_called_once_with(NEWS_URL)
    get_content.assert_not_called()


def test_parse_entry_returns_placeholder_when_extracted_content_is_empty():
    agent = RSSCollectorAgent()
    html = "<html><body></body></html>"
    get_news_url = MagicMock(return_value=NEWS_URL)
    fetch_url = MagicMock(return_value=html)
    get_content = MagicMock(return_value="")

    with patch.object(collector, "datetime", FixedDatetime), \
         patch.object(agent, "get_news_url", get_news_url), \
         patch.object(collector.trafilatura, "fetch_url", fetch_url), \
         patch.object(agent, "get_content", get_content):
        result = run_parse_entry(agent)

    assert_placeholder(result)
    get_news_url.assert_called_once_with(GOOGLE_NEWS_URL)
    fetch_url.assert_called_once_with(NEWS_URL)
    get_content.assert_called_once_with(NEWS_URL, html)
