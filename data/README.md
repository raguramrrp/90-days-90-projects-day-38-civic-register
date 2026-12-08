# Data Sources, Geographic Reference & Licensing

## 1. Geographic Reference Data (`app/database/tamil_nadu_data.py`)

- **38 Official Tamil Nadu Districts**: Verified against the Government of Tamil Nadu portal (`tn.gov.in`), storing canonical codes (`TN-AR` through `TN-VR`), canonical slugs, Tamil script names, zone classification, headquarters coordinates, and known spelling aliases (e.g., `Tirupathur`/`Tirupattur`, `Kanniyakumari`/`Kanyakumari`, `The Nilgiris`/`Ooty`, `Tiruchirappalli`/`Trichy`).
- **Location Grounding Policy**: Every ingested article is tagged as `confirmed`, `inferred_district`, `state_level`, or `unknown`. Articles without reliable location grounding are excluded from precise map pins.

## 2. Default Permitted Public News Feeds (`app/database/seed_reference.py`)

The default source registry includes publicly accessible RSS/Atom syndication feeds:
- **Press Information Bureau (PIB India)** (`pib.gov.in`) — Official Government of India press releases.
- **The Hindu RSS Feeds** (`thehindu.com`) — Tamil Nadu, Chennai, Coimbatore, Madurai, Tiruchirapalli, National, Business, Education, Sport, Sci-Tech.
- **BBC News & BBC Tamil RSS Feeds** (`feeds.bbci.co.uk`) — India, World, and Tamil-script coverage.
- **Optional External APIs**: `NewsAPI` and `GNews` remain disabled by default and require user-provided API keys in `.env`.

## 3. Copyright & Attribution Compliance

- External articles are treated strictly as untrusted data.
- Only headlines, publication timestamps, permitted RSS excerpts, and canonical source URLs are stored.
- Every article page links directly back to the original publisher.
- Paywalled pages are never bypassed or scraped.
