import requests
import json
import google.generativeai as genai

class CommanderStrategist:
    """
    Analyzes a commander card to define its strategies and themes using an LLM.
    """
    SCRYFALL_API_BASE = "https://api.scryfall.com"

    def __init__(self, prompts: dict[str, str]):
        """
        Initializes the strategist with a dictionary of prompts.

        Args:
            prompts: A dictionary containing all the prompts, including 'commander_analysis_prompt'.
        """
        if not prompts or "commander_analysis_prompt" not in prompts:
            raise ValueError("A dictionary of prompts with 'commander_analysis_prompt' must be provided.")
        self.prompts = prompts
        self.commander_analysis_prompt = prompts["commander_analysis_prompt"]
        self.llm_client = genai.GenerativeModel('gemini-2.5-flash', generation_config={"temperature": 0})


    def get_commander_data(self, commander_name: str) -> dict:
        """
        Fetches card data for a given commander name from the Scryfall API.

        Args:
            commander_name: The exact name of the commander card.

        Returns:
            A dictionary containing the card data from Scryfall.

        Raises:
            ValueError: If the card is not found or is not a legal commander.
        """
        url = f"{self.SCRYFALL_API_BASE}/cards/named"
        params = {"exact": commander_name}

        try:
            response = requests.get(url, params=params)
            response.raise_for_status()  # Raises HTTPError for bad responses (4xx or 5xx)
            card_data = response.json()

            # A card is generally considered a legal commander if it's a Legendary Creature
            # or has specific text like "can be your commander".
            # For simplicity, we'll check 'legalities.commander == "legal"' AND 'type_line' contains 'Legendary Creature'.
            is_legendary_creature = "Legendary" in card_data.get("type_line", "") and "Creature" in card_data.get("type_line", "")
            is_legal_in_commander_format = card_data.get("legalities", {}).get("commander") == "legal"

            if not (is_legal_in_commander_format and is_legendary_creature):
                # This is a simplification. Some non-Legendary Creatures can be commanders.
                # However, for most cases and initial implementation, this is a good filter.
                raise ValueError(f"'{commander_name}' is not a legal commander based on type and format legality.")

            return card_data

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                raise ValueError(f"Commander card '{commander_name}' not found.")
            else:
                raise RuntimeError(f"Scryfall API request failed: {e}")
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"An error occurred while communicating with Scryfall API: {e}")

    def analyze(self, commander_name: str) -> dict:
        """
        Performs a full analysis of a commander using an LLM.

        Args:
            commander_name: The name of the commander.

        Returns:
            A strategic profile of the commander, including LLM-generated analysis.

        Raises:
            RuntimeError: If LLM analysis fails or returns malformed data.
        """
        print(f"Fetching data for {commander_name}...")
        card_data = self.get_commander_data(commander_name)
        color_identity = card_data.get("color_identity", [])

        # Format the prompt using card data
        llm_prompt = self.commander_analysis_prompt.format(
            card_name=card_data.get('name'),
            card_type_line=card_data.get('type_line'),
            mana_cost=card_data.get('mana_cost'),
            color_identity=', '.join(color_identity),
            oracle_text=card_data.get('oracle_text'),
            power_toughness=f"{card_data.get('power')}/{card_data.get('toughness')}",
            keywords=', '.join(card_data.get('keywords', []))
        )

        print(f"Sending commander data for {commander_name} to LLM for analysis...")
        try:
            llm_response = self.llm_client.generate_content(llm_prompt)
            
            # Clean the response to remove markdown fences
            cleaned_text = llm_response.text.strip()
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
            cleaned_text = cleaned_text.strip()

            llm_analysis = json.loads(cleaned_text)

            # Basic validation of LLM output structure
            if not all(k in llm_analysis for k in ["main_strategies", "key_mechanics", "synergistic_themes"]):
                raise ValueError("LLM response is missing required keys.")
            if not all(isinstance(llm_analysis[k], list) for k in ["main_strategies", "key_mechanics", "synergistic_themes"]):
                raise ValueError("LLM response values for strategies, mechanics, and themes must be lists.")

        except json.JSONDecodeError as e:
            raise RuntimeError(f"LLM returned malformed JSON: {llm_response.text}. Error: {e}")
        except Exception as e:
            raise RuntimeError(f"LLM analysis failed for {commander_name}: {e}")

        strategic_profile = {
            "card_data": card_data,
            "color_identity": color_identity,
            "analysis": llm_analysis
        }

        return strategic_profile
