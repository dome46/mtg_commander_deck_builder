# Database Setup per MTG Deck Builder

Questa applicazione usa PostgreSQL per salvare i deck generati.

## Avvio con Docker

Per avviare l'applicazione con il database:

```bash
# Assicurati di avere un file .env con la tua API key
cp .env.example .env
# Modifica .env e inserisci la tua GOOGLE_API_KEY

# Avvia i container (app + database)
docker-compose up --build
```

L'applicazione sarà disponibile su http://localhost:8501

## Struttura Database

Il database PostgreSQL viene creato automaticamente con la seguente tabella:

```sql
CREATE TABLE decks (
    id SERIAL PRIMARY KEY,
    commander_name TEXT NOT NULL,
    deck_summary TEXT,
    combos_and_synergies TEXT,
    decklist_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
```

## Connessione al Database

I dati vengono salvati automaticamente in un volume Docker persistente, quindi i deck non vengono persi quando riavvii i container.

Per connetterti direttamente al database PostgreSQL:

```bash
docker-compose exec db psql -U mtg_user -d mtg_decks
```

## Variabili d'Ambiente

- `DATABASE_URL`: URL di connessione al database (impostato automaticamente nel docker-compose)
- `GOOGLE_API_KEY`: La tua API key di Google Gemini (da configurare nel file .env)
