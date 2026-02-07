import requests

class LandRetriever:
    """
    Retrieves land cards from the Scryfall API based on color identity and EDHREC rank.
    """
    SCRYFALL_API_BASE = "https://api.scryfall.com"
    EDHREC_RANK_THRESHOLD = 7500 # Lowered threshold to find fewer, more relevant lands
    MAX_LANDS_TO_RETRIEVE = 20 # Limit the total number of lands retrieved

    def retrieve_lands(self, color_identity: list[str]) -> list[dict]:
        """
        Retrieves a list of land cards from Scryfall API based on the commander's
        color identity and filters them by EDHREC rank.

        Args:
            color_identity: A list of single-character color codes (e.g., ["W", "U", "B", "R", "G"]).

        Returns:
            A list of dictionaries, where each dictionary represents a land card.
        """
        print(f"Retrieving land cards for color identity: {color_identity} (Max {self.MAX_LANDS_TO_RETRIEVE}, EDHREC Rank <= {self.EDHREC_RANK_THRESHOLD})...")

        color_identity_string = ''.join(sorted(color_identity))
        
        # Query for lands that are not basic and match color identity
        # The 'is:fetchland' or 'is:dual' etc. could be added for more specific searches
        # For now, a general 't:land' with color identity and EDHREC ordering is a good start.
        base_query = f"t:land identity<={color_identity_string}"

        all_lands = []
        page = 1
        has_more = True

        while has_more and len(all_lands) < self.MAX_LANDS_TO_RETRIEVE:
            url = f"{self.SCRYFALL_API_BASE}/cards/search"
            params = {
                "q": base_query,
                "page": page,
                "order": "edhrec" # Order by EDHREC rank for relevance
            }
            
            try:
                response = requests.get(url, params=params)
                response.raise_for_status()
                data = response.json()

                # Filter by EDHREC rank
                current_page_lands = [
                    card for card in data.get("data", []) 
                    if card.get("edhrec_rank") is not None and card.get("edhrec_rank") <= self.EDHREC_RANK_THRESHOLD
                ]
                
                # Add image_uri to each land
                for land in current_page_lands:
                    image_uris = land.get("image_uris", {})
                    if not image_uris and "card_faces" in land:
                        # For double-faced cards, use the first face
                        image_uris = land["card_faces"][0].get("image_uris", {})
                    land["image_uri"] = image_uris.get("normal", image_uris.get("small", ""))
                
                all_lands.extend(current_page_lands)

                has_more = data.get("has_more", False)
                page += 1

            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 404:
                    print(f"No more lands found for the given color identity on page {page}.")
                    has_more = False
                else:
                    raise RuntimeError(f"Scryfall API request failed for lands: {e}")
            except requests.exceptions.RequestException as e:
                raise RuntimeError(f"An error occurred while communicating with Scryfall API: {e}")
        
        # Trim to MAX_LANDS_TO_RETRIEVE if too many were fetched in the last batch
        return all_lands[:self.MAX_LANDS_TO_RETRIEVE]
