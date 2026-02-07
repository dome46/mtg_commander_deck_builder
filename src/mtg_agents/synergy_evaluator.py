import json
import logging
import google.generativeai as genai
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from threading import Lock

logger = logging.getLogger(__name__)

class SynergyEvaluator:
    """
    Evaluates the synergy of candidate cards with a commander using an LLM in batches.
    """
    BATCH_SIZE = 40  # Number of cards to evaluate in a single LLM call (increased for faster evaluation)
    MAX_REQUESTS_PER_SECOND = 2  # Rate limit: 2 requests per second to respect API limits
    MIN_REQUEST_INTERVAL = 1.0 / MAX_REQUESTS_PER_SECOND  # 0.5 seconds between requests

    def __init__(self, prompts: dict[str, str]):
        """
        Initializes the evaluator with a dictionary of prompts.

        Args:
            prompts: A dictionary containing all prompts, including 'card_batch_synergy_evaluation_prompt'.
        """
        if not prompts or "card_batch_synergy_evaluation_prompt" not in prompts:
            raise ValueError("A dictionary of prompts with 'card_batch_synergy_evaluation_prompt' must be provided.")
        self.prompts = prompts
        self.card_batch_synergy_evaluation_prompt = prompts["card_batch_synergy_evaluation_prompt"]
        # Using temperature 0.3 for faster responses while maintaining quality
        self.llm_client = genai.GenerativeModel('gemini-2.5-flash', generation_config={"temperature": 0.3})
        
        # Rate limiting
        self.last_request_time = 0
        self.request_lock = Lock()


    def _deduplicate_cards(self, cards: list[dict]) -> list[dict]:
        """
        Removes duplicate cards based on their 'name'.
        The first encountered card with a given name is kept.
        """
        unique_cards = {}
        for card in cards:
            card_name = card.get("name")
            if card_name and card_name not in unique_cards:
                unique_cards[card_name] = card
        return list(unique_cards.values())

    def evaluate_synergy(self, commander_profile: dict, candidate_cards: list[dict], progress_callback=None) -> list[dict]:
        """
        Evaluates the synergy of each candidate card with the commander in batches.

        Args:
            commander_profile: The strategic profile of the commander from CommanderStrategist.
            candidate_cards: A list of candidate card dictionaries from CardRetriever.
            progress_callback: Optional callback function to report progress.

        Returns:
            A list of recommended cards, sorted by synergy score, with justifications and roles.
        """
        if not candidate_cards:
            logger.info("No candidate cards provided")
            return []

        deduplicated_cards = self._deduplicate_cards(candidate_cards)
        logger.info(f"Deduplicated to {len(deduplicated_cards)} unique cards")

        commander_name = commander_profile["card_data"].get("name")
        commander_analysis = commander_profile["analysis"]

        recommended_cards = []
        completed_cards = 0

        # Calculate total number of batches
        total_batches = (len(deduplicated_cards) + self.BATCH_SIZE - 1) // self.BATCH_SIZE
        logger.info(f"Will process {total_batches} batches of {self.BATCH_SIZE} cards each in parallel")
        
        # Create a helper function to process a single batch with rate limiting
        def process_batch(batch_idx, batch):
            # Apply rate limiting: ensure we don't exceed max requests per second
            with self.request_lock:
                current_time = time.time()
                time_since_last_request = current_time - self.last_request_time
                
                if time_since_last_request < self.MIN_REQUEST_INTERVAL:
                    sleep_time = self.MIN_REQUEST_INTERVAL - time_since_last_request
                    logger.info(f"Rate limiting: sleeping {sleep_time:.2f}s before batch {batch_idx + 1}")
                    time.sleep(sleep_time)
                
                self.last_request_time = time.time()
            
            logger.info(f"Processing batch {batch_idx + 1}/{total_batches}")
            
            # Prepare the list of cards for the prompt
            batch_for_prompt = [
                {
                    "name": card.get("name", "Unknown Card"),
                    "type_line": card.get("type_line", "Unknown Type"),
                    "mana_cost": card.get("mana_cost", ""),
                    "oracle_text": card.get("oracle_text", "No Oracle Text"),
                    "keywords": ", ".join(card.get("keywords", []))
                }
                for card in batch
            ]
            
            candidate_cards_json = json.dumps(batch_for_prompt, indent=2)

            llm_prompt = self.card_batch_synergy_evaluation_prompt.format(
                commander_name=commander_name,
                commander_main_strategies=', '.join(commander_analysis['main_strategies']),
                commander_key_mechanics=', '.join(commander_analysis['key_mechanics']),
                commander_synergistic_themes=', '.join(commander_analysis['synergistic_themes']),
                candidate_cards_json=candidate_cards_json
            )

            try:
                llm_response = self.llm_client.generate_content(llm_prompt)
                
                cleaned_text = llm_response.text.strip()
                if cleaned_text.startswith("```json"):
                    cleaned_text = cleaned_text[7:]
                if cleaned_text.endswith("```"):
                    cleaned_text = cleaned_text[:-3]
                cleaned_text = cleaned_text.strip()

                batch_evaluations = json.loads(cleaned_text)

                # Basic validation for the batch response
                if not isinstance(batch_evaluations, list):
                    raise ValueError("LLM response for batch is not a list.")

                batch_results = []
                for card_evaluation in batch_evaluations:
                    if not all(k in card_evaluation for k in ["card_name", "synergy_score", "justification", "roles"]):
                        raise ValueError(f"LLM response for {card_evaluation.get('card_name', 'Unknown Card')} is missing required keys.")
                    if not isinstance(card_evaluation["roles"], list):
                        raise ValueError(f"LLM response for roles of {card_evaluation.get('card_name', 'Unknown Card')} is not a list.")
                    batch_results.append(card_evaluation)
                
                return batch_results

            except json.JSONDecodeError as e:
                logger.warning(f"LLM returned malformed JSON for batch {batch_idx + 1}: {e}")
                return []
            except Exception as e:
                logger.warning(f"LLM evaluation failed for batch {batch_idx + 1}: {e}")
                return []
        
        # Process batches in parallel using ThreadPoolExecutor
        # Use 2 workers to respect rate limits (2 requests per second)
        with ThreadPoolExecutor(max_workers=2) as executor:
            # Submit all batch jobs
            future_to_batch = {}
            for batch_idx, i in enumerate(range(0, len(deduplicated_cards), self.BATCH_SIZE)):
                batch = deduplicated_cards[i:i + self.BATCH_SIZE]
                future = executor.submit(process_batch, batch_idx, batch)
                future_to_batch[future] = (batch_idx, len(batch), batch)
            
            # Track submitted batches for progress estimation
            total_submitted = len(future_to_batch)
            batches_started = 0
            
            # Collect results as they complete
            for future in as_completed(future_to_batch):
                batch_idx, batch_size, original_batch = future_to_batch[future]
                batches_started += 1
                
                try:
                    batch_results = future.result()
                    # Add image_uri from original cards to results
                    for result in batch_results:
                        matching_card = next((c for c in original_batch if c.get("name") == result["card_name"]), None)
                        if matching_card:
                            result["image_uri"] = matching_card.get("image_uri", "")
                    recommended_cards.extend(batch_results)
                    completed_cards += batch_size
                    
                    # Update progress with detailed info
                    if progress_callback:
                        # Show both cards processed and batches progress
                        progress_text = f"{completed_cards}/{len(deduplicated_cards)} cards (Batch {batches_started}/{total_submitted})"
                        logger.info(f"Progress: {progress_text}")
                        progress_callback(completed_cards, len(deduplicated_cards))
                except Exception as e:
                    logger.error(f"Error processing batch {batch_idx + 1}: {e}")

        # Filter for cards with a synergy score of 6 or higher
        recommended_cards = [card for card in recommended_cards if card.get("synergy_score", 0) >= 6]

        # Sort by synergy score in descending order
        recommended_cards.sort(key=lambda x: x.get("synergy_score", 0), reverse=True)

        return recommended_cards