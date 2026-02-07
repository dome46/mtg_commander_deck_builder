import google.generativeai as genai
import json
import logging

class RoleMapper:
    """
    Maps card roles to deck categories with support for synonyms, variations, and normalization.
    """
    
    # Standardized category to role mapping with synonyms
    CATEGORY_ROLE_MAPPING = {
        "lands": ["land", "lands"],
        "ramp": ["ramp", "mana acceleration", "mana_acceleration"],
        "card_draw": ["card draw", "card_draw", "card advantage", "card_advantage", "draw"],
        "removal": ["removal", "destroy", "exile"],
        "interaction": ["interaction", "counterspell", "counter", "protection", "combat trick"],
        "win_condition": ["win condition", "win_condition", "finisher", "wincon", "win conditions"],
        "utility": ["utility", "tutor", "recursion", "sacrifice outlet", "sacrifice_outlet", "token generation", "token_generation", "combo piece", "combo_piece"],
        "other": ["other", "misc", "miscellaneous"]
    }
    
    def __init__(self, logger=None):
        self.logger = logger or logging.getLogger(__name__)
        # Create reverse mapping for faster lookup: role -> category
        self.role_to_category = {}
        for category, roles in self.CATEGORY_ROLE_MAPPING.items():
            for role in roles:
                self.role_to_category[self._normalize(role)] = category
    
    def _normalize(self, text: str) -> str:
        """Normalize text to lowercase with underscores for comparison."""
        return text.lower().strip().replace(" ", "_")
    
    def match_role_to_category(self, role: str, category: str) -> bool:
        """
        Check if a role matches a category.
        
        Args:
            role: The role string from a card
            category: The category string from deck skeleton
            
        Returns:
            True if the role maps to the category
        """
        normalized_role = self._normalize(role)
        normalized_category = self._normalize(category)
        
        # Direct match
        if normalized_role == normalized_category:
            return True
        
        # Check if role maps to this category via synonyms
        mapped_category = self.role_to_category.get(normalized_role)
        if mapped_category and mapped_category == normalized_category:
            return True
        
        return False
    
    def get_category_for_role(self, role: str) -> str:
        """
        Get the standardized category name for a given role.
        
        Args:
            role: The role string from a card
            
        Returns:
            The standardized category name, or "other" if not found
        """
        normalized_role = self._normalize(role)
        category = self.role_to_category.get(normalized_role, "other")
        
        if category == "other" and normalized_role not in ["other", "misc", "miscellaneous"]:
            self.logger.warning(f"Unknown role '{role}' mapped to 'other' category")
        
        return category
    
    def get_primary_category_for_card(self, card_roles: list[str], priority_categories: list[str] = None) -> str:
        """
        Get the primary category for a card with multiple roles.
        
        Args:
            card_roles: List of role strings from a card
            priority_categories: Optional list of categories to prioritize
            
        Returns:
            The primary category name
        """
        if not card_roles:
            return "other"
        
        # Map all roles to categories
        categories = [self.get_category_for_role(role) for role in card_roles]
        
        # If priority categories specified, return first match
        if priority_categories:
            for cat in categories:
                if cat in priority_categories:
                    return cat
        
        # Otherwise return first non-"other" category, or "other" if all are "other"
        for cat in categories:
            if cat != "other":
                return cat
        
        return "other"

class DeckBuilder:
    """
    Constructs a 99-card Commander deck from recommended cards, balancing categories
    and aligning with selected strategies, using an LLM.
    """

    def __init__(self, prompts: dict[str, str]):
        """
        Initializes the DeckBuilder with a dictionary of prompts.

        Args:
            prompts: A dictionary containing all the prompts, including 'deck_building_prompt'.
        """
        if not prompts or "deck_building_prompt" not in prompts:
            raise ValueError("A dictionary of prompts with 'deck_building_prompt' must be provided.")
        self.prompts = prompts
        self.deck_building_prompt = prompts["deck_building_prompt"]
        self.llm_client = genai.GenerativeModel('gemini-2.5-flash', generation_config={"temperature": 0})
        self.logger = logging.getLogger(__name__)
        self.role_mapper = RoleMapper(self.logger)  # Initialize RoleMapper
    
    def _get_basic_lands_for_color_identity(self, color_identity: list[str]) -> list[str]:
        """
        Returns a list of basic land names based on the commander's color identity.
        
        Args:
            color_identity: List of color symbols (e.g., ['W', 'U', 'B'])
            
        Returns:
            List of basic land names
        """
        color_to_basic_land = {
            'W': 'Plains',
            'U': 'Island',
            'B': 'Swamp',
            'R': 'Mountain',
            'G': 'Forest'
        }
        
        basic_lands = []
        for color in color_identity:
            if color in color_to_basic_land:
                basic_lands.append(color_to_basic_land[color])
        
        # If no color identity (colorless), default to Wastes
        if not basic_lands:
            basic_lands = ['Wastes']
        
        return basic_lands
    
    def _distribute_basic_lands(self, num_lands: int, color_identity: list[str]) -> list[str]:
        """
        Distributes a number of basic lands evenly across the commander's color identity.
        
        Args:
            num_lands: Number of basic lands to distribute
            color_identity: List of color symbols
            
        Returns:
            List of basic land names (e.g., ['Plains', 'Plains', 'Island', 'Island'])
        """
        basic_lands = self._get_basic_lands_for_color_identity(color_identity)
        
        if not basic_lands:
            return ['Wastes'] * num_lands
        
        distributed = []
        lands_per_color = num_lands // len(basic_lands)
        remainder = num_lands % len(basic_lands)
        
        # Distribute evenly
        for land in basic_lands:
            distributed.extend([land] * lands_per_color)
        
        # Add remainder lands (cycle through colors)
        for i in range(remainder):
            distributed.append(basic_lands[i % len(basic_lands)])
        
        return distributed

    def build_deck(self, commander_profile: dict, recommended_cards: list[dict], selected_strategies: list[str]) -> dict:
        """
        Builds a 99-card deck from the recommended cards, considering strategies and balance.

        Args:
            commander_profile: The strategic profile of the commander.
            recommended_cards: A list of highly synergistic cards with their scores and roles.
            selected_strategies: The strategies chosen by the user.

        Returns:
            A dictionary containing the final deck list and a summary.
        """
        self.logger.info("Building the final deck...")

        commander_name = commander_profile["card_data"].get("name")
        commander_color_identity = commander_profile["color_identity"]

        # Prepare recommended cards for the prompt, including their roles and synergy scores
        cards_for_prompt = []
        for card in recommended_cards:
            cards_for_prompt.append({
                "name": card["card_name"],
                "synergy_score": card["synergy_score"],
                "roles": card["roles"], # Changed from "role" to "roles"
                "justification": card["justification"]
            })
        
        recommended_cards_json = json.dumps(cards_for_prompt, indent=2)

        llm_prompt = self.deck_building_prompt.format(
            commander_name=commander_name,
            commander_color_identity=', '.join(commander_color_identity),
            selected_strategies='\n'.join([f"- {s}" for s in selected_strategies]),
            recommended_cards_json=recommended_cards_json
        )

        try:
            llm_response = self.llm_client.generate_content(llm_prompt)
            
            # Clean the response to remove markdown fences
            cleaned_text = llm_response.text.strip()
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]
            cleaned_text = cleaned_text.strip()

            llm_output = json.loads(cleaned_text)

            # Basic validation of LLM output structure
            if "deck_skeleton" not in llm_output or not isinstance(llm_output["deck_skeleton"], dict):
                raise ValueError("LLM response for deck_skeleton is missing or not a dictionary.")
            if "justification" not in llm_output or not isinstance(llm_output["justification"], str):
                raise ValueError("LLM response for justification is missing or not a string.")
            if "identified_combos" not in llm_output or not isinstance(llm_output["identified_combos"], list):
                raise ValueError("LLM response for identified_combos is missing or not a list.")
            
            # Now, build the deck based on the skeleton
            deck_skeleton = llm_output["deck_skeleton"]
            deck_justification = llm_output["justification"]
            identified_combos = llm_output["identified_combos"]

            final_deck_list = []
            deck_summary = {category: 0 for category in deck_skeleton.keys()} # Initialize with categories from LLM's deck_skeleton
            
            # Sort recommended cards by synergy score
            sorted_recommended_cards = sorted(recommended_cards, key=lambda x: x["synergy_score"], reverse=True)

            # Helper to add card to deck and update summary
            def add_card_to_deck(card, category_key):
                nonlocal cards_to_select # Declare as nonlocal to modify the outer scope variable
                final_deck_list.append({
                    "card_name": card["card_name"],
                    "image_uri": card.get("image_uri", "")
                })
                deck_summary[category_key] = deck_summary.get(category_key, 0) + 1
                selected_card_ids.add(card["card_name"])
                cards_to_select -= 1
            
            # Distribute cards based on roles and skeleton targets
            cards_to_select = 99 # Total cards for the deck (excluding commander)
            selected_card_ids = set() # To track unique cards by their 'id' if available, or name

            # 1. Fill lands FIRST - prioritizing non-basic/utility lands, then fill with basics
            lands_target = deck_skeleton.get("lands", 0)
            SOFT_LAND_CAP = 40 # Don't exceed this many lands even if skeleton asks for more
            lands_target_capped = min(lands_target, SOFT_LAND_CAP)
            
            self.logger.info(f"Filling lands first (target: {lands_target_capped})...")

            # Separate lands into basic and non-basic using RoleMapper
            non_basic_lands = [
                card for card in sorted_recommended_cards 
                if card["card_name"] not in selected_card_ids
                and any(self.role_mapper.match_role_to_category(role, "lands") for role in card.get("roles", []))
                and "Basic" not in card.get("roles", [])
            ]
            basic_lands_from_retriever = [
                card for card in sorted_recommended_cards 
                if card["card_name"] not in selected_card_ids
                and any(self.role_mapper.match_role_to_category(role, "lands") for role in card.get("roles", []))
                and "Basic" in card.get("roles", [])
            ]
            
            self.logger.info(f"Land pool: {len(non_basic_lands)} non-basic, {len(basic_lands_from_retriever)} basic from retriever")
            
            # Add non-basic lands first
            for card in non_basic_lands:
                if deck_summary.get("lands", 0) < lands_target_capped and cards_to_select > 0:
                    add_card_to_deck(card, "lands")
            
            # Add basic lands from retriever if still need more lands
            for card in basic_lands_from_retriever:
                if deck_summary.get("lands", 0) < lands_target_capped and cards_to_select > 0:
                    add_card_to_deck(card, "lands")
            
            # Fill remaining land slots with appropriate basic lands
            current_land_count = deck_summary.get("lands", 0)
            if current_land_count < lands_target_capped:
                lands_needed = lands_target_capped - current_land_count
                basic_lands_to_add = self._distribute_basic_lands(lands_needed, commander_color_identity)
                self.logger.info(f"Adding {lands_needed} basic lands to reach target: {basic_lands_to_add}")
                
                for land_name in basic_lands_to_add:
                    if cards_to_select > 0:
                        final_deck_list.append({"card_name": land_name})
                        deck_summary["lands"] = deck_summary.get("lands", 0) + 1
                        cards_to_select -= 1
            
            self.logger.info(f"Lands filled: {deck_summary.get('lands', 0)} lands added")

            # 2. Fill non-land categories based on priority and skeleton targets
            non_land_categories_from_skeleton = [
                cat for cat in deck_skeleton.keys()
                if cat not in ["lands", "other"]
            ]
            
            for category in non_land_categories_from_skeleton:
                target_count = deck_skeleton.get(category, 0)
                
                # Find cards that fit this category and haven't been added yet
                category_cards = [
                    card for card in sorted_recommended_cards 
                    if card["card_name"] not in selected_card_ids
                    and any(self.role_mapper.match_role_to_category(role, category) for role in card.get("roles", []))
                ]
                
                self.logger.debug(f"Category '{category}': found {len(category_cards)} matching cards (target: {target_count})")
                
                for card in category_cards:
                    if deck_summary.get(category, 0) < target_count and cards_to_select > 0:
                        add_card_to_deck(card, category)

            # 3. Fill 'other' category or any remaining slots with highly synergistic cards
            other_target = deck_skeleton.get("other", 0)
            
            remaining_cards_pool = [card for card in sorted_recommended_cards if card["card_name"] not in selected_card_ids]
            
            # Try to fill 'other' target first
            for card in remaining_cards_pool:
                if deck_summary.get("other", 0) < other_target and cards_to_select > 0:
                    # Check if the card has any specific roles that map to unfilled categories
                    added_to_specific_category = False
                    for p_cat in non_land_categories_from_skeleton:
                        # Check if this card's roles match this category and category needs more cards
                        if (p_cat in deck_skeleton and 
                            deck_summary.get(p_cat, 0) < deck_skeleton.get(p_cat, 0) and 
                            any(self.role_mapper.match_role_to_category(role, p_cat) for role in card.get("roles", [])) and 
                            cards_to_select > 0):
                            if p_cat not in deck_summary:
                                deck_summary[p_cat] = 0
                            add_card_to_deck(card, p_cat)
                            added_to_specific_category = True
                            self.logger.debug(f"Added '{card['card_name']}' to '{p_cat}' during 'other' fill phase")
                            break
                    if not added_to_specific_category:
                        add_card_to_deck(card, "other")

            # Final pass to fill remaining slots if any, prioritizing highest synergy non-selected cards
            # This handles cases where skeleton targets might not sum up to 99, or if some categories couldn't be filled.
            final_remaining_fillers = [card for card in sorted_recommended_cards if card["card_name"] not in selected_card_ids]
            for card in final_remaining_fillers:
                if cards_to_select > 0:
                    add_card_to_deck(card, "other")

            # Ensure exactly 99 cards (trimming or padding)
            if len(final_deck_list) > 99:
                # This trimming should be done more intelligently, e.g., removing lowest synergy fillers
                final_deck_list = final_deck_list[:99]
            
            # Add basic lands if deck is under 99 cards
            if len(final_deck_list) < 99:
                lands_needed = 99 - len(final_deck_list)
                basic_lands_to_add = self._distribute_basic_lands(lands_needed, commander_color_identity)
                for land_name in basic_lands_to_add:
                    final_deck_list.append({"card_name": land_name})
                    deck_summary["lands"] = deck_summary.get("lands", 0) + 1


            self.logger.info("Deck built successfully.")
            
            # Log final deck composition for monitoring
            self.logger.info(f"Final deck composition: {deck_summary}")
            self.logger.info(f"Total cards in deck: {len(final_deck_list)}")
            
            # Analyze unmatched roles for improvement
            all_roles_used = set()
            for card in recommended_cards:
                all_roles_used.update(card.get("roles", []))
            
            unmatched_roles = []
            for role in all_roles_used:
                category = self.role_mapper.get_category_for_role(role)
                if category == "other" and role.lower() not in ["other", "misc", "miscellaneous"]:
                    unmatched_roles.append(role)
            
            if unmatched_roles:
                self.logger.warning(f"Roles that mapped to 'other' category: {unmatched_roles}")
            
            # Post-processing to strictly enforce land count between 35 and 38
            current_land_count = deck_summary.get("lands", 0)
            
            # If too few lands, add appropriate basic lands
            if current_land_count < 35:
                lands_needed = min(35 - current_land_count, 99 - len(final_deck_list))
                if lands_needed > 0:
                    basic_lands_to_add = self._distribute_basic_lands(lands_needed, commander_color_identity)
                    for land_name in basic_lands_to_add:
                        final_deck_list.append({
                            "card_name": land_name,
                            "image_uri": ""
                        })
                        deck_summary["lands"] = deck_summary.get("lands", 0) + 1
                        current_land_count += 1
            
            # If too many lands, remove excess lands
            while current_land_count > 38:
                # Get list of basic land names for this commander
                basic_land_names = self._get_basic_lands_for_color_identity(commander_color_identity)
                
                # Prioritize removing basic lands we added as fillers
                filler_land_index = -1
                for i, card in enumerate(final_deck_list):
                    if card["card_name"] in basic_land_names:
                        filler_land_index = i
                        break
                
                if filler_land_index != -1:
                    final_deck_list.pop(filler_land_index)
                    deck_summary["lands"] = deck_summary.get("lands", 0) - 1
                    current_land_count -= 1
                else:
                    # If no fillers, remove a less synergistic land (e.g., a generic Land role card)
                    land_to_remove_index = -1
                    for i, card_dict in enumerate(final_deck_list):
                        # We need to find the original recommended_card to get its roles accurately
                        original_card_data = next((rc for rc in recommended_cards if rc["card_name"] == card_dict["card_name"] and rc.get("roles") is not None), None)
                        if original_card_data and any(self.role_mapper.match_role_to_category(role, "lands") for role in original_card_data.get("roles", [])):
                            if "Basic" not in original_card_data.get("roles", []): # Prefer removing non-basic filler if possible
                                land_to_remove_index = i
                                break
                    if land_to_remove_index == -1: # Fallback to any land if no non-basic found
                         for i, card_dict in enumerate(final_deck_list):
                            original_card_data = next((rc for rc in recommended_cards if rc["card_name"] == card_dict["card_name"] and rc.get("roles") is not None), None)
                            if original_card_data and any(self.role_mapper.match_role_to_category(role, "lands") for role in original_card_data.get("roles", [])):
                                land_to_remove_index = i
                                break
                    
                    if land_to_remove_index != -1:
                        final_deck_list.pop(land_to_remove_index)
                        deck_summary["lands"] = deck_summary.get("lands", 0) - 1
                        current_land_count -= 1
                    else:
                        # Should not happen if there are lands and current_land_count > 38
                        break 
            
            # Ensure total deck size is 99 cards again after land adjustments
            # Fill with Filler cards if lands were removed and deck size is < 99
            while len(final_deck_list) < 99:
                final_deck_list.append({
                    "card_name": "Filler Card (Non-Land)",
                    "image_uri": ""
                })
                deck_summary["other"] = deck_summary.get("other", 0) + 1 # Assume fillers are 'other'

            # Trim if somehow ended up with more than 99 cards after adding fillers
            if len(final_deck_list) > 99:
                # Remove filler cards first, then lowest synergy spells
                # For simplicity, just trim from the end (likely fillers or lowest synergy)
                final_deck_list = final_deck_list[:99]
                # Re-calculate deck_summary after trimming if necessary (complex, leave for now)


            return {
                "deck_list": final_deck_list,
                "deck_summary": deck_summary, # Return the re-calculated summary
                "justification": deck_justification,
                "identified_combos": identified_combos
            }

        except json.JSONDecodeError as e:
            self.logger.error(f"LLM returned malformed JSON for deck building: {llm_response.text}. Error: {e}")
            raise RuntimeError(f"Failed to build deck due to malformed LLM response: {e}")
        except Exception as e:
            self.logger.error(f"LLM deck building failed for {commander_name}: {e}")
            raise RuntimeError(f"LLM deck building failed: {e}")
