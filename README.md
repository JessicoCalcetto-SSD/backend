# JessicoCalcetto — Backend REST API

Back-end del progetto di **Secure Software Design** per la prenotazione di campetti da calcio e l'organizzazione di partite con iscrizione giocatori. L'API REST è sviluppata con **Django** e **Django REST Framework** ed è consumata da due client in repository dedicati:
- **[Python TUI](https://github.com/JessicoCalcetto-SSD/TUI)**
- **[Frontend Web](https://github.com/JessicoCalcetto-SSD/frontend)**

```mermaid
flowchart LR
    TUI["Python TUI"] -->|HTTP / JSON + Token| API["Backend Django REST Framework"]
    WEB["Frontend Web (localhost:5173)"] -->|HTTP / JSON + CORS + Token| API
    API --> DB["SQLite Database"]
```

---

## Avvio in Locale

Servono **Python ≥ 3.13** e **Poetry 2** (oppure `venv` + `pip`).

### Con Poetry
```bash
git clone https://github.com/JessicoCalcetto-SSD/backend.git
cd backend
cp .env.example .env
poetry install
poetry run python manage.py check
poetry run python manage.py migrate
poetry run python manage.py createsuperuser
poetry run python manage.py runserver
```

### Alternativa con `venv`
```bash
python3 -m venv venv
venv/bin/pip install django djangorestframework django-cors-headers drf-spectacular python-dotenv pytest pytest-django pytest-cov coverage
cp .env.example .env
venv/bin/python manage.py migrate
venv/bin/python manage.py createsuperuser
venv/bin/python manage.py runserver
```

> **Nota di sicurezza sull'account Gestore:** quando crei un account amministratore con `createsuperuser`, scegli sempre uno username **diverso da `admin`** e una password robusta.
> L'URL del pannello Django Admin è offuscato (configurabile via `DJANGO_ADMIN_URL` in `.env`, predefinito: `http://localhost:8000/gestione-interna-9x4k7m2p/`). L'indirizzo `/admin/` restituisce `404`.

---

## Documentazione Interattiva OpenAPI

Con il server avviato su `http://localhost:8000`, la documentazione generata da `drf-spectacular` è disponibile su:
- **Swagger UI:** `http://localhost:8000/api/docs/`
- **ReDoc:** `http://localhost:8000/api/redoc/`
- **Schema OpenAPI 3:** `http://localhost:8000/api/schema/`

---

## Struttura del Codice

| Percorso | Responsabilità |
| :--- | :--- |
| [`config/settings.py`](config/settings.py) | Configurazione Django/DRF, variabili `.env`, `CORS_ALLOWED_ORIGINS` esplicito, policy di default restrittiva `IsAdminUser`, `TokenAuthentication` e `drf-spectacular`. |
| [`config/urls.py`](config/urls.py) | Routing principale: URL Admin offuscato, schema OpenAPI/Swagger/ReDoc e inclusione di `/api/`. |
| [`core/validators.py`](core/validators.py) | Validatori di dominio riutilizzabili ordinati (*Dimensione → Lessico/Sintassi → Semantica*) con regex ancorate `\Z` e senza echo dell'input utente. |
| [`core/models.py`](core/models.py) | Modelli `Pitch`, `Player` (1:1 con `AUTH_USER_MODEL`), `Match` e `Registration`, con relazioni `PROTECT` e vincoli `UniqueConstraint`. |
| [`core/permissions.py`](core/permissions.py) | Permessi per ruolo (`IsAdminOrReadOnlyAuthenticated`) e object-level anti-IDOR (`IsMatchOrganizerOrAdmin`, `IsRegistrationOwnerOrAdmin`). |
| [`core/services.py`](core/services.py) | Logica di dominio atomica con `@transaction.atomic()` e `select_for_update()` (prevenzione race condition / TOCTOU). |
| [`core/serializers.py`](core/serializers.py) | DTO espliciti (`fields` e `read_only_fields` dichiarati, mai `'__all__'`) e validazione richieste. |
| [`core/views.py`](core/views.py) e [`core/urls.py`](core/urls.py) | Endpoint di autenticazione e `ViewSet` privi di mutazioni `PUT`/`PATCH` arbitrarie su partite e iscrizioni. |
| [`tests/core/`](tests/core/) | Suite completa di test su setup, validatori, modelli, permessi, serializer, servizi e API REST. |

---

## Modelli e Regole di Dominio

| Modello | Dati e Vincoli Principali |
| :--- | :--- |
| **`Pitch`** | Nome univoco (`3–50` caratteri ASCII alfanumerici, spazi, `'` o `-`), formato squadra (`5`, `7`, `8` o `11`, da cui `max_players = team_size * 2`), `price_per_player` intero tra `4` e `10` € (nessun `float`), flag `available`. I dettagli non sono modificabili né il campo è eliminabile se esistono partite associate (resta modificabile `available`). |
| **`Player`** | Collegato `OneToOneField` all'utente Django (`AUTH_USER_MODEL`), creato atomicamente alla registrazione utente. Nome `3–50` caratteri e flag `active`. Non eliminabile se ha iscrizioni a partite. |
| **`Match`** | Campo (`PROTECT`), `organizer` fissato lato server a `request.user` (`PROTECT`), `scheduled_at` vincolato a **slot orari esatti** (`HH:00:00`) nella fascia **`09:00–22:00`**, nel futuro ed entro massimo **7 giorni**, con `UniqueConstraint(pitch, scheduled_at)` e proprietà `is_full`. |
| **`Registration`** | Lega un `Player` attivo a un `Match` futuro non ancora al completo (`UniqueConstraint(match, player)`). Il giocatore viene sempre ricavato lato server da `request.user`. |

---

## Endpoint API REST (`/api/`)

### Autenticazione
Le richieste autenticate inviano l'header `Authorization: Token <chiave>`.

| Metodo | Rotta | Permesso | Descrizione |
| :---: | :--- | :--- | :--- |
| `POST` | `/api/auth/register/` | Pubblico | Registra atomicamente `User` + `Player` + `Token` (`username` `3–30`, `email ≤ 254`, `password` `8–128`, `name` opzionale `3–50`). |
| `POST` | `/api/auth/login/` *(alias `/api/auth/token/`)* | Pubblico | Autentica l'utente attivo e restituisce `token` + profilo `user`. |
| `POST` | `/api/auth/logout/` | Autenticato | Revoca ed elimina il token dal database (`204 No Content`). |
| `GET` | `/api/auth/me/` | Autenticato | Restituisce il profilo dell'utente corrente (`id`, `username`, `email`, `is_staff`, `player`). |

### Risorse di Dominio

| Metodo | Rotta | Permesso | Descrizione |
| :---: | :--- | :--- | :--- |
| `GET` | `/api/pitches/` e `/api/pitches/{id}/` | Autenticato | Lista e dettaglio dei campetti. |
| `POST`, `PUT`, `PATCH`, `DELETE` | `/api/pitches/` e `/api/pitches/{id}/` | Solo Gestore (`is_staff`) | Creazione, modifica disponibilità/dettagli ed eliminazione campetti. |
| `GET` | `/api/players/` e `/api/players/{id}/` | Autenticato | Lista e dettaglio dei profili giocatore. |
| `PUT`, `PATCH`, `DELETE` | `/api/players/{id}/` | Solo Gestore (`is_staff`) | Attivazione/disattivazione o eliminazione di giocatori senza iscrizioni. |
| `GET` | `/api/matches/` e `/api/matches/{id}/` | Autenticato | Lista e dettaglio delle partite con elenco `registrations` e stato `is_full`. |
| `POST` | `/api/matches/` | Giocatore attivo o Gestore | Prenota uno slot futuro valido (`organizer` assegnato a `request.user`). |
| `DELETE` | `/api/matches/{id}/` | Organizzatore (se futura) o Gestore | Annulla una prenotazione (`PUT`/`PATCH` disabilitati → `405`). |
| `GET` | `/api/registrations/` e `/api/registrations/{id}/` | Autenticato | Lista e dettaglio delle iscrizioni. |
| `POST` | `/api/registrations/` | Giocatore attivo | Unisce `request.user.player` alla partita indicata. |
| `DELETE` | `/api/registrations/{id}/` | Titolare (se futura) o Gestore | Rimuove l'iscrizione (`PUT`/`PATCH` disabilitati → `405`). |

---

## Test e Coverage (> 90%)

Esegui dalla radice del repository:

```bash
poetry run pytest -v
poetry run pytest --cov=core --cov-report=term-missing
```

*(Oppure con `venv`: `venv/bin/coverage run --source=core -m pytest -v && venv/bin/coverage report -m`.)*

La suite comprende **69 test** (copertura del modulo `core`: **100%**) su configurazione di sicurezza, validatori boundary, vincoli dei modelli (`full_clean()`), autenticazione/revoca token, permessi object-level anti-IDOR e servizi transazionali.

---

## Principi di Secure Software Design Applicati

- **Fail-Safe Defaults:** `DEFAULT_PERMISSION_CLASSES = ['rest_framework.permissions.IsAdminUser']` sovrascritto esplicitamente su ciascuna view.
- **Controllo dell'Origine:** `CORS_ALLOW_ALL_ORIGINS = False` con whitelist esplicita (`CORS_ALLOWED_ORIGINS`) e `CorsMiddleware` posizionato prima di `CommonMiddleware`.
- **Ordine di Validazione e Anti-Echo:** controlli di tipo e dimensione eseguiti sempre prima delle espressioni regolari (ancorate con `\Z` per impedire bypass tramite newline), senza riflettere valori non validi nei messaggi d'errore e senza enumerazione utenti al login (`"Invalid credentials."`).
- **Prevenzione IDOR e Integrità dello Stato:** ownership (`organizer` e `player`) determinata esclusivamente lato server da `request.user`, permessi object-level dedicati, assenza di `PUT`/`PATCH` arbitrari su partite e iscrizioni, prezzi espressi come interi (nessun `float`).
- **Prevenzione TOCTOU:** mutazioni critiche incapsulate in `core/services.py` con `@transaction.atomic()` e lock pessimistico `select_for_update()`, supportate da `UniqueConstraint` a livello database.
