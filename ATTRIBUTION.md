# Source Attribution, Copyright & Open-Source Credits

## 1. Educational & Non-Commercial Fair-Use Notice

**CIVIC REGISTER** is an educational, non-commercial portfolio and research software project built as part of the **90 Days – 90 Projects** engineering challenge.

- **No Ownership Claim**: CIVIC REGISTER does not claim ownership, endorsement, affiliation, or editorial sponsorship from any news publisher, government agency, or third-party organization whose public RSS/Atom feeds may be indexed by a user running this software locally.
- **Metadata & Backlinks Only**: The ingestion pipeline parses publicly available RSS/Atom syndication feeds using `feedparser`, truncates feed summaries by default (`allow_full_excerpt=False`), never bypasses paywalls or anti-bot protections, never scrapes restricted pages, and always attributes and links directly back to the original publisher's canonical URL.
- **No Redistributed News Content**: No copyrighted news articles, scraped HTML bodies, or third-party databases are committed to this Git repository (`data/*.db` is excluded in `.gitignore`).

## 2. News Publishers & Public Feed Sources

All trademarks, service marks, headlines, excerpts, and linked media belong exclusively to their respective owners:

| Publisher / Organization | Public Resource Referenced | Ownership & Usage Notes |
|---|---|---|
| **The Hindu** | Public RSS Feeds (`thehindu.com`) | © The Hindu Group. Headlines, RSS excerpts, and canonical links used strictly for local aggregation and attribution. |
| **BBC News / BBC Tamil** | Public Syndication RSS (`feeds.bbci.co.uk`) | © British Broadcasting Corporation. Public RSS feeds referenced with direct attribution links. |
| **News18 Tamil** | Public Regional RSS (`tamil.news18.com`) | © Network18. Public Tamil Nadu regional RSS feed referenced with direct attribution links. |
| **Oneindia Tamil** | Public News RSS (`tamil.oneindia.com`) | © Greynium Information Technologies. Public Tamil RSS feed referenced with direct attribution links. |
| **Press Information Bureau (India)** | Official Press Feed (`pib.gov.in`) | Government of India public information portal. Automated clients must respect upstream HTTP access policies. |
| **NewsAPI / GNews (Optional)** | Official Developer APIs | Disabled by default (`requires_credential=True`); requires your own valid API key and compliance with their terms of service. |

### Publisher Opt-Out / Takedown Notice
If you are a copyright holder or publisher representative and wish for a default feed URL to be removed from the example registry or disabled, please open an issue or pull request in the repository and it will be removed promptly.

## 3. Geographic, Mapping & Font Resources

- **Government of Tamil Nadu (`tn.gov.in`)**: Official 38-district directory reference and canonical district naming.
- **OpenStreetMap (`openstreetmap.org`)**: Interactive map tiles © OpenStreetMap contributors (ODbL).
- **Google Fonts**: `Merriweather`, `Inter`, and `Noto Sans Tamil` (Open Font License).

## 4. Open-Source Software Acknowledgments

Built with open-source libraries including **FastAPI**, **Uvicorn**, **Jinja2**, **SQLAlchemy**, **Alembic**, **Pydantic**, **scikit-learn**, **Pandas**, **NumPy**, **feedparser**, **HTTPX**, **BeautifulSoup4**, **Plotly**, **Leaflet**, **Leaflet.markercluster**, **Streamlit**, **Folium**, **bcrypt**, **PyJWT**, **Pytest**, and **Playwright**.
