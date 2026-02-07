import pytest
from unittest.mock import patch, MagicMock
from src.mtg_agents.tag_retriever import TagRetriever

MOCK_COMMANDER_DATA = {
    "set": "set_code",
    "collector_number": "123",
    "name": "Test Commander"
}

MOCK_HTML_WITH_TAGS = """
<div class="taggings">
    <div class="tag-row">
        <span class="tag-row-flex">
            <a href="/tags/card/artifactify" class="" rel="nofollow">artifactify</a>
        </span>
    </div>
    <div class="tag-row">
        <span class="tag-row-flex">
            <a href="/tags/card/burn-player" class="" rel="nofollow">burn player</a>
        </span>
    </div>
    <div class="tag-row">
        <span class="tag-row-flex">
            <a href="/tags/card/death-trigger" class="" rel="nofollow">death trigger</a>
        </span>
    </div>
</div>
"""

MOCK_HTML_NO_TAGS = "<html><body></body></html>"

@pytest.fixture
def tag_retriever():
    return TagRetriever()

@patch('src.mtg_agents.tag_retriever.webdriver.Chrome')
def test_get_tags_success(mock_chrome, tag_retriever):
    """
    Tests successful retrieval and parsing of functional tags.
    """
    mock_driver = MagicMock()
    mock_driver.page_source = MOCK_HTML_WITH_TAGS
    mock_chrome.return_value = mock_driver

    tags = tag_retriever.get_tags(MOCK_COMMANDER_DATA)

    expected_url = f"{tag_retriever.TAGGER_BASE_URL}/{MOCK_COMMANDER_DATA['set']}/{MOCK_COMMANDER_DATA['collector_number']}"
    mock_driver.get.assert_called_once_with(expected_url)
    assert tags == ["artifactify", "burn player", "death trigger"]

@patch('src.mtg_agents.tag_retriever.webdriver.Chrome')
def test_get_tags_no_functional_section(mock_chrome, tag_retriever):
    """
    Tests parsing a page that has no tags.
    """
    mock_driver = MagicMock()
    mock_driver.page_source = MOCK_HTML_NO_TAGS
    mock_chrome.return_value = mock_driver

    tags = tag_retriever.get_tags(MOCK_COMMANDER_DATA)
    assert tags == []

@patch('src.mtg_agents.tag_retriever.webdriver.Chrome')
def test_get_tags_empty_page(mock_chrome, tag_retriever):
    """
    Tests parsing a valid but empty HTML page.
    """
    mock_driver = MagicMock()
    mock_driver.page_source = MOCK_HTML_NO_TAGS
    mock_chrome.return_value = mock_driver

    tags = tag_retriever.get_tags(MOCK_COMMANDER_DATA)
    assert tags == []

@patch('src.mtg_agents.tag_retriever.webdriver.Chrome')
def test_get_tags_selenium_error(mock_chrome, tag_retriever):
    """
    Tests that an empty list is returned on a Selenium error.
    """
    mock_driver = MagicMock()
    mock_driver.get.side_effect = Exception("Selenium error")
    mock_chrome.return_value = mock_driver

    tags = tag_retriever.get_tags(MOCK_COMMANDER_DATA)
    assert tags == []

def test_get_tags_missing_set_or_collector_number(tag_retriever):
    """
    Tests that the function returns an empty list if the card data is missing 'set' or 'collector_number'.
    """
    tags = tag_retriever.get_tags({"name": "Commander without set/collector_number"})
    assert tags == []
