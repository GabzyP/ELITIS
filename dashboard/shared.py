"""Modul bersama logika rekomendasi, query PostgreSQL/MongoDB, dan komponen UI ELITIS."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import html
import io
import os
from pathlib import Path
import re
import sys
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

try:
    for _secret_key, _secret_val in st.secrets.items():
        if (
            isinstance(_secret_key, str)
            and _secret_key not in os.environ
            and not isinstance(_secret_val, dict)
        ):
            os.environ[_secret_key] = str(_secret_val)
except Exception:
    pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.config import Settings, get_mongo_db, get_pg_connection, get_settings

PLACEHOLDER_IMAGE_SVG = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='460' height='215' viewBox='0 0 460 215'>"
    "<rect width='460' height='215' fill='%231e2430'/>"
    "<text x='50%' y='50%' dominant-baseline='middle' text-anchor='middle' "
    "fill='%238b98a5' font-family='sans-serif' font-size='18'>Media Tidak Tersedia</text>"
    "</svg>"
)

STEAM_CDN_HEADER_URL = "https://cdn.akamai.steamstatic.com/steam/apps/{app_id}/header.jpg"

PLATFORM_COL_MAP = {
    "Windows": "win",
    "Mac": "mac",
    "Linux": "linux",
}

CLOUD_MIRROR_BANNER_TEXT = (
    "Cermin cloud ELITIS — snapshot 7 Desember 2026. "
    "Agregat dan hidden gem lengkap dari data produksi; "
    "tabel recommendations berupa sampel sistematis ±2,5%. "
    "Database produksi penuh berjalan lokal (Docker)."
)


def is_cloud_mode() -> bool:
    """True bila dashboard berjalan pada cermin cloud (ELITIS_DEPLOYMENT=cloud)."""
    return os.getenv("ELITIS_DEPLOYMENT") == "cloud"


def format_id_int(value: int | float | None) -> str:
    """Format bilangan bulat dengan pemisah ribuan titik ala Indonesia (mis. 27.957)."""
    if value is None:
        return "0"
    return f"{int(round(float(value))):,}".replace(",", ".")


def render_cloud_mirror_banner() -> None:
    """Tampilkan label penanda cermin cloud bila berjalan dalam mode cloud."""
    if is_cloud_mode():
        st.info(CLOUD_MIRROR_BANNER_TEXT)


@st.cache_resource
def _hero_illustration_data_uri() -> str:
    asset_path = Path(__file__).resolve().parent / "assets" / "hero-character.png"
    if not asset_path.exists():
        return ""
    try:
        from PIL import Image

        with Image.open(asset_path) as img:
            rgb = img.convert("RGB")
            rgb = rgb.resize((800, 450), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=52, optimize=True)
            encoded = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{encoded}"
    except Exception:
        encoded = base64.b64encode(asset_path.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{encoded}"


def _html(markup: str) -> None:
    """Render HTML/CSS via st.markdown tanpa artefak code-block CommonMark (>=4 spasi / baris kosong)."""
    cleaned = "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def resolve_game_image_url(
    app_id: int,
    media_doc: dict[str, Any] | None = None,
) -> str:
    """Selesaikan URL header game: utamakan `game_media`, fallback on-demand ke Steam CDN."""
    if isinstance(media_doc, dict) and media_doc.get("status") == "ok":
        header_url = str(media_doc.get("header_image_url") or "").strip()
        if header_url:
            return header_url
    return STEAM_CDN_HEADER_URL.format(app_id=int(app_id))


def _game_title_initials(title: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9]+", str(title or ""))
    if not tokens:
        return "IG"
    if len(tokens) == 1:
        return tokens[0][:2].upper()
    return (tokens[0][0] + tokens[1][0]).upper()


def render_game_image(
    app_id: int,
    title: str,
    media_doc: dict[str, Any] | None = None,
) -> None:
    """Render header game via <img> lazy CDN dengan fallback inline SVG/CSS onerror tanpa beban server."""
    aid = int(app_id)
    safe_title = html.escape(str(title or f"App {aid}"), quote=True)
    safe_url = html.escape(resolve_game_image_url(aid, media_doc), quote=True)
    initials = html.escape(_game_title_initials(str(title or "")), quote=True)

    markup = (
        f'<div class="elitis-game-thumb" data-app-id="{aid}">'
        '<div class="elitis-game-thumb-ph" aria-hidden="true">'
        '<svg class="elitis-thumb-icon" viewBox="0 0 24 24" width="22" height="22" '
        'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="2" y="6" width="20" height="12" rx="4"/>'
        '<path d="M6 12h4M8 10v4"/>'
        '<circle cx="15.5" cy="11" r="1"/>'
        '<circle cx="17.5" cy="13" r="1"/>'
        "</svg>"
        f'<span class="elitis-thumb-init">{initials}</span>'
        f'<span class="elitis-thumb-title">{safe_title}</span>'
        "</div>"
        f'<img class="elitis-game-thumb-img" src="{safe_url}" alt="{safe_title}" '
        'loading="lazy" decoding="async" />'
        "</div>"
    )
    _html(markup)


def inject_steam_red_theme_css() -> None:
    """Suntikkan tema editorial gelap Steam merah dengan latar game penuh berbasis layer GPU."""
    hero_uri = _hero_illustration_data_uri()
    if hero_uri:
        bg_layer_css = f"""
        .stApp::before {{
            content: "";
            position: fixed;
            inset: 0;
            z-index: -1;
            pointer-events: none;
            background:
                linear-gradient(180deg, rgba(14,17,22,0.80) 0%, rgba(14,17,22,0.87) 45%, rgba(14,17,22,0.93) 100%),
                url('{hero_uri}') center center / cover no-repeat;
        }}
        """
    else:
        bg_layer_css = ""

    _html(
        f"""
        <style>
        :root {{
            --elitis-sans: "Bricolage Grotesque", "Segoe UI", system-ui, -apple-system, sans-serif;
            --elitis-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Consolas, monospace;
            --elitis-bg: #0E1116;
            --elitis-pn: #141820;
            --elitis-ln: #2A313D;
            --elitis-ln2: #3A4352;
            --elitis-tx: #E8EAED;
            --elitis-tx-strong: #F1F3F5;
            --elitis-sub: #CBD5E1;
            --elitis-mu: #9AA4B2;
            --elitis-rd: #E5484D;
            --elitis-gd: #E8B33C;
            --elitis-gr: #2FBF9B;
        }}
        header[data-testid="stHeader"],
        [data-testid="stToolbar"],
        footer {{
            display: none !important;
        }}
        html,
        body,
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        [data-testid="stMarkdownContainer"],
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li,
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p,
        [data-testid="stWidgetLabel"],
        [data-testid="stWidgetLabel"] p,
        [data-testid="stAlertContainer"],
        [data-testid="stAlertContainer"] p,
        .stApp p,
        .stApp li,
        .stApp label,
        .stApp button,
        .stApp input,
        .stApp textarea,
        .stApp select,
        .stTabs button,
        .stButton button,
        .stLinkButton a,
        .st-key-active_tab button,
        div[data-testid="stButtonGroup"] button,
        .stMultiSelect,
        .stMultiSelect div,
        .stTextInput,
        .stNumberInput {{
            font-family: var(--elitis-sans) !important;
        }}
        .stApp {{
            isolation: isolate;
            background-color: var(--elitis-bg) !important;
            color: var(--elitis-tx);
            font-size: 16px;
            line-height: 1.55;
        }}
        {bg_layer_css}
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            background: transparent !important;
        }}
        .block-container {{
            padding: 1.4rem 1.65rem 2.5rem 1.65rem !important;
            max-width: 1200px !important;
            margin: 0 auto !important;
        }}
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li {{
            font-size: 0.975rem;
            line-height: 1.55;
        }}
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p,
        [data-testid="stWidgetLabel"] p {{
            font-size: 0.85rem !important;
            color: var(--elitis-mu) !important;
            line-height: 1.5 !important;
        }}
        [data-testid="stHeading"],
        [data-testid="stHeadingWithActionElements"],
        [data-testid="stHeading"] h1,
        [data-testid="stHeading"] h2,
        [data-testid="stHeading"] h3,
        [data-testid="stHeading"] h4,
        [data-testid="stHeading"] span,
        [data-testid="stHeading"] a,
        .stMarkdown h1,
        .stMarkdown h2,
        .stMarkdown h3,
        .stMarkdown h4 {{
            background: transparent !important;
            background-color: transparent !important;
            box-shadow: none !important;
        }}
        [data-testid="stHeading"] h1,
        [data-testid="stHeading"] h2,
        [data-testid="stHeading"] h3,
        [data-testid="stHeading"] h4,
        .stMarkdown h1,
        .stMarkdown h2,
        .stMarkdown h3,
        .stMarkdown h4 {{
            font-family: var(--elitis-sans) !important;
            font-weight: 800 !important;
            letter-spacing: -0.02em !important;
            line-height: 1.06 !important;
            color: var(--elitis-tx-strong) !important;
        }}
        [data-testid="stHeading"] h2,
        [data-testid="stHeading"] h3,
        .stMarkdown h2,
        .stMarkdown h3 {{
            font-size: clamp(1.75rem, 3.1vw, 2.35rem) !important;
            font-weight: 800 !important;
            line-height: 1.08 !important;
            border-left: 3px solid var(--elitis-rd) !important;
            padding-left: 0.65rem !important;
            border-radius: 0 !important;
        }}
        [data-testid="stHeading"] h4,
        .stMarkdown h4,
        div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stHeading"] h3,
        div[data-testid="stVerticalBlockBorderWrapper"] .stMarkdown h3 {{
            font-family: var(--elitis-sans) !important;
            font-size: 1.32rem !important;
            font-weight: 800 !important;
            line-height: 1.12 !important;
            letter-spacing: -0.02em !important;
            color: var(--elitis-tx-strong) !important;
            border-left: 0 !important;
            padding-left: 0 !important;
        }}
        [data-testid="stHeading"] h4 code,
        .stMarkdown h4 code {{
            font-family: var(--elitis-mono) !important;
            font-size: 0.80em !important;
            font-weight: 500 !important;
            letter-spacing: 0 !important;
        }}
        .elitis-hero-head {{
            padding: 0.15rem 0 0.25rem 0;
        }}
        .stMarkdown h1.elitis-hero-h1,
        .elitis-hero-h1 {{
            font-family: var(--elitis-sans) !important;
            font-size: clamp(2.8rem, 6.0vw, 5.1rem) !important;
            font-weight: 800 !important;
            line-height: 1.04 !important;
            letter-spacing: -0.02em !important;
            margin: 0 0 0.45rem 0 !important;
            padding: 0 !important;
            color: var(--elitis-tx-strong) !important;
            background: transparent !important;
            border-left: 0 !important;
        }}
        .elitis-hero-h1 em {{
            font-style: normal;
            color: var(--elitis-rd);
        }}
        .elitis-hero-subtitle {{
            font-family: var(--elitis-sans) !important;
            font-size: 1.06rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: var(--elitis-gd);
            margin-bottom: 0.45rem;
        }}
        .elitis-hero-tagline {{
            font-family: var(--elitis-sans) !important;
            font-size: 1.05rem !important;
            color: var(--elitis-sub);
            max-width: 540px;
            margin: 0 0 0.9rem 0;
            line-height: 1.55 !important;
        }}
        .elitis-live-strip {{
            display: flex;
            flex-wrap: nowrap;
            align-items: center;
            gap: 0.45rem;
            font-family: var(--elitis-sans) !important;
            font-size: 0.82rem;
            font-variant-numeric: tabular-nums;
            color: var(--elitis-sub);
            margin: 0.85rem 0 0 0;
        }}
        .elitis-live-item {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(20, 24, 32, 0.88);
            border: 1px solid var(--elitis-ln);
            border-radius: 99px;
            padding: 0.24rem 0.62rem;
            white-space: nowrap;
            flex-shrink: 0;
        }}
        .elitis-dot {{
            display: inline-block;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--elitis-gr);
            box-shadow: 0 0 0 3px rgba(47, 191, 155, 0.22);
        }}
        .elitis-dot.err {{
            background: var(--elitis-rd);
            box-shadow: 0 0 0 3px rgba(229, 72, 77, 0.22);
        }}
        .elitis-term {{
            background: #11151C;
            border: 1px solid var(--elitis-ln);
            border-radius: 6px;
            box-shadow: 0 30px 60px -30px rgba(0, 0, 0, 0.85);
            overflow: hidden;
        }}
        .elitis-term-bar {{
            display: flex;
            align-items: center;
            gap: 6px;
            padding: 10px 14px;
            background: #171B22;
            border-bottom: 1px solid var(--elitis-ln);
        }}
        .elitis-term-bar i {{
            display: inline-block;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #3B4454;
        }}
        .elitis-term-bar span {{
            margin-left: 8px;
            font-family: var(--elitis-mono) !important;
            font-size: 0.72rem;
            color: var(--elitis-mu);
        }}
        .elitis-term-body {{
            padding: 14px 18px;
            font-family: var(--elitis-mono) !important;
            font-size: 0.78rem;
            line-height: 1.8;
            color: #CFD6E0;
            white-space: pre-wrap;
            overflow-x: auto;
        }}
        .elitis-term-body .ok {{ color: var(--elitis-gr); }}
        .elitis-term-body .bd {{ color: var(--elitis-rd); }}
        .elitis-term-body .gd {{ color: var(--elitis-gd); }}
        .elitis-strip {{
            width: 100%;
            border-top: 1px solid var(--elitis-ln);
            border-bottom: 1px solid var(--elitis-ln);
            background: var(--elitis-pn);
            margin-top: 1.25rem;
            margin-bottom: 1.45rem;
        }}
        .elitis-strip-grid {{
            width: 100%;
            display: grid;
            grid-template-columns: repeat(4, 1fr);
        }}
        .elitis-strip-cell {{
            padding: 1.35rem 1.45rem;
            border-right: 1px solid var(--elitis-ln);
        }}
        .elitis-strip-cell:last-child {{
            border-right: 0;
        }}
        .elitis-strip-val {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: clamp(2.25rem, 3.6vw, 3rem) !important;
            font-weight: 800 !important;
            line-height: 1 !important;
            letter-spacing: -0.02em;
            font-variant-numeric: tabular-nums;
            margin-bottom: 0.5rem;
        }}
        .elitis-strip-cell.kpi-red .elitis-strip-val {{ color: var(--elitis-rd); }}
        .elitis-strip-cell.kpi-gold .elitis-strip-val {{ color: var(--elitis-gd); }}
        .elitis-strip-cell.kpi-teal .elitis-strip-val {{ color: var(--elitis-gr); }}
        .elitis-strip-cell.kpi-light .elitis-strip-val {{ color: var(--elitis-tx); }}
        .elitis-strip-lbl {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.90rem;
            font-weight: 500;
            color: var(--elitis-sub);
        }}
        .elitis-strip-sub {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.80rem;
            color: var(--elitis-mu);
            margin-top: 0.2rem;
        }}
        .elitis-cat-card {{
            background: var(--elitis-pn);
            border: 1px solid var(--elitis-ln);
            border-top: 6px solid var(--cat-accent, var(--elitis-rd));
            border-radius: 3px;
            padding: 1.15rem 1.2rem 1rem 1.2rem;
            margin-bottom: 0.4rem;
        }}
        .elitis-cat-count {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 2.7rem !important;
            font-weight: 800 !important;
            line-height: 1 !important;
            letter-spacing: -0.02em;
            color: var(--cat-accent, var(--elitis-rd));
            font-variant-numeric: tabular-nums;
            margin-bottom: 0.4rem;
        }}
        .elitis-cat-name {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 1.12rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: var(--elitis-tx-strong);
            margin-bottom: 0.15rem;
        }}
        .elitis-cat-sub {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.82rem;
            color: var(--elitis-mu);
        }}
        .elitis-panel-box {{
            background: var(--elitis-pn);
            border: 1px solid var(--elitis-ln);
            border-radius: 3px;
            padding: 1.15rem 1.3rem;
            margin-bottom: 0.9rem;
        }}
        .elitis-fr {{
            display: grid;
            grid-template-columns: 220px 1fr;
            gap: 1rem;
            align-items: center;
            margin: 0.7rem 0;
        }}
        .elitis-fr-label b {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.94rem;
            font-weight: 700;
            color: var(--elitis-tx-strong);
        }}
        .elitis-fr-label em {{
            display: block;
            font-style: normal;
            font-family: var(--elitis-sans) !important;
            font-size: 0.80rem;
            color: var(--elitis-mu);
            margin-top: 0.15rem;
        }}
        .elitis-fr-track {{
            width: 100%;
            background: #0B0E13;
            border: 1px solid var(--elitis-ln);
            border-radius: 2px;
            overflow: hidden;
        }}
        .elitis-fr-bar {{
            height: 34px;
            background: linear-gradient(90deg, var(--elitis-rd) 0%, var(--elitis-gd) 100%);
            display: flex;
            align-items: center;
            justify-content: flex-end;
            padding: 0 10px;
            font-family: var(--elitis-mono) !important;
            font-size: 0.82rem;
            font-weight: 500;
            color: #FFFFFF;
            min-width: 72px;
            white-space: nowrap;
        }}
        .elitis-q-row {{
            display: grid;
            grid-template-columns: 185px 1fr 62px;
            gap: 0.75rem;
            align-items: center;
            margin: 0.75rem 0;
            font-size: 0.92rem;
        }}
        .elitis-q-label {{
            font-family: var(--elitis-sans) !important;
            color: var(--elitis-tx);
            font-weight: 500;
        }}
        .elitis-q-track {{
            height: 9px;
            background: var(--elitis-ln);
            border-radius: 5px;
            overflow: hidden;
        }}
        .elitis-q-fill {{
            height: 100%;
            border-radius: 5px;
        }}
        .elitis-q-pct {{
            font-family: var(--elitis-mono) !important;
            font-size: 0.80rem;
            text-align: right;
            font-weight: 500;
            font-variant-numeric: tabular-nums;
        }}
        .elitis-arch {{
            display: flex;
            flex-wrap: wrap;
            align-items: stretch;
            gap: 10px;
            margin: 0.35rem 0 1.2rem 0;
        }}
        .elitis-nd {{
            flex: 1 1 170px;
            min-width: 160px;
            background: var(--elitis-pn);
            border: 1px solid var(--elitis-ln);
            border-top: 4px solid var(--nd-accent, var(--elitis-ln2));
            border-radius: 3px;
            padding: 15px 16px;
        }}
        .elitis-nd-step {{
            display: block;
            font-family: var(--elitis-mono) !important;
            font-size: 0.72rem;
            font-weight: 500;
            color: var(--nd-accent, var(--elitis-mu));
            margin-bottom: 4px;
        }}
        .elitis-nd b {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.98rem;
            font-weight: 700;
            color: var(--elitis-tx-strong);
            margin-bottom: 4px;
            line-height: 1.2;
        }}
        .elitis-nd small {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.80rem;
            line-height: 1.4;
            color: var(--elitis-mu);
        }}
        .elitis-ar {{
            align-self: center;
            color: var(--elitis-mu);
            font-size: 1.25rem;
            font-weight: 700;
            flex: 0 0 auto;
        }}
        .elitis-dur-row {{
            display: grid;
            grid-template-columns: 235px 1fr 125px;
            gap: 0.85rem;
            align-items: center;
            margin: 0.72rem 0;
            font-size: 0.90rem;
        }}
        .elitis-dur-label b {{
            display: block;
            font-family: var(--elitis-sans) !important;
            font-size: 0.92rem;
            font-weight: 700;
            color: var(--elitis-tx-strong);
            line-height: 1.2;
        }}
        .elitis-dur-label em {{
            display: block;
            font-style: normal;
            font-family: var(--elitis-sans) !important;
            font-size: 0.78rem;
            color: var(--elitis-mu);
            margin-top: 2px;
        }}
        .elitis-dur-val {{
            font-family: var(--elitis-mono) !important;
            font-size: 0.80rem;
            text-align: right;
            font-weight: 500;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}
        .elitis-limit-box {{
            background: var(--elitis-pn);
            border: 1px solid var(--elitis-ln);
            border-left: 6px solid var(--elitis-gd);
            border-radius: 3px;
            padding: 1rem 1.25rem;
            font-family: var(--elitis-sans) !important;
            font-size: 0.94rem;
            color: var(--elitis-sub);
            line-height: 1.55;
        }}
        .elitis-limit-box code {{
            font-family: var(--elitis-mono) !important;
        }}
        /* Tabel bergaya editorial ala wisata-sumut-pipeline (.tw + table) */
        .elitis-tw {{
            width: 100%;
            overflow-x: auto;
            background: var(--elitis-pn);
            border: 1px solid var(--elitis-ln);
            border-radius: 3px;
            margin: 0.35rem 0 1.15rem 0;
        }}
        .stMarkdown table.elitis-table,
        table.elitis-table {{
            width: 100%;
            border-collapse: collapse;
            border: 0 !important;
            margin: 0 !important;
            font-family: var(--elitis-sans) !important;
            font-size: 0.88rem;
            line-height: 1.5;
            color: var(--elitis-tx);
            background: transparent !important;
        }}
        .stMarkdown table.elitis-table thead,
        table.elitis-table thead {{
            background: transparent !important;
        }}
        .stMarkdown table.elitis-table thead th,
        table.elitis-table thead th {{
            font-family: var(--elitis-sans) !important;
            font-size: 0.84rem;
            font-weight: 500;
            color: var(--elitis-mu) !important;
            text-align: left;
            padding: 9px 12px;
            border: 0 !important;
            border-bottom: 1px solid var(--elitis-ln) !important;
            background: var(--elitis-pn) !important;
            white-space: nowrap;
        }}
        .stMarkdown table.elitis-table tbody tr,
        .stMarkdown table.elitis-table tbody tr:nth-child(even),
        .stMarkdown table.elitis-table tbody tr:nth-child(odd),
        table.elitis-table tbody tr {{
            background: transparent !important;
            border: 0 !important;
        }}
        .stMarkdown table.elitis-table tbody tr:hover td,
        table.elitis-table tbody tr:hover td {{
            background: rgba(255, 255, 255, 0.025) !important;
        }}
        .stMarkdown table.elitis-table tbody td,
        table.elitis-table tbody td {{
            font-family: var(--elitis-sans) !important;
            font-size: 0.88rem;
            line-height: 1.5;
            padding: 10px 12px;
            border: 0 !important;
            border-bottom: 1px solid var(--elitis-ln) !important;
            color: var(--elitis-tx);
            background: transparent !important;
            vertical-align: top;
        }}
        .stMarkdown table.elitis-table tbody tr:last-child td,
        table.elitis-table tbody tr:last-child td {{
            border-bottom: 0 !important;
        }}
        .stMarkdown table.elitis-table th.is-num,
        .stMarkdown table.elitis-table td.is-num,
        table.elitis-table th.is-num,
        table.elitis-table td.is-num {{
            text-align: right !important;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}
        .stMarkdown table.elitis-table td.is-mono,
        table.elitis-table td.is-mono {{
            font-family: var(--elitis-mono) !important;
            font-size: 0.82rem;
            font-variant-numeric: tabular-nums;
        }}
        .stMarkdown table.elitis-table td.is-nowrap,
        table.elitis-table td.is-nowrap {{
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
        }}
        .stMarkdown table.elitis-table td.is-notes,
        table.elitis-table td.is-notes {{
            color: var(--elitis-sub);
            font-size: 0.82rem;
            min-width: 240px;
            word-break: break-word;
        }}
        .stMarkdown table.elitis-table td.is-muted,
        table.elitis-table td.is-muted {{
            color: var(--elitis-mu);
        }}
        .stMarkdown table.elitis-table[data-elitis-table="live-updates"] thead th,
        table.elitis-table[data-elitis-table="live-updates"] thead th {{
            font-size: 0.80rem;
            padding: 9px 10px;
        }}
        .stMarkdown table.elitis-table[data-elitis-table="live-updates"] tbody td,
        table.elitis-table[data-elitis-table="live-updates"] tbody td {{
            font-size: 0.85rem;
            padding: 10px 10px;
        }}
        .elitis-status-ok {{
            color: var(--elitis-gr) !important;
            font-weight: 500;
        }}
        .elitis-status-warn {{
            color: var(--elitis-gd) !important;
            font-weight: 500;
        }}
        .elitis-status-err {{
            color: var(--elitis-rd) !important;
            font-weight: 500;
        }}
        .elitis-footer {{
            border-top: 1px solid var(--elitis-ln);
            margin-top: 2.5rem;
            padding: 1.35rem 0 0.5rem 0;
            font-family: var(--elitis-sans) !important;
            font-size: 0.84rem;
            color: var(--elitis-mu);
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
        }}
        .st-key-active_tab div[role="radiogroup"],
        div[data-testid="stButtonGroup"] {{
            background: transparent;
            border: 0;
            padding: 0.15rem 0;
            display: flex;
            flex-wrap: wrap;
            gap: 0.4rem;
        }}
        .st-key-active_tab button,
        div[data-testid="stButtonGroup"] button {{
            background: transparent !important;
            border: 1px solid var(--elitis-ln) !important;
            border-radius: 99px !important;
            color: var(--elitis-mu) !important;
            font-family: var(--elitis-sans) !important;
            font-size: 0.95rem !important;
            font-weight: 700 !important;
            padding: 0.5rem 1.2rem !important;
        }}
        .st-key-active_tab button:hover,
        div[data-testid="stButtonGroup"] button:hover {{
            color: var(--elitis-tx) !important;
            border-color: var(--elitis-ln2) !important;
        }}
        .st-key-active_tab button[aria-checked="true"],
        .st-key-active_tab button[aria-pressed="true"],
        .st-key-active_tab button[data-testid="stBaseButton-segmented_controlActive"],
        div[data-testid="stButtonGroup"] button[aria-checked="true"],
        div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"] {{
            background: var(--elitis-tx) !important;
            border-color: var(--elitis-tx) !important;
            color: var(--elitis-bg) !important;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: var(--elitis-pn);
            border-color: var(--elitis-ln) !important;
            border-radius: 3px !important;
        }}
        .stTextInput input,
        .stNumberInput input,
        .stMultiSelect div[data-baseweb="select"] > div {{
            background: rgba(23, 27, 34, 0.94) !important;
            border-color: var(--elitis-ln2) !important;
            border-radius: 3px !important;
            font-family: var(--elitis-sans) !important;
        }}
        .stButton button[kind="primary"] {{
            background-color: var(--elitis-rd) !important;
            border-color: var(--elitis-rd) !important;
            color: #FFFFFF !important;
            border-radius: 3px !important;
            font-weight: 700 !important;
        }}
        .stButton button[kind="secondary"],
        .stLinkButton a {{
            border-radius: 3px !important;
            font-weight: 700 !important;
        }}
        .elitis-game-thumb {{
            position: relative;
            width: 100%;
            aspect-ratio: 460 / 215;
            overflow: hidden;
            border-radius: 3px;
            border: 1px solid var(--elitis-ln);
            background: linear-gradient(135deg, #171B22 0%, #202632 100%);
        }}
        .elitis-game-thumb-ph {{
            position: absolute;
            inset: 0;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 0.2rem;
            padding: 0.45rem 0.65rem;
            text-align: center;
            color: var(--elitis-mu);
        }}
        .elitis-thumb-icon {{
            color: var(--elitis-rd);
            opacity: 0.9;
            flex-shrink: 0;
        }}
        .elitis-thumb-init {{
            font-family: var(--elitis-mono) !important;
            font-size: 0.72rem;
            font-weight: 500;
            letter-spacing: 0.08em;
            color: var(--elitis-gd);
        }}
        .elitis-thumb-title {{
            font-family: var(--elitis-sans) !important;
            font-size: 0.74rem;
            font-weight: 700;
            line-height: 1.25;
            color: #CFD6E0;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
            max-width: 100%;
        }}
        .elitis-game-thumb-img {{
            position: absolute;
            inset: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
            background: transparent;
            font-size: 0;
            color: transparent;
        }}
        .elitis-game-thumb.is-fallback .elitis-game-thumb-img {{
            display: none !important;
        }}
        .stElementContainer:has([data-testid="stHtml"] script:only-child) {{
            display: none !important;
        }}
        @media (max-width: 900px) {{
            .elitis-live-strip {{
                flex-wrap: wrap;
            }}
            .elitis-strip-grid {{
                grid-template-columns: 1fr 1fr;
            }}
            .elitis-strip-cell:nth-child(2) {{
                border-right: 0;
            }}
            .elitis-strip-cell:nth-child(-n + 2) {{
                border-bottom: 1px solid var(--elitis-ln);
            }}
            .elitis-fr {{
                grid-template-columns: 1fr;
                gap: 0.35rem;
            }}
            .elitis-ar {{
                display: none;
            }}
            .elitis-dur-row {{
                grid-template-columns: 1fr;
                gap: 0.3rem;
            }}
            .elitis-dur-val {{
                text-align: left;
            }}
        }}
        @media (max-width: 560px) {{
            .block-container {{
                padding: 1rem 1rem 2rem 1rem !important;
            }}
            .elitis-strip-grid {{
                grid-template-columns: 1fr;
                padding: 0 1rem;
            }}
            .elitis-strip-cell {{
                padding: 1rem 0;
                border-right: 0;
                border-bottom: 1px solid var(--elitis-ln);
            }}
            .elitis-strip-cell:last-child {{
                border-bottom: 0;
            }}
            .elitis-q-row {{
                grid-template-columns: 120px 1fr 52px;
                gap: 0.45rem;
            }}
        }}
        </style>
        """
    )

    head_and_fallback = (
        "<script>"
        "(function(){"
        "var head=document.head||document.getElementsByTagName('head')[0];"
        "if(head&&!document.getElementById('elitis-google-fonts')){"
        "var p1=document.createElement('link');"
        "p1.id='elitis-gf-preconnect-1';"
        "p1.rel='preconnect';"
        "p1.href='https://fonts.googleapis.com';"
        "head.appendChild(p1);"
        "var p2=document.createElement('link');"
        "p2.id='elitis-gf-preconnect-2';"
        "p2.rel='preconnect';"
        "p2.href='https://fonts.gstatic.com';"
        "p2.crossOrigin='anonymous';"
        "head.appendChild(p2);"
        "var css=document.createElement('link');"
        "css.id='elitis-google-fonts';"
        "css.rel='stylesheet';"
        "css.href='https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400;12..96,500;12..96,700;12..96,800&family=JetBrains+Mono:wght@400;500&display=swap';"
        "head.appendChild(css);"
        "}"
        "function hideBroken(img){"
        "if(!img||!img.classList||!img.classList.contains('elitis-game-thumb-img'))return;"
        "img.style.display='none';"
        "if(img.parentElement)img.parentElement.classList.add('is-fallback');"
        "}"
        "function scanBroken(){"
        "document.querySelectorAll('img.elitis-game-thumb-img').forEach(function(img){"
        "if(img.complete&&img.naturalWidth===0)hideBroken(img);"
        "});"
        "}"
        "if(!window.__elitisImgFallbackBound){"
        "window.__elitisImgFallbackBound=true;"
        "document.addEventListener('error',function(ev){hideBroken(ev.target);},true);"
        "new MutationObserver(scanBroken).observe(document.body,{childList:true,subtree:true});"
        "}"
        "scanBroken();"
        "})();"
        "</script>"
    )
    try:
        st.html(head_and_fallback, unsafe_allow_javascript=True)
    except TypeError:
        pass


# ---------------------------------------------------------------------------
# Logika murni rekomendasi (D-6, REC-01..REC-06) — satu sumber kebenaran
# ---------------------------------------------------------------------------


def compute_recommendation_score(
    matched_tag_count: int,
    selected_tag_count: int,
    positive_ratio: float,
    is_hidden_gem: bool,
) -> float:
    """Hitung skor rekomendasi rule-based persis sesuai rumus D-6 / REC-03."""
    tag_component = (
        matched_tag_count / selected_tag_count if selected_tag_count > 0 else 0.0
    )
    hg_component = 1.0 if is_hidden_gem else 0.0
    score = 100.0 * (
        0.50 * tag_component + 0.30 * float(positive_ratio) + 0.20 * hg_component
    )
    return round(score, 4)


def _join_indonesian_clauses(clauses: list[str]) -> str:
    if not clauses:
        return ""
    if len(clauses) == 1:
        return clauses[0]
    if len(clauses) == 2:
        return f"{clauses[0]} dan {clauses[1]}"
    return ", ".join(clauses[:-1]) + f", dan {clauses[-1]}"


def build_recommendation_reason(
    *,
    matched_tags: list[str],
    selected_tags: list[str],
    positive_ratio: float,
    total_reviews: int,
    is_hidden_gem: bool,
    price_usd: float,
    max_price: float | None,
    supported_selected_platforms: list[str],
) -> str:
    """Bangun satu kalimat alasan REC-05 yang hanya mengklaim komponen terpenuhi."""
    clauses: list[str] = []

    if selected_tags and matched_tags:
        tag_list = ", ".join(matched_tags[:5])
        if len(matched_tags) > 5:
            tag_list += f" (+{len(matched_tags) - 5} lainnya)"
        clauses.append(f"cocok dengan tags favoritmu ({tag_list})")

    pct = float(positive_ratio) * 100.0
    if float(positive_ratio) >= 0.80:
        clauses.append(
            f"kualitasnya tinggi (positive ratio {pct:.1f}% dari {int(total_reviews):,} review)"
        )
    else:
        clauses.append(
            f"memiliki positive ratio {pct:.1f}% dari {int(total_reviews):,} review"
        )

    if is_hidden_gem:
        clauses.append("termasuk hidden gem")

    if max_price is not None and float(price_usd) <= float(max_price):
        if float(price_usd) == 0.0:
            clauses.append("gratis dan sesuai budgetmu")
        else:
            clauses.append("harganya di bawah budgetmu")

    if supported_selected_platforms:
        clauses.append(f"tersedia di {', '.join(supported_selected_platforms)}")

    return f"Direkomendasikan karena {_join_indonesian_clauses(clauses)}."


def filter_and_rank_recommendations(
    games_df: pd.DataFrame,
    tags_by_app: dict[int, list[str]],
    *,
    selected_tags: list[str],
    max_price: float | None,
    selected_platforms: list[str],
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Terapkan filter keras REC-02, skor D-6 / REC-03, dan kembalikan maksimal 20 kandidat."""
    if games_df.empty:
        return []

    selected_tag_set = set(selected_tags)
    candidates: list[dict[str, Any]] = []

    for row in games_df.itertuples(index=False):
        app_id = int(row.app_id)
        price = float(row.price_usd)

        # REC-02: batas harga maksimal (game gratis selalu lolos bila max_price >= 0 atau None)
        if max_price is not None and price > 0.0 and price > float(max_price):
            continue

        # REC-02: platform terpilih harus didukung
        supported_selected: list[str] = []
        platform_ok = True
        for plat_label in selected_platforms:
            col_name = PLATFORM_COL_MAP.get(plat_label)
            if col_name and bool(getattr(row, col_name, False)):
                supported_selected.append(plat_label)
            else:
                platform_ok = False
                break
        if not platform_ok:
            continue

        game_tags = tags_by_app.get(app_id, [])
        if selected_tags:
            matched_tags = [tag for tag in selected_tags if tag in game_tags]
            if not matched_tags:
                continue
        else:
            matched_tags = []

        ratio = float(row.positive_ratio or 0.0)
        total_reviews = int(row.total_reviews or 0)
        is_hidden_gem = bool(row.is_hidden_gem)

        score = compute_recommendation_score(
            matched_tag_count=len(matched_tags),
            selected_tag_count=len(selected_tag_set),
            positive_ratio=ratio,
            is_hidden_gem=is_hidden_gem,
        )
        reason = build_recommendation_reason(
            matched_tags=matched_tags,
            selected_tags=selected_tags,
            positive_ratio=ratio,
            total_reviews=total_reviews,
            is_hidden_gem=is_hidden_gem,
            price_usd=price,
            max_price=max_price,
            supported_selected_platforms=supported_selected,
        )

        candidates.append(
            {
                "app_id": app_id,
                "title": str(row.title),
                "positive_ratio": ratio,
                "total_reviews": total_reviews,
                "price_usd": price,
                "is_hidden_gem": is_hidden_gem,
                "win": bool(row.win),
                "mac": bool(row.mac),
                "linux": bool(row.linux),
                "tags": game_tags,
                "matched_tags": matched_tags,
                "score": score,
                "reason": reason,
            }
        )

    candidates.sort(
        key=lambda item: (
            -item["score"],
            -item["positive_ratio"],
            -item["total_reviews"],
            item["app_id"],
        )
    )
    return candidates[:limit]


# ---------------------------------------------------------------------------
# Query layer (PostgreSQL & MongoDB terpisah agar gagal satu DB tidak crash total)
# ---------------------------------------------------------------------------


def fetch_pg_game_stats(cfg: Settings) -> tuple[pd.DataFrame | None, str | None]:
    """Ambil seluruh baris `game_stats` dari PostgreSQL."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    app_id, title, release_date, win, mac, linux,
                    rating_category, positive_ratio, total_reviews, price_usd,
                    total_recommendations, recommended_share, avg_hours_played, is_hidden_gem
                FROM game_stats;
                """
            )
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
        df = pd.DataFrame(rows, columns=cols)
        if not df.empty:
            df["positive_ratio"] = df["positive_ratio"].astype(float)
            df["price_usd"] = df["price_usd"].astype(float)
            df["total_reviews"] = df["total_reviews"].astype(int)
            df["total_recommendations"] = df["total_recommendations"].astype(int)
            df["is_hidden_gem"] = df["is_hidden_gem"].astype(bool)
        return df, None
    except Exception as exc:
        return None, f"PostgreSQL tidak dapat diakses ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_pg_kpis(cfg: Settings) -> tuple[dict[str, Any] | None, str | None]:
    """Hitung 4 KPI utama dari PostgreSQL (`games` dan `game_stats`)."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*)::bigint AS total_games,
                    AVG(positive_ratio)::float AS avg_positive_ratio,
                    percentile_cont(0.5) WITHIN GROUP (ORDER BY total_reviews)::float AS median_total_reviews
                FROM games;
                """
            )
            total_games, avg_ratio, median_reviews = cur.fetchone()

            cur.execute(
                "SELECT COUNT(*)::bigint FROM game_stats WHERE is_hidden_gem = TRUE;"
            )
            hidden_gems = int(cur.fetchone()[0])

        return (
            {
                "total_games": int(total_games or 0),
                "avg_positive_ratio": float(avg_ratio or 0.0),
                "median_total_reviews": float(median_reviews or 0.0),
                "hidden_gem_count": hidden_gems,
            },
            None,
        )
    except Exception as exc:
        return None, f"PostgreSQL KPI gagal dimuat ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_pg_monthly_trend(cfg: Settings) -> tuple[pd.DataFrame | None, str | None]:
    """Ambil jumlah rekomendasi per bulan dari `recommendations.review_date`."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    date_trunc('month', review_date)::date AS month,
                    COUNT(*)::bigint AS total_recommendations
                FROM recommendations
                WHERE review_date IS NOT NULL
                GROUP BY 1
                ORDER BY 1;
                """
            )
            rows = cur.fetchall()
        df = pd.DataFrame(rows, columns=["month", "total_recommendations"])
        return df, None
    except Exception as exc:
        return None, f"PostgreSQL Tren Rekomendasi gagal dimuat ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_pg_top10(cfg: Settings) -> tuple[pd.DataFrame | None, str | None]:
    """Ambil 10 game dengan `total_recommendations` terbesar dari `game_stats`."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    app_id, title, total_recommendations, positive_ratio::float,
                    total_reviews, price_usd::float, is_hidden_gem
                FROM game_stats
                ORDER BY total_recommendations DESC, app_id ASC
                LIMIT 10;
                """
            )
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
        return pd.DataFrame(rows, columns=cols), None
    except Exception as exc:
        return None, f"PostgreSQL Top 10 gagal dimuat ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_pg_hidden_gems_page(
    cfg: Settings,
    *,
    page: int,
    page_size: int = 20,
) -> tuple[tuple[pd.DataFrame, int] | None, str | None]:
    """Ambil halaman daftar hidden gem dari `game_stats` urut `positive_ratio` menurun."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        offset = max(page - 1, 0) * page_size
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*)::bigint FROM game_stats WHERE is_hidden_gem = TRUE;"
            )
            total_count = int(cur.fetchone()[0])

            cur.execute(
                """
                SELECT
                    app_id, title, positive_ratio::float, total_reviews,
                    price_usd::float, total_recommendations, win, mac, linux
                FROM game_stats
                WHERE is_hidden_gem = TRUE
                ORDER BY positive_ratio DESC, total_reviews DESC, app_id ASC
                LIMIT %s OFFSET %s;
                """,
                (page_size, offset),
            )
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
        return (pd.DataFrame(rows, columns=cols), total_count), None
    except Exception as exc:
        return None, f"PostgreSQL Daftar Hidden Gems gagal dimuat ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_pg_live_updates(cfg: Settings, limit: int = 20) -> tuple[dict[str, Any] | None, str | None]:
    """Ambil perbandingan dua observasi terakhir per game (dan observasi terbaru) dari `live_updates`."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH ranked AS (
                    SELECT
                        l.app_id,
                        g.title,
                        l.price_usd::float AS price_usd,
                        l.steam_recommendations,
                        l.polled_at,
                        ROW_NUMBER() OVER (PARTITION BY l.app_id ORDER BY l.polled_at DESC, l.id DESC) AS rn
                    FROM live_updates l
                    JOIN games g ON g.app_id = l.app_id
                ),
                paired AS (
                    SELECT
                        cur.app_id,
                        cur.title,
                        prev.price_usd AS prev_price_usd,
                        cur.price_usd AS latest_price_usd,
                        (cur.price_usd - prev.price_usd) AS delta_price_usd,
                        prev.steam_recommendations AS prev_steam_recs,
                        cur.steam_recommendations AS latest_steam_recs,
                        cur.polled_at AS latest_polled_at
                    FROM ranked cur
                    LEFT JOIN ranked prev ON prev.app_id = cur.app_id AND prev.rn = 2
                    WHERE cur.rn = 1
                )
                SELECT *
                FROM paired
                ORDER BY
                    (prev_price_usd IS NOT NULL AND latest_price_usd IS DISTINCT FROM prev_price_usd) DESC,
                    (prev_price_usd IS NOT NULL) DESC,
                    latest_polled_at DESC,
                    app_id ASC
                LIMIT %s;
                """,
                (limit,),
            )
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()

            cur.execute("SELECT COUNT(*)::bigint, COUNT(DISTINCT app_id)::bigint FROM live_updates;")
            total_obs, distinct_apps = cur.fetchone()

        return (
            {
                "df": pd.DataFrame(rows, columns=cols),
                "total_observations": int(total_obs or 0),
                "distinct_apps": int(distinct_apps or 0),
            },
            None,
        )
    except Exception as exc:
        return None, f"PostgreSQL Live Updates gagal dimuat ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_pg_random_hidden_gem(cfg: Settings) -> tuple[dict[str, Any] | None, str | None]:
    """Ambil satu baris hidden gem acak dari `game_stats` (ORDER BY random() LIMIT 1)."""
    conn = None
    try:
        conn = get_pg_connection(cfg)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    app_id, title, positive_ratio::float, total_reviews,
                    price_usd::float, total_recommendations, win, mac, linux
                FROM game_stats
                WHERE is_hidden_gem = TRUE
                ORDER BY random()
                LIMIT 1;
                """
            )
            row = cur.fetchone()
            if row is None:
                return None, None
            cols = [desc[0] for desc in cur.description]
        rec = dict(zip(cols, row))
        rec["app_id"] = int(rec["app_id"])
        rec["positive_ratio"] = float(rec["positive_ratio"] or 0.0)
        rec["total_reviews"] = int(rec["total_reviews"] or 0)
        rec["price_usd"] = float(rec["price_usd"] or 0.0)
        rec["total_recommendations"] = int(rec["total_recommendations"] or 0)
        return rec, None
    except Exception as exc:
        return None, f"PostgreSQL Hidden Gem Acak gagal dimuat ({type(exc).__name__}: {exc})"
    finally:
        if conn is not None:
            conn.close()


def fetch_mongo_cohort_metadata(
    cfg: Settings,
) -> tuple[dict[str, Any] | None, str | None]:
    """Ambil tags cohort, frekuensi tags ($unwind), dan map metadata cohort dari MongoDB."""
    client = None
    try:
        client, db = get_mongo_db(cfg)
        tag_pipeline = [
            {"$match": {"tags": "Indie"}},
            {"$project": {"_id": 0, "app_id": 1, "tags": 1}},
            {"$unwind": "$tags"},
            {
                "$group": {
                    "_id": "$tags",
                    "game_count": {"$sum": 1},
                    "app_ids": {"$push": "$app_id"},
                }
            },
            {"$sort": {"game_count": -1, "_id": 1}},
        ]
        tag_agg = list(db["game_metadata"].aggregate(tag_pipeline))

        docs_cursor = db["game_metadata"].find(
            {"tags": "Indie"},
            {"_id": 0, "app_id": 1, "description": 1, "tags": 1},
        )
        tags_by_app: dict[int, list[str]] = {}
        desc_by_app: dict[int, str] = {}
        for doc in docs_cursor:
            app_id = int(doc["app_id"])
            tags_by_app[app_id] = list(doc.get("tags") or [])
            desc_by_app[app_id] = str(doc.get("description") or "")

        return (
            {
                "tag_agg": tag_agg,
                "ordered_tags": [str(item["_id"]) for item in tag_agg],
                "tags_by_app": tags_by_app,
                "desc_by_app": desc_by_app,
            },
            None,
        )
    except Exception as exc:
        return None, f"MongoDB game_metadata tidak dapat diakses ({type(exc).__name__}: {exc})"
    finally:
        if client is not None:
            client.close()


def fetch_mongo_media_map(
    cfg: Settings,
    app_ids: list[int],
) -> tuple[dict[int, dict[str, Any]] | None, str | None]:
    """Ambil dokumen `game_media` dari MongoDB untuk daftar `app_id` tertentu."""
    if not app_ids:
        return {}, None
    client = None
    try:
        client, db = get_mongo_db(cfg)
        cursor = db["game_media"].find(
            {"app_id": {"$in": [int(aid) for aid in app_ids]}},
            {"_id": 0},
        )
        return {int(doc["app_id"]): doc for doc in cursor}, None
    except Exception as exc:
        return None, f"MongoDB game_media tidak dapat diakses ({type(exc).__name__}: {exc})"
    finally:
        if client is not None:
            client.close()


def fetch_mongo_etl_logs(cfg: Settings) -> tuple[dict[str, Any] | None, str | None]:
    """Ambil run terakhir per tahap dan waktu sinkron polling terakhir dari `etl_logs`."""
    client = None
    try:
        client, db = get_mongo_db(cfg)
        pipeline = [
            {"$sort": {"started_at": -1}},
            {"$group": {"_id": "$stage", "doc": {"$first": "$$ROOT"}}},
            {"$replaceRoot": {"newRoot": "$doc"}},
            {"$sort": {"started_at": -1}},
        ]
        latest_per_stage = list(db["etl_logs"].aggregate(pipeline))
        latest_overall = db["etl_logs"].find_one(sort=[("started_at", -1)])
        latest_polling = db["etl_logs"].find_one(
            {"stage": "polling"}, sort=[("started_at", -1)]
        )
        return (
            {
                "latest_per_stage": latest_per_stage,
                "latest_overall": latest_overall,
                "latest_polling": latest_polling,
            },
            None,
        )
    except Exception as exc:
        return None, f"MongoDB etl_logs tidak dapat diakses ({type(exc).__name__}: {exc})"
    finally:
        if client is not None:
            client.close()


def compute_tag_saturation_df(
    tag_agg: list[dict[str, Any]],
    ratio_by_app: dict[int, float],
) -> pd.DataFrame:
    """Gabungkan hasil `$unwind tags` MongoDB dengan rata-rata `positive_ratio` dari PG."""
    rows: list[dict[str, Any]] = []
    for entry in tag_agg:
        tag_name = str(entry["_id"])
        if tag_name == "Indie":
            # Seluruh kohort pasti memiliki tag 'Indie', sehingga dikecualikan dari saturasi tag niche.
            continue
        app_ids = entry.get("app_ids") or []
        ratios = [ratio_by_app[int(aid)] for aid in app_ids if int(aid) in ratio_by_app]
        if not ratios:
            continue
        game_count = int(entry["game_count"])
        avg_ratio = sum(ratios) / len(ratios)
        rows.append(
            {
                "tag": tag_name,
                "game_count": game_count,
                "avg_positive_ratio": avg_ratio,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    median_count = float(df["game_count"].median())
    df["niche_berkualitas"] = (df["game_count"] <= median_count) & (
        df["avg_positive_ratio"] >= 0.80
    )
    return df


def compute_top_categories_and_gems(
    tag_agg: list[dict[str, Any]],
    games_df: pd.DataFrame,
    top_n: int = 8,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Hitung kategori tag teratas (tanpa 'Indie') dan hidden gem terbaik per kategori."""
    if not tag_agg or games_df.empty:
        return [], []

    hg_df = games_df[games_df["is_hidden_gem"] == True].copy()  # noqa: E712
    hg_by_app: dict[int, dict[str, Any]] = {}
    for row in hg_df.itertuples(index=False):
        aid = int(row.app_id)
        hg_by_app[aid] = {
            "app_id": aid,
            "title": str(row.title),
            "positive_ratio": float(row.positive_ratio or 0.0),
            "total_reviews": int(row.total_reviews or 0),
            "price_usd": float(row.price_usd or 0.0),
            "total_recommendations": int(row.total_recommendations or 0),
            "win": bool(row.win),
            "mac": bool(row.mac),
            "linux": bool(row.linux),
        }

    top_categories: list[dict[str, Any]] = []
    best_per_category: list[dict[str, Any]] = []
    seen_app_ids: set[int] = set()

    for entry in tag_agg:
        tag_name = str(entry["_id"])
        if tag_name == "Indie":
            continue
        game_count = int(entry.get("game_count", 0))
        app_ids = [int(aid) for aid in (entry.get("app_ids") or [])]

        top_categories.append({"tag": tag_name, "game_count": game_count})

        matching_gems = [hg_by_app[aid] for aid in app_ids if aid in hg_by_app]
        if matching_gems:
            matching_gems.sort(
                key=lambda g: (-g["positive_ratio"], -g["total_reviews"], g["app_id"])
            )
            chosen = next(
                (g for g in matching_gems if int(g["app_id"]) not in seen_app_ids),
                matching_gems[0],
            )
            seen_app_ids.add(int(chosen["app_id"]))
            best_gem = dict(chosen)
            best_gem["category"] = tag_name
            best_gem["category_count"] = game_count
            best_per_category.append(best_gem)

        if len(top_categories) >= top_n:
            break

    return top_categories, best_per_category


# ---------------------------------------------------------------------------
# Caching ringan (maksimal DASHBOARD_REFRESH_SECONDS sesuai DB-01)
# ---------------------------------------------------------------------------


def _get_cache_ttl(cfg: Settings) -> int:
    return max(int(cfg.dashboard_refresh_seconds), 1)


@st.cache_data(ttl=300, show_spinner=False)
def _cached_game_stats(ttl_bucket: int) -> tuple[pd.DataFrame | None, str | None]:
    del ttl_bucket
    return fetch_pg_game_stats(get_settings())


@st.cache_data(ttl=300, show_spinner=False)
def _cached_cohort_metadata(ttl_bucket: int) -> tuple[dict[str, Any] | None, str | None]:
    del ttl_bucket
    return fetch_mongo_cohort_metadata(get_settings())


@st.cache_data(ttl=300, show_spinner=False)
def _cached_pg_kpis() -> tuple[dict[str, Any] | None, str | None]:
    return fetch_pg_kpis(get_settings())


@st.cache_data(ttl=15, show_spinner=False)
def _cached_etl_logs() -> tuple[dict[str, Any] | None, str | None]:
    return fetch_mongo_etl_logs(get_settings())


@st.cache_data(ttl=300, show_spinner=False)
def _cached_media_map(app_ids_key: tuple[int, ...]) -> tuple[dict[int, dict[str, Any]] | None, str | None]:
    return fetch_mongo_media_map(get_settings(), list(app_ids_key))


@st.cache_data(ttl=300, show_spinner=False)
def _cached_monthly_trend() -> tuple[pd.DataFrame | None, str | None]:
    return fetch_pg_monthly_trend(get_settings())


@st.cache_data(ttl=300, show_spinner=False)
def _cached_top10() -> tuple[pd.DataFrame | None, str | None]:
    return fetch_pg_top10(get_settings())


@st.cache_data(ttl=300, show_spinner=False)
def _cached_live_updates(limit: int = 20) -> tuple[dict[str, Any] | None, str | None]:
    return fetch_pg_live_updates(get_settings(), limit=limit)


@st.cache_data(ttl=300, show_spinner=False)
def _cached_ringkasan_summary(cohort_bucket: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
    games_df, pg_err = _cached_game_stats(cohort_bucket)
    mongo_meta, mongo_err = _cached_cohort_metadata(cohort_bucket)
    if pg_err or mongo_err or games_df is None or mongo_meta is None:
        return None
    return compute_top_categories_and_gems(mongo_meta["tag_agg"], games_df, top_n=8)


def _cohort_ttl_bucket() -> int:
    return int(datetime.now(timezone.utc).timestamp()) // 300


def _current_ttl_bucket(cfg: Settings) -> int:
    ttl = _get_cache_ttl(cfg)
    return int(datetime.now(timezone.utc).timestamp()) // ttl


# ---------------------------------------------------------------------------
# Komponen UI Streamlit
# ---------------------------------------------------------------------------


def _format_dt(dt_val: Any) -> str:
    if dt_val is None or (isinstance(dt_val, float) and pd.isna(dt_val)):
        return "Belum ada"
    if isinstance(dt_val, pd.Timestamp):
        if pd.isna(dt_val):
            return "Belum ada"
        dt_val = dt_val.to_pydatetime()
    if isinstance(dt_val, datetime):
        if dt_val.tzinfo is None:
            dt_val = dt_val.replace(tzinfo=timezone.utc)
        local_dt = dt_val.astimezone()
        tz_raw = local_dt.tzname() or ""
        if "SE Asia" in tz_raw or tz_raw == "+07":
            tz_short = "WIB"
        elif tz_raw in ("UTC", "GMT", "+00"):
            tz_short = "UTC"
        elif len(tz_raw) <= 5 and tz_raw:
            tz_short = tz_raw
        else:
            tz_short = local_dt.strftime("%z") or "UTC"
        return f"{local_dt.strftime('%Y-%m-%d %H:%M:%S')} {tz_short}".strip()
    return str(dt_val)


def _status_css_class(value: Any) -> str:
    """Petakan nilai status ke kelas warna semantik ala wisata-sumut-pipeline (teal/emas/merah)."""
    normalized = str(value or "").strip().lower()
    if normalized in {"success", "baik", "ok", "lulus", "berhasil"}:
        return "elitis-status-ok"
    if normalized in {"warning", "peringatan", "perlu dicek", "partial", "degraded", "berjalan"}:
        return "elitis-status-warn"
    if normalized in {"failed", "gagal", "error", "buruk"}:
        return "elitis-status-err"
    return ""


def _render_editorial_table(
    columns: list[str],
    rows: list[dict[str, Any]],
    *,
    numeric_cols: set[str] | None = None,
    status_cols: set[str] | None = None,
    nowrap_cols: set[str] | None = None,
    notes_cols: set[str] | None = None,
    mono_cols: set[str] | None = None,
    table_id: str = "",
) -> None:
    """Render tabel HTML kustom (.elitis-tw + .elitis-table) bergaya editorial wisata-sumut-pipeline."""
    num_set = numeric_cols or set()
    stat_set = status_cols or set()
    nw_set = nowrap_cols or set()
    note_set = notes_cols or set()
    mono_set = mono_cols or set()

    head_cells: list[str] = []
    for col in columns:
        th_cls = ' class="is-num"' if col in num_set else ""
        head_cells.append(f"<th{th_cls}>{html.escape(str(col), quote=True)}</th>")

    body_rows: list[str] = []
    for row in rows:
        tds: list[str] = []
        for col in columns:
            raw_val = row.get(col, "")
            if raw_val is None or (isinstance(raw_val, float) and pd.isna(raw_val)):
                text = ""
            else:
                text = str(raw_val)
            classes: list[str] = []
            if col in num_set:
                classes.append("is-num")
            if col in mono_set:
                classes.append("is-mono")
            if col in nw_set:
                classes.append("is-nowrap")
            if col in note_set:
                classes.append("is-notes")
            if col in stat_set:
                st_cls = _status_css_class(text)
                if st_cls:
                    classes.append(st_cls)
            elif text == "—":
                classes.append("is-muted")
            cls_attr = f' class="{" ".join(classes)}"' if classes else ""
            tds.append(f"<td{cls_attr}>{html.escape(text, quote=True)}</td>")
        body_rows.append(f"<tr>{''.join(tds)}</tr>")

    id_attr = f' data-elitis-table="{html.escape(table_id, quote=True)}"' if table_id else ""
    markup = (
        '<div class="elitis-tw">'
        f'<table class="elitis-table"{id_attr}>'
        f"<thead><tr>{''.join(head_cells)}</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody>"
        "</table>"
        "</div>"
    )
    _html(markup)


def _format_etl_log_int(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    try:
        return str(int(value))
    except (TypeError, ValueError):
        return str(value)


def _format_live_updates_display_df(live_df: pd.DataFrame) -> pd.DataFrame:
    """Format tabel Live Updates untuk presentasi tanpa nilai 'None' mentah."""
    if live_df.empty:
        return live_df
    disp = live_df.copy()
    for col in ("prev_price_usd", "latest_price_usd"):
        if col in disp.columns:
            disp[col] = disp[col].map(lambda v: "—" if pd.isna(v) else f"${float(v):.2f}")
    if "delta_price_usd" in disp.columns:
        disp["delta_price_usd"] = disp["delta_price_usd"].map(
            lambda v: "—" if pd.isna(v) else f"{float(v):+.2f}"
        )
    for col in ("prev_steam_recs", "latest_steam_recs"):
        if col in disp.columns:
            disp[col] = disp[col].map(lambda v: "—" if pd.isna(v) else f"{int(v):,}")
    if "latest_polled_at" in disp.columns:
        disp["latest_polled_at"] = disp["latest_polled_at"].map(
            lambda v: "—" if pd.isna(v) else _format_dt(v)
        )
    for col in disp.columns:
        disp[col] = disp[col].map(lambda v: "—" if v is None or (isinstance(v, float) and pd.isna(v)) else v)
    return disp


def _snippet(text: str, max_len: int = 200) -> str:
    cleaned = " ".join(text.split())
    if not cleaned:
        return "(Deskripsi tidak tersedia di dataset)"
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


def _render_game_card(
    item: dict[str, Any],
    description: str,
    media_doc: dict[str, Any] | None,
) -> None:
    app_id = int(item["app_id"])
    store_url = (
        str(media_doc.get("store_url")).strip()
        if media_doc and media_doc.get("store_url")
        else f"https://store.steampowered.com/app/{app_id}/"
    )
    price_label = "Gratis" if item["price_usd"] == 0.0 else f"${item['price_usd']:.2f}"
    platforms = [
        name
        for name, col in (("Windows", "win"), ("Mac", "mac"), ("Linux", "linux"))
        if item[col]
    ]

    with st.container(border=True):
        col_img, col_body = st.columns([1.15, 2.35], vertical_alignment="center")
        with col_img:
            render_game_image(app_id, str(item["title"]), media_doc)
        with col_body:
            title_col, badge_col = st.columns([4, 1])
            with title_col:
                st.markdown(f"#### {item['title']}")
            with badge_col:
                if item["is_hidden_gem"]:
                    st.markdown(":green-badge[Hidden Gem]")

            st.caption(
                f"Skor: **{item['score']:.1f}** | "
                f"Positive Ratio: **{item['positive_ratio'] * 100:.1f}%** | "
                f"Reviews: **{item['total_reviews']:,}** | "
                f"Harga: **{price_label}** | "
                f"Platform: {', '.join(platforms) if platforms else '-'}"
            )
            st.write(_snippet(description, 200))
            if item["tags"]:
                shown_tags = ", ".join(item["tags"][:8])
                if len(item["tags"]) > 8:
                    shown_tags += f" (+{len(item['tags']) - 8})"
                st.caption(f"**Tags:** {shown_tags}")
            st.info(item["reason"])
            st.link_button("Lihat di Steam Store", store_url)


def render_recommendation_section(cfg: Settings) -> None:
    """Mode Temukan Game Untukmu (REC-01..REC-06) tanpa auto-refresh; state bertahan lintas tab."""
    _html('<div id="elitis-explore-anchor"></div>')
    st.subheader("Temukan Game Untukmu")
    if st.session_state.pop("_scroll_to_explore", False):
        try:
            st.html(
                "<script>"
                "setTimeout(function(){"
                "var el=document.getElementById('elitis-explore-anchor');"
                "if(el)el.scrollIntoView({behavior:'smooth',block:'start'});"
                "},120);"
                "</script>",
                unsafe_allow_javascript=True,
            )
        except TypeError:
            pass

    bucket = _cohort_ttl_bucket()
    games_df, pg_err = _cached_game_stats(bucket)
    mongo_meta, mongo_err = _cached_cohort_metadata(bucket)

    if pg_err:
        st.error(pg_err)
    if mongo_err:
        st.error(mongo_err)
    if pg_err or mongo_err or games_df is None or mongo_meta is None:
        st.warning("Mode rekomendasi membutuhkan PostgreSQL dan MongoDB aktif secara bersamaan.")
        return

    ordered_tags: list[str] = mongo_meta["ordered_tags"]

    st.session_state.setdefault("explore_search_query", "")
    st.session_state.setdefault("rec_selected_tags", [])
    st.session_state.setdefault("rec_max_price", None)
    st.session_state.setdefault("rec_platforms", ["Windows"])

    with st.container(border=True):
        keyword_query = st.text_input(
            "Kata kunci judul game atau tag (opsional)",
            key="explore_search_query",
            placeholder="Ketik judul atau tag, mis. Monaco, Stealth, Roguelike...",
        ).strip()
        col1, col2, col3 = st.columns([2.2, 1.0, 1.3])
        with col1:
            selected_tags = st.multiselect(
                "Tags Favorit (urut frekuensi di cohort Indie, ketik untuk mencari)",
                options=ordered_tags,
                key="rec_selected_tags",
                persist_state="session",
                placeholder="Pilih satu atau lebih tag (opsional)...",
            )
        with col2:
            max_price = st.number_input(
                "Harga Maksimal (USD)",
                min_value=0.0,
                value=None,
                step=1.0,
                key="rec_max_price",
                persist_state="session",
                placeholder="Kosong = tanpa batas",
                help="Kosongkan untuk tanpa batas harga. Game gratis selalu lolos.",
            )
        with col3:
            selected_platforms = st.multiselect(
                "Platform yang Didukung",
                options=["Windows", "Mac", "Linux"],
                key="rec_platforms",
                persist_state="session",
                placeholder="Semua platform",
            )

    filtered_source_df = games_df
    if keyword_query:
        kw_lower = keyword_query.lower()
        tags_by_app: dict[int, list[str]] = mongo_meta["tags_by_app"]
        match_mask = [
            (kw_lower in str(row.title).lower())
            or any(kw_lower in str(t).lower() for t in tags_by_app.get(int(row.app_id), []))
            for row in games_df.itertuples(index=False)
        ]
        filtered_source_df = games_df[match_mask]

    ranked = filter_and_rank_recommendations(
        filtered_source_df,
        mongo_meta["tags_by_app"],
        selected_tags=selected_tags,
        max_price=max_price,
        selected_platforms=selected_platforms,
        limit=20,
    )
    st.session_state["rec_last_results"] = ranked

    if not ranked:
        st.info(
            "Belum ada game indie yang cocok dengan seluruh kombinasi filter tersebut. "
            "Coba kurangi jumlah tag favorit, naikkan atau kosongkan batas harga maksimal, "
            "atau longgarkan pilihan platform."
        )
        return

    st.caption(
        f"Menampilkan **{len(ranked)}** rekomendasi terbaik (maksimal 20) "
        "berdasarkan skor rekomendasi rule-based."
    )

    media_map, media_err = _cached_media_map(tuple(sorted(int(item["app_id"]) for item in ranked)))
    if media_err:
        st.warning(f"Media Steam gagal dimuat ({media_err}); menampilkan placeholder.")
        media_map = {}

    for item in ranked:
        _render_game_card(
            item=item,
            description=mongo_meta["desc_by_app"].get(item["app_id"], ""),
            media_doc=(media_map or {}).get(item["app_id"]),
        )


def render_live_header_status(cfg: Settings) -> None:
    """Status ETL terakhir, waktu sinkron Live Updates, dan indikator auto-refresh (DB-01)."""
    logs_data, mongo_err = _cached_etl_logs()
    col_status, col_sync, col_refresh = st.columns(3)

    if mongo_err or logs_data is None:
        col_status.error(mongo_err or "Status ETL tidak tersedia")
        col_sync.info("Sinkron Live Updates: -")
    else:
        latest = logs_data["latest_overall"]
        polling_doc = logs_data["latest_polling"]
        if latest:
            col_status.metric(
                "Status ETL Terakhir",
                f"{latest.get('stage', '-')} ({latest.get('status', '-')})",
                delta=_format_dt(latest.get("finished_at")),
            )
        else:
            col_status.metric("Status ETL Terakhir", "Belum ada run")

        if polling_doc:
            col_sync.metric(
                "Sinkron Live Updates Terakhir",
                _format_dt(polling_doc.get("finished_at")),
                delta=f"status: {polling_doc.get('status', '-')}",
            )
        else:
            col_sync.metric("Sinkron Live Updates Terakhir", "Belum ada polling")

    if is_cloud_mode():
        col_refresh.metric(
            "Pembaruan Data",
            "Data snapshot",
            delta="Diperbarui saat ekspor ulang",
        )
    else:
        col_refresh.metric(
            "Auto-Refresh Pipeline",
            f"Aktif tiap {cfg.dashboard_refresh_seconds} dtk",
            delta=f"Diperbarui {_format_dt(datetime.now(timezone.utc))}",
        )


def render_analytics_panels(cfg: Settings) -> None:
    """Panel KPI, analitik, daftar hidden gems, log ETL, dan Live Updates di dalam st.fragment."""
    # KPI Cohort Indie
    st.subheader("Ringkasan Cohort Indie (KPI)")
    kpis, kpi_err = fetch_pg_kpis(cfg)
    if kpi_err or kpis is None:
        st.error(kpi_err or "Gagal memuat KPI dari PostgreSQL.")
    else:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total Game Indie", f"{kpis['total_games']:,}")
        k2.metric("Rata-rata Positive Ratio", f"{kpis['avg_positive_ratio'] * 100:.2f}%")
        k3.metric("Median Total Reviews", f"{kpis['median_total_reviews']:,.0f}")
        k4.metric("Jumlah Hidden Gems", f"{kpis['hidden_gem_count']:,}")

    st.divider()

    # Saturasi Tags + Harga vs Positive Ratio
    st.subheader("Saturasi Tags & Harga vs Positive Ratio")
    col_tags, col_price = st.columns(2)

    games_df, pg_games_err = fetch_pg_game_stats(cfg)
    mongo_meta, mongo_err = fetch_mongo_cohort_metadata(cfg)

    with col_tags:
        st.markdown("**Saturasi Tags Niche (MongoDB `$unwind` + PG `positive_ratio`)**")
        if mongo_err or mongo_meta is None:
            st.error(mongo_err or "MongoDB tags tidak tersedia.")
        elif pg_games_err or games_df is None:
            st.error(pg_games_err or "Data positive_ratio dari PostgreSQL tidak tersedia.")
        else:
            ratio_by_app = dict(
                zip(games_df["app_id"].astype(int), games_df["positive_ratio"].astype(float))
            )
            sat_df = compute_tag_saturation_df(mongo_meta["tag_agg"], ratio_by_app)
            if sat_df.empty:
                st.info("Belum ada data saturasi tag.")
            else:
                fig_tags = px.scatter(
                    sat_df,
                    x="game_count",
                    y="avg_positive_ratio",
                    color="niche_berkualitas",
                    hover_name="tag",
                    labels={
                        "game_count": "Jumlah Game pada Tag",
                        "avg_positive_ratio": "Rata-rata Positive Ratio",
                        "niche_berkualitas": "Niche Volume Kecil & Berkualitas",
                    },
                    color_discrete_map={True: "#10b981", False: "#64748b"},
                    height=380,
                )
                fig_tags.add_hline(y=0.80, line_dash="dash", line_color="#10b981")
                fig_tags.update_yaxes(tickformat=".0%")
                fig_tags.update_layout(margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig_tags, width="stretch")
                st.caption(
                    "Tag 'Indie' dikecualikan karena dimiliki seluruh cohort. "
                    "Titik hijau menandai tag bervolume kecil–menengah dengan rata-rata positive ratio ≥ 80%."
                )

    with col_price:
        st.markdown("**Harga (USD) vs Positive Ratio**")
        if pg_games_err or games_df is None:
            st.error(pg_games_err or "PostgreSQL tidak tersedia.")
        else:
            fig_price = go.Figure()
            non_hg = games_df[~games_df["is_hidden_gem"]]
            hg = games_df[games_df["is_hidden_gem"]]
            fig_price.add_trace(
                go.Scattergl(
                    x=non_hg["price_usd"],
                    y=non_hg["positive_ratio"],
                    mode="markers",
                    name="Non-Hidden Gem",
                    text=non_hg["title"],
                    marker=dict(size=4, color="#64748b", opacity=0.45),
                )
            )
            fig_price.add_trace(
                go.Scattergl(
                    x=hg["price_usd"],
                    y=hg["positive_ratio"],
                    mode="markers",
                    name="Hidden Gem",
                    text=hg["title"],
                    marker=dict(size=5, color="#10b981", opacity=0.75),
                )
            )
            max_x = max(float(games_df["price_usd"].max()), 10.0)
            fig_price.add_shape(
                type="rect",
                x0=0,
                x1=max_x,
                y0=0.80,
                y1=1.0,
                line=dict(color="#10b981", width=2, dash="dash"),
            )
            fig_price.add_annotation(
                x=max_x * 0.98,
                y=0.98,
                text="Zona Hidden Gem (ratio ≥ 80% & reviews < median)",
                showarrow=False,
                xanchor="right",
                font=dict(color="#10b981", size=11),
            )
            fig_price.update_layout(
                xaxis_title="Harga (USD)",
                yaxis_title="Positive Ratio",
                xaxis=dict(gridcolor="#2A313D"),
                yaxis=dict(tickformat=".0%", range=[0, 1.05], gridcolor="#2A313D"),
                height=380,
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(23,27,34,0.75)",
                font=dict(color="#E8EAED"),
            )
            st.plotly_chart(fig_price, width="stretch")

    st.divider()

    # Tren Rekomendasi + Top 10
    st.subheader("Tren Rekomendasi & Top 10 Game")
    col_trend, col_top10 = st.columns(2)

    with col_trend:
        st.markdown("**Tren Jumlah Rekomendasi per Bulan**")
        trend_df, trend_err = _cached_monthly_trend()
        if trend_err or trend_df is None:
            st.error(trend_err or "Gagal memuat tren rekomendasi.")
        elif trend_df.empty:
            st.info("Belum ada data rekomendasi pada tabel `recommendations`.")
        else:
            fig_trend = px.area(
                trend_df,
                x="month",
                y="total_recommendations",
                labels={"month": "Bulan", "total_recommendations": "Jumlah Rekomendasi"},
                color_discrete_sequence=["#E5484D"],
                height=360,
            )
            fig_trend.update_xaxes(gridcolor="#2A313D")
            fig_trend.update_yaxes(gridcolor="#2A313D")
            fig_trend.update_layout(
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(23,27,34,0.75)",
                font=dict(color="#E8EAED"),
            )
            st.plotly_chart(fig_trend, width="stretch")

    with col_top10:
        st.markdown("**Top 10 Game Indie (`total_recommendations` Terbanyak)**")
        top10_df, top10_err = _cached_top10()
        if top10_err or top10_df is None:
            st.error(top10_err or "Gagal memuat Top 10 game.")
        elif top10_df.empty:
            st.info("Belum ada data Top 10 game.")
        else:
            fig_top = px.bar(
                top10_df.sort_values("total_recommendations", ascending=True),
                x="total_recommendations",
                y="title",
                orientation="h",
                labels={"total_recommendations": "Total Recommendations", "title": "Game"},
                color_discrete_sequence=["#E8B33C"],
                height=360,
            )
            fig_top.update_xaxes(gridcolor="#2A313D")
            fig_top.update_yaxes(gridcolor="#2A313D")
            fig_top.update_layout(
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(23,27,34,0.75)",
                font=dict(color="#E8EAED"),
            )
            st.plotly_chart(fig_top, width="stretch")

    st.divider()

    # Daftar Hidden Gems lengkap, Log ETL terakhir, Panel Live Updates
    st.subheader("Daftar Hidden Gems, Log ETL, & Live Updates")

    st.markdown("**Daftar Hidden Gems Lengkap (Terpaginasi)**")
    page_size = 20
    if "hg_page_input" not in st.session_state:
        st.session_state["hg_page_input"] = 1

    hg_res, hg_err = fetch_pg_hidden_gems_page(
        cfg, page=int(st.session_state["hg_page_input"]), page_size=page_size
    )
    if hg_err or hg_res is None:
        st.error(hg_err or "Gagal memuat daftar hidden gems.")
    else:
        hg_df, hg_total = hg_res
        total_pages = max((hg_total + page_size - 1) // page_size, 1)
        if st.session_state["hg_page_input"] > total_pages:
            st.session_state["hg_page_input"] = total_pages
        p_col1, p_col2, _ = st.columns([1.2, 2, 3])
        with p_col1:
            current_page = int(
                st.number_input(
                    "Halaman",
                    min_value=1,
                    max_value=total_pages,
                    step=1,
                    key="hg_page_input",
                    persist_state="session",
                )
            )
        with p_col2:
            st.caption(
                f"Total **{hg_total:,}** hidden gem | Halaman **{current_page}** dari **{total_pages}**"
            )

        if hg_df.empty:
            st.info("Belum ada hidden gem.")
        else:
            media_map, media_err = _cached_media_map(
                tuple(sorted(int(aid) for aid in hg_df["app_id"].tolist()))
            )
            if media_err:
                st.warning(f"Foto dari MongoDB game_media tidak tersedia ({media_err}).")
                media_map = {}

            for row in hg_df.itertuples(index=False):
                aid = int(row.app_id)
                media = (media_map or {}).get(aid)
                store_url = (
                    str(media.get("store_url")).strip()
                    if media and media.get("store_url")
                    else f"https://store.steampowered.com/app/{aid}/"
                )
                c_img, c_info, c_link = st.columns([1.0, 3.2, 1.0], vertical_alignment="center")
                with c_img:
                    render_game_image(aid, str(row.title), media)
                with c_info:
                    price_str = "Gratis" if row.price_usd == 0 else f"${row.price_usd:.2f}"
                    st.markdown(
                        f"**{row.title}** (`app_id`: {aid}) — "
                        f"Positive Ratio: **{row.positive_ratio * 100:.2f}%** | "
                        f"Reviews: **{int(row.total_reviews):,}** | "
                        f"Harga: **{price_str}** | "
                        f"Recommendations: **{int(row.total_recommendations):,}**"
                    )
                with c_link:
                    st.link_button("Steam", store_url)

    st.divider()
    col_logs, col_live = st.columns(2)

    logs_data, logs_err = _cached_etl_logs()

    with col_logs:
        st.markdown("**Log ETL Terakhir per Tahap (MongoDB `etl_logs`)**")
        if logs_err or logs_data is None:
            st.error(logs_err or "Gagal memuat log ETL.")
        elif not logs_data["latest_per_stage"]:
            st.info("Belum ada catatan di koleksi `etl_logs`.")
        else:
            logs_df = pd.DataFrame(
                [
                    {
                        "stage": doc.get("stage"),
                        "status": doc.get("status"),
                        "rows_read": doc.get("rows_read"),
                        "rows_loaded": doc.get("rows_loaded"),
                        "rows_discarded": doc.get("rows_discarded"),
                        "finished_at": _format_dt(doc.get("finished_at")),
                        "notes": doc.get("notes", ""),
                    }
                    for doc in logs_data["latest_per_stage"]
                ]
            )
            st.dataframe(logs_df, width="stretch", hide_index=True)

    with col_live:
        st.markdown("**Live Updates (Sinkron Polling & Perubahan Harga Terakhir)**")
        if logs_err:
            st.warning(f"Waktu sinkron dari MongoDB tidak tersedia ({logs_err}).")
        elif logs_data and logs_data["latest_polling"]:
            poll_doc = logs_data["latest_polling"]
            st.caption(
                f"Waktu sinkron polling terakhir: **{_format_dt(poll_doc.get('finished_at'))}** "
                f"(status: `{poll_doc.get('status')}`)"
            )
        else:
            st.caption("Waktu sinkron polling terakhir: belum ada run polling.")

        live_res, live_err = fetch_pg_live_updates(cfg, limit=20)
        if live_err or live_res is None:
            st.error(live_err or "Gagal memuat `live_updates` dari PostgreSQL.")
        else:
            live_df: pd.DataFrame = live_res["df"]
            st.caption(
                f"Total observasi di `live_updates`: **{live_res['total_observations']:,}** "
                f"pada **{live_res['distinct_apps']:,}** game."
            )
            if live_df.empty:
                st.info("Belum ada data pada tabel `live_updates`.")
            else:
                st.dataframe(_format_live_updates_display_df(live_df), width="stretch", hide_index=True)


# ---------------------------------------------------------------------------
# Struktur Tampilan Baru: Hero, Pita KPI, dan 4 Tab Pil
# ---------------------------------------------------------------------------


def _on_hero_search_submit(allow_empty: bool = False) -> None:
    query = str(st.session_state.get("hero_search_input") or "").strip()
    if query or allow_empty:
        st.session_state["explore_search_query"] = query
        st.session_state["active_tab"] = "Jelajahi Game"
        st.session_state["_scroll_to_explore"] = True


def _on_select_category_tag(tag_name: str) -> None:
    st.session_state["rec_selected_tags"] = [tag_name]
    st.session_state["explore_search_query"] = ""
    st.session_state["active_tab"] = "Jelajahi Game"
    st.session_state["_scroll_to_explore"] = True


def _build_hero_terminal_lines(
    logs_data: dict[str, Any] | None,
    mongo_err: str | None,
) -> str:
    if mongo_err or logs_data is None:
        return "<span class='bd'>✗ MongoDB etl_logs tidak dapat diakses</span>\n<span>  mode baca parsial aktif</span>"

    by_stage = {
        str(doc.get("stage")): doc
        for doc in (logs_data.get("latest_per_stage") or [])
    }
    lines = ["<span class='gd'>$ python -m etl.run_etl --stage full</span>"]
    for stg in ("metadata", "games", "users", "recommendations", "enrichment", "polling"):
        doc = by_stage.get(stg)
        if not doc:
            continue
        status = str(doc.get("status", "-"))
        loaded = int(doc.get("rows_loaded") or 0)
        mark = "<span class='ok'>✓</span>" if status == "success" else "<span class='bd'>✗</span>"
        lines.append(f"{mark} {stg:<16} {format_id_int(loaded):>10} dimuat ({status})")
    latest = logs_data.get("latest_overall")
    if latest:
        lines.append(
            f"<span class='gd'>terakhir:</span> {latest.get('stage', '-')} @ {_format_dt(latest.get('finished_at'))}"
        )
    return "\n".join(lines)


def render_hero_section(cfg: Settings, kpis: dict[str, Any] | None) -> None:
    """Render Hero editorial 2 kolom, kotak cari, tombol Hidden Gem Acak, dan strip status."""
    total_games_text = (
        format_id_int(kpis["total_games"]) if kpis is not None else "27.957"
    )
    logs_data, mongo_err = _cached_etl_logs()

    if mongo_err or logs_data is None:
        etl_status_txt = f"Status ETL Terakhir: {mongo_err or 'tidak tersedia'}"
        poll_sync_txt = "Sinkron Live Updates Terakhir: -"
        dot_cls = "elitis-dot err"
    else:
        latest = logs_data.get("latest_overall")
        polling_doc = logs_data.get("latest_polling")
        etl_status_txt = (
            f"Status ETL Terakhir: {latest.get('stage', '-')} ({latest.get('status', '-')})"
            if latest
            else "Status ETL Terakhir: belum ada run"
        )
        poll_sync_txt = (
            f"Sinkron Live Updates Terakhir: {_format_dt(polling_doc.get('finished_at'))}"
            if polling_doc
            else "Sinkron Live Updates Terakhir: belum ada polling"
        )
        dot_cls = (
            "elitis-dot"
            if latest and latest.get("status") == "success"
            else "elitis-dot err"
        )

    cloud_mode = is_cloud_mode()
    if cloud_mode:
        refresh_badge = "Polling harga otomatis tiap 6 jam (GitHub Actions)"
    else:
        refresh_badge = f"Auto-Refresh Pipeline: Aktif tiap {cfg.dashboard_refresh_seconds} dtk"

    col_left, col_right = st.columns([1.15, 0.85], gap="large", vertical_alignment="center")
    with col_left:
        _html(
            f"""
            <div class="elitis-hero-head">
                <h1 class="elitis-hero-h1">ELITIS</h1>
                <div class="elitis-hero-subtitle">Engine for Locating Indie Treasures in Steam</div>
                <p class="elitis-hero-tagline">
                    Menemukan game indie niche berkualitas dari <strong>{total_games_text}</strong> game indie Steam yang dianalisis.
                </p>
            </div>
            """
        )

        col_search, col_go, col_btn = st.columns([2.25, 0.72, 1.28], vertical_alignment="bottom")
        with col_search:
            st.text_input(
                "Cari game...",
                key="hero_search_input",
                label_visibility="collapsed",
                placeholder="Cari game atau tag...",
                on_change=_on_hero_search_submit,
            )
        with col_go:
            st.button(
                "Cari",
                key="btn_hero_search",
                width="stretch",
                on_click=_on_hero_search_submit,
                args=(True,),
            )
        with col_btn:
            if st.button(
                "Hidden Gem Acak",
                type="primary",
                key="btn_random_hidden_gem",
                width="stretch",
            ):
                gem, gem_err = fetch_pg_random_hidden_gem(cfg)
                if gem_err:
                    st.session_state["random_hidden_gem_err"] = gem_err
                    st.session_state["random_hidden_gem"] = None
                else:
                    st.session_state["random_hidden_gem_err"] = None
                    if gem is not None:
                        media_map, _ = _cached_media_map((int(gem["app_id"]),))
                        gem["media_doc"] = (media_map or {}).get(gem["app_id"])
                    st.session_state["random_hidden_gem"] = gem

    with col_right:
        term_html = _build_hero_terminal_lines(logs_data, mongo_err)
        _html(
            f"""
            <div class="elitis-term">
                <div class="elitis-term-bar"><i></i><i></i><i></i><span>eksekusi terakhir</span></div>
                <div class="elitis-term-body">{term_html}</div>
            </div>
            """
        )

    _html(
        f"""
        <div class="elitis-live-strip">
            <span class="elitis-live-item"><span class="{dot_cls}"></span>{etl_status_txt}</span>
            <span class="elitis-live-item">{poll_sync_txt}</span>
            <span class="elitis-live-item">{refresh_badge}</span>
        </div>
        """
    )

    if st.session_state.get("random_hidden_gem_err"):
        st.error(st.session_state["random_hidden_gem_err"])

    random_gem = st.session_state.get("random_hidden_gem")
    if isinstance(random_gem, dict):
        media_doc = random_gem.get("media_doc")
        store_url = (
            str(media_doc.get("store_url")).strip()
            if isinstance(media_doc, dict) and media_doc.get("store_url")
            else f"https://store.steampowered.com/app/{random_gem['app_id']}/"
        )
        price_str = (
            "Gratis"
            if float(random_gem["price_usd"]) == 0.0
            else f"${float(random_gem['price_usd']):.2f}"
        )

        with st.container(border=True):
            c_img, c_info, c_act = st.columns([1.2, 3.0, 1.0], vertical_alignment="center")
            with c_img:
                render_game_image(int(random_gem["app_id"]), str(random_gem["title"]), media_doc)
            with c_info:
                st.markdown(":red-badge[Hidden Gem Acak]")
                st.markdown(f"#### {random_gem['title']}")
                st.caption(
                    f"Positive Ratio: **{random_gem['positive_ratio'] * 100:.1f}%** | "
                    f"Reviews: **{int(random_gem['total_reviews']):,}** | "
                    f"Harga: **{price_str}**"
                )
            with c_act:
                st.link_button("Steam", store_url, width="stretch")
                if st.button("Tutup", key="btn_close_random_gem", width="stretch"):
                    st.session_state["random_hidden_gem"] = None
                    st.rerun()


def render_kpi_ribbon(
    cfg: Settings,
    kpis: dict[str, Any] | None,
    kpi_err: str | None,
) -> None:
    """Render pita 4 KPI bergaris tipis penuh ala referensi dari query PostgreSQL dan batas D-4."""
    if kpi_err or kpis is None:
        st.error(kpi_err or "Gagal memuat KPI dari PostgreSQL.")
        return

    cells = [
        (
            "kpi-red",
            format_id_int(kpis["total_games"]),
            "game indie dianalisis",
            f"Rata-rata positif {kpis['avg_positive_ratio'] * 100:.2f}%",
        ),
        (
            "kpi-gold",
            format_id_int(kpis["hidden_gem_count"]),
            "hidden gem ditemukan",
            "Rasio ≥ 80% & review < median",
        ),
        (
            "kpi-teal",
            format_id_int(kpis["median_total_reviews"]),
            "median ulasan cohort",
            "Ambang batas ulasan",
        ),
        (
            "kpi-light",
            format_id_int(cfg.tracked_limit),
            "game terlacak live",
            "Prioritas pantauan harga Steam",
        ),
    ]
    cells_html = "".join(
        f"""
        <div class="elitis-strip-cell {cls_name}">
            <strong class="elitis-strip-val">{val}</strong>
            <span class="elitis-strip-lbl">{label}</span>
            <span class="elitis-strip-sub">{sub}</span>
        </div>
        """
        for cls_name, val, label, sub in cells
    )
    _html(f'<div class="elitis-strip"><div class="elitis-strip-grid">{cells_html}</div></div>')


def render_ringkasan_tab(cfg: Settings) -> None:
    """Tab Ringkasan: kategori tag teratas dan hidden gem terbaik per kategori."""
    bucket = _cohort_ttl_bucket()
    summary = _cached_ringkasan_summary(bucket)
    if summary is None:
        games_df, pg_err = _cached_game_stats(bucket)
        mongo_meta, mongo_err = _cached_cohort_metadata(bucket)
        if pg_err:
            st.error(pg_err)
        if mongo_err:
            st.error(mongo_err)
        st.warning("Tab Ringkasan membutuhkan PostgreSQL dan MongoDB aktif.")
        return

    top_categories, best_per_category = summary

    st.subheader("Kategori tag teratas")
    st.caption("Agregasi langsung tag pada `game_metadata` cohort Indie (tag 'Indie' dikecualikan).")
    if not top_categories:
        st.info("Belum ada kategori tag.")
    else:
        cat_accents = ["#2FBF9B", "#E5484D", "#E8B33C", "#7C6CE0"]
        for start in range(0, len(top_categories), 4):
            cols = st.columns(4)
            for idx, cat in enumerate(top_categories[start : start + 4]):
                accent = cat_accents[(start + idx) % len(cat_accents)]
                with cols[idx]:
                    _html(
                        f"""
                        <div class="elitis-cat-card" style="--cat-accent: {accent};">
                            <strong class="elitis-cat-count">{format_id_int(cat['game_count'])}</strong>
                            <span class="elitis-cat-name">{cat['tag']}</span>
                            <span class="elitis-cat-sub">game cohort Indie</span>
                        </div>
                        """
                    )
                    st.button(
                        "Jelajahi tag",
                        key=f"cat_btn_{start + idx}_{cat['tag']}",
                        width="stretch",
                        on_click=_on_select_category_tag,
                        args=(cat["tag"],),
                    )

    st.divider()
    st.subheader("Hidden gem terbaik per kategori")
    st.caption(
        "Satu hidden gem dengan `positive_ratio` tertinggi lalu `total_reviews` tertinggi pada tiap kategori teratas."
    )
    if not best_per_category:
        st.info("Belum ada hidden gem per kategori yang ditemukan.")
        return

    media_map, media_err = _cached_media_map(
        tuple(sorted(int(item["app_id"]) for item in best_per_category))
    )
    if media_err:
        st.warning(f"Media Steam gagal dimuat ({media_err}); menampilkan placeholder.")
        media_map = {}

    for start in range(0, len(best_per_category), 2):
        cols = st.columns(2)
        for idx, gem in enumerate(best_per_category[start : start + 2]):
            aid = int(gem["app_id"])
            media = (media_map or {}).get(aid)
            store_url = (
                str(media.get("store_url")).strip()
                if media and media.get("store_url")
                else f"https://store.steampowered.com/app/{aid}/"
            )
            price_str = (
                "Gratis" if gem["price_usd"] == 0.0 else f"${gem['price_usd']:.2f}"
            )
            with cols[idx]:
                with st.container(border=True):
                    c_img, c_body = st.columns([1.15, 2.0], vertical_alignment="center")
                    with c_img:
                        render_game_image(aid, str(gem["title"]), media)
                    with c_body:
                        st.markdown(f":orange-badge[{gem['category']}]")
                        st.markdown(f"**{gem['title']}**")
                        st.caption(
                            f"Ratio: **{gem['positive_ratio'] * 100:.1f}%** | "
                            f"Reviews: **{gem['total_reviews']:,}** | "
                            f"Harga: **{price_str}**"
                        )
                        st.link_button("Lihat di Steam", store_url)


def render_hidden_gems_explorer(cfg: Settings) -> None:
    """Daftar lengkap Hidden Gems terpaginasi (7.337 game / 367 halaman)."""
    st.subheader("Daftar Hidden Gems Lengkap (Terpaginasi)")
    page_size = 20
    if "hg_page_input" not in st.session_state:
        st.session_state["hg_page_input"] = 1

    hg_res, hg_err = fetch_pg_hidden_gems_page(
        cfg, page=int(st.session_state["hg_page_input"]), page_size=page_size
    )
    if hg_err or hg_res is None:
        st.error(hg_err or "Gagal memuat daftar hidden gems.")
        return

    hg_df, hg_total = hg_res
    total_pages = max((hg_total + page_size - 1) // page_size, 1)
    if st.session_state["hg_page_input"] > total_pages:
        st.session_state["hg_page_input"] = total_pages
    p_col1, p_col2, _ = st.columns([1.2, 2, 3])
    with p_col1:
        current_page = int(
            st.number_input(
                "Halaman",
                min_value=1,
                max_value=total_pages,
                step=1,
                key="hg_page_input",
                persist_state="session",
            )
        )
    with p_col2:
        st.caption(
            f"Total **{hg_total:,}** hidden gem | Halaman **{current_page}** dari **{total_pages}**"
        )

    if hg_df.empty:
        st.info("Belum ada hidden gem.")
        return

    media_map, media_err = _cached_media_map(
        tuple(sorted(int(aid) for aid in hg_df["app_id"].tolist()))
    )
    if media_err:
        st.warning(f"Foto dari MongoDB game_media tidak tersedia ({media_err}).")
        media_map = {}

    for row in hg_df.itertuples(index=False):
        aid = int(row.app_id)
        media = (media_map or {}).get(aid)
        store_url = (
            str(media.get("store_url")).strip()
            if media and media.get("store_url")
            else f"https://store.steampowered.com/app/{aid}/"
        )
        c_img, c_info, c_link = st.columns([1.0, 3.2, 1.0], vertical_alignment="center")
        with c_img:
            render_game_image(aid, str(row.title), media)
        with c_info:
            price_str = "Gratis" if row.price_usd == 0 else f"${row.price_usd:.2f}"
            st.markdown(
                f"**{row.title}** (`app_id`: {aid}) — "
                f"Positive Ratio: **{row.positive_ratio * 100:.2f}%** | "
                f"Reviews: **{int(row.total_reviews):,}** | "
                f"Harga: **{price_str}** | "
                f"Recommendations: **{int(row.total_recommendations):,}**"
            )
        with c_link:
            st.link_button("Steam", store_url)


def render_jelajahi_tab(cfg: Settings) -> None:
    """Tab Jelajahi Game: mode rekomendasi D-6 + penjelajah hidden gems terpaginasi."""
    render_recommendation_section(cfg)
    st.divider()
    render_hidden_gems_explorer(cfg)


def _extract_stage_duration_seconds(doc: dict[str, Any]) -> float | None:
    """Hitung durasi eksekusi tahap (detik) dari started_at/finished_at atau notes elapsed_s."""
    start = doc.get("started_at")
    end = doc.get("finished_at")
    if isinstance(start, pd.Timestamp):
        start = start.to_pydatetime()
    if isinstance(end, pd.Timestamp):
        end = end.to_pydatetime()
    if isinstance(start, datetime) and isinstance(end, datetime):
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        diff = (end - start).total_seconds()
        if diff >= 0:
            return diff
    notes = str(doc.get("notes") or "")
    match = re.search(r"elapsed_s=([0-9]+(?:\.[0-9]+)?)", notes)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def _format_duration_label(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    if seconds < 60.0:
        return f"{seconds:.1f} dtk"
    mins = int(seconds // 60)
    rem = int(round(seconds % 60))
    if rem == 60:
        mins += 1
        rem = 0
    return f"{seconds:.1f} dtk ({mins}m {rem:02d}d)"


def render_pipeline_architecture_and_durations() -> None:
    """Visual alur arsitektur tahapan pipeline + durasi per tahap dari MongoDB etl_logs."""
    st.subheader("Alur Tahapan Pipeline & Durasi")
    st.caption(
        "Urutan alur data lintas basis data (MongoDB + PostgreSQL 3NF) serta lama eksekusi terakhir tiap tahap dari `etl_logs`."
    )

    arch_nodes = [
        (
            "01 · SUMBER",
            "Kaggle Steam + API",
            "4 berkas (2,24 GB) & Steam CDN / Store API",
            "#9AA4B2",
        ),
        (
            "02 · EXTRACT & TRANSFORM",
            "Python Chunk 100k",
            "Filter kohort Indie, validasi tipe & nol orphan",
            "#E5484D",
        ),
        (
            "03 · NOSQL DOKUMEN",
            "MongoDB 7 / Atlas",
            "raw_metadata, game_metadata, game_media, etl_logs",
            "#2FBF9B",
        ),
        (
            "04 · RELASIONAL 3NF",
            "PostgreSQL 16 / Supabase",
            "games, users, recommendations, live_updates, game_stats",
            "#E8B33C",
        ),
        (
            "05 · SAJIAN & OTOMASI",
            "Dasbor & Penjadwal",
            "Streamlit 4-Tab · APScheduler · Watchdog · CI",
            "#7C6CE0",
        ),
    ]
    arch_parts: list[str] = []
    for idx, (step_lbl, title, desc, accent) in enumerate(arch_nodes):
        if idx > 0:
            arch_parts.append('<span class="elitis-ar" aria-hidden="true">→</span>')
        arch_parts.append(
            f"""
            <div class="elitis-nd" style="--nd-accent: {accent};">
                <span class="elitis-nd-step">{html.escape(step_lbl)}</span>
                <b>{html.escape(title)}</b>
                <small>{html.escape(desc)}</small>
            </div>
            """
        )
    _html(f'<div class="elitis-arch">{"".join(arch_parts)}</div>')

    st.markdown("#### Lama Eksekusi per Tahap (MongoDB `etl_logs`)")
    logs_data, logs_err = _cached_etl_logs()
    if logs_err or logs_data is None:
        st.error(logs_err or "Gagal memuat durasi tahap dari MongoDB `etl_logs`.")
        return

    by_stage = {
        str(doc.get("stage")): doc
        for doc in (logs_data.get("latest_per_stage") or [])
        if doc.get("stage")
    }
    stage_order = [
        ("metadata", "1. metadata", "MongoDB raw_metadata & game_metadata (kohort Indie)"),
        ("games", "2. games", "PostgreSQL games (filter kohort & normalisasi rasio)"),
        ("users", "3. users", "PostgreSQL users (streaming 144 chunk × 100k)"),
        ("recommendations", "4. recommendations", "PostgreSQL recommendations (412 chunk) + refresh game_stats"),
        ("enrichment", "5. enrichment", "MongoDB game_media (200 game prioritas Steam CDN)"),
        ("polling", "6. polling", "PostgreSQL live_updates (harga Steam Store API)"),
        ("replay", "7. replay", "Simulasi streaming replay_buffer (6 batch × 100k)"),
    ]

    entries: list[tuple[str, str, str, float | None, str]] = []
    for key, label, desc in stage_order:
        doc = by_stage.get(key)
        if not doc:
            continue
        dur = _extract_stage_duration_seconds(doc)
        status = str(doc.get("status") or "-")
        loaded = format_id_int(doc.get("rows_loaded"))
        sub_txt = f"{desc} · {loaded} dimuat ({status})"
        entries.append((key, label, sub_txt, dur, status))

    if not entries:
        st.info("Belum ada catatan durasi tahap di koleksi `etl_logs`.")
        return

    max_dur = max((e[3] or 0.0) for e in entries) or 1.0
    rows_html: list[str] = []
    core_total = 0.0
    for key, label, sub_txt, dur, status in entries:
        if key in {"metadata", "games", "users", "recommendations"} and dur is not None:
            core_total += dur
        pct = max(((dur or 0.0) / max_dur) * 100.0, 4.0) if dur is not None else 0.0
        st_norm = status.strip().lower()
        if st_norm in {"success", "ok", "berhasil"}:
            bar_color = "#2FBF9B"
        elif st_norm in {"partial", "warning", "berjalan"}:
            bar_color = "#E8B33C"
        else:
            bar_color = "#E5484D"
        dur_text = _format_duration_label(dur)
        rows_html.append(
            f"""
            <div class="elitis-dur-row">
                <div class="elitis-dur-label">
                    <b>{html.escape(label)}</b>
                    <em>{html.escape(sub_txt)}</em>
                </div>
                <div class="elitis-q-track">
                    <div class="elitis-q-fill" style="width: {pct:.2f}%; background: {bar_color};"></div>
                </div>
                <span class="elitis-dur-val" style="color: {bar_color};">{html.escape(dur_text)}</span>
            </div>
            """
        )

    _html(f'<div class="elitis-panel-box">{"".join(rows_html)}</div>')
    if core_total > 0:
        st.caption(
            f"Total durasi 4 tahap ETL inti (`metadata` → `games` → `users` → `recommendations`): "
            f"**{_format_duration_label(core_total)}**. Warna batang mengikuti status eksekusi terakhir (hijau = success, emas = partial, merah = failed)."
        )


def render_pipeline_funnel() -> None:
    """Corong pipeline ETL bergaya batang horizontal editorial (.fr + .bar) dari angka etl_logs produksi."""
    st.subheader("Corong Pipeline ETL (Produksi Terverifikasi)")
    st.caption(
        "Ringkasan jumlah baris yang masuk dan lolos filter di setiap tahap pipeline utama (`etl_logs`)."
    )
    funnel_stages = [
        (
            "Metadata (MongoDB)",
            54.96,
            "27.957",
            "50.872 dokumen dibaca → 27.957 game cohort Indie (54,96%) · 22.915 non-Indie dibuang",
        ),
        (
            "Users (PostgreSQL)",
            99.99999,
            "14.306.063",
            "14.306.064 dibaca → 14.306.063 dimuat (1 dibuang: user_id tidak valid)",
        ),
        (
            "Recommendations (PostgreSQL)",
            24.61,
            "10.129.675",
            "41.154.794 dibaca → 10.129.675 dimuat (31.025.119 dibuang: 31.025.097 di luar cohort, 22 user tidak ditemukan, 0 game tidak ditemukan)",
        ),
    ]
    bars_html = []
    for title, pct, count_label, summary in funnel_stages:
        bars_html.append(
            f"""
            <div class="elitis-fr">
                <div class="elitis-fr-label">
                    <b>{title}</b>
                    <em>{summary}</em>
                </div>
                <div class="elitis-fr-track">
                    <div class="elitis-fr-bar" style="width: {pct:.2f}%;">{count_label} ({pct:.2f}%)</div>
                </div>
            </div>
            """
        )
    _html(f'<div class="elitis-panel-box">{"".join(bars_html)}</div>')


def render_pipeline_tab_content(cfg: Settings, include_funnel: bool = True) -> None:
    """Tab Pipeline: alur tahapan & durasi, corong ETL, analitik, tren + top 10, Log ETL, dan Live Updates."""
    if include_funnel:
        render_pipeline_architecture_and_durations()
        st.divider()
        render_pipeline_funnel()
        st.divider()
    cloud_mode = is_cloud_mode()

    # 1. Saturasi Tags + Harga vs Positive Ratio
    st.subheader("Saturasi Tags & Harga vs Positive Ratio")
    col_tags, col_price = st.columns(2)

    games_df, pg_games_err = fetch_pg_game_stats(cfg)
    mongo_meta, mongo_err = fetch_mongo_cohort_metadata(cfg)

    with col_tags:
        st.markdown("#### Saturasi Tags Niche (MongoDB `$unwind` + PG `positive_ratio`)")
        if mongo_err or mongo_meta is None:
            st.error(mongo_err or "MongoDB tags tidak tersedia.")
        elif pg_games_err or games_df is None:
            st.error(pg_games_err or "Data positive_ratio dari PostgreSQL tidak tersedia.")
        else:
            ratio_by_app = dict(
                zip(games_df["app_id"].astype(int), games_df["positive_ratio"].astype(float))
            )
            sat_df = compute_tag_saturation_df(mongo_meta["tag_agg"], ratio_by_app)
            if sat_df.empty:
                st.info("Belum ada data saturasi tag.")
            else:
                fig_tags = px.scatter(
                    sat_df,
                    x="game_count",
                    y="avg_positive_ratio",
                    color="niche_berkualitas",
                    hover_name="tag",
                    labels={
                        "game_count": "Jumlah Game pada Tag",
                        "avg_positive_ratio": "Rata-rata Positive Ratio",
                        "niche_berkualitas": "Niche Volume Kecil & Berkualitas",
                    },
                    color_discrete_map={True: "#2FBF9B", False: "#64748b"},
                    height=380,
                )
                fig_tags.add_hline(y=0.80, line_dash="dash", line_color="#2FBF9B")
                fig_tags.update_yaxes(tickformat=".0%", gridcolor="#2A313D")
                fig_tags.update_xaxes(gridcolor="#2A313D")
                fig_tags.update_layout(
                    margin=dict(l=10, r=10, t=20, b=10),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(23,27,34,0.75)",
                    font=dict(family="Bricolage Grotesque, Segoe UI, system-ui, sans-serif", color="#E8EAED"),
                )
                st.plotly_chart(fig_tags, width="stretch")
                st.caption(
                    "Tag 'Indie' dikecualikan karena dimiliki seluruh cohort. "
                    "Titik hijau menandai tag bervolume kecil–menengah dengan rata-rata positive ratio ≥ 80%."
                )

    with col_price:
        st.markdown("#### Harga (USD) vs Positive Ratio")
        if pg_games_err or games_df is None:
            st.error(pg_games_err or "PostgreSQL tidak tersedia.")
        else:
            fig_price = go.Figure()
            non_hg = games_df[~games_df["is_hidden_gem"]]
            hg = games_df[games_df["is_hidden_gem"]]
            fig_price.add_trace(
                go.Scattergl(
                    x=non_hg["price_usd"],
                    y=non_hg["positive_ratio"],
                    mode="markers",
                    name="Non-Hidden Gem",
                    text=non_hg["title"],
                    marker=dict(size=4, color="#64748b", opacity=0.45),
                )
            )
            fig_price.add_trace(
                go.Scattergl(
                    x=hg["price_usd"],
                    y=hg["positive_ratio"],
                    mode="markers",
                    name="Hidden Gem",
                    text=hg["title"],
                    marker=dict(size=5, color="#2FBF9B", opacity=0.75),
                )
            )
            max_x = max(float(games_df["price_usd"].max()), 10.0)
            fig_price.add_shape(
                type="rect",
                x0=0,
                x1=max_x,
                y0=0.80,
                y1=1.0,
                line=dict(color="#2FBF9B", width=2, dash="dash"),
            )
            fig_price.add_annotation(
                x=max_x * 0.98,
                y=0.98,
                text="Zona Hidden Gem (ratio ≥ 80% & reviews < median)",
                showarrow=False,
                xanchor="right",
                font=dict(color="#2FBF9B", size=11),
            )
            fig_price.update_layout(
                xaxis_title="Harga (USD)",
                yaxis_title="Positive Ratio",
                xaxis=dict(gridcolor="#2A313D"),
                yaxis=dict(tickformat=".0%", range=[0, 1.05], gridcolor="#2A313D"),
                height=380,
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(23,27,34,0.75)",
                font=dict(family="Bricolage Grotesque, Segoe UI, system-ui, sans-serif", color="#E8EAED"),
            )
            st.plotly_chart(fig_price, width="stretch")

    st.divider()

    # 2. Tren Rekomendasi + Top 10
    st.subheader("Tren Rekomendasi & Top 10 Game")
    col_trend, col_top10 = st.columns(2)

    with col_trend:
        st.markdown("#### Tren Jumlah Rekomendasi per Bulan")
        trend_df, trend_err = _cached_monthly_trend()
        if trend_err or trend_df is None:
            st.error(trend_err or "Gagal memuat tren rekomendasi.")
        elif trend_df.empty:
            st.info("Belum ada data rekomendasi pada tabel `recommendations`.")
        else:
            fig_trend = px.area(
                trend_df,
                x="month",
                y="total_recommendations",
                labels={"month": "Bulan", "total_recommendations": "Jumlah Rekomendasi"},
                color_discrete_sequence=["#E5484D"],
                height=360,
            )
            fig_trend.update_xaxes(gridcolor="#2A313D")
            fig_trend.update_yaxes(gridcolor="#2A313D")
            fig_trend.update_layout(
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(23,27,34,0.75)",
                font=dict(family="Bricolage Grotesque, Segoe UI, system-ui, sans-serif", color="#E8EAED"),
            )
            st.plotly_chart(fig_trend, width="stretch")
            if cloud_mode:
                st.caption(
                    "Catatan cermin cloud: grafik ini dihitung dari sampel sistematis ±2,5% "
                    "tabel `recommendations` (review_id % 40 = 0), bukan 10.129.675 baris penuh."
                )

    with col_top10:
        st.markdown("#### Top 10 Game Indie (`total_recommendations` Terbanyak)")
        top10_df, top10_err = _cached_top10()
        if top10_err or top10_df is None:
            st.error(top10_err or "Gagal memuat Top 10 game.")
        elif top10_df.empty:
            st.info("Belum ada data Top 10 game.")
        else:
            fig_top = px.bar(
                top10_df.sort_values("total_recommendations", ascending=True),
                x="total_recommendations",
                y="title",
                orientation="h",
                labels={"total_recommendations": "Total Recommendations", "title": "Game"},
                color_discrete_sequence=["#E8B33C"],
                height=360,
            )
            fig_top.update_xaxes(gridcolor="#2A313D")
            fig_top.update_yaxes(gridcolor="#2A313D")
            fig_top.update_layout(
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(23,27,34,0.75)",
                font=dict(family="Bricolage Grotesque, Segoe UI, system-ui, sans-serif", color="#E8EAED"),
            )
            st.plotly_chart(fig_top, width="stretch")

    st.divider()

    # 3. Log ETL & Live Updates
    st.subheader("Log ETL & Live Updates")
    if cloud_mode:
        _render_pipeline_live_panels(cfg, cloud_mode=True, live_fresh=False)
    else:
        refresh_seconds = max(int(cfg.dashboard_refresh_seconds), 1)

        @st.fragment(run_every=refresh_seconds)
        def _live_pipeline_fragment() -> None:
            _render_pipeline_live_panels(cfg, cloud_mode=False, live_fresh=True)

        _live_pipeline_fragment()


def _render_pipeline_live_panels(
    cfg: Settings,
    cloud_mode: bool,
    live_fresh: bool,
) -> None:
    """Render panel penuh Log ETL & Live Updates (refresh tiap 5s hanya pada mode lokal)."""
    if live_fresh:
        logs_data, logs_err = fetch_mongo_etl_logs(cfg)
        live_res, live_err = fetch_pg_live_updates(cfg, limit=20)
    else:
        logs_data, logs_err = _cached_etl_logs()
        live_res, live_err = _cached_live_updates(limit=20)

    st.markdown("#### Log ETL Terakhir per Tahap (MongoDB `etl_logs`)")
    if logs_err or logs_data is None:
        st.error(logs_err or "Gagal memuat log ETL.")
    elif not logs_data["latest_per_stage"]:
        st.info("Belum ada catatan di koleksi `etl_logs`.")
    else:
        etl_rows = [
            {
                "stage": doc.get("stage", ""),
                "status": doc.get("status", ""),
                "rows_read": _format_etl_log_int(doc.get("rows_read")),
                "rows_loaded": _format_etl_log_int(doc.get("rows_loaded")),
                "rows_discarded": _format_etl_log_int(doc.get("rows_discarded")),
                "finished_at": _format_dt(doc.get("finished_at")),
                "notes": doc.get("notes", ""),
            }
            for doc in logs_data["latest_per_stage"]
        ]
        _render_editorial_table(
            columns=[
                "stage",
                "status",
                "rows_read",
                "rows_loaded",
                "rows_discarded",
                "finished_at",
                "notes",
            ],
            rows=etl_rows,
            numeric_cols={"rows_read", "rows_loaded", "rows_discarded"},
            status_cols={"status"},
            nowrap_cols={"stage", "status", "finished_at"},
            mono_cols={"rows_read", "rows_loaded", "rows_discarded", "finished_at"},
            notes_cols={"notes"},
            table_id="etl-logs",
        )
        if cloud_mode:
            st.caption(
                "Catatan cermin cloud: `etl_logs` di Atlas merupakan salinan log eksekusi pipeline penuh dari produksi lokal."
            )

    st.markdown("#### Live Updates (Sinkron Polling & Perubahan Harga Terakhir)")
    if logs_err:
        st.warning(f"Waktu sinkron dari MongoDB tidak tersedia ({logs_err}).")
    elif logs_data and logs_data["latest_polling"]:
        poll_doc = logs_data["latest_polling"]
        st.caption(
            f"Waktu sinkron polling terakhir: **{_format_dt(poll_doc.get('finished_at'))}** "
            f"(status: `{poll_doc.get('status')}`)"
        )
    else:
        st.caption("Waktu sinkron polling terakhir: belum ada run polling.")

    if live_err or live_res is None:
        st.error(live_err or "Gagal memuat `live_updates` dari PostgreSQL.")
    else:
        live_df = live_res["df"]
        st.caption(
            f"Total observasi di `live_updates`: **{live_res['total_observations']:,}** "
            f"pada **{live_res['distinct_apps']:,}** game."
        )
        if live_df.empty:
            st.info("Belum ada data pada tabel `live_updates`.")
        else:
            disp_live = _format_live_updates_display_df(live_df)
            _render_editorial_table(
                columns=list(disp_live.columns),
                rows=disp_live.to_dict(orient="records"),
                numeric_cols={
                    "app_id",
                    "prev_price_usd",
                    "latest_price_usd",
                    "delta_price_usd",
                    "prev_steam_recs",
                    "latest_steam_recs",
                },
                mono_cols={"app_id", "latest_polled_at"},
                nowrap_cols={"latest_polled_at"},
                table_id="live-updates",
            )


def _completeness_color(pct: float) -> str:
    if pct >= 80.0:
        return "#2FBF9B"
    if pct >= 30.0:
        return "#E8B33C"
    return "#E5484D"


def render_kualitas_data_tab(cfg: Settings) -> None:
    """Tab Kualitas Data: 2-kolom kelengkapan + konsistensi dan kotak keterbatasan data."""
    del cfg
    st.subheader("Kualitas data")

    col_left, col_right = st.columns([1.0, 1.15], gap="large")

    with col_left:
        st.markdown("#### Kelengkapan per Kolom")
        completeness_rows = [
            ("Deskripsi game", 79.61, "79,61%"),
            ("Kolom helpful", 100.0, "100%"),
            ("Kolom funny", 100.0, "100%"),
            ("Jam dimainkan (hours_played)", 100.0, "100%"),
            ("Tanggal rilis", 100.0, "100%"),
        ]
        comp_html = []
        for label, pct, pct_text in completeness_rows:
            color = _completeness_color(pct)
            comp_html.append(
                f"""
                <div class="elitis-q-row">
                    <span class="elitis-q-label">{label}</span>
                    <div class="elitis-q-track">
                        <div class="elitis-q-fill" style="width: {pct:.2f}%; background: {color};"></div>
                    </div>
                    <span class="elitis-q-pct" style="color: {color};">{pct_text}</span>
                </div>
                """
            )
        _html(f'<div class="elitis-panel-box">{"".join(comp_html)}</div>')
        st.caption("Warna indikator: hijau ≥ 80%, emas 30–79%, merah < 30%.")

    with col_right:
        st.markdown("#### Tabel Konsistensi")
        consistency_rows = [
            {"Pemeriksaan": "Duplikat review_id", "Jumlah": "0", "Status": "Baik"},
            {"Pemeriksaan": "Rekomendasi tanpa game (orphan)", "Jumlah": "0", "Status": "Baik"},
            {"Pemeriksaan": "Hidden gem melanggar definisi", "Jumlah": "0", "Status": "Baik"},
            {
                "Pemeriksaan": "Rasio minimum hidden gem",
                "Jumlah": "0,8000 (tepat di batas minimum)",
                "Status": "Baik",
            },
            {
                "Pemeriksaan": "Ulasan maksimum hidden gem",
                "Jumlah": "45 (< median 46)",
                "Status": "Baik",
            },
        ]
        _render_editorial_table(
            columns=["Pemeriksaan", "Jumlah", "Status"],
            rows=consistency_rows,
            numeric_cols={"Jumlah"},
            status_cols={"Status"},
            nowrap_cols={"Status"},
            table_id="consistency",
        )

    st.divider()
    st.markdown("#### Keterbatasan data")
    _html(
        """
        <div class="elitis-limit-box">
            <strong>Keterbatasan data sumber &amp; API:</strong><br/>
            (a) Sebagian game terkenal (<em>RimWorld</em>, <em>Stardew Valley</em>, <em>Terraria</em>, <em>Hades</em>)
            memiliki <code>tags</code> kosong di metadata sumber Kaggle sehingga berada di luar kohort Indie.<br/>
            (b) Steam Store API <code>appdetails</code> mengembalikan <code>recommendations = null</code> untuk game yang dilacak,
            sehingga live polling hanya melacak harga.
        </div>
        """
    )


def render_footer() -> None:
    """Footer editorial tipis di bagian bawah website."""
    _html(
        """
        <div class="elitis-footer">
            <span>ELITIS — Engine for Locating Indie Treasures in Steam</span>
            <span>PostgreSQL + MongoDB · Cohort Indie · Hidden Gem Discovery</span>
        </div>
        """
    )
