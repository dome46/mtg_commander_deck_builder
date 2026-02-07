import pytest
import requests
from unittest.mock import patch, MagicMock
from src.mtg_agents.land_retriever import LandRetriever

# Mock Scryfall API search result for lands
MOCK_LAND_SEARCH_RESULT_PAGE_1 = {
    "object": "list",
    "total_cards": 5, # More cards to test MAX_LANDS_TO_RETRIEVE
    "has_more": True,
    "next_page": "https://api.scryfall.com/cards/search?page=2&q=t%3Aland+identity%3C%3DBGU",
    "data": [
        {"name": "Land A (Rank 100)", "edhrec_rank": 100},
        {"name": "Land B (Rank 5000)", "edhrec_rank": 5000},
        {"name": "Land C (Rank 7000)", "edhrec_rank": 7000}, # Included with new threshold
        {"name": "Land D (Rank 8000 - too high)", "edhrec_rank": 8000}, # Excluded with new threshold
        {"name": "Land E (No rank)"},
    ]
}

MOCK_LAND_SEARCH_RESULT_PAGE_2 = {
    "object": "list",
    "total_cards": 2, # Fewer cards to test MAX_LANDS_TO_RETRIEVE
    "has_more": False,
    "next_page": "https://api.scryfall.com/cards/search?page=2&q=t%3Aland+identity%3C%3DBGU",
    "data": [
        {"name": "Land F (Rank 1000)", "edhrec_rank": 1000},
        {"name": "Land G (Rank 6000)", "edhrec_rank": 6000},
    ]
}

@pytest.fixture
def land_retriever():
    """Provides a LandRetriever instance for testing."""
    return LandRetriever()

@patch('requests.get')
def test_retrieve_lands_single_page_success(mock_get, land_retriever):
    """
    Tests successful retrieval of lands from a single page with EDHREC filtering
    and MAX_LANDS_TO_RETRIEVE.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_search_result = MOCK_LAND_SEARCH_RESULT_PAGE_1.copy()
    mock_search_result["has_more"] = False # Ensure only one page
    mock_response.json.return_value = mock_search_result
    mock_get.return_value = mock_response

    color_identity = ["B", "G", "U"]
    lands = land_retriever.retrieve_lands(color_identity)

    # Land A, Land B, Land C should be included due to EDHREC rank filter <= 7500
    assert len(lands) == 3
    assert "Land A (Rank 100)" in [l['name'] for l in lands]
    assert "Land B (Rank 5000)" in [l['name'] for l in lands]
    assert "Land C (Rank 7000)" in [l['name'] for l in lands]
    assert "Land D (Rank 8000 - too high)" not in [l['name'] for l in lands]
    assert "Land E (No rank)" not in [l['name'] for l in lands]
    
    # Verify the correct query was made
    expected_query = 't:land identity<=BGU'
    mock_get.assert_called_once_with(
        f"{LandRetriever.SCRYFALL_API_BASE}/cards/search",
        params={"q": expected_query, "page": 1, "order": "edhrec"}
    )

@patch('requests.get')
def test_retrieve_lands_multiple_pages_success(mock_get, land_retriever):
    """
    Tests successful retrieval of lands across multiple pages with EDHREC filtering
    and MAX_LANDS_TO_RETRIEVE.
    """
    mock_response_page1 = MagicMock()
    mock_response_page1.status_code = 200
    mock_response_page1.json.return_value = MOCK_LAND_SEARCH_RESULT_PAGE_1
    
    mock_response_page2 = MagicMock()
    mock_response_page2.status_code = 200
    mock_response_page2.json.return_value = MOCK_LAND_SEARCH_RESULT_PAGE_2
    
    mock_get.side_effect = [mock_response_page1, mock_response_page2]

    color_identity = ["B", "G", "U"]
    lands = land_retriever.retrieve_lands(color_identity)

    # Max 20 lands. Page 1 provides 3. Page 2 provides 2. Total 5.
    assert len(lands) == 5
    assert "Land A (Rank 100)" in [l['name'] for l in lands]
    assert "Land B (Rank 5000)" in [l['name'] for l in lands]
    assert "Land C (Rank 7000)" in [l['name'] for l in lands]
    assert "Land F (Rank 1000)" in [l['name'] for l in lands]
    assert "Land G (Rank 6000)" in [l['name'] for l in lands]
    
    assert mock_get.call_count == 2
    
    # Verify queries
    expected_query = 't:land identity<=BGU'
    mock_get.call_args_list[0].assert_called_with(
        f"{LandRetriever.SCRYFALL_API_BASE}/cards/search",
        params={"q": expected_query, "page": 1, "order": "edhrec"}
    )
    mock_get.call_args_list[1].assert_called_with(
        f"{LandRetriever.SCRYFALL_API_BASE}/cards/search",
        params={"q": expected_query, "page": 2, "order": "edhrec"}
    )

@patch('requests.get')
def test_retrieve_lands_exceeding_max_lands(mock_get, land_retriever):
    """
    Tests that retrieval stops after MAX_LANDS_TO_RETRIEVE are found.
    """
    # Create mock data that would yield more than MAX_LANDS_TO_RETRIEVE
    mock_data = {
        "object": "list",
        "total_cards": 30,
        "has_more": True,
        "next_page": "https://api.scryfall.com/cards/search?page=2&q=t%3Aland+identity%3C%3DBGU",
        "data": [{"name": f"Land {i}", "edhrec_rank": i * 100} for i in range(1, 26)] # 25 lands, all below 7500
    }
    mock_get.return_value = MagicMock(status_code=200, json=lambda: mock_data) # Corrected json.return_value to json
    
    color_identity = ["B", "G", "U"]
    lands = land_retriever.retrieve_lands(color_identity)

    # Should only return MAX_LANDS_TO_RETRIEVE lands
    assert len(lands) == LandRetriever.MAX_LANDS_TO_RETRIEVE
    # Ensure the first MAX_LANDS_TO_RETRIEVE cards are picked
    assert lands[0]["name"] == "Land 1"
    assert lands[LandRetriever.MAX_LANDS_TO_RETRIEVE - 1]["name"] == f"Land {LandRetriever.MAX_LANDS_TO_RETRIEVE}"
    # Ensure no more than 20 lands are in the list, even if more were theoretically available in the first page
    
    mock_get.assert_called_once() # Should only call once as MAX_LANDS_TO_RETRIEVE are found on the first page

@patch('requests.get')
def test_retrieve_lands_no_results(mock_get, land_retriever):
    """
    Tests the case where no lands are found for the given color identity (404).
    """
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock_response)
    mock_get.return_value = mock_response

    lands = land_retriever.retrieve_lands(["R"])
    assert lands == []
    mock_get.assert_called_once()

@patch('requests.get')
def test_retrieve_lands_http_error(mock_get, land_retriever):
    """
    Tests that a RuntimeError is raised for non-404 HTTP errors during land retrieval.
    """
    mock_response = MagicMock()
    mock_response.status_code = 500
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock_response)
    mock_get.return_value = mock_response

    with pytest.raises(RuntimeError, match="Scryfall API request failed for lands"):
        land_retriever.retrieve_lands(["W"])

@patch('requests.get')
def test_retrieve_lands_request_exception(mock_get, land_retriever):
    """
    Tests that a RuntimeError is raised for general request exceptions during land retrieval.
    """
    mock_get.side_effect = requests.exceptions.RequestException("Network error")

    with pytest.raises(RuntimeError, match="An error occurred while communicating with Scryfall API"):
        land_retriever.retrieve_lands(["U"])