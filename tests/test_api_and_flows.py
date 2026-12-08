"""End-to-end API, routing, alert deduplication, RBAC, and admin workflow tests."""

from __future__ import annotations

from app.config import get_settings
from app.database.models import Article, AuditLog, NewsSource, Notification, StoryCluster
from app.ingestion.pipeline import ingest_source
from app.services.alert_service import dispatch_alerts_for_articles

MULTI_PUBLISHER_XML_1 = """<rss version="2.0"><channel><title>Source One</title>
<item>
  <title>Tirunelveli reservoir water release begins after monsoon inflow</title>
  <link>https://pub1.example.org/tirunelveli-dam</link>
  <description>Papanasam and Manimuthar reservoirs in Tirunelveli recorded steady inflow following rainfall.</description>
  <pubDate>Tue, 08 Dec 2026 09:00:00 GMT</pubDate>
</item>
<item>
  <title>Parliament reviews national education policy rollout</title>
  <link>https://pub1.example.org/education-policy</link>
  <description>Education ministry presented implementation updates in New Delhi.</description>
  <pubDate>Tue, 08 Dec 2026 08:00:00 GMT</pubDate>
</item>
</channel></rss>"""

MULTI_PUBLISHER_XML_2 = """<rss version="2.0"><channel><title>Source Two</title>
<item>
  <title>Monsoon inflow prompts Tirunelveli reservoir water release</title>
  <link>https://pub2.example.org/tirunelveli-dam-release</link>
  <description>Tirunelveli district officials opened surplus shutters as reservoir inflow rose.</description>
  <pubDate>Tue, 08 Dec 2026 10:00:00 GMT</pubDate>
</item>
</channel></rss>"""


def test_all_28_routes_and_404_handling(client, db_session):
    src1 = db_session.query(NewsSource).filter_by(slug="the-hindu-tamil-nadu").one()
    src2 = db_session.query(NewsSource).filter_by(slug="pib-india").one()
    ingest_source(db_session, src1, trigger_type="test", xml_override=MULTI_PUBLISHER_XML_1)
    ingest_source(db_session, src2, trigger_type="test", xml_override=MULTI_PUBLISHER_XML_2)

    article_id = db_session.query(Article.id).first()[0]
    cluster_id = db_session.query(StoryCluster.id).first()[0]

    routes = [
        "/", "/tamil-nadu", "/districts", "/district/tirunelveli", "/india", "/world",
        "/politics", "/business", "/education", "/weather", "/sports", "/technology",
        "/breaking", "/live", "/map", "/topics", "/trends", "/clusters",
        f"/article/{article_id}", f"/compare/{cluster_id}", "/saved", "/alerts",
        "/profile", "/admin", "/admin/sources", "/admin/ingestion", "/admin/nlp", "/settings",
    ]
    for path in routes:
        resp = client.get(path)
        assert resp.status_code == 200, f"Route {path} returned {resp.status_code}"

    not_found = client.get("/non-existent-route-check")
    assert not_found.status_code == 404


def test_search_district_map_and_saved_articles_workflow(client, db_session):
    src1 = db_session.query(NewsSource).filter_by(slug="the-hindu-tamil-nadu").one()
    ingest_source(db_session, src1, trigger_type="test", xml_override=MULTI_PUBLISHER_XML_1)

    # Search API
    search_res = client.get("/api/articles?q=Tirunelveli").json()
    assert search_res["total"] == 1
    assert search_res["items"][0]["district_slug"] == "tirunelveli"

    # Grounded map markers only include located Tirunelveli article, not New Delhi article in TN map
    map_res = client.get("/api/map/markers?hours=8760").json()
    assert len(map_res["markers"]) == 1
    assert map_res["markers"][0]["district_slug"] == "tirunelveli"

    # Reader login, save article, and deduplicated alert subscription
    login = client.post("/api/auth/login", json={"email": "reader@civicregister.local", "password": "ReaderPass123!"})
    assert login.status_code == 200

    art_id = search_res["items"][0]["id"]
    save_res = client.post(f"/api/articles/{art_id}/save")
    assert save_res.status_code == 200 and save_res.json()["saved"] is True

    sub_res = client.post("/api/alerts/subscriptions", json={"subscription_type": "district", "target_value": "tirunelveli"})
    assert sub_res.status_code == 200

    # Dispatch twice for same article/cluster -> no duplicate notification!
    created_1 = dispatch_alerts_for_articles(db_session, [art_id])
    created_2 = dispatch_alerts_for_articles(db_session, [art_id])
    assert created_1 == 1
    assert created_2 == 0
    assert db_session.query(Notification).count() == 1


def test_rbac_and_admin_source_cluster_audit(client, db_session):
    src1 = db_session.query(NewsSource).filter_by(slug="the-hindu-tamil-nadu").one()
    ingest_source(db_session, src1, trigger_type="test", xml_override=MULTI_PUBLISHER_XML_1)

    # Reader cannot access admin API
    client.post("/api/auth/login", json={"email": "reader@civicregister.local", "password": "ReaderPass123!"})
    forbidden = client.get("/api/admin/sources")
    assert forbidden.status_code == 403

    # Admin login
    settings = get_settings()
    admin_login = client.post("/api/auth/login", json={"email": settings.admin_email, "password": settings.admin_password})
    assert admin_login.status_code == 200

    create_src = client.post(
        "/api/admin/sources",
        json={
            "name": "Regional Test Wire",
            "website": "https://wire.example.org",
            "feed_url": "https://wire.example.org/rss.xml",
            "geo_scope": "tamil_nadu",
            "category_hint": "tamil-nadu",
        },
    )
    assert create_src.status_code == 200
    assert db_session.query(AuditLog).filter_by(action="create_source").count() == 1

    # Correct article district
    art_id = db_session.query(Article.id).first()[0]
    corr = client.post(f"/api/admin/articles/{art_id}/correct", json={"district_slug": "madurai"})
    assert corr.status_code == 200
    assert db_session.query(AuditLog).filter_by(action="correct_article_metadata").count() == 1


def test_tamil_language_toggle_and_localized_rendering(client, db_session):
    tamil_xml = """<rss version="2.0"><channel><title>BBC Tamil Test</title>
    <item>
      <title>சென்னையில் குடிநீர் விநியோகத் திட்டம் விரிவாக்கம்</title>
      <link>https://bbc.example.org/tamil/chennai-water</link>
      <description>சென்னை மாநகராட்சி புதிய குடிநீர் திட்டத்தைத் தொடங்கியுள்ளது.</description>
      <pubDate>Tue, 08 Dec 2026 11:00:00 GMT</pubDate>
    </item></channel></rss>"""
    src_ta = db_session.query(NewsSource).filter_by(slug="bbc-tamil").one()
    ingest_source(db_session, src_ta, trigger_type="test", xml_override=tamil_xml)

    toggle_ta = client.post("/api/language", json={"lang": "ta"})
    assert toggle_ta.status_code == 200
    assert toggle_ta.json()["lang"] == "ta"

    home_ta = client.get("/")
    assert home_ta.status_code == 200
    assert "முக்கியச் செய்திகள்" in home_ta.text
    assert "சென்னையில் குடிநீர் விநியோகத் திட்டம் விரிவாக்கம்" in home_ta.text

    ta_api = client.get("/api/articles?lang=ta").json()
    assert ta_api["total"] == 1
    assert ta_api["items"][0]["district_slug"] == "chennai"

    toggle_en = client.post("/api/language", json={"lang": "en"})
    assert toggle_en.status_code == 200
    home_en = client.get("/")
    assert "TOP STORIES" in home_en.text
