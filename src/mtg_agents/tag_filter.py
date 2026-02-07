import google.generativeai as genai
import json
import logging

class TagFilter:
    def __init__(self, prompts: dict[str, str]):
        self.prompts = prompts
        self.logger = logging.getLogger(__name__)

    def filter_tags(self, strategies: list[str], tags: list[str]) -> list[str]:
        """
        Filters tags based on the selected strategies using an LLM.

        Args:
            strategies: A list of selected strategies.
            tags: A list of all available tags.

        Returns:
            A list of filtered tags.
        """
        self.logger.info("Filtering tags based on selected strategies...")
        prompt = self.prompts['tag_filtering_prompt'].format(
            strategies=strategies,
            tags=tags
        )

        try:
            model = genai.GenerativeModel('gemini-2.5-flash', generation_config={"temperature": 0})
            response = model.generate_content(prompt)
            
            # Extract JSON from the response, which might be embedded in a code block
            cleaned_response = response.text.strip()
            if cleaned_response.startswith("```json"):
                cleaned_response = cleaned_response[7:]
            if cleaned_response.endswith("```"):
                cleaned_response = cleaned_response[:-3]
            
            filtered_tags = json.loads(cleaned_response)
            self.logger.info(f"Filtered tags: {filtered_tags}")
            return filtered_tags
        except (json.JSONDecodeError, Exception) as e:
            self.logger.error(f"Error filtering tags: {e}")
            self.logger.error(f"LLM response that caused the error: {response.text}")
            # Fallback to using all tags if filtering fails
            return tags
