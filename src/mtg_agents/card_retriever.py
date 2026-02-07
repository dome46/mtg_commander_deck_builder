import requests
import logging

logger = logging.getLogger(__name__)

class CardRetriever:
    """
    Retrieves cards from the Scryfall API based on functional tags and color identity.
    """
    SCRYFALL_API_BASE = "https://api.scryfall.com"
    MAX_CARDS_PER_TAG = 60 # Max cards to retrieve for each tag (reduced for faster evaluation)
    EDHREC_RANK_THRESHOLD = 5000 # Stricter threshold for more relevant cards (faster evaluation)

    def retrieve_cards(self, themes: list[str], color_identity: list[str]) -> list[dict]:
        """
        Retrieves a list of cards from Scryfall API based on functional themes
        and the commander's color identity.

        Args:
            themes: A list of functional themes (e.g., ["Ramp", "Card Draw"]).
            color_identity: A list of single-character color codes (e.g., ["W", "U", "B", "R", "G"]).

        Returns:
            A list of dictionaries, where each dictionary represents a card. Returns an empty list
            if no themes are provided.
        """
        if not themes:
            return []

        all_cards = []
        seen_card_ids = set()
        
        for idx, theme in enumerate(themes):
            if not theme:
                continue
            
            # Extract just the tag name if it contains a colon (description)
            # E.g., "Cheat into Play Aggro: Focus on..." -> "Cheat into Play Aggro"
            theme_name = theme.split(':')[0].strip() if ':' in theme else theme
            logger.info(f"Processing theme {idx + 1}/{len(themes)}: '{theme_name}' (original: '{theme}')")
            
            # Scryfall search query construction
            # We search for cards that have the specified theme.
            formatted_theme = theme_name.replace(" ", "-")
            tag_query_part = f'otag:{formatted_theme}'
            logger.info(f"Scryfall query tag: {tag_query_part}")

            color_identity_string = ''.join(sorted(color_identity))
            
            # Final query combines theme, format legality, and color identity.
            base_query = f"{tag_query_part} f:commander identity<={color_identity_string}"
            logger.info(f"Full Scryfall query: {base_query}")

            theme_cards = []
            page = 1
            has_more = True

            while has_more and len(theme_cards) < self.MAX_CARDS_PER_TAG:
                url = f"{self.SCRYFALL_API_BASE}/cards/search"
                params = {
                    "q": base_query,
                    "page": page,
                    "order": "edhrec" # Order by EDHREC rank for relevance
                }
                
                logger.info(f"Fetching page {page} for theme '{theme_name}'...")
                
                try:
                    response = requests.get(url, params=params, timeout=10)
                    logger.info(f"Received response with status code: {response.status_code}")
                    response.raise_for_status()
                    data = response.json()
                    logger.info(f"Found {len(data.get('data', []))} cards on page {page}")

                    # Filter by EDHREC rank
                    current_page_cards = [card for card in data.get("data", []) if card.get("edhrec_rank") is not None and card.get("edhrec_rank") <= self.EDHREC_RANK_THRESHOLD]
                    theme_cards.extend(current_page_cards)

                    has_more = data.get("has_more", False)
                    page += 1

                except requests.exceptions.HTTPError as e:
                    if e.response.status_code == 404:
                        logger.warning(f"No cards found for tag '{theme_name}' on page {page}")
                        has_more = False
                    else:
                        logger.error(f"Scryfall API request failed for theme '{theme_name}': {e}")
                        raise RuntimeError(f"Scryfall API request failed for theme '{theme_name}': {e}")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Network error while communicating with Scryfall API: {e}")
                    raise RuntimeError(f"An error occurred while communicating with Scryfall API: {e}")
        
            # Add cards from this theme, avoiding duplicates
            for card in theme_cards[:self.MAX_CARDS_PER_TAG]:
                card_id = card.get("id")
                if card_id and card_id not in seen_card_ids:
                    seen_card_ids.add(card_id)
                    # Extract image URI - prefer normal size, fallback to small
                    image_uris = card.get("image_uris", {})
                    if not image_uris and "card_faces" in card:
                        # For double-faced cards, use the first face
                        image_uris = card["card_faces"][0].get("image_uris", {})
                    
                    card_with_image = card.copy()
                    card_with_image["image_uri"] = image_uris.get("normal", image_uris.get("small", ""))
                    all_cards.append(card_with_image)
        
        return all_cards
