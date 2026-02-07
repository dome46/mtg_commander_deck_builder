import pytest
import requests
from unittest.mock import patch, MagicMock
from src.mtg_agents.card_retriever import CardRetriever

# Mock Scryfall API search result
MOCK_SEARCH_RESULT_PAGE_1 = {
    "object": "list",
    "total_cards": 3,
    "has_more": True,
    "next_page": "https://api.scryfall.com/cards/search?page=2&q=f%3Acommander+t%3Acreature",
    "data": [{"name": "Card A", "edhrec_rank": 1000}, {"name": "Card B", "edhrec_rank": 20000}]
}

MOCK_SEARCH_RESULT_PAGE_2 = {
    "object": "list",
    "total_cards": 3,
    "has_more": False,
    "next_page": "https://api.scryfall.com/cards/search?page=2&q=f%3Acommander+t%3Acreature",
    "data": [{"name": "Card C", "edhrec_rank": 5000}]
}

@pytest.fixture
def card_retriever():
    """Provides a CardRetriever instance for testing."""
    return CardRetriever()

@patch('requests.get')
def test_retrieve_cards_single_page(mock_get, card_retriever):
    """
    Tests retrieving cards when the result is a single page.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_search_result = MOCK_SEARCH_RESULT_PAGE_1.copy()
    mock_search_result["has_more"] = False # Ensure only one page
    mock_response.json.return_value = mock_search_result
    mock_get.return_value = mock_response

    theme = "Ramp"
    color_identity = ["G"]
    cards = card_retriever.retrieve_cards(theme, color_identity)

    assert len(cards) == 1
    assert cards[0]["name"] == "Card A"
    
    # Verify the correct query was made
    expected_query = 'otag:Ramp f:commander identity<=G'
    mock_get.assert_called_once()
    assert mock_get.call_args[1]['params']['q'] == expected_query

@patch('requests.get')
def test_retrieve_cards_multiple_pages(mock_get, card_retriever):
    """
    Tests retrieving cards that span multiple pages.
    """
    mock_response_page1 = MagicMock()
    mock_response_page1.status_code = 200
    mock_response_page1.json.return_value = MOCK_SEARCH_RESULT_PAGE_1
    
    mock_response_page2 = MagicMock()
    mock_response_page2.status_code = 200
    mock_response_page2.json.return_value = MOCK_SEARCH_RESULT_PAGE_2
    
    mock_get.side_effect = [mock_response_page1, mock_response_page2]

    theme = "Card Draw"
    color_identity = ["U", "B"]
    cards = card_retriever.retrieve_cards(theme, color_identity)

    assert len(cards) == 2
    assert cards[1]["name"] == "Card C"
    assert mock_get.call_count == 2
    
    # Verify query for the first call
    expected_query = 'otag:Card-Draw f:commander identity<=BU'
    assert mock_get.call_args_list[0][1]['params']['q'] == expected_query
    assert mock_get.call_args_list[0][1]['params']['page'] == 1
    
    # Verify query for the second call
    assert mock_get.call_args_list[1][1]['params']['q'] == expected_query
    assert mock_get.call_args_list[1][1]['params']['page'] == 2

@patch('requests.get')
def test_retrieve_cards_no_results(mock_get, card_retriever):
    """
    Tests the case where the Scryfall search yields no results (404).
    """
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock_response)
    mock_get.return_value = mock_response

    cards = card_retriever.retrieve_cards("Nonexistent Theme", ["W"])
    assert cards == []

def test_retrieve_cards_no_theme_provided(card_retriever):
    """
    Tests that no API call is made and an empty list is returned if no theme is provided.
    """
    with patch('requests.get') as mock_get:
        cards = card_retriever.retrieve_cards("", ["W", "U"])
        assert cards == []
        mock_get.assert_not_called()

@patch('requests.get')
def test_retrieve_cards_http_error(mock_get, card_retriever):
    """
    Tests that a RuntimeError is raised for non-404 HTTP errors.
    """
    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock_response)
    mock_get.return_value = mock_response

    with pytest.raises(RuntimeError):
        card_retriever.retrieve_cards("Ramp", ["R"])

@patch('requests.get')
def test_retrieve_cards_edhrec_filter(mock_get, card_retriever):
    """
    Tests that cards are filtered by edhrec_rank in memory.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "object": "list",
        "total_cards": 4,
        "has_more": False,
        "data": [
            {"name": "Popular Card", "edhrec_rank": 5000},
            {"name": "Less Popular Card", "edhrec_rank": 14999},
            {"name": "Borderline Unpopular Card", "edhrec_rank": 15000},
            {"name": "Too Unpopular Card", "edhrec_rank": 15001},
            {"name": "No Rank Card"},
        ]
    }
    mock_get.return_value = mock_response

    theme = "Filter Test"
    color_identity = ["W"]
    cards = card_retriever.retrieve_cards(theme, color_identity)

    assert len(cards) == 1
    assert "Popular Card" in [c['name'] for c in cards]
    assert "Less Popular Card" not in [c['name'] for c in cards]
    assert "Borderline Unpopular Card" not in [c['name'] for c in cards]
    assert "Too Unpopular Card" not in [c['name'] for c in cards]
    assert "No Rank Card" not in [c['name'] for c in cards]

@patch('requests.get')
def test_retrieve_cards_max_limit(mock_get, card_retriever):
    """
    Tests that retrieval stops at MAX_CARDS_PER_TAG and trims excess.
    """
    # Create mock data that yields more than MAX_CARDS_PER_TAG in a single page
    num_cards_in_mock_data = CardRetriever.MAX_CARDS_PER_TAG + 10 # Provide more than enough
    mock_data = {
        "object": "list",
        "total_cards": num_cards_in_mock_data,
        "has_more": False, # Ensure it's a single page for simplicity
        "data": [{"name": f"Card {i}", "edhrec_rank": i * 100} for i in range(1, num_cards_in_mock_data + 1) if i * 100 <= card_retriever.EDHREC_RANK_THRESHOLD]
    }
    
    # Ensure all generated cards have edhrec_rank below the threshold to simplify the test
    mock_data["data"] = [card for card in mock_data["data"] if card["edhrec_rank"] <= CardRetriever.EDHREC_RANK_THRESHOLD]
    
    # If after filtering, there aren't enough, create cards explicitly to meet the max limit
    while len(mock_data["data"]) < CardRetriever.MAX_CARDS_PER_TAG:
        new_card_index = len(mock_data["data"]) + 1
        mock_data["data"].append({"name": f"Card {new_card_index}", "edhrec_rank": 1000})

    mock_get.return_value = MagicMock(status_code=200, json=lambda: mock_data)

    theme = "Max Limit Test"
    color_identity = ["W"]
    cards = card_retriever.retrieve_cards(theme, color_identity)

    assert len(cards) == CardRetriever.MAX_CARDS_PER_TAG
    assert mock_get.call_count == 1 # Should only call once for a single page
    # Ensure the cards are from the mock data and correctly trimmed
    assert cards[0]["name"] == "Card 1"
    assert cards[CardRetriever.MAX_CARDS_PER_TAG - 1]["name"] == f"Card {CardRetriever.MAX_CARDS_PER_TAG}"

