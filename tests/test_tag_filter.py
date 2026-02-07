import unittest
from unittest.mock import patch, MagicMock
from src.mtg_agents.tag_filter import TagFilter

class TestTagFilter(unittest.TestCase):

    def setUp(self):
        self.prompts = {
            "tag_filtering_prompt": "Filter these tags: {tags} for these strategies: {strategies}"
        }
        self.tag_filter = TagFilter(self.prompts)

    @patch('google.generativeai.GenerativeModel')
    def test_filter_tags_success(self, mock_generative_model):
        # Arrange
        mock_model_instance = MagicMock()
        mock_generative_model.return_value = mock_model_instance
        
        mock_response = MagicMock()
        mock_response.text = '```json\n["tag1", "tag3"]\n```'
        mock_model_instance.generate_content.return_value = mock_response

        strategies = ["strategy1", "strategy2"]
        tags = ["tag1", "tag2", "tag3"]
        
        # Act
        filtered_tags = self.tag_filter.filter_tags(strategies, tags)

        # Assert
        self.assertEqual(filtered_tags, ["tag1", "tag3"])
        mock_model_instance.generate_content.assert_called_once()

    @patch('google.generativeai.GenerativeModel')
    def test_filter_tags_json_error_fallback(self, mock_generative_model):
        # Arrange
        mock_model_instance = MagicMock()
        mock_generative_model.return_value = mock_model_instance
        
        mock_response = MagicMock()
        mock_response.text = 'invalid json'
        mock_model_instance.generate_content.return_value = mock_response

        strategies = ["strategy1"]
        tags = ["tag1", "tag2", "tag3"]

        # Act
        filtered_tags = self.tag_filter.filter_tags(strategies, tags)

        # Assert
        # Should return all tags as a fallback
        self.assertEqual(filtered_tags, tags)
        mock_model_instance.generate_content.assert_called_once()

    @patch('google.generativeai.GenerativeModel')
    def test_filter_tags_empty_input(self, mock_generative_model):
        # Arrange
        mock_model_instance = MagicMock()
        mock_generative_model.return_value = mock_model_instance
        
        mock_response = MagicMock()
        mock_response.text = '```json\n[]\n```'
        mock_model_instance.generate_content.return_value = mock_response

        strategies = []
        tags = []

        # Act
        filtered_tags = self.tag_filter.filter_tags(strategies, tags)

        # Assert
        self.assertEqual(filtered_tags, [])
        mock_model_instance.generate_content.assert_called_once()

if __name__ == '__main__':
    unittest.main()
