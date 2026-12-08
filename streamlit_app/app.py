"""CIVIC REGISTER — Streamlit Intelligence Workbench Companion.

Shares the exact SQLAlchemy database, NLP pipelines, Plotly charts, and Folium/Leaflet
mapping layer with the main FastAPI portal.
"""

from __future__ import annotations

import folium
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from app.config import current_edition_label, current_ist_now
from app.database.models import Article, ArticleCategory, ArticleLocation, District, StoryCluster, TrendSnapshot
from app.database.seed_reference import seed_reference_data
from app.database.session import SessionLocal, init_db
from app.services.news_service import get_homepage_payload

st.set_page_config(
    page_title="CIVIC REGISTER — Intelligence Workbench",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .stApp { background-color: #FAF8F1; color: #171717; }
      section[data-testid="stSidebar"] { background-color: #103A2C; color: #FFFFFF; }
      section[data-testid="stSidebar"] * { color: #FFFFFF !important; }
      h1, h2, h3 { font-family: 'Merriweather', Georgia, serif; color: #103A2C; }
      .cr-st-header {
        background: #174A38; color: #FFFFFF; padding: 12px 18px;
        border-bottom: 3px solid #E7BD54; margin-bottom: 16px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

init_db()
db = SessionLocal()
seed_reference_data(db)

now_ist = current_ist_now()
st.markdown(
    f"""
    <div class="cr-st-header">
      <div style="font-size:24px; font-weight:800; font-family:Georgia, serif;">CIVIC REGISTER</div>
      <div style="font-size:12px; letter-spacing:0.15em; color:#F5E7BE;">
        STATE &bull; NATIONAL &bull; WORLD &nbsp;|&nbsp; {now_ist.strftime('%a, %b %d, %Y')} &bull; {current_edition_label(now_ist)}
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

page = st.sidebar.radio(
    "Workbench Section",
    ["Edition Overview", "Tamil Nadu 38 Districts & Map", "Emerging Trends & NLP", "Story Clusters"],
)

try:
    if page == "Edition Overview":
        payload = get_homepage_payload(db)
        if not payload["has_articles"]:
            st.info("No articles ingested yet. Start the web server or run `python -m app.cli ingest-once`.")
        else:
            c1, c2, c3 = st.columns([1.1, 2.2, 1.1])
            with c1:
                st.subheader("TOP STORIES")
                for idx, item in enumerate(payload["top_stories"], 1):
                    st.markdown(f"**{idx}.** {item['title']}  \n*{item['relative_time']}*")
            with c2:
                lead = payload["lead_story"]
                st.markdown(f"**`{lead['category'].upper()}`**")
                st.markdown(f"## {lead['title']}")
                st.caption(f"{lead['published_date_str']} | {lead['publisher']}")
                st.write(lead["excerpt"])
            with c3:
                st.subheader("STATE BRIEFING")
                for item in payload["state_briefing"]:
                    st.markdown(f"**{item['location_label']}**  \n{item['category']} &bull; {item['compact_time']}")

    elif page == "Tamil Nadu 38 Districts & Map":
        districts = db.query(District).order_by(District.name.asc()).all()
        selected = st.selectbox("Select Tamil Nadu District", [d.name for d in districts], index=29)
        dist_obj = next(d for d in districts if d.name == selected)

        m = folium.Map(location=[dist_obj.latitude, dist_obj.longitude], zoom_start=8, tiles="OpenStreetMap")
        for d in districts:
            folium.CircleMarker(
                location=[d.latitude, d.longitude],
                radius=6 if d.slug != dist_obj.slug else 10,
                color="#174A38",
                fill=True,
                fill_color="#E7BD54" if d.slug == dist_obj.slug else "#174A38",
                popup=f"{d.name} ({d.region_zone})",
            ).add_to(m)
        st_folium(m, width=900, height=450)

    elif page == "Emerging Trends & NLP":
        window = st.selectbox("Time Window", ["15m", "1h", "6h", "24h", "7d", "30d"], index=3)
        rows = (
            db.query(TrendSnapshot)
            .filter(TrendSnapshot.window_label == window, TrendSnapshot.geo_filter == "all")
            .order_by(TrendSnapshot.growth_rate.desc())
            .all()
        )
        if rows:
            fig = px.bar(
                x=[r.topic_term for r in rows],
                y=[r.article_count for r in rows],
                labels={"x": "Topic Term", "y": "Current Window Articles"},
                color_discrete_sequence=["#174A38"],
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No trend snapshots computed for this window yet.")

    elif page == "Story Clusters":
        clusters = db.query(StoryCluster).order_by(StoryCluster.source_count.desc()).limit(20).all()
        for cl in clusters:
            with st.expander(f"[{cl.verification_status}] {cl.headline} ({cl.source_count} sources)"):
                st.write(cl.summary)
finally:
    db.close()
