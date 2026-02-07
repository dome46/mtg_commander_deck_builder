#!/usr/bin/env python3
"""
Script per testare la connessione al database e il salvataggio dei deck.
"""
import os
import sys
from datetime import datetime

# Configura DATABASE_URL se non è già impostata
if 'DATABASE_URL' not in os.environ:
    # Per test da container Docker
    os.environ['DATABASE_URL'] = 'postgresql://mtg_user:mtg_password@db:5432/mtg_decks'

# Aggiungi il percorso src al PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

try:
    import database as db
    
    print("=" * 60)
    print("TEST CONNESSIONE DATABASE")
    print("=" * 60)
    
    # Test 1: Connessione al database
    print("\n1. Test connessione al database...")
    try:
        conn = db.get_db_connection()
        print("   ✓ Connessione riuscita!")
        conn.close()
    except Exception as e:
        print(f"   ✗ Errore connessione: {e}")
        sys.exit(1)
    
    # Test 2: Inizializzazione tabelle
    print("\n2. Test inizializzazione database...")
    try:
        db.init_db()
        print("   ✓ Database inizializzato!")
    except Exception as e:
        print(f"   ✗ Errore inizializzazione: {e}")
        sys.exit(1)
    
    # Test 3: Salvataggio deck di test
    print("\n3. Test salvataggio deck...")
    test_deck = {
        'deck_summary': 'Questo è un deck di test per verificare il salvataggio su PostgreSQL',
        'combos_and_synergies': 'Combo 1: Test A + Test B\nCombo 2: Test C + Test D',
        'decklist': {
            'Creatures': [
                {'name': 'Test Creature 1', 'tags': ['test']},
                {'name': 'Test Creature 2', 'tags': ['test']}
            ],
            'Instants': [
                {'name': 'Test Instant', 'tags': ['test']}
            ],
            'Lands': [
                {'name': 'Test Land 1', 'tags': ['land']},
                {'name': 'Test Land 2', 'tags': ['land']}
            ]
        }
    }
    
    try:
        db.save_deck('Test Commander', test_deck)
        print("   ✓ Deck salvato con successo!")
    except Exception as e:
        print(f"   ✗ Errore salvataggio: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # Test 4: Recupero dei deck salvati
    print("\n4. Test recupero deck...")
    try:
        decks = db.get_all_decks()
        print(f"   ✓ Trovati {len(decks)} deck nel database")
        if decks:
            print("\n   Deck salvati:")
            for deck in decks:
                print(f"     - ID: {deck['id']}, Commander: {deck['commander_name']}, "
                      f"Data: {deck['created_at']}")
    except Exception as e:
        print(f"   ✗ Errore recupero: {e}")
        sys.exit(1)
    
    # Test 5: Recupero deck specifico
    if decks:
        print(f"\n5. Test recupero deck specifico (ID: {decks[0]['id']})...")
        try:
            deck = db.get_deck_by_id(decks[0]['id'])
            if deck:
                print(f"   ✓ Deck recuperato: {deck['commander_name']}")
                print(f"   ✓ Numero di categorie nella decklist: {len(deck['decklist'])}")
            else:
                print("   ✗ Deck non trovato")
        except Exception as e:
            print(f"   ✗ Errore: {e}")
    
    print("\n" + "=" * 60)
    print("TUTTI I TEST COMPLETATI CON SUCCESSO! ✓")
    print("=" * 60)
    
except ImportError as e:
    print(f"Errore import: {e}")
    print("Assicurati che psycopg2-binary sia installato: pip install psycopg2-binary")
    sys.exit(1)
except Exception as e:
    print(f"Errore inatteso: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
