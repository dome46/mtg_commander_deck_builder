import pytest
import json
from unittest.mock import MagicMock, patch
from src.mtg_agents.deck_builder import DeckBuilder

# Mock Commander Profile
MOCK_COMMANDER_PROFILE = {
    "card_data": {"name": "Test Commander"},
    "color_identity": ["U", "B", "R"],
    "analysis": {
        "main_strategies": ["Control", "Reanimator"],
        "key_mechanics": ["Discard", "Mill"],
        "synergistic_themes": ["Graveyard Recursion", "Card Advantage"]
    }
}

# Mock Recommended Cards
MOCK_RECOMMENDED_CARDS = []

# Lands (Target 38)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Swamp", "synergy_score": 7, "roles": ["Land"], "justification": "Basic land."}, 
    {"card_name": "Island", "synergy_score": 7, "roles": ["Land"], "justification": "Basic land."}, 
    {"card_name": "Mountain", "synergy_score": 7, "roles": ["Land"], "justification": "Basic land."}, 
    {"card_name": "Command Tower", "synergy_score": 9, "roles": ["Land", "Color Fixing"], "justification": "Tricolor land."}, 
    {"card_name": "Urborg, Tomb of Yawgmoth", "synergy_score": 8, "roles": ["Utility Land", "Land"], "justification": "Swamp lord."}, 
    {"card_name": "Plains", "synergy_score": 7, "roles": ["Land"], "justification": "Basic land."}, 
    {"card_name": "Forest", "synergy_score": 7, "roles": ["Land"], "justification": "Basic land."},
])
# Add more lands to reach 38
for i in range(31): # MOCK_RECOMMENDED_CARDS already has 7 lands, need 31 more
    MOCK_RECOMMENDED_CARDS.append({"card_name": f"Basic Land {i+1}", "synergy_score": 7, "roles": ["Land"], "justification": "Basic land."})

# Ramp (Target 10)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Sol Ring", "synergy_score": 9, "roles": ["Ramp"], "justification": "Fast mana."}, 
    {"card_name": "Dimir Signet", "synergy_score": 8, "roles": ["Ramp", "Color Fixing"], "justification": "Color fixing."}, 
    {"card_name": "Birds of Paradise", "synergy_score": 9, "roles": ["Ramp", "Color Fixing", "Utility"], "justification": "Versatile ramp."},
    {"card_name": "Mana Crypt", "synergy_score": 10, "roles": ["Ramp"], "justification": "Free mana."},
    {"card_name": "Talisman of Indulgence", "synergy_score": 8, "roles": ["Ramp", "Color Fixing"], "justification": "Color fixing."},
    {"card_name": "Fellwar Stone", "synergy_score": 7, "roles": ["Ramp", "Color Fixing"], "justification": "Color fixing."},
    {"card_name": "Arcane Signet", "synergy_score": 9, "roles": ["Ramp", "Color Fixing"], "justification": "Color fixing."},
    {"card_name": "Gilded Lotus", "synergy_score": 7, "roles": ["Ramp"], "justification": "Big mana."},
    {"card_name": "Chromatic Lantern", "synergy_score": 8, "roles": ["Ramp", "Color Fixing"], "justification": "All colors."},
    {"card_name": "Coalition Relic", "synergy_score": 8, "roles": ["Ramp", "Color Fixing"], "justification": "Flexible mana."},
])
    
# Card Draw (Target 9)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Brainstorm", "synergy_score": 9, "roles": ["Card Draw"], "justification": "Powerful cantrip."}, 
    {"card_name": "Mystic Remora", "synergy_score": 9, "roles": ["Card Draw"], "justification": "Tax and draw."}, 
    {"card_name": "Rhystic Study", "synergy_score": 8, "roles": ["Card Draw", "Tax"], "justification": "Offers significant card advantage."}, 
    {"card_name": "Consecrated Sphinx", "synergy_score": 9, "roles": ["Card Draw", "Win Condition"], "justification": "Massive card advantage."}, 
    {"card_name": "Ponder", "synergy_score": 8, "roles": ["Card Draw"], "justification": "Card selection."}, 
    {"card_name": "Dark Confidant", "synergy_score": 7, "roles": ["Card Draw"], "justification": "Aggressive draw."}, 
    {"card_name": "Esper Sentinel", "synergy_score": 8, "roles": ["Card Draw", "Tax"], "justification": "Cheap tax and draw."}, 
    {"card_name": "Blue Sun's Zenith", "synergy_score": 7, "roles": ["Card Draw"], "justification": "X-spell draw."}, 
    {"card_name": "Fact or Fiction", "synergy_score": 8, "roles": ["Card Draw", "Instant"], "justification": "Efficient instant draw."},
])

# Removal (Target 8)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Counterspell", "synergy_score": 9, "roles": ["Removal", "Interaction"], "justification": "Interaction."}, 
    {"card_name": "Fatal Push", "synergy_score": 8, "roles": ["Removal", "Interaction"], "justification": "Efficient removal."}, 
    {"card_name": "Cyclonic Rift", "synergy_score": 9, "roles": ["Removal", "Interaction"], "justification": "One-sided board wipe."}, 
    {"card_name": "Swords to Plowshares", "synergy_score": 9, "roles": ["Removal"], "justification": "Efficient removal."}, 
    {"card_name": "Vandalblast", "synergy_score": 8, "roles": ["Removal"], "justification": "Mass artifact removal."}, 
    {"card_name": "Anguished Unmaking", "synergy_score": 8, "roles": ["Removal"], "justification": "Versatile removal."}, 
    {"card_name": "Assassin's Trophy", "synergy_score": 9, "roles": ["Removal"], "justification": "Any permanent removal."}, 
    {"card_name": "Beast Within", "synergy_score": 8, "roles": ["Removal"], "justification": "Any permanent removal."},
])

# Win Conditions (Target 12)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Craterhoof Behemoth", "synergy_score": 10, "roles": ["Win Condition"], "justification": "Game ending."}, 
    {"card_name": "Approach of the Second Sun", "synergy_score": 8, "roles": ["Win Condition"], "justification": "Alternative win."}, 
    {"card_name": "Torment of Hailfire", "synergy_score": 9, "roles": ["Win Condition"], "justification": "Drain win."}, 
    {"card_name": "Exsanguinate", "synergy_score": 8, "roles": ["Win Condition"], "justification": "Massive drain."}, 
    {"card_name": "Kiki-Jiki, Mirror Breaker", "synergy_score": 9, "roles": ["Win Condition", "Combo Piece"], "justification": "Combo enabler."}, 
    {"card_name": "Thassa's Oracle", "synergy_score": 9, "roles": ["Win Condition", "Combo Piece"], "justification": "Consultation win."}, 
    {"card_name": "Ad Nauseam", "synergy_score": 10, "roles": ["Win Condition", "Card Draw"], "justification": "Combo enabler."}, 
    {"card_name": "Doomsday", "synergy_score": 10, "roles": ["Win Condition", "Tutor"], "justification": "Piles win."}, 
    {"card_name": "Aetherflux Reservoir", "synergy_score": 9, "roles": ["Win Condition", "Combo Piece"], "justification": "Storm/lifegain win."}, 
    {"card_name": "Dockside Extortionist", "synergy_score": 10, "roles": ["Win Condition", "Ramp", "Combo Piece"], "justification": "Explosive ramp/combo."}, 
    {"card_name": "Grand Abolisher", "synergy_score": 8, "roles": ["Win Condition", "Protection"], "justification": "Combo protection."}, 
    {"card_name": "Dark Petition", "synergy_score": 9, "roles": ["Win Condition", "Tutor"], "justification": "Combo tutor."},
])

# Interaction (Target 8)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Force of Will", "synergy_score": 10, "roles": ["Interaction", "Counterspell"], "justification": "Free interaction."}, 
    {"card_name": "Mana Drain", "synergy_score": 9, "roles": ["Interaction", "Counterspell", "Ramp"], "justification": "Counter and ramp."}, 
    {"card_name": "Delay", "synergy_score": 7, "roles": ["Interaction", "Counterspell"], "justification": "Temporary counter."}, 
    {"card_name": "Dispel", "synergy_score": 7, "roles": ["Interaction", "Counterspell"], "justification": "Cheap instant counter."}, 
    {"card_name": "Pact of Negation", "synergy_score": 9, "roles": ["Interaction", "Counterspell"], "justification": "Free counter, drawback."}, 
    {"card_name": "Deflecting Swat", "synergy_score": 9, "roles": ["Interaction", "Redirect"], "justification": "Free redirect."}, 
    {"card_name": "Fierce Guardianship", "synergy_score": 9, "roles": ["Interaction", "Counterspell"], "justification": "Free counter."}, 
    {"card_name": "Veil of Summer", "synergy_score": 8, "roles": ["Interaction", "Protection"], "justification": "Cantrip protection."},
])
    
# Other (Target 14 - remaining slots from 99 after commander and other categories)
MOCK_RECOMMENDED_CARDS.extend([
    {"card_name": "Demonic Consultation", "synergy_score": 10, "roles": ["Tutor", "Combo Piece"], "justification": "Combo enabler."}, 
    {"card_name": "Tainted Pact", "synergy_score": 10, "roles": ["Tutor", "Combo Piece"], "justification": "Combo enabler."}, 
    {"card_name": "Praetor's Grasp", "synergy_score": 8, "roles": ["Tutor", "Theft"], "justification": "Steal from opponent."}, 
    {"card_name": "Imperial Seal", "synergy_score": 10, "roles": ["Tutor"], "justification": "Top deck tutor."}, 
    {"card_name": "Vampiric Tutor", "synergy_score": 10, "roles": ["Tutor"], "justification": "Instant speed tutor."}, 
    {"card_name": "Enlightened Tutor", "synergy_score": 9, "roles": ["Tutor"], "justification": "Artifact/Enchantment tutor."}, 
    {"card_name": "Worldly Tutor", "synergy_score": 9, "roles": ["Tutor"], "justification": "Creature tutor."}, 
    {"card_name": "Drannith Magistrate", "synergy_score": 8, "roles": ["Stax", "Interaction"], "justification": "Commander lock."}, 
    {"card_name": "Aura of Silence", "synergy_score": 7, "roles": ["Stax", "Removal"], "justification": "Slows artifacts/enchantments."}, 
    {"card_name": "Smothering Tithe", "synergy_score": 10, "roles": ["Ramp", "Card Advantage"], "justification": "Explosive ramp."}, 
    {"card_name": "Ragavan, Nimble Pilferer", "synergy_score": 9, "roles": ["Ramp", "Card Advantage"], "justification": "Fast mana and draw."}, 
    {"card_name": "Opposition Agent", "synergy_score": 9, "roles": ["Stax", "Theft"], "justification": "Anti-tutor."}, 
    {"card_name": "Notion Thief", "synergy_score": 8, "roles": ["Card Advantage", "Stax"], "justification": "Wheel hate."}, 
    {"card_name": "Timetwister", "synergy_score": 10, "roles": ["Card Advantage", "Shuffle"], "justification": "Powerful wheel."},
])
# Ensure total recommended cards is sufficient, pad with fillers if necessary
for i in range(len(MOCK_RECOMMENDED_CARDS), 150): # Ensure at least 150 cards in total for flexibility
    MOCK_RECOMMENDED_CARDS.append({
        "card_name": f"Generic Filler Card {i}", 
        "synergy_score": 6, 
        "roles": ["Filler", "Other"], 
        "justification": "Just a card to fill up the pool."
    })


# Mock LLM Response for DeckBuilder (now returns a skeleton)
MOCK_LLM_DECK_BUILDER_RESPONSE = {
    "deck_skeleton": {
        "lands": 38,
        "ramp": 10,
        "card_draw": 9,
        "removal": 8,
        "win_conditions": 12,
        "interaction": 8,
        "other": 14
    },
    "justification": "This deck skeleton prioritizes the 'Control' strategy by allocating ample slots for interaction and efficient card draw, while maintaining a consistent mana base to support the commander's abilities.",
    "identified_combos": [
        "Basalt Monolith + Rings of Brighthearth: Infinite colorless mana."
    ]
}

# Mock prompt string for DeckBuilder
MOCK_DECK_BUILDING_PROMPT = """
Commander: {commander_name}
Color Identity: {commander_color_identity}
Selected Strategies: {selected_strategies}
Recommended Cards: {recommended_cards_json}
"""

@pytest.fixture
def mock_llm_client():
    mock = MagicMock()
    mock.generate_content.return_value = MagicMock(text=f"""```json
{json.dumps(MOCK_LLM_DECK_BUILDER_RESPONSE)}
```""")
    return mock

@pytest.fixture
def deck_builder(mock_llm_client):
    """Provides a DeckBuilder instance for testing."""
    prompts = {"deck_building_prompt": MOCK_DECK_BUILDING_PROMPT}
    deck_builder_instance = DeckBuilder(prompts=prompts)
    deck_builder_instance.llm_client = mock_llm_client
    return deck_builder_instance

def test_init_validations():
    """Tests the __init__ method's input validations."""
    with pytest.raises(ValueError, match="A dictionary of prompts with 'deck_building_prompt' must be provided."):
        DeckBuilder(prompts=None)
    with pytest.raises(ValueError, match="A dictionary of prompts with 'deck_building_prompt' must be provided."):
        DeckBuilder(prompts={})

def test_build_deck_success(deck_builder, mock_llm_client):
    """Tests successful deck building."""
    selected_strategies = ["Control", "Reanimator"]
    deck_data = deck_builder.build_deck(MOCK_COMMANDER_PROFILE, MOCK_RECOMMENDED_CARDS, selected_strategies)

    mock_llm_client.generate_content.assert_called_once()
    assert "deck_list" in deck_data
    assert "deck_summary" in deck_data
    assert "justification" in deck_data
    assert "identified_combos" in deck_data
    assert isinstance(deck_data["identified_combos"], list)
    assert len(deck_data["deck_list"]) == 99 # Commander + 99 other cards
    
    # Assertions for expected cards and categories based on the skeleton
    assert any(card["card_name"] == "Sol Ring" for card in deck_data["deck_list"])
    # The number of lands should be less than or equal to the skeleton target,
    # and also less than or equal to the actual number of land cards available in MOCK_RECOMMENDED_CARDS
    assert deck_data["deck_summary"]["lands"] <= MOCK_LLM_DECK_BUILDER_RESPONSE["deck_skeleton"]["lands"]
    assert deck_data["deck_summary"]["lands"] <= len([c for c in MOCK_RECOMMENDED_CARDS if "Land" in c["roles"]])
    
    # Check if ramp target is at least partially met
    expected_ramp_cards_in_mock = len([c for c in MOCK_RECOMMENDED_CARDS if "Ramp" in c["roles"]])
    assert deck_data["deck_summary"]["ramp"] <= MOCK_LLM_DECK_BUILDER_RESPONSE["deck_skeleton"]["ramp"]
    assert deck_data["deck_summary"]["ramp"] <= expected_ramp_cards_in_mock

    assert len(deck_data["identified_combos"]) == 1
    assert deck_data["identified_combos"][0] == "Basalt Monolith + Rings of Brighthearth: Infinite colorless mana."

    # Verify the prompt content
    call_args, _ = mock_llm_client.generate_content.call_args
    prompt = call_args[0]
    assert MOCK_COMMANDER_PROFILE['card_data']['name'] in prompt
    assert "Control" in prompt
    assert "Reanimator" in prompt
    assert "Sol Ring" in prompt # Ensure recommended cards are in prompt

def test_build_deck_llm_malformed_json(deck_builder, mock_llm_client):
    """Tests error handling when LLM returns malformed JSON."""
    mock_llm_client.generate_content.return_value = MagicMock(text="{invalid json")
    selected_strategies = ["Control"]
    with pytest.raises(RuntimeError, match="Failed to build deck due to malformed LLM response"):
        deck_builder.build_deck(MOCK_COMMANDER_PROFILE, MOCK_RECOMMENDED_CARDS, selected_strategies)

def test_build_deck_llm_missing_deck_skeleton(deck_builder, mock_llm_client):
    """Tests error handling when LLM returns JSON missing the 'deck_skeleton' key."""
    mock_llm_client.generate_content.return_value = MagicMock(text=json.dumps({
        "justification": "Some justification.",
        "identified_combos": ["A combo"]
    }))
    selected_strategies = ["Control"]
    with pytest.raises(RuntimeError, match="LLM deck building failed: LLM response for deck_skeleton is missing or not a dictionary."):
        deck_builder.build_deck(MOCK_COMMANDER_PROFILE, MOCK_RECOMMENDED_CARDS, selected_strategies)

def test_build_deck_llm_missing_justification(deck_builder, mock_llm_client):
    """Tests error handling when LLM returns JSON missing the 'justification' key."""
    mock_llm_client.generate_content.return_value = MagicMock(text=json.dumps({
        "deck_skeleton": {"lands": 38},
        "identified_combos": ["A combo"]
    }))
    selected_strategies = ["Control"]
    with pytest.raises(RuntimeError, match="LLM deck building failed: LLM response for justification is missing or not a string."):
        deck_builder.build_deck(MOCK_COMMANDER_PROFILE, MOCK_RECOMMENDED_CARDS, selected_strategies)

def test_build_deck_llm_missing_identified_combos(deck_builder, mock_llm_client):
    """Tests error handling when LLM returns JSON missing the 'identified_combos' key."""
    mock_llm_client.generate_content.return_value = MagicMock(text=json.dumps({
        "deck_skeleton": {"lands": 38},
        "justification": "Some justification."
    }))
    selected_strategies = ["Control"]
    with pytest.raises(RuntimeError, match="LLM deck building failed: LLM response for identified_combos is missing or not a list."):
        deck_builder.build_deck(MOCK_COMMANDER_PROFILE, MOCK_RECOMMENDED_CARDS, selected_strategies)