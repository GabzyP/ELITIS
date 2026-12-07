from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.shared import (  # noqa: E402, F401
    PLACEHOLDER_IMAGE_SVG,
    PLATFORM_COL_MAP,
    build_recommendation_reason,
    compute_recommendation_score,
    compute_tag_saturation_df,
    fetch_mongo_cohort_metadata,
    _cached_pg_kpis,
    fetch_mongo_etl_logs,
    fetch_mongo_media_map,
    fetch_pg_game_stats,
    fetch_pg_hidden_gems_page,
    fetch_pg_kpis,
    fetch_pg_live_updates,
    fetch_pg_monthly_trend,
    fetch_pg_random_hidden_gem,
    fetch_pg_top10,
    filter_and_rank_recommendations,
    inject_steam_red_theme_css,
    render_analytics_panels,
    render_cloud_mirror_banner,
    render_footer,
    render_hero_section,
    render_hidden_gems_explorer,
    render_jelajahi_tab,
    render_kpi_ribbon,
    render_kualitas_data_tab,
    render_live_header_status,
    render_pipeline_tab_content,
    render_recommendation_section,
    render_ringkasan_tab,
)
from etl.config import get_settings  # noqa: E402

TAB_OPTIONS = ["Ringkasan", "Jelajahi Game", "Pipeline", "Kualitas Data"]


def main() -> None:
    """Konfigurasi halaman tunggal ELITIS (Hero, Pita KPI, dan 4 Tab Pil)."""
    favicon_path = Path(__file__).resolve().parent / "favicon.ico"
    page_icon: str = str(favicon_path) if favicon_path.exists() else "🎮"

    st.set_page_config(
        page_title="ELITIS — Engine for Locating Indie Treasures in Steam",
        page_icon=page_icon,
        layout="wide",
    )

    inject_steam_red_theme_css()

    cfg = get_settings()
    refresh_seconds = max(int(cfg.dashboard_refresh_seconds), 1)
    kpis, kpi_err = _cached_pg_kpis()

    render_hero_section(cfg, kpis)
    render_kpi_ribbon(cfg, kpis, kpi_err)

    st.session_state.setdefault("active_tab", "Ringkasan")
    active_tab = st.segmented_control(
        "Navigasi",
        options=TAB_OPTIONS,
        key="active_tab",
        label_visibility="collapsed",
        selection_mode="single",
    )
    if not active_tab:
        active_tab = "Ringkasan"

    st.divider()

    if active_tab == "Ringkasan":
        render_ringkasan_tab(cfg)
    elif active_tab == "Jelajahi Game":
        render_jelajahi_tab(cfg)
    elif active_tab == "Pipeline":
        @st.fragment(run_every=refresh_seconds)
        def _pipeline_fragment() -> None:
            render_pipeline_tab_content(cfg)

        _pipeline_fragment()
    elif active_tab == "Kualitas Data":
        render_kualitas_data_tab(cfg)

    render_footer()


if __name__ == "__main__":
    main()
