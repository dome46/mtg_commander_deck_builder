import pytest
import json
from unittest.mock import MagicMock, patch
from src.mtg_agents.synergy_evaluator import SynergyEvaluator

# Mock Commander Profile (from CommanderStrategist)
MOCK_COMMANDER_PROFILE = {
    "card_data": {"name": "Atraxa, Praetors' Voice"},
    "analysis": {
        "main_strategies": ["Proliferate", "Counters"],
        "key_mechanics": ["Proliferate"],
        "synergistic_themes": ["+1/+1 Counters", "Planeswalkers"]
    }
}

# Mock Candidate Cards (from CardRetriever)
MOCK_CANDIDATE_CARDS = [
    {"name": "Sol Ring", "set": "c18", "oracle_text": "T: Add {C}{C}."},
    {"name": "Grateful Apparition", "set": "war", "oracle_text": "Flying... Proliferate."}, 
    {"name": "Cultivate", "set": "c18", "oracle_text": "Search for two basic lands..."},
    {"name": "Sol Ring", "set": "cmd"}, # Duplicate
]

# Mock LLM Response for a batch of cards
MOCK_LLM_BATCH_EVALUATION = [
    {"card_name": "Sol Ring", "synergy_score": 9, "justification": "Fast mana.", "roles": ["Ramp", "Mana Source"]},
    {"card_name": "Grateful Apparition", "synergy_score": 8, "justification": "Proliferate.", "roles": ["Proliferate Enabler", "Flying Threat"]},
    {"card_name": "Cultivate", "synergy_score": 7, "justification": "Ramp and fixing.", "roles": ["Ramp", "Card Advantage"]},
    {"card_name": "Bad Card", "synergy_score": 5, "justification": "Doesn't fit.", "roles": ["Dud"]},
]

# Mock prompt string for batch evaluation
MOCK_BATCH_PROMPT = """
Commander: {commander_name}
Strategies: {commander_main_strategies}
Cards: {candidate_cards_json}
"""

@pytest.fixture
def mock_llm_client():
    """Provides a mock LLM client."""
    mock = MagicMock()
    # Default behavior: return a valid JSON list for a batch
    mock.generate_content.return_value = MagicMock(text=f"```json\n{json.dumps(MOCK_LLM_BATCH_EVALUATION)}\n```")
    return mock

@pytest.fixture
def evaluator(mock_llm_client):
    """Provides a SynergyEvaluator instance with a batch prompt."""
    prompts = {"card_batch_synergy_evaluation_prompt": MOCK_BATCH_PROMPT}
    evaluator = SynergyEvaluator(prompts=prompts)
    evaluator.llm_client = mock_llm_client # Mock the client after initialization
    return evaluator

def test_init_validations():
    """Tests the __init__ method's input validations."""
    with pytest.raises(ValueError, match="A dictionary of prompts with 'card_batch_synergy_evaluation_prompt' must be provided."):
        SynergyEvaluator(prompts=None)
    with pytest.raises(ValueError, match="A dictionary of prompts with 'card_batch_synergy_evaluation_prompt' must be provided."):
        SynergyEvaluator(prompts={})


def test_deduplicate_cards(evaluator):
    """Tests that cards are correctly deduplicated by name."""
    deduplicated = evaluator._deduplicate_cards(MOCK_CANDIDATE_CARDS)
    assert len(deduplicated) == 3
    assert {card['name'] for card in deduplicated} == {"Sol Ring", "Grateful Apparition", "Cultivate"}
    # Ensure the first instance of 'Sol Ring' was kept
    sol_ring = next(c for c in deduplicated if c['name'] == 'Sol Ring')
    assert sol_ring['set'] == 'c18'

def test_evaluate_synergy_empty_candidates(evaluator):
    """Tests that no LLM call is made for an empty list of cards."""
    result = evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, [])
    assert result == []
    evaluator.llm_client.generate_content.assert_not_called()

def test_evaluate_synergy_success_single_batch(evaluator, mock_llm_client):
    """Tests a successful synergy evaluation with a single batch."""
    recommended_cards = evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, MOCK_CANDIDATE_CARDS)

    # All unique cards fit in one batch, so only one LLM call
    mock_llm_client.generate_content.assert_called_once()
    assert len(recommended_cards) == 3

    # Verify the content of the prompt sent to the LLM
    call_args, _ = mock_llm_client.generate_content.call_args
    prompt = call_args[0]
    
    # Check that the commander's info is in the prompt
    assert MOCK_COMMANDER_PROFILE['card_data']['name'] in prompt
    
    # Check that the candidate cards JSON is correctly formatted and included
    assert '"name": "Sol Ring"' in prompt
    assert '"name": "Grateful Apparition"' in prompt
    assert '"name": "Cultivate"' in prompt

    # Verify sorting by synergy score (descending)
    assert recommended_cards[0]["synergy_score"] == 9
    assert recommended_cards[1]["synergy_score"] == 8
    assert recommended_cards[2]["synergy_score"] == 7
    
    # Verify roles are lists
    assert recommended_cards[0]["roles"] == ["Ramp", "Mana Source"]
    assert recommended_cards[1]["roles"] == ["Proliferate Enabler", "Flying Threat"]

@patch.object(SynergyEvaluator, 'BATCH_SIZE', 2) # Override BATCH_SIZE for this test
def test_evaluate_synergy_multiple_batches(mock_llm_client):
    """Tests synergy evaluation spanning multiple batches."""
    # Re-initialize evaluator with the patched BATCH_SIZE
    prompts = {"card_batch_synergy_evaluation_prompt": MOCK_BATCH_PROMPT}
    evaluator = SynergyEvaluator(prompts=prompts)
    evaluator.llm_client = mock_llm_client
    
    # With BATCH_SIZE=2, 3 unique cards should result in 2 batches
    evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, MOCK_CANDIDATE_CARDS)
    assert mock_llm_client.generate_content.call_count == 2

def test_evaluate_synergy_llm_malformed_json(evaluator, mock_llm_client):
    """Tests handling of a malformed JSON response from the LLM."""
    mock_llm_client.generate_content.return_value = MagicMock(text="{invalid json")
    
    recommended_cards = evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, MOCK_CANDIDATE_CARDS)
    assert recommended_cards == [] # The whole batch fails if JSON is malformed

def test_evaluate_synergy_llm_not_a_list(evaluator, mock_llm_client):
    """Tests handling of a valid JSON response that is not a list."""
    mock_llm_client.generate_content.return_value = MagicMock(text='{"error": "not a list"}')

    recommended_cards = evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, MOCK_CANDIDATE_CARDS)
    assert recommended_cards == [] # The whole batch fails if the type is wrong

def test_evaluate_synergy_llm_missing_keys_in_item(evaluator, mock_llm_client):
    """Tests handling of a list where an item is missing required keys."""
    bad_evaluation = [{"card_name": "Sol Ring"}] # Missing other keys
    mock_llm_client.generate_content.return_value = MagicMock(text=json.dumps(bad_evaluation))

    # The current implementation would raise a ValueError which is caught, and the batch fails.
    recommended_cards = evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, MOCK_CANDIDATE_CARDS)
    assert recommended_cards == []

def test_evaluate_synergy_llm_roles_not_a_list(evaluator, mock_llm_client):
    """Tests handling of a list where a card's 'roles' field is not a list."""
    bad_evaluation = [{"card_name": "Sol Ring", "synergy_score": 9, "justification": "Fast mana.", "roles": "Ramp"}] # roles is a string, not a list
    mock_llm_client.generate_content.return_value = MagicMock(text=json.dumps(bad_evaluation))

    recommended_cards = evaluator.evaluate_synergy(MOCK_COMMANDER_PROFILE, MOCK_CANDIDATE_CARDS)
    assert recommended_cards == []
