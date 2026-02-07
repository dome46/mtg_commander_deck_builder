import psycopg2
import psycopg2.extras
import json
import os
from typing import Dict, Any, List

# Get database URL from environment variable
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql://mtg_user:mtg_password@localhost:5432/mtg_decks')

def get_db_connection():
    """Establishes a connection to the PostgreSQL database."""
    conn = psycopg2.connect(DATABASE_URL)
    return conn

def init_db():
    """
    Initializes the database and creates the 'decks' table if it doesn't exist.
    """
    print("Initializing database...")
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS decks (
                id SERIAL PRIMARY KEY,
                commander_name TEXT NOT NULL,
                deck_summary TEXT,
                combos_and_synergies TEXT,
                decklist_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        print("Database initialized and 'decks' table created.")
    finally:
        conn.close()


def save_deck(commander_name: str, deck_data: Dict[str, Any]):
    """
    Saves a generated deck to the database.

    Args:
        commander_name: The name of the commander.
        deck_data: A dictionary containing the deck details, including
                   'deck_summary', 'combos_and_synergies', and 'decklist'.
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Helper function to safely convert values to strings
        def safe_to_string(value):
            if isinstance(value, dict):
                return json.dumps(value)
            elif isinstance(value, list):
                return json.dumps(value)
            elif value is None:
                return ''
            else:
                return str(value)
        
        # Prepare all fields, converting dicts to JSON strings
        deck_summary = safe_to_string(deck_data.get('deck_summary', ''))
        combos = safe_to_string(deck_data.get('combos_and_synergies', ''))
        decklist_json = safe_to_string(deck_data.get('decklist', {}))
        
        cursor.execute("""
            INSERT INTO decks (commander_name, deck_summary, combos_and_synergies, decklist_json)
            VALUES (%s, %s, %s, %s)
        """, (
            commander_name,
            deck_summary,
            combos,
            decklist_json
        ))
        conn.commit()
        print(f"Deck for {commander_name} saved successfully.")
    finally:
        conn.close()

def get_all_decks() -> List[Dict[str, Any]]:
    """
    Retrieves all saved decks from the database, ordered by creation date.

    Returns:
        A list of dictionaries, where each dictionary represents a saved deck.
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT id, commander_name, created_at FROM decks ORDER BY created_at DESC")
        decks = cursor.fetchall()
        return [dict(row) for row in decks]
    finally:
        conn.close()

def get_deck_by_id(deck_id: int) -> Dict[str, Any] | None:
    """
    Retrieves a single deck by its ID.

    Args:
        deck_id: The ID of the deck to retrieve.

    Returns:
        A dictionary representing the deck, or None if not found.
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cursor.execute("SELECT * FROM decks WHERE id = %s", (deck_id,))
        deck_row = cursor.fetchone()
        
        if deck_row:
            deck = dict(deck_row)
            # Deserialize the decklist from JSON
            deck['decklist'] = json.loads(deck['decklist_json'])
            return deck
        return None
    finally:
        conn.close()

def delete_deck(deck_id: int) -> bool:
    """
    Deletes a deck from the database.

    Args:
        deck_id: The ID of the deck to delete.

    Returns:
        True if the deck was deleted successfully, False otherwise.
    """
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM decks WHERE id = %s", (deck_id,))
        conn.commit()
        deleted = cursor.rowcount > 0
        if deleted:
            print(f"Deck with ID {deck_id} deleted successfully.")
        return deleted
    finally:
        conn.close()

