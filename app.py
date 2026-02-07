import streamlit as st
import yaml
import os
import logging
import time
import google.generativeai as genai

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Local Imports ---
from src.mtg_agents.commander_strategist import CommanderStrategist
from src.mtg_agents.tag_retriever import TagRetriever
from src.mtg_agents.tag_filter import TagFilter
from src.mtg_agents.card_retriever import CardRetriever
from src.mtg_agents.land_retriever import LandRetriever
from src.mtg_agents.synergy_evaluator import SynergyEvaluator
from src.mtg_agents.deck_builder import DeckBuilder
import src.database as db

# --- Page Configuration ---
st.set_page_config(
    page_title="MTG AI Deck Builder",
    page_icon="🤖",
    layout="wide",
)

# --- Database Initialization ---
db.init_db()

# --- App State Initialization ---
st.session_state.setdefault('analysis', None)
st.session_state.setdefault('commander_name', "")
st.session_state.setdefault('error', None)
st.session_state.setdefault('recommended_cards', None)
st.session_state.setdefault('recommended_lands', None)
st.session_state.setdefault('selected_strategies', [])
st.session_state.setdefault('final_deck', None)
st.session_state.setdefault('deck_saved', False)

# --- API and Prompts Configuration ---
try:
    if 'GOOGLE_API_KEY' not in os.environ:
        from dotenv import load_dotenv
        load_dotenv()
    genai.configure(api_key=os.environ['GOOGLE_API_KEY'])
    with open("config/prompts.yml", "r") as f:
        prompts = yaml.safe_load(f)
except (FileNotFoundError, KeyError) as e:
    st.error(f"Configuration error: {e}. Make sure GOOGLE_API_KEY is set and config/prompts.yml exists.")
    st.stop()

# --- Agent Initialization ---
@st.cache_resource
def get_strategist(): return CommanderStrategist(prompts)
@st.cache_resource
def get_tag_retriever(): return TagRetriever()
@st.cache_resource
def get_tag_filter(): return TagFilter(prompts)
@st.cache_resource
def get_card_retriever(): return CardRetriever()
@st.cache_resource
def get_land_retriever(): return LandRetriever()
@st.cache_resource
def get_synergy_evaluator(): return SynergyEvaluator(prompts)
@st.cache_resource
def get_deck_builder(): return DeckBuilder(prompts)

# --- Helper Functions ---
def format_deck_for_download(deck_dict, commander_name, analysis):
    output = [f"Commander: {commander_name}"]
    if analysis:
        output.append("\n--- Commander Analysis ---")
        # Safely access analysis data
        analysis_data = analysis.get('analysis', {})
        
        # Try to get overall_summary or build from main strategies
        overall_summary = analysis_data.get('overall_summary', '')
        if not overall_summary and 'main_strategies' in analysis_data:
            overall_summary = "Main Strategies:\n" + "\n".join([f"- {s}" for s in analysis_data['main_strategies']])
        
        if overall_summary:
            output.append(overall_summary)
            
    output.extend([
        "\n--- Deck Summary ---", deck_dict['deck_summary'],
        "\n--- Combos & Synergies ---", deck_dict['combos_and_synergies'],
        "\n--- Decklist (99 Cards) ---"
    ])
    for category, cards in deck_dict['decklist'].items():
        output.append(f"\n# {category} ({len(cards)})")
        for card in cards:
            output.append(f"1 {card['name']}")
    return "\n".join(output)

def get_card_names_for_download(deck_dict):
    return "\n".join(sorted([card['name'] for cards in deck_dict['decklist'].values() for card in cards]))

def categorize_deck_list(deck_data, recommended_cards):
    """
    Trasforma il deck_list in un decklist categorizzato per il rendering.
    
    Args:
        deck_data: Il risultato del deck_builder con deck_list e deck_summary
        recommended_cards: Le carte consigliate con i loro roles
    
    Returns:
        Un dizionario con la struttura necessaria per render_deck_details
    """
    from src.mtg_agents.deck_builder import RoleMapper
    
    role_mapper = RoleMapper()
    decklist_by_category = {}
    
    # Crea un mapping per trovare facilmente i roles delle carte
    card_roles_map = {card["card_name"]: card.get("roles", []) for card in recommended_cards}
    
    for card in deck_data["deck_list"]:
        card_name = card["card_name"]
        image_uri = card.get("image_uri", "")
        
        # Trova la categoria per questa carta
        roles = card_roles_map.get(card_name, [])
        if roles:
            category = role_mapper.get_primary_category_for_card(roles)
        else:
            # Per basic lands e filler cards, deduce dalla categoria nel summary o dal nome
            if "Land" in card_name or any(land in card_name for land in ["Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"]):
                category = "lands"
            else:
                category = "other"
        
        # Aggiungi alla categoria
        if category not in decklist_by_category:
            decklist_by_category[category] = []
        
        decklist_by_category[category].append({
            "name": card_name,
            "card_name": card_name,  # Mantieni entrambi per compatibilità
            "image_uri": image_uri
        })
    
    return {
        "decklist": decklist_by_category,
        "deck_summary": deck_data.get("justification", ""),
        "combos_and_synergies": "\n".join(deck_data.get("identified_combos", []))
    }

# --- UI Sections ---
def render_deck_details(deck_data, commander_name, analysis_data=None):
    """Renders the full details of a deck."""
    st.header(f"Deck Details: {commander_name}")
    
    col1, col2 = st.columns(2)
    full_report_data = format_deck_for_download(deck_data, commander_name, analysis_data)
    card_list_data = get_card_names_for_download(deck_data)
    
    col1.download_button("Download Full Report (.txt)", full_report_data, f"{commander_name}_report.txt", "text/plain")
    col2.download_button("Download Card List (.txt)", card_list_data, f"{commander_name}_list.txt", "text/plain")

    st.subheader("Deck Summary")
    st.text(deck_data['deck_summary'])
    
    st.subheader("Combos & Synergies")
    st.text(deck_data['combos_and_synergies'])
    
    st.subheader("Decklist")
    
    # Add custom CSS for card hover tooltip
    st.markdown("""
        <style>
        .card-item {
            position: relative;
            display: inline-block;
            padding: 4px 8px;
            margin: 2px;
            border-radius: 4px;
            cursor: help;
            transition: background-color 0.2s;
        }
        .card-item:hover {
            background-color: rgba(255, 255, 255, 0.1);
        }
        .card-tooltip {
            visibility: hidden;
            opacity: 0;
            position: fixed;
            z-index: 9999;
            transition: opacity 0.3s;
            pointer-events: none;
            left: 50%;
            top: 50%;
            transform: translate(-50%, -50%);
        }
        .card-item:hover .card-tooltip {
            visibility: visible;
            opacity: 1;
        }
        .card-tooltip img {
            max-width: 300px;
            max-height: 420px;
            border-radius: 12px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.6);
            display: block;
        }
        </style>
    """, unsafe_allow_html=True)
    
    for category, cards in deck_data['decklist'].items():
        with st.expander(f"{category.replace('_', ' ').title()} ({len(cards)})"):
            # Create 3 columns for cards
            sorted_cards = sorted(cards, key=lambda x: x.get('name', x.get('card_name', '')))
            
            # Display cards in rows of 3
            for i in range(0, len(sorted_cards), 3):
                cols = st.columns(3)
                for col_idx, card in enumerate(sorted_cards[i:i+3]):
                    card_name = card.get('name', card.get('card_name', 'Unknown'))
                    image_uri = card.get('image_uri', '')
                    
                    with cols[col_idx]:
                        if image_uri:
                            # Card with hover tooltip
                            st.markdown(f"""
                                <div class="card-item">
                                    {card_name}
                                    <div class="card-tooltip">
                                        <img src="{image_uri}" alt="{card_name}">
                                    </div>
                                </div>
                            """, unsafe_allow_html=True)
                        else:
                            # Card without image (basic lands, etc)
                            st.markdown(f"{card_name}")

def deck_builder_page():
    """Content for the Deck Builder page."""
    st.title("🧙‍♂️ MTG AI Deck Builder")
    st.write("Enter your Commander's name, select a strategy, and get a tailored decklist.")

    commander_name_input = st.text_input("Enter Commander Name:", st.session_state.commander_name, placeholder="e.g., Atraxa, Praetors' Voice")

    if st.button("Analyze Commander", type="primary"):
        # Reset the state but keep the keys initialized
        st.session_state.analysis = None
        st.session_state.error = None
        st.session_state.recommended_cards = None
        st.session_state.recommended_lands = None
        st.session_state.selected_strategies = []
        st.session_state.final_deck = None
        st.session_state.deck_saved = False
        
        st.session_state.commander_name = commander_name_input
        if commander_name_input:
            with st.spinner(f"Analyzing {st.session_state.commander_name}..."):
                st.session_state.analysis = get_strategist().analyze(st.session_state.commander_name)
        else:
            st.session_state.error = "Please enter a commander name."

    if st.session_state.analysis and not st.session_state.final_deck:
        analysis_data = st.session_state.analysis['analysis']
        card_data = st.session_state.analysis['card_data']
        col1, col2 = st.columns([1, 2])
        col1.image(card_data['image_uris']['normal'], caption=card_data['name'])
        with col2:
            st.header("Commander Analysis")
            st.write(analysis_data.get('overall_summary', ''))
            st.subheader("Main Strategies")
            st.markdown("\n".join([f"- **{s}**" for s in analysis_data['main_strategies']]))

        st.header("Select Your Strategy")
        st.session_state.selected_strategies = st.multiselect("Choose strategies:", options=analysis_data['main_strategies'], default=st.session_state.selected_strategies or [])

        if st.button("Generate Card List"):
            logger.info("Generate Card List button clicked")
            st.session_state.recommended_cards = None
            st.session_state.recommended_lands = None
            st.session_state.candidate_cards = None
            st.session_state.error = None
            
            try:
                color_identity = st.session_state.analysis['color_identity']
                logger.info(f"Color identity: {color_identity}")

                st.write("🔍 Retrieving functional tags...")
                logger.info("Starting tag retrieval")
                tags = get_tag_retriever().get_tags(card_data)
                logger.info(f"Retrieved {len(tags)} tags")
                
                st.write("🏷️ Filtering tags...")
                logger.info("Filtering tags")
                filtered_tags = get_tag_filter().filter_tags(st.session_state.selected_strategies, tags)
                logger.info(f"Filtered to {len(filtered_tags)} tags: {filtered_tags}")
                
                if not filtered_tags:
                    logger.warning("No filtered tags found")
                    st.warning("No relevant tags were found after filtering. Cannot proceed with card search.")
                    st.session_state.error = "No tags found"
                    st.stop()

                st.write("🃏 Retrieving candidate cards...")
                logger.info("Retrieving candidate cards")
                cards = get_card_retriever().retrieve_cards(filtered_tags, color_identity)
                logger.info(f"Retrieved {len(cards)} candidate cards")
                
                if not cards:
                    st.warning("No candidate cards found matching the tags and EDHREC rank criteria.")
                    st.session_state.error = "No cards found"
                    st.stop()

                st.write("🏞️ Retrieving synergistic lands...")
                logger.info("Retrieving lands")
                land_progress = st.progress(0)
                land_progress.progress(0.5)
                lands = get_land_retriever().retrieve_lands(color_identity)
                st.session_state.recommended_lands = lands
                logger.info(f"Retrieved {len(lands)} lands")
                land_progress.progress(1.0)
                land_progress.empty()
                
                st.session_state.candidate_cards = cards
                logger.info("Stored candidate cards in session state")
                
            except (ValueError, RuntimeError) as e:
                logger.error(f"Error occurred: {e}", exc_info=True)
                st.session_state.error = f"An error occurred: {e}"
                st.error(f"Error: {e}")
                st.stop()
            
            # Progress bar for synergy evaluation
            logger.info(f"Checking if should evaluate synergy: candidate_cards={st.session_state.candidate_cards is not None}, error={st.session_state.get('error')}")
            if st.session_state.candidate_cards and not st.session_state.get('error'):
                logger.info(f"Starting synergy evaluation for {len(st.session_state.candidate_cards)} cards")
                
                # Create progress display elements
                progress_container = st.container()
                with progress_container:
                    st.write(f"✨ Evaluating synergy for {len(st.session_state.candidate_cards)} cards...")
                    progress_bar = st.progress(0)
                    progress_text = st.empty()
                    progress_detail = st.empty()
                
                logger.info("Created progress bar and text elements")
                
                def update_synergy_progress(current, total):
                    logger.info(f"Progress update: {current}/{total}")
                    progress = current / total if total > 0 else 0
                    progress_bar.progress(progress)
                    progress_text.markdown(f"**Evaluating: {current}/{total} cards**")
                    progress_detail.caption(f"Processing with rate limiting (2 req/sec)")
                    time.sleep(0.01)  # Small delay to allow Streamlit to render
                
                logger.info("Calling evaluate_synergy with progress callback")
                st.session_state.recommended_cards = get_synergy_evaluator().evaluate_synergy(
                    st.session_state.analysis, 
                    st.session_state.candidate_cards,
                    progress_callback=update_synergy_progress
                )
                logger.info(f"Synergy evaluation complete, found {len(st.session_state.recommended_cards)} cards")
                
                progress_bar.empty()
                progress_text.empty()
                
                st.success("✅ Card evaluation complete!")
                st.info(f"Found {len(st.session_state.recommended_cards)} cards with a synergy score of 6 or higher.")

    if st.session_state.recommended_cards is not None and not st.session_state.get('final_deck'):
        if st.session_state.recommended_cards: # Check if the list is not empty
            st.header("Recommended Cards")
            st.write(f"Found {len(st.session_state.recommended_cards)} synergistic cards.")
            
            if st.button("Build Full Deck", type="primary"):
                with st.spinner("Constructing the final deck..."):
                    st.session_state.final_deck = get_deck_builder().build_deck(
                        st.session_state.analysis, st.session_state.recommended_cards, st.session_state.recommended_lands
                    )
        else:
            st.warning("No cards with high enough synergy were found. You might want to try selecting different strategies or using a different commander.")

    if st.session_state.final_deck:
        st.balloons()
        # Categorizza il deck per il salvataggio e la visualizzazione
        categorized_deck = categorize_deck_list(st.session_state.final_deck, st.session_state.recommended_cards)
        
        if not st.session_state.deck_saved:
            db.save_deck(st.session_state.commander_name, categorized_deck)
            st.toast("Deck saved to your collection!", icon="💾")
            st.session_state.deck_saved = True
        render_deck_details(categorized_deck, st.session_state.commander_name, st.session_state.analysis)

def saved_decks_page():
    """Content for the Saved Decks page."""
    st.title("📚 Your Saved Decks")
    
    all_decks = db.get_all_decks()
    
    if not all_decks:
        st.info("You haven't built any decks yet. Go to the 'Deck Builder' to get started!")
        return

    deck_options = {f"{deck['commander_name']} ({deck['created_at']})": deck['id'] for deck in all_decks}
    selected_deck_str = st.selectbox("Select a deck to view:", options=deck_options.keys())
    
    if selected_deck_str:
        deck_id = deck_options[selected_deck_str]
        selected_deck = db.get_deck_by_id(deck_id)
        if selected_deck:
            # Crea due colonne per il bottone di cancellazione
            col1, col2 = st.columns([6, 1])
            with col2:
                if st.button("🗑️ Delete", type="secondary", help="Delete this deck", use_container_width=True):
                    if db.delete_deck(deck_id):
                        st.success(f"Deck '{selected_deck['commander_name']}' deleted successfully!")
                        st.rerun()
                    else:
                        st.error("Failed to delete deck.")
            
            render_deck_details(selected_deck, selected_deck['commander_name'])
        else:
            st.error("Could not retrieve deck details.")

# --- Main App Navigation ---
st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to", ["Deck Builder", "Saved Decks"])

if st.session_state.error:
    st.error(st.session_state.error)
    st.session_state.error = None

if page == "Deck Builder":
    deck_builder_page()
elif page == "Saved Decks":
    saved_decks_page()
