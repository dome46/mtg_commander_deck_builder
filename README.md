# 🧙‍♂️ MTG AI Deck Builder (Streamlit Edition)

This project is a Python-based, multi-agent system that helps users build Magic: The Gathering Commander decks. It uses the Google Generative AI API (Gemini) to analyze a chosen commander, retrieve synergistic cards, evaluate them, and construct a complete 99-card deck.

This version features a user-friendly web interface built with Streamlit and is fully containerized with Docker for easy setup and execution.

## Features

-   **AI-Powered Commander Analysis**: Leverages a Large Language Model (LLM) to understand your commander's core strategies, mechanics, and themes.
-   **Interactive Strategy Selection**: Choose which of the AI-identified strategies you want to focus on for your deck.
-   **Synergy-Focused Card Retrieval**: Finds the most synergistic cards for your commander and chosen strategy from the Scryfall database.
-   **Automated Deck Construction**: Builds a complete and balanced 99-card decklist based on an AI-generated deck skeleton.
-   **Web Interface**: An intuitive UI built with Streamlit that guides you through the deck-building process.
-   **Dockerized Environment**: Run the entire application with a single command, without worrying about local dependencies.

## How to Run the Application

### Prerequisites

*   **Docker**: You must have Docker and Docker Compose installed.
*   **Google API Key**: An active Google API key with the Gemini API enabled.

### Installation & Execution

1.  **Clone the Repository**
    ```bash
    git clone <repository_url>
    cd mtg-ai-deckbuilder
    ```

2.  **Create an Environment File**
    Create a file named `.env` in the root of the project directory. Add your Google API key to this file:
    ```
    GOOGLE_API_KEY=your_google_api_key_here
    ```

3.  **Build and Run with Docker Compose**
    Open your terminal in the project root and run the following command:
    ```bash
    docker-compose up --build
    ```
    This command will build the Docker image, install all dependencies, and start the Streamlit application.

4.  **Access the Application**
    Open your web browser and navigate to:
    [http://localhost:8501](http://localhost:8501)

    You can now start building your deck by entering a commander's name!

## Development

For developers who wish to run the application locally without Docker.

1.  **Create a Virtual Environment**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

2.  **Install Dependencies**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Set Environment Variable**
    Ensure your `.env` file from the Docker setup is present.

4.  **Run the Streamlit App**
    ```bash
    streamlit run app.py
    ```

## Project Structure

*   `app.py`: The main entrypoint for the Streamlit web application.
*   `src/mtg_agents/`: Contains the core logic, with each "agent" responsible for a specific task (e.g., `CommanderStrategist`, `CardRetriever`, `DeckBuilder`).
*   `config/prompts.yml`: Stores the prompts used to interact with the Gemini LLM.
*   `Dockerfile`: Defines the container for the application.
*   `docker-compose.yml`: Orchestrates the build and run process for the Docker container.
*   `tests/`: Unit tests for the agents.