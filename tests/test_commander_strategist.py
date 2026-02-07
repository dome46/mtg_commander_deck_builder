import pytest
import requests
import json
from unittest.mock import patch, MagicMock
from src.mtg_agents.commander_strategist import CommanderStrategist

# Sample Scryfall JSON data for a legal commander: Atraxa, Praetors' Voice
MOCK_ATRAXA_DATA = {
    "object": "card",
    "id": "d0d33d52-3d28-4635-b985-51e126289259",
    "name": "Atraxa, Praetors' Voice",
    "lang": "en",
    "uri": "https://api.scryfall.com/cards/d0d33d52-3d28-4635-b985-51e126289259",
    "scryfall_uri": "https://scryfall.com/card/cmm/342/atraxa-praetors-voice?utm_source=api",
    "layout": "normal",
    "mana_cost": "{G}{W}{U}{B}",
    "cmc": 4.0,
    "type_line": "Legendary Creature — Phyrexian Angel Horror",
    "oracle_text": "Flying, vigilance, deathtouch, lifelink\nAt the beginning of your end step, proliferate. (Choose any number of permanents and/or players, then give each another counter of each kind already there.)",
    "power": "4",
    "toughness": "4",
    "colors": ["B", "G", "U", "W"],
    "color_identity": ["B", "G", "U", "W"],
    "keywords": ["Flying", "Vigilance", "Deathtouch", "Lifelink", "Proliferate"],
    "legalities": {
        "standard": "not_legal",
        "commander": "legal",
    },
}

# Sample Scryfall JSON for a non-legal commander (not legendary creature)
MOCK_NON_LEGAL_COMMANDER_DATA = {
    "object": "card",
    "name": "Lightning Bolt",
    "type_line": "Instant", # Not a Legendary Creature
    "legalities": {
        "commander": "legal", # Legal in the 99, but not as a commander
    },
}

# Sample Scryfall JSON for a card that is not legal in commander format
MOCK_NOT_COMMANDER_LEGAL_DATA = {
    "object": "card",
    "name": "Ancestral Recall",
    "type_line": "Instant", 
    "legalities": {
        "commander": "banned", # Banned in commander
    },
}

# Mock LLM response for Atraxa
MOCK_LLM_ATRAXA_ANALYSIS = {
    "main_strategies": ["Proliferate", "Goodstuff"],
    "key_mechanics": ["Proliferate", "Flying", "Vigilance", "Deathtouch", "Lifelink"],
    "synergistic_themes": ["+1/+1 Counters", "Planeswalkers", "Infect", "Tokens", "Card Draw", "Ramp"]
}

# Mock prompt string
MOCK_COMMANDER_ANALYSIS_PROMPT = "Analyze commander {card_name} with oracle text {oracle_text}."

@pytest.fixture
def mock_llm_client():
    mock = MagicMock()
    mock.generate_content.return_value.text = f"```json\n{json.dumps(MOCK_LLM_ATRAXA_ANALYSIS)}\n```"
    return mock

@pytest.fixture
def strategist(mock_llm_client):
    """Provides a CommanderStrategist instance for testing."""
    prompts = {"commander_analysis_prompt": MOCK_COMMANDER_ANALYSIS_PROMPT}
    strategist = CommanderStrategist(prompts=prompts)
    strategist.llm_client = mock_llm_client # Mock the client after initialization
    return strategist

def test_init_no_prompts():
    with pytest.raises(ValueError, match="A dictionary of prompts with 'commander_analysis_prompt' must be provided."):
        CommanderStrategist(prompts=None)

def test_init_no_commander_analysis_prompt():
    with pytest.raises(ValueError, match="A dictionary of prompts with 'commander_analysis_prompt' must be provided."):
        CommanderStrategist(prompts={})


@patch('requests.get')
def test_get_commander_data_success(mock_get, strategist):
    """
    Tests successful fetching of a legal commander's data.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = MOCK_ATRAXA_DATA.copy() # Use a copy to avoid modification issues
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    commander_name = "Atraxa, Praetors' Voice"
    data = strategist.get_commander_data(commander_name)

    # Verify the correct URL was called
    expected_url = f"{strategist.SCRYFALL_API_BASE}/cards/named"
    mock_get.assert_called_once_with(expected_url, params={"exact": commander_name})

    # Verify the returned data
    assert data is not None
    assert data["name"] == commander_name

@patch('requests.get')
def test_get_commander_data_not_found(mock_get, strategist):
    """
    Tests the case where the commander card is not found (404).
    """
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock_response)
    mock_get.return_value = mock_response

    with pytest.raises(ValueError, match="Commander card 'Nonexistent Commander' not found."):
        strategist.get_commander_data("Nonexistent Commander")

@patch('requests.get')
def test_get_commander_data_not_legal_commander_type(mock_get, strategist):
    """
    Tests the case where the card exists but is not a legal commander (e.g., not a Legendary Creature).
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = MOCK_NON_LEGAL_COMMANDER_DATA
    mock_get.return_value = mock_response

    with pytest.raises(ValueError, match="'Lightning Bolt' is not a legal commander based on type and format legality."):
        strategist.get_commander_data("Lightning Bolt")

@patch('requests.get')
def test_get_commander_data_not_legal_commander_format(mock_get, strategist):
    """
    Tests the case where the card exists, is a Legendary Creature, but is banned in Commander.
    """
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = MOCK_NOT_COMMANDER_LEGAL_DATA # Assume this has a Legendary Creature type line for this test
    mock_get.return_value = mock_response

    with pytest.raises(ValueError, match="'Ancestral Recall' is not a legal commander based on type and format legality."):
        # Temporarily modify MOCK_NOT_COMMANDER_LEGAL_DATA for this specific test case
        temp_data = MOCK_NOT_COMMANDER_LEGAL_DATA.copy()
        temp_data["type_line"] = "Legendary Creature — Human Wizard"
        mock_response.json.return_value = temp_data
        strategist.get_commander_data("Ancestral Recall")

@patch.object(CommanderStrategist, 'get_commander_data', return_value=MOCK_ATRAXA_DATA)
def test_analyze_with_llm_success(mock_get_commander_data, strategist, mock_llm_client):
    """
    Tests the full analyze method with a mocked LLM response.
    """
    commander_name = "Atraxa, Praetors' Voice"
    result = strategist.analyze(commander_name)

    mock_get_commander_data.assert_called_once_with(commander_name)
    mock_llm_client.generate_content.assert_called_once() # Verify LLM was called

    # Verify that the LLM was called with the correctly formatted prompt
    expected_prompt = MOCK_COMMANDER_ANALYSIS_PROMPT.format(
        card_name=MOCK_ATRAXA_DATA['name'],
        card_type_line=MOCK_ATRAXA_DATA['type_line'],
        mana_cost=MOCK_ATRAXA_DATA['mana_cost'],
        color_identity=', '.join(MOCK_ATRAXA_DATA['color_identity']),
        oracle_text=MOCK_ATRAXA_DATA['oracle_text'],
        power_toughness=f"{MOCK_ATRAXA_DATA['power']}/{MOCK_ATRAXA_DATA['toughness']}",
        keywords=', '.join(MOCK_ATRAXA_DATA['keywords'])
    )
    mock_llm_client.generate_content.assert_called_once_with(expected_prompt)

    assert "card_data" in result
    assert "color_identity" in result
    assert "analysis" in result
    assert result["card_data"]["name"] == commander_name
    assert result["color_identity"] == ["B", "G", "U", "W"]

    # Verify LLM analysis structure and content
    llm_analysis = result["analysis"]
    assert llm_analysis == MOCK_LLM_ATRAXA_ANALYSIS

@patch.object(CommanderStrategist, 'get_commander_data', return_value=MOCK_ATRAXA_DATA)
def test_analyze_llm_malformed_json(mock_get_commander_data, strategist, mock_llm_client):
    """
    Tests error handling when LLM returns malformed JSON.
    """
    mock_llm_client.generate_content.return_value.text = "{invalid json"
    commander_name = "Atraxa, Praetors' Voice"

    with pytest.raises(RuntimeError, match="LLM returned malformed JSON"):
        strategist.analyze(commander_name)

@patch.object(CommanderStrategist, 'get_commander_data', return_value=MOCK_ATRAXA_DATA)
def test_analyze_llm_missing_keys(mock_get_commander_data, strategist, mock_llm_client):
    """
    Tests error handling when LLM returns JSON missing required keys.
    """
    mock_llm_client.generate_content.return_value.text = json.dumps({"some_other_key": "value"})
    commander_name = "Atraxa, Praetors' Voice"

    with pytest.raises(RuntimeError, match="LLM analysis failed"):
        strategist.analyze(commander_name)
