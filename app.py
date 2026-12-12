import re
import base64
import json
from pathlib import Path
from typing import Dict, List, Optional, Union
import streamlit as st

UE_PLACEHOLDER = "— Choisir une tension (Ue) —"


# === CARTE VISUELLE FILIATION ===
def _afficher_carte_filiation_visuelle(resultats, ik3_ka=None):
    """Affiche le Verdict + Schéma unifilaire vertical (Amont -> Aval) + Fiche technique."""
    if resultats is None:
        return

    if hasattr(resultats, "empty"):
        if len(resultats) != 1:
            return
        row = dict(resultats.iloc[0])
    elif isinstance(resultats, (list, tuple)):
        if len(resultats) != 1:
            return
        first = resultats[0]
        row = first if isinstance(first, dict) else {}
    else:
        return

    def _to_float(val):
        if val is None:
            return None
        s = str(val).replace(",", ".").strip()
        for tok in s.split():
            try:
                return float(tok)
            except ValueError:
                continue
        return None

    amont = str(row.get("Amont", "")).strip() or "—"
    in_am = str(row.get("In amont", "")).strip() or "—"
    ir_am = str(row.get("Ir / Réglage", "")).strip() or "—"
    icu_am_f = _to_float(row.get("Icu amont (kA)"))
    aval_gamme = str(row.get("Gamme aval", "")).strip() or "—"
    aval_cal = str(row.get("Calibre aval", "")).strip() or "—"
    icu_av_f = _to_float(row.get("Icu natif aval (kA)"))
    pdc_f = _to_float(row.get("PdC filiation (kA)"))
    page = str(row.get("Page", "")).strip() or "—"
    tension_raw = str(row.get("Tension", "")).strip() or "—"
    tension = _fmt_ue_affichage(tension_raw) if "_fmt_ue_affichage" in globals() else tension_raw

    pdc_txt = f"{pdc_f:g} kA" if pdc_f is not None else "—"
    gain_val = (pdc_f - icu_av_f) if (pdc_f is not None and icu_av_f is not None and pdc_f > icu_av_f) else None
    gain_pill = f"Filiation : +{gain_val:g} kA" if gain_val is not None else f"PdC : {pdc_txt}"
    gain_sub = (
        f"Gain +{gain_val:g} kA par rapport à l'Icu natif aval ({icu_av_f:g} kA)"
        if gain_val is not None
        else (f"Icu natif aval : {icu_av_f:g} kA" if icu_av_f is not None else "Pouvoir de coupure renforcé")
    )

    if pdc_f is None or ik3_ka is None:
        v_cls = "neutral"
        v_pill = '<span class="verdict-pill neutral">Ik3 non saisi</span>'
        v_margin = "Sélectionner Ik3 à gauche pour vérifier la conformité"
    else:
        ik3_f = float(ik3_ka)
        delta = pdc_f - ik3_f
        if delta >= 0:
            v_cls = "ok"
            v_pill = '<span class="verdict-pill ok">✓ CONFORME</span>'
            v_margin = f"Ik3 = {ik3_f:g} kA"
        else:
            v_cls = "ko"
            v_pill = '<span class="verdict-pill ko">✕ NON CONFORME</span>'
            v_margin = f"Ik3 = {ik3_f:g} kA"

    am_meta_parts = []
    if in_am != "—":
        am_meta_parts.append(f"In : {in_am}")
    if ir_am != "—":
        am_meta_parts.append(f"Ir : {ir_am}")
    if icu_am_f is not None:
        am_meta_parts.append(f"Icu natif : {icu_am_f:g} kA")
    am_meta = " · ".join(am_meta_parts)

    av_meta_parts = []
    if aval_cal != "—":
        av_meta_parts.append(f"Calibre : {aval_cal}")
    if icu_av_f is not None:
        av_meta_parts.append(f"Icu natif : {icu_av_f:g} kA")
    av_meta = " · ".join(av_meta_parts)

    st.markdown(
        f"""
        <div class="verdict-banner {v_cls}">
            <div>
                <div class="verdict-kicker">Pouvoir de coupure renforcé (Filiation)</div>
                <div class="verdict-pdc">{pdc_txt}</div>
                <div class="verdict-sub">{gain_sub}</div>
            </div>
            <div class="verdict-right">
                <div>{v_pill}</div>
                <div class="verdict-sub" style="margin-top:0.35rem;">{v_margin}</div>
            </div>
        </div>
        <div class="be-grid">
            <div class="be-panel">
                <div class="be-panel-title">Schéma unifilaire — Association</div>
                <div class="v-node">
                    <div class="v-node-tag">Amont</div>
                    <div class="v-node-name">{amont}</div>
                    <div class="v-node-meta">{am_meta}</div>
                </div>
                <div class="v-connector">
                    <div class="v-line"></div>
                    <div class="v-gain-pill">{gain_pill}</div>
                    <div class="v-line"></div>
                    <div class="v-arrow">▼</div>
                </div>
                <div class="v-node aval">
                    <div class="v-node-tag">Aval</div>
                    <div class="v-node-name">{aval_gamme}</div>
                    <div class="v-node-meta">{av_meta}</div>
                </div>
            </div>
            <div class="be-panel">
                <div class="be-panel-title">Fiche technique</div>
                <div class="spec-row"><span class="spec-k">Tension (Ue)</span><span class="spec-v">{tension}</span></div>
                <div class="spec-row"><span class="spec-k">Page catalogue</span><span class="spec-v">{page}</span></div>
                <div class="spec-row"><span class="spec-k">In amont</span><span class="spec-v">{in_am}</span></div>
                <div class="spec-row"><span class="spec-k">Ir / Réglage</span><span class="spec-v">{ir_am}</span></div>
                <div class="spec-row"><span class="spec-k">Icu natif amont</span><span class="spec-v">{f"{icu_am_f:g} kA" if icu_am_f is not None else "—"}</span></div>
                <div class="spec-row"><span class="spec-k">Icu natif aval</span><span class="spec-v">{f"{icu_av_f:g} kA" if icu_av_f is not None else "—"}</span></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

def _ue_sort_key(label: str):
    txt = str(label or "").strip().lower().replace(",", ".")
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", txt)]
    max_v = max(nums) if nums else 999999.0
    min_v = min(nums) if nums else 999999.0
    is_leq = 0 if ("≤" in txt or "<=" in txt) else 1
    return (max_v, min_v, is_leq, txt)

def _sort_ue_options(values):
    cleaned = [str(v).strip() for v in values if v is not None and str(v).strip() and str(v).strip().lower() != "tous"]
    return sorted(set(cleaned), key=_ue_sort_key)

st.set_page_config(
    page_title="Calculateur de Filiation BT — Pouvoir de Coupure Renforcé",
    layout="wide", initial_sidebar_state="expanded")

# === DARK_TECH_THEME_START ===
def _appliquer_theme_dark_tech():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
            font-variant-numeric: tabular-nums;
        }

        .stApp {
            background: radial-gradient(circle at 60% -15%, #172554 0%, #0B1120 45%, #070B14 100%) !important;
        }

        section[data-testid="stSidebar"] {
            background: #0D1424 !important;
            border-right: 1px solid #1E293B !important;
        }

        section[data-testid="stSidebar"] > div:first-child {
            padding-top: 1.1rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }

        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 3rem !important;
            max-width: 1520px !important;
        }

        h1 {
            text-align: center !important;
            font-weight: 700 !important;
            font-size: 1.8rem !important;
            letter-spacing: -0.025em !important;
            background: linear-gradient(90deg, #F8FAFC 0%, #94A3B8 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.2rem !important;
        }

        h2, h3 {
            color: #F1F5F9 !important;
            font-weight: 600 !important;
            letter-spacing: -0.015em !important;
        }

        .cockpit-sec-title {
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #38BDF8;
            border-left: 3px solid #38BDF8;
            padding-left: 0.5rem;
            margin: 0.95rem 0 0.5rem 0;
        }
        .cockpit-sec-title.aval {
            color: #818CF8;
            border-left-color: #818CF8;
        }

        .kpi-card {
            background: rgba(17, 24, 39, 0.88);
            border: 1px solid #1F2937;
            border-top: 3px solid #38BDF8;
            border-radius: 12px;
            padding: 0.85rem 1.05rem;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.28);
        }
        .kpi-card.ok { border-top-color: #10B981; }
        .kpi-card.ko { border-top-color: #F43F5E; }
        .kpi-card.neutral { border-top-color: #818CF8; }
        .kpi-label {
            font-size: 0.7rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #94A3B8;
            font-weight: 600;
        }
        .kpi-val {
            font-size: 1.5rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-top: 0.12rem;
        }
        .kpi-sub {
            font-size: 0.76rem;
            color: #94A3B8;
            margin-top: 0.1rem;
        }

        /* Schéma unifilaire compact */
        .unif-box {
            display: grid;
            grid-template-columns: 1fr auto 1fr;
            gap: 0.85rem;
            align-items: center;
            background: rgba(15, 23, 42, 0.85);
            border: 1px solid #1E293B;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin: 0.65rem 0 1rem 0;
        }
        .unif-node {
            background: rgba(17, 24, 39, 0.95);
            border: 1px solid #1F2937;
            border-radius: 10px;
            padding: 0.75rem 0.9rem;
        }
        .unif-link {
            text-align: center;
            padding: 0.65rem 1.1rem;
            border-radius: 12px;
            background: rgba(56, 189, 248, 0.08);
            border: 1px solid rgba(56, 189, 248, 0.3);
            min-width: 175px;
        }
        .unif-link.ok {
            background: rgba(16, 185, 129, 0.1);
            border-color: rgba(16, 185, 129, 0.4);
        }
        .unif-link.ko {
            background: rgba(244, 63, 94, 0.1);
            border-color: rgba(244, 63, 94, 0.4);
        }
        .unif-tag {
            font-size: 0.68rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #64748B;
        }
        .unif-title {
            font-size: 0.96rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-top: 0.2rem;
        }
        .unif-pdc {
            font-size: 1.45rem;
            font-weight: 800;
            color: #38BDF8;
            line-height: 1.15;
            margin-top: 0.15rem;
        }
        .unif-link.ok .unif-pdc { color: #34D399; }
        .unif-link.ko .unif-pdc { color: #FB7185; }
        .unif-meta {
            font-size: 0.75rem;
            color: #94A3B8;
            margin-top: 0.2rem;
        }
        .unif-badge {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 600;
            padding: 0.2rem 0.55rem;
            border-radius: 999px;
        }
        .unif-badge.ok { background: rgba(16, 185, 129, 0.18); color: #6EE7B7; }
        .unif-badge.ko { background: rgba(244, 63, 94, 0.18); color: #FDA4AF; }
        .unif-badge.neutral { background: rgba(148, 163, 184, 0.18); color: #CBD5E1; }

        div[data-baseweb="select"] > div {
            background-color: #0F172A !important;
            border: 1px solid #1E293B !important;
            border-radius: 9px !important;
        }
        div[data-baseweb="select"] > div:hover {
            border-color: #38BDF8 !important;
        }

        label[data-testid="stWidgetLabel"] p {
            color: #94A3B8 !important;
            font-size: 0.74rem !important;
            font-weight: 600 !important;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }

        div[data-testid="stCaptionContainer"] {
            background: rgba(56, 189, 248, 0.08);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 8px;
            padding: 0.38rem 0.65rem;
            margin-top: 0.35rem;
        }
        div[data-testid="stCaptionContainer"] p {
            color: #E2E8F0 !important;
            font-size: 0.8rem !important;
            margin: 0 !important;
        }

        hr {
            border-color: rgba(148, 163, 184, 0.16) !important;
            margin: 1rem 0 !important;
        }

        div[data-testid="stDataFrame"] {
            border: 1px solid #1F2937;
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
        }

        /* === VERDICT + UNIFILAIRE VERTICAL (BUREAU D'ÉTUDES) === */
        .verdict-banner {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 1rem;
            background: rgba(15, 23, 42, 0.9);
            border: 1px solid #1E293B;
            border-left: 4px solid #38BDF8;
            border-radius: 12px;
            padding: 1rem 1.3rem;
            margin: 0.4rem 0 1rem 0;
        }
        .verdict-banner.ok {
            border-left-color: #10B981;
            background: linear-gradient(90deg, rgba(16, 185, 129, 0.10) 0%, rgba(15, 23, 42, 0.92) 45%);
        }
        .verdict-banner.ko {
            border-left-color: #F43F5E;
            background: linear-gradient(90deg, rgba(244, 63, 94, 0.12) 0%, rgba(15, 23, 42, 0.92) 45%);
        }
        .verdict-kicker {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #94A3B8;
        }
        .verdict-pdc {
            font-size: 2rem;
            font-weight: 800;
            color: #F8FAFC;
            line-height: 1.1;
            margin-top: 0.15rem;
        }
        .verdict-banner.ok .verdict-pdc { color: #34D399; }
        .verdict-banner.ko .verdict-pdc { color: #FB7185; }
        .verdict-sub {
            font-size: 0.8rem;
            color: #94A3B8;
            margin-top: 0.2rem;
        }
        .verdict-right {
            text-align: right;
        }
        .verdict-pill {
            display: inline-block;
            font-size: 0.82rem;
            font-weight: 700;
            padding: 0.28rem 0.75rem;
            border-radius: 999px;
        }
        .verdict-pill.ok { background: rgba(16, 185, 129, 0.18); color: #6EE7B7; border: 1px solid rgba(52, 211, 153, 0.4); }
        .verdict-pill.ko { background: rgba(244, 63, 94, 0.18); color: #FDA4AF; border: 1px solid rgba(251, 113, 133, 0.4); }
        .verdict-pill.neutral { background: rgba(148, 163, 184, 0.16); color: #CBD5E1; border: 1px solid #334155; }

        .be-grid {
            display: grid;
            grid-template-columns: 1.15fr 0.85fr;
            gap: 1rem;
            margin-bottom: 1rem;
        }
        @media (max-width: 820px) {
            .be-grid { grid-template-columns: 1fr; }
        }
        .be-panel {
            background: rgba(15, 23, 42, 0.82);
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 1rem 1.15rem;
        }
        .be-panel-title {
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #64748B;
            margin-bottom: 0.8rem;
        }
        .v-node {
            background: #0B1120;
            border: 1px solid #1E293B;
            border-left: 3px solid #38BDF8;
            border-radius: 10px;
            padding: 0.75rem 0.95rem;
        }
        .v-node.aval {
            border-left-color: #818CF8;
        }
        .v-node-tag {
            font-size: 0.66rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #38BDF8;
        }
        .v-node.aval .v-node-tag { color: #818CF8; }
        .v-node-name {
            font-size: 1rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-top: 0.15rem;
        }
        .v-node-meta {
            font-size: 0.78rem;
            color: #94A3B8;
            margin-top: 0.15rem;
        }
        .v-connector {
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 0.3rem 0;
        }
        .v-line {
            width: 2px;
            height: 14px;
            background: #334155;
        }
        .v-gain-pill {
            font-size: 0.74rem;
            font-weight: 700;
            color: #38BDF8;
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.35);
            padding: 0.18rem 0.65rem;
            border-radius: 999px;
        }
        .v-arrow {
            color: #64748B;
            font-size: 0.85rem;
            line-height: 0.9;
        }
        .spec-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.48rem 0;
            border-bottom: 1px solid rgba(30, 41, 59, 0.85);
            font-size: 0.84rem;
        }
        .spec-row:last-child { border-bottom: none; }
        .spec-k { color: #94A3B8; }
        .spec-v { color: #F8FAFC; font-weight: 600; text-align: right; }

        .block-container {
            padding-top: 3.5rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
# === DARK_TECH_THEME_END ===

_appliquer_theme_dark_tech()

st.caption("ℹ️ Si une gamme, un calibre ou une association amont/aval n'apparaît pas dans les listes ou résultats, cela signifie qu'il n'existe pas de filiation répertoriée pour cette combinaison dans les tableaux.")

BASE_DIR = Path(__file__).parent

def _norm_gamme(val):
    s = str(val or '').strip()
    return 'iDT40' if s.lower() == 'idt40' else s

def _norm_decl_amont(val):
    if not val:
        return None
    s = str(val).strip()
    if s.lower().startswith("micrologic"):
        return "Micrologic"
    if s.upper() == "TM-D":
        return "TM-D"
    return s


def _cle_tri_naturel(val):
    s = str(val or '').strip().casefold()
    return [int(part) if part.isdigit() else part for part in re.split(r'(\d+)', s)]

DOSSIER_PDF = BASE_DIR / "Schneider" / "pages_pdf"
if not DOSSIER_PDF.exists() and (BASE_DIR / "pages_pdf").exists():
    DOSSIER_PDF = BASE_DIR / "pages_pdf"

NumType = Optional[Union[float, int]]


def _fmt_num(val: NumType) -> str:
    if val is None:
        return "—"
    fval = float(val)
    return f"{int(fval)}" if fval.is_integer() else f"{fval}"


def _fmt_calibre_a(val: NumType) -> str:
    if val is None:
        return "—"
    return f"{_fmt_num(val)} A"

def _fmt_calibre_amont(am: dict) -> str:
    lbl = am.get("calibre_label")
    if lbl:
        return _norm_ir_label(lbl)
    return _fmt_calibre_a(am.get("calibre_a"))


def _fmt_ka(val: NumType) -> str:
    if val is None:
        return "—"
    return f"{_fmt_num(val)} kA"


def _gamme_aval_sans_lettre(r: dict) -> str:
    av = r.get("aval", {})
    gamme_brute = (_norm_gamme(_norm_gamme(av.get("gamme"))) or "").strip()
    if str(r.get("fabricant") or "").strip().casefold() == "legrand":
        return gamme_brute
    perf = (av.get("perf") or "").strip()

    if perf and gamme_brute.endswith(perf) and len(gamme_brute) > len(perf):
        base = gamme_brute[: -len(perf)].strip()
        if base:
            return base

    if perf:
        parts = gamme_brute.split(" ", 1)
        if parts[0].endswith(perf) and len(parts[0]) > len(perf):
            racine = parts[0][: -len(perf)]
            return f"{racine} {parts[1]}".strip() if len(parts) > 1 else racine

    return gamme_brute



def _norm_ir_label(val) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if not s or s == "—":
        return s
    # Unifie les plages type "200/250 A" -> "200-250 A" (hors "Ph/N" ou "≤")
    s_norm = re.sub(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", r"\1-\2", s)
    return s_norm


def _fmt_ue_affichage(val: str) -> str:
    s = str(val or "").strip()
    s = re.sub(r"^\s*(?:<=|≤)\s*", "", s)
    s = re.sub(r"\s+CA\s*$", "", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip()


def _norm_ue_label(val) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if not s:
        return ""
    return re.sub(r"(\d+)\s*/\s*(\d+)", r"\1-\2", s)

def _cle_tri_tranche(s: str) -> tuple:
    txt = (s or "").strip()
    is_upper_bound = 0 if ("≤" in txt or "<" in txt) else 1
    nums = []
    buf = ""
    for ch in txt:
        if ch.isdigit() or ch == ".":
            buf += ch
        else:
            if buf:
                nums.append(float(buf))
                buf = ""
    if buf:
        nums.append(float(buf))
    first_num = nums[0] if nums else 0.0
    return (is_upper_bound, first_num, txt)


def _dossiers_pdf_pour_fabricant(fabricant: Optional[str] = None) -> List[Path]:
    dossiers: List[Path] = []
    if fabricant:
        fab_clean = fabricant.strip()
        candidats_fab = [
            BASE_DIR / fab_clean / "pages_pdf",
            BASE_DIR / fab_clean.split()[0] / "pages_pdf",
        ]
        for d in candidats_fab:
            if d.exists() and d.is_dir() and d not in dossiers:
                dossiers.append(d)
    if DOSSIER_PDF.exists() and DOSSIER_PDF not in dossiers:
        dossiers.append(DOSSIER_PDF)
    for d in [BASE_DIR / "Schneider" / "pages_pdf", BASE_DIR / "Legrand" / "pages_pdf", BASE_DIR / "Hager" / "pages_pdf", BASE_DIR / "ABB" / "pages_pdf", BASE_DIR / "pages_pdf"]:
        if d.exists() and d.is_dir() and d not in dossiers:
            dossiers.append(d)
    return dossiers


def _trouver_pdf_page(page_code: Optional[str], fabricant: Optional[str] = None) -> Optional[Path]:
    if not page_code:
        return None
    cible_norm = page_code.lower().replace("-", "").replace(".", "").replace("_", "").replace(" ", "")
    for dossier in _dossiers_pdf_pour_fabricant(fabricant):
        candidats = [
            dossier / f"{page_code}.pdf",
            dossier / f"{page_code.replace('-', '.')}.pdf",
            dossier / f"{page_code.replace('.', '-')}.pdf",
        ]
        for c in candidats:
            if c.exists() and c.is_file():
                return c
        for f in sorted(dossier.glob("*.pdf")):
            nom_norm = f.stem.lower().replace("-", "").replace(".", "").replace("_", "").replace(" ", "")
            if cible_norm and cible_norm in nom_norm:
                return f
    return None


def _lister_pages_disponibles(regles: List[dict], fabricant: Optional[str] = None) -> List[str]:
    pages = []
    for r in regles:
        p = r.get("page_catalogue")
        if p and p not in pages:
            pages.append(p)
    for dossier in _dossiers_pdf_pour_fabricant(fabricant):
        for f in sorted(dossier.glob("*.pdf")):
            if f.stem not in pages:
                pages.append(f.stem)
    return pages


def _afficher_pdf_integre(pdf_path: Path, hauteur: int = 720) -> None:
    pdf_bytes = pdf_path.read_bytes()
    st.download_button(
        label=f"Télécharger / ouvrir {pdf_path.name}",
        data=pdf_bytes,
        file_name=pdf_path.name,
        mime="application/pdf",
        key=f"dl_{pdf_path.name}",
    )
    try:
        import fitz

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        mat = fitz.Matrix(2.0, 2.0)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=mat, alpha=False)
            st.image(
                pix.tobytes("png"),
                caption=f"{pdf_path.name} — Page {i + 1}/{len(doc)}",
                use_container_width=True,
            )
        doc.close()
    except Exception:
        b64 = base64.b64encode(pdf_bytes).decode("utf-8")
        html = (
            f'<iframe src="data:application/pdf;base64,{b64}" '
            f'width="100%" height="{hauteur}" style="border: 1px solid #444; border-radius: 6px;"></iframe>'
        )
        st.markdown(html, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _charger_toutes_bases_cached(signature: tuple) -> List[dict]:
    _ = signature
    toutes_regles: List[dict] = []
    fichiers = sorted(f for f in BASE_DIR.glob("filiation_*.json") if ".bak_" not in f.name)
    for fp in fichiers:
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, list):
            fab_fichier = "Legrand" if "legrand" in fp.stem.lower() else "Schneider Electric"
            liste_regles = data
        elif isinstance(data, dict):
            fab_fichier = (data.get("fabricant") or ("Legrand" if "legrand" in fp.stem.lower() else "Schneider Electric")).strip()
            liste_regles = data.get("regles", [])
        else:
            continue
        for r in liste_regles:
            if not isinstance(r, dict):
                continue
            regle = dict(r)
            if not regle.get("fabricant"):
                regle["fabricant"] = fab_fichier
            toutes_regles.append(regle)
    return toutes_regles


def charger_regles() -> List[dict]:
    fichiers = sorted(
        f for f in BASE_DIR.glob("filiation_*.json")
        if ".bak_" not in f.name
    )
    signature = tuple((f.name, f.stat().st_mtime_ns) for f in fichiers if f.exists())
    return _charger_toutes_bases_cached(signature)


def _fmt_ir_amont(amont: dict):
    """Retourne un libelle Ir pertinent (priorite au label catalogue, sinon valeur numerique si distincte)."""
    lbl = amont.get("reglage_ir_label")
    if isinstance(lbl, str) and lbl.strip() and lbl.strip().lower() != "tous":
        return lbl.strip()

    ir_a = amont.get("reglage_ir_a")
    cal_a = amont.get("calibre_a")
    if ir_a is not None and ir_a != cal_a:
        try:
            ir_num = int(ir_a) if float(ir_a).is_integer() else ir_a
            return f"{ir_num} A"
        except (TypeError, ValueError):
            return str(ir_a)
    return None


def _options_ir_pertinentes(regles_filtrees: list) -> list:
    """Retourne les options Ir uniquement s'il y a au moins une distinction reelle a proposer."""
    vals = []
    for r in regles_filtrees:
        fmt = _fmt_ir_amont(r.get("amont", {}))
        if fmt and fmt not in vals:
            vals.append(fmt)
    if len(vals) <= 1:
        return []
    return vals


def _options_decl_aval_pertinentes(pool_regles: list) -> list:
    """Retourne les declencheurs aval uniquement s'il y a au moins 2 options distinctes."""
    vals = []
    for r in pool_regles:
        d = r.get("aval", {}).get("declencheur")
        if isinstance(d, str) and d.strip() and d.strip() not in vals:
            vals.append(d.strip())
    return vals if len(vals) >= 2 else []


def _selectbox_optionnel(label: str, valeurs: list, fmt_fn=str, key: Optional[str] = None, disabled: bool = False):
    clean_valeurs = []
    seen_labels = set()
    for v in valeurs:
        if v is None:
            continue
        lbl = "Tous" if str(v) == "Tous" else fmt_fn(v)
        lbl_key = str(lbl).strip().casefold()
        if not lbl_key or lbl_key == "tous" or lbl_key in seen_labels:
            continue
        seen_labels.add(lbl_key)
        clean_valeurs.append(v)

    if not clean_valeurs:
        st.selectbox(label, options=["Aucun"], disabled=True, key=key)
        return None
    options = ["Tous"] + clean_valeurs
    choix = st.selectbox(
        label,
        options=options,
        format_func=lambda x: "Tous" if x == "Tous" else fmt_fn(x),
        key=key,
        disabled=disabled,
    )
    if disabled:
        return None
    return None if choix == "Tous" else choix


def _resume_icu_pool(pool: List[dict], bloc: str, cle: str) -> str:
    valeurs = sorted(
        {
            float(r[bloc][cle])
            for r in pool
            if r.get(bloc, {}).get(cle) is not None
        }
    )
    if not valeurs:
        return "—"
    return " / ".join(_fmt_ka(v) for v in valeurs)


def _extraire_champs_bloc(r: dict, bloc: str) -> dict:
    d = r.get(bloc, {}) if isinstance(r, dict) else {}
    gamme = _norm_gamme(d.get("gamme")) or ""
    perf = str(d.get("perf") or "").strip()
    if gamme:
        _m_gp = re.match(r"^(iC60|iK60|iDT40|iDD40|C60|C120|NG125|DT40)([NHLFKTBaSR])$", gamme)
        if _m_gp:
            gamme = _m_gp.group(1)
            if not perf:
                perf = _m_gp.group(2)
    decl = _norm_decl_amont(d.get("declencheur")) or str(d.get("declencheur") or "").strip()
    courbe = str(d.get("courbe") or "").strip()
    if bloc == "amont":
        cal = _fmt_calibre_amont(d)
        cal = "" if cal == "—" else cal
    else:
        cal = str(d.get("calibre_label") or d.get("tranche_label") or (_fmt_calibre_a(d.get("calibre_a")) if d.get("calibre_a") is not None else "")).strip()
        cal = "" if cal == "—" else cal
    if cal and cal.lower() not in ("tous", "toutes", "tous calibres"):
        cal = re.sub(r"\s*[–—-]\s*", "-", cal)
        cal = re.sub(r"\s+", " ", cal).strip()
        if re.search(r"\d$", cal):
            cal = f"{cal} A"
    if cal and cal.lower() not in ("tous", "toutes", "tous calibres"):
        cal = re.sub(r"\s*[–—-]\s*", "-", cal)
        cal = re.sub(r"\s+", " ", cal).strip()
        if re.search(r"\d$", cal):
            cal = f"{cal} A"
    ir = _norm_ir_label(d.get("reglage_ir_label") or _fmt_calibre_a(d.get("reglage_ir_a"))) if (
        d.get("reglage_ir_label") or d.get("reglage_ir_a") is not None
    ) else ""
    pole_raw = str(d.get("pole") or "").strip()
    pole_low = pole_raw.lower()
    if "4p4d" in pole_low:
        pole = "4P4d"
    elif "1p+n" in pole_low or "1pn" in pole_low:
        pole = "1P+N"
    else:
        pole = pole_raw

    return {
        "gamme": gamme,
        "pole": pole,
        "perf": perf,
        "declencheur": decl,
        "courbe": courbe,
        "calibre": cal,
        "ir": ir,
    }


def _selectionner_appareil_cascade(items: list, titre: str, prefix: str, autoriser_4p: bool = True):
    """Sélecteur en cascade (Gamme -> Pôles -> Perf -> Déclencheur -> Courbe -> Calibre -> Ir)."""
    st.markdown(f"**{titre}**")
    gammes = sorted({it["gamme"] for it in items if it["gamme"]}, key=_cle_tri_naturel)
    gamme = _selectbox_optionnel("Gamme", gammes, key=f"{prefix}_gamme")
    if not gamme:
        return None

    pool = [it for it in items if it["gamme"] == gamme]
    if not autoriser_4p:
        pool = [it for it in pool if "4p" not in str(it.get("pole") or "").lower()]
    criteres = {"gamme": gamme}

    poles = sorted({it.get("pole") for it in pool if it.get("pole")}, key=_cle_tri_naturel)
    if poles:
        if len(poles) == 1:
            pole_unique = poles[0]
            st.selectbox(
                "Pôles",
                options=[pole_unique],
                index=0,
                disabled=True,
                key=f"{prefix}_pole_lock",
            )
            criteres["pole"] = pole_unique
            pool = [it for it in pool if it.get("pole") == pole_unique]
        else:
            pole_sel = _selectbox_optionnel("Pôles", poles, key=f"{prefix}_pole")
            if pole_sel:
                criteres["pole"] = pole_sel
                pool = [it for it in pool if it.get("pole") == pole_sel]

    decls = sorted({it["declencheur"] for it in pool if it["declencheur"]}, key=_cle_tri_naturel)
    if len(decls) >= 2:
        decl = _selectbox_optionnel("Déclencheur", decls, key=f"{prefix}_decl")
        if decl:
            criteres["declencheur"] = decl
            pool = [it for it in pool if it["declencheur"] == decl]

    perfs = sorted({it["perf"] for it in pool if it["perf"]}, key=_cle_tri_naturel)
    if len(perfs) >= 2:
        perf = _selectbox_optionnel("Niveau de coupure", perfs, key=f"{prefix}_perf")
        if perf:
            criteres["perf"] = perf
            pool = [it for it in pool if it["perf"] == perf]

    courbes = sorted({it["courbe"] for it in pool if it["courbe"]}, key=_cle_tri_naturel)
    if len(courbes) >= 2:
        courbe = _selectbox_optionnel("Courbe", courbes, key=f"{prefix}_courbe")
        if courbe:
            criteres["courbe"] = courbe
            pool = [it for it in pool if it["courbe"] == courbe]

    calibres = sorted({it["calibre"] for it in pool if it["calibre"]}, key=_cle_tri_tranche)
    if len(calibres) >= 2:
        cal = _selectbox_optionnel("Calibre / tranche", calibres, key=f"{prefix}_calibre")
        if cal:
            criteres["calibre"] = cal
            pool = [it for it in pool if _bloc_correspond(it, {"calibre": cal})]

    irs = sorted({it["ir"] for it in pool if it["ir"]}, key=_cle_tri_tranche)
    if len(irs) >= 2:
        ir = _selectbox_optionnel("Réglage (Ir)", irs, key=f"{prefix}_ir")
        if ir:
            criteres["ir"] = ir

    return criteres


def _parse_calibre_intervalle(txt: str):
    if not txt:
        return None
    s = txt.replace(",", ".").replace("–", "-").replace("—", "-").strip()
    m = re.match(r"^(?:<=|≤)\s*(\d+(?:\.\d+)?)\s*A?$", s, re.I)
    if m:
        return (0.0, float(m.group(1)))
    m = re.match(r"^(?:>=|≥)\s*(\d+(?:\.\d+)?)\s*A?$", s, re.I)
    if m:
        return (float(m.group(1)), 1e9)
    m = re.match(r"^(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*A?$", s, re.I)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*A?$", s, re.I)
    if m:
        v = float(m.group(1))
        return (v, v)
    return None


def _bloc_correspond(champs: dict, criteres: dict) -> bool:
    for k, v in criteres.items():
        if not v:
            continue
        val_regle = (champs.get(k) or "").strip()
        if k in ("declencheur", "courbe", "calibre", "ir") and val_regle.lower() in ("tous", "toutes", ""):
            continue
        if k == "calibre":
            iv_u = _parse_calibre_intervalle(v)
            iv_r = _parse_calibre_intervalle(val_regle)
            if iv_u and iv_r:
                if not (iv_r[0] <= iv_u[0] and iv_u[1] <= iv_r[1]):
                    return False
                continue
        if val_regle != v:
            return False
    return True


def _pdc_num(r: dict):
    val = r.get("pdc_filiation_ka") if isinstance(r, dict) else None
    if val is None:
        return None
    try:
        return float(str(val).replace(",", ".").strip())
    except ValueError:
        return None


def calculer_imp_transformateur_mohm(
    sn_kva: float,
    ucc_pct: float,
    u20_v: float = 400.0,
    ratio_x_sur_r: float = 3.2,
) -> tuple[float, float]:
    """IEC 60909 / UTE C 15-105 : retourne (R_tr, X_tr) en mOhm rapportés au secondaire BT."""
    if sn_kva <= 0 or ucc_pct <= 0 or u20_v <= 0:
        return 0.0, 0.0
    z_tr_mohm = (ucc_pct / 100.0) * ((u20_v ** 2) / (sn_kva * 1000.0)) * 1000.0
    cos_phi = 1.0 / (1.0 + (ratio_x_sur_r ** 2)) ** 0.5
    sin_phi = max(0.0, 1.0 - (cos_phi ** 2)) ** 0.5
    return z_tr_mohm * cos_phi, z_tr_mohm * sin_phi


def calculer_imp_cable_froid_mohm(
    longueur_m: float,
    section_mm2: float,
    matiere: str = "Cu",
    paralleles: int = 1,
    neutre_reduit: bool = False,
    section_neutre_mm2=None,
    x_lin_mohm_m: float = 0.08,
) -> dict:
    """
    Impédance de câble à froid (~20 °C) en mOhm selon NF C 15-100 / UTE C 15-105 / IEC 60909 :
    - r_3p, x_3p : impédance directe par phase (Ik3)
    - r_1p, x_1p : impédance de boucle phase-retour (Ik1, plafonnée à Ik3)
    """
    if longueur_m <= 0.0 or section_mm2 <= 0.0:
        return {"r_3p": 0.0, "x_3p": 0.0, "r_1p": 0.0, "x_1p": 0.0}
    nb_par = max(1, int(paralleles))
    rho_20 = 18.5 if str(matiere).upper() == "CU" else 29.4
    r_ph = (rho_20 * longueur_m) / (section_mm2 * nb_par)
    x_ph = (x_lin_mohm_m * longueur_m) / nb_par

    if neutre_reduit:
        if section_neutre_mm2 is not None and section_neutre_mm2 > 0:
            r_n = (rho_20 * longueur_m) / (float(section_neutre_mm2) * nb_par)
        else:
            r_n = r_ph * 2.0
        r_1p = r_ph + r_n
        x_1p = x_ph + (x_ph * 1.15)
    else:
        r_1p = 2.0 * r_ph
        x_1p = 2.0 * x_ph
    return {"r_3p": r_ph, "x_3p": x_ph, "r_1p": r_1p, "x_1p": x_1p}


def calculer_ik3_ik1_ka(
    r_3p_mohm: float,
    x_3p_mohm: float,
    r_1p_mohm: float,
    x_1p_mohm: float,
    u20_v: float = 400.0,
    c_max: float = 1.05,
    ik1_connu_ka: Optional[float] = None,
) -> dict:
    """Calcule Ik3 et Ik1 en kA avec c_max = 1,05 (IEC 60909) et borne stricte Ik1 <= Ik3."""
    u0_v = u20_v / (3.0 ** 0.5)
    z_3p_mohm = (r_3p_mohm ** 2 + x_3p_mohm ** 2) ** 0.5
    ik3_ka = 100.0 if z_3p_mohm <= 1e-9 else (c_max * u0_v) / z_3p_mohm

    if ik1_connu_ka is not None and ik1_connu_ka > 0:
        ik1_ka = float(ik1_connu_ka)
    else:
        # Estimation rapide : ordre de grandeur conservateur sans jamais dépasser Ik3
        z_1p_mohm = (r_1p_mohm ** 2 + x_1p_mohm ** 2) ** 0.5
        ik1_boucle = 100.0 if z_1p_mohm <= 1e-9 else (c_max * u0_v) / z_1p_mohm
        ik1_ka = min(ik1_boucle, 0.95 * ik3_ka)

    ik1_ka = min(ik1_ka, ik3_ka)
    return {
        "ik3_ka": ik3_ka,
        "ik1_ka": ik1_ka,
        "ik1_estime": False,
        "ik_contraignant_ka": ik3_ka,
        "z_3p_mohm": z_3p_mohm,
    }

def _executer_verification_3_niveaux(regles_marque: list, tension_defaut: str, ik3_ka=None) -> None:
    import math

    st.markdown("### Vérification 3 niveaux (Bêta) — Transformateur, câbles et Icc aval")

    # === 1. PARAMÈTRES TRANSFORMATEUR & CÂBLES ===
    with st.expander("Estimation Ik", expanded=True):
        t1, t2, t3, t4 = st.columns(4, gap="small")
        sn_presets = [100, 160, 250, 400, 630, 800, 1000, 1250, 1600, 2000, 2500]
        cb_tr, cb_td1, cb_td2 = st.columns([2, 1, 1], gap="medium")
        with cb_tr:
            type_source = st.radio(
                "Source d'alimentation",
                options=["Transformateur HTA/BT", "Tarif à puissance surveillée"],
                horizontal=True,
                key="n3_type_source",
            )
            avec_transfo = (type_source == "Transformateur HTA/BT")
        with cb_td1:
            avec_td1 = st.checkbox("TD1", value=True, key="n3_avec_td1")
        with cb_td2:
            avec_td2 = st.checkbox("TD2", value=True, disabled=not avec_td1, key="n3_avec_td2")
        if not avec_td1:
            avec_td2 = False
        if avec_transfo:
            with st.container(border=True):
                st.markdown("**Transformateur HTA/BT**")
                t1, t2, t3, t4 = st.columns([1, 1, 1, 1.5], gap="medium")
                with t1:
                    _sn_usuelles = [50.0, 100.0, 160.0, 250.0, 400.0, 630.0, 800.0, 1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0]
                    sn_kva = st.selectbox("Puissance Sn (kVA)", options=_sn_usuelles, index=_sn_usuelles.index(1000.0), format_func=lambda x: f"{x:g}", key="n3_tr_sn_kva")
                with t2:
                    ucc_pct = st.number_input("Tension de cc ucc (%)", min_value=1.0, max_value=15.0, value=5.0, step=0.25, key="n3_tr_ucc_pct")
                with t3:
                    u20_v = st.number_input("Tension à vide U20 (V)", min_value=230.0, max_value=690.0, value=400.0, step=5.0, key="n3_tr_u20_v")
                i2n_calc = (sn_kva * 1000.0) / (math.sqrt(3.0) * u20_v)
                with t4:
                    utiliser_i2n_manuel = st.checkbox("Forcer I2n (A)", value=False, key="n3_tr_forcer_i2n")
                    if utiliser_i2n_manuel:
                        i2n_a = st.number_input("Courant secondaire I2n (A)", min_value=10.0, max_value=10000.0, value=round(i2n_calc, 1), step=10.0, key="n3_tr_i2n_a")
                    else:
                        i2n_a = i2n_calc
                        st.caption(f"I2n calculé : **{i2n_a:.0f} A** (Sn={sn_kva:g} kVA · U20={u20_v:g} V)")

        else:
            sn_kva = 1000.0
            ucc_pct = 5.0
            with st.container(border=True):
                st.markdown("**Tarif à puissance surveillée (source réseau)**")
                s1, s2 = st.columns([1.2, 1.2], gap="medium")
                with s1:
                    ik3_source_tps_ka = st.number_input("Ik3 source (kA)", min_value=1.0, max_value=100.0, value=20.0, step=1.0, key="n3_tps_ik3_ka")
                with s2:
                    u20_v = st.number_input("Tension à vide U20 (V)", min_value=230.0, max_value=690.0, value=400.0, step=5.0, key="n3_tps_u20_v")
            i2n_a = (sn_kva * 1000.0) / (math.sqrt(3.0) * u20_v)

        def _saisie_troncon(titre: str, prefix: str, def_len: float, def_sec: float, def_mat: str = "Cu", def_par: int = 1):
            with st.container(border=True):
                st.markdown(f"**{titre}**")
                r1_a, r1_b = st.columns(2, gap="small")
                with r1_a:
                    long_m = st.number_input("Longueur (m)", min_value=0.0, max_value=2000.0, value=def_len, step=1.0, key=f"{prefix}_len")
                with r1_b:
                    _sections_usuelles = [1.5, 2.5, 4.0, 6.0, 10.0, 16.0, 25.0, 35.0, 50.0, 70.0, 95.0, 120.0, 150.0, 185.0, 240.0, 300.0, 400.0, 500.0, 630.0]
                    _idx_sec = min(range(len(_sections_usuelles)), key=lambda i: abs(_sections_usuelles[i] - float(def_sec)))
                    sec_mm2 = st.selectbox("Section (mm²)", options=_sections_usuelles, index=_idx_sec, format_func=lambda x: f"{x:g}", key=f"{prefix}_sec")
                r2_a, r2_b = st.columns(2, gap="small")
                with r2_a:
                    mat = st.selectbox("Matière", options=["Cu", "Al"], index=0 if def_mat == "Cu" else 1, key=f"{prefix}_mat")
                with r2_b:
                    para = st.number_input("Nbre de conducteurs", min_value=1, max_value=12, value=def_par, step=1, key=f"{prefix}_par")
                neutre_reduit = st.checkbox("Neutre réduit", value=False, key=f"{prefix}_nr")
                sec_n_mm2 = float(sec_mm2)
                if neutre_reduit:
                    _opts_n = [s for s in _sections_usuelles if s <= float(sec_mm2)]
                    _cible_n = float(sec_mm2) / 2.0
                    _idx_n = min(range(len(_opts_n)), key=lambda i: abs(_opts_n[i] - _cible_n))
                    sec_n_mm2 = st.selectbox("Section neutre (mm²)", options=_opts_n, index=_idx_n, format_func=lambda x: f"{x:g}", key=f"{prefix}_sec_n")
                return {
                    "long_m": float(long_m),
                    "sec_mm2": float(sec_mm2),
                    "mat": mat,
                    "para": int(para),
                    "neutre_reduit": bool(neutre_reduit),
                    "sec_n_mm2": float(sec_n_mm2),
                }

        l1, l2, l3 = st.columns(3, gap="medium")
        with l1:
            if True:
                _lbl_c01 = "Liaison Point de livraison → TGBT" if type_source == "Tarif à puissance surveillée" else "Liaison Transfo → TGBT"
                troncon_01 = _saisie_troncon(_lbl_c01, "n3_c01", def_len=5.0, def_sec=240.0, def_mat="Cu", def_par=1)
            else:
                troncon_01 = {"long_m": 0.0, "sec_mm2": 240.0, "mat": "Cu", "para": 1, "neutre_reduit": False, "sec_n_mm2": 240.0}
                st.caption("Pas de liaison Transfo → TGBT")
        with l2:
            if avec_td1:
                troncon_12 = _saisie_troncon("Liaison TGBT → TD1", "n3_c12", def_len=30.0, def_sec=35.0, def_mat="Cu", def_par=1)
            else:
                troncon_12 = {"long_m": 0.0, "sec_mm2": 35.0, "mat": "Cu", "para": 1, "neutre_reduit": False, "sec_n_mm2": 35.0}
                st.caption("TD1 désactivé")
        with l3:
            troncon_23 = _saisie_troncon("Liaison TD1 → TD2", "n3_c23", def_len=15.0, def_sec=16.0, def_mat="Cu", def_par=1)

        ik1_override_actif = st.checkbox(
            "Saisir Ik1 source manuellement (sinon estimation conservatrice ≤ Ik3)",
            value=False,
            key="n3_ik1_manuel_chk",
        )
        ik1_source_manuel_ka = None
        if ik1_override_actif:
            ik1_source_manuel_ka = st.number_input(
                "Ik1 aux bornes source (kA)",
                min_value=0.1,
                max_value=250.0,
                value=25.0,
                step=0.5,
                key="n3_ik1_source_ka",
            )

        _visuel_slot = st.empty()
    # === 2. CALCUL IMPÉDANCES (TRANSFO + CÂBLES À FROID C_MAX = 1,05) ===
    c_max = 1.05
    # Impédance transformateur rapportée au secondaire (en mOhm)
    u_ph_v = u20_v / math.sqrt(3.0)
    z_tr_ohm = (ucc_pct / 100.0) * ((u20_v ** 2) / (sn_kva * 1000.0))
    z_tr_mohm = z_tr_ohm * 1000.0
    # Répartition conservatrice R_tr / X_tr (ratio X/R typique BT ~ 3,2 => cos(phi_cc) ~ 0,30)
    r_tr_mohm = z_tr_mohm * 0.30
    x_tr_mohm = z_tr_mohm * math.sqrt(max(0.0, 1.0 - 0.30 ** 2))

    c01 = calculer_imp_cable_froid_mohm(
        longueur_m=troncon_01["long_m"],
        section_mm2=troncon_01["sec_mm2"],
        matiere=troncon_01["mat"],
        paralleles=troncon_01["para"],
        neutre_reduit=troncon_01["neutre_reduit"],
        section_neutre_mm2=troncon_01["sec_n_mm2"],
    )
    c12 = calculer_imp_cable_froid_mohm(
        longueur_m=troncon_12["long_m"],
        section_mm2=troncon_12["sec_mm2"],
        matiere=troncon_12["mat"],
        paralleles=troncon_12["para"],
        neutre_reduit=troncon_12["neutre_reduit"],
        section_neutre_mm2=troncon_12["sec_n_mm2"],
    )
    c23 = calculer_imp_cable_froid_mohm(
        longueur_m=troncon_23["long_m"],
        section_mm2=troncon_23["sec_mm2"],
        matiere=troncon_23["mat"],
        paralleles=troncon_23["para"],
        neutre_reduit=troncon_23["neutre_reduit"],
        section_neutre_mm2=troncon_23["sec_n_mm2"],
    )

    if not avec_transfo:
        _z_src_mohm = (1.05 * u20_v) / (math.sqrt(3.0) * max(ik3_source_tps_ka, 0.1))
        x_tr_mohm = _z_src_mohm / math.sqrt(1.0 + 0.3 ** 2)
        r_tr_mohm = 0.3 * x_tr_mohm
    icc_n1 = calculer_ik3_ik1_ka(
        r_tr_mohm + c01["r_3p"],
        x_tr_mohm + c01["x_3p"],
        r_tr_mohm + c01["r_1p"],
        x_tr_mohm + c01["x_1p"],
        u20_v=u20_v,
        c_max=c_max,
        ik1_connu_ka=ik1_source_manuel_ka,
    )
    icc_n2 = calculer_ik3_ik1_ka(
        r_tr_mohm + c01["r_3p"] + c12["r_3p"],
        x_tr_mohm + c01["x_3p"] + c12["x_3p"],
        r_tr_mohm + c01["r_1p"] + c12["r_1p"],
        x_tr_mohm + c01["x_1p"] + c12["x_1p"],
        u20_v=u20_v,
        c_max=c_max,
    )
    icc_n3 = calculer_ik3_ik1_ka(
        r_tr_mohm + c01["r_3p"] + c12["r_3p"] + c23["r_3p"],
        x_tr_mohm + c01["x_3p"] + c12["x_3p"] + c23["x_3p"],
        r_tr_mohm + c01["r_1p"] + c12["r_1p"] + c23["r_1p"],
        x_tr_mohm + c01["x_1p"] + c12["x_1p"] + c23["x_1p"],
        u20_v=u20_v,
        c_max=c_max,
    )

    ik3_n1, ik1_n1, ikref_n1 = icc_n1["ik3_ka"], icc_n1["ik1_ka"], icc_n1["ik_contraignant_ka"]
    ik3_n2, ik1_n2, ikref_n2 = icc_n2["ik3_ka"], icc_n2["ik1_ka"], icc_n2["ik_contraignant_ka"]
    ik3_n3, ik1_n3, ikref_n3 = icc_n3["ik3_ka"], icc_n3["ik1_ka"], icc_n3["ik_contraignant_ka"]

    # Courant de référence retenu si ik3_ka externe n'est pas fourni
    ik3_effectif = ik3_n1 if ik3_ka is None else float(ik3_ka)

    # === 3. SÉLECTION DES 3 NIVEAUX ===
    tensions_dispo = []
    for r in regles_marque:
        t_lbl = _norm_ue_label(r.get("tension_label"))
        if t_lbl and t_lbl not in tensions_dispo:
            tensions_dispo.append(t_lbl)
    tensions_triees = _sort_ue_options(tensions_dispo)

    tension_1 = tension_defaut
    regles_1 = [r for r in regles_marque if _norm_ue_label(r.get("tension_label")) == tension_1]
    idx_def = tensions_triees.index(tension_defaut) if tension_defaut in tensions_triees else 0

    with st.container(border=True):
        st.markdown("**Sélection des disjoncteurs**")
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            st.selectbox(
                "Tension Ue (Disjoncteur 1)",
                options=[tension_1],
                index=0,
                format_func=_fmt_ue_affichage,
                disabled=True,
                key="n3_ue_d1",
            )
        with c2:
            tension_2 = st.selectbox(
                "Tension Ue (Disjoncteur 2)",
                options=tensions_triees,
                index=idx_def,
                format_func=_fmt_ue_affichage,
                key="n3_ue_d2",
            )
        with c3:
            tension_3 = st.selectbox(
                "Tension Ue (Disjoncteur 3)",
                options=tensions_triees,
                index=idx_def,
                format_func=_fmt_ue_affichage,
                key="n3_ue_d3",
            )

    regles_2 = [r for r in regles_marque if _norm_ue_label(r.get("tension_label")) == tension_2]
    regles_3 = [r for r in regles_marque if _norm_ue_label(r.get("tension_label")) == tension_3]

    items_d1 = [_extraire_champs_bloc(r, "amont") for r in regles_1]

    with c1:
        tableau_d1 = st.selectbox("Tableau / Localisation", ["TGBT", "TD1", "TD2"], index=0, key="n3_tab_d1")
        crit_d1 = _selectionner_appareil_cascade(items_d1, "1. Disjoncteur Amont", "n3_d1", autoriser_4p=True)

    with c2:
        tableau_d2 = st.selectbox("Tableau / Localisation", ["TGBT", "TD1", "TD2"], index=1, key="n3_tab_d2")
        _afficher_tous_d2 = st.toggle(
            "Afficher tous les disjoncteurs intermédiaires",
            value=False,
            key="n3_d2_afficher_tous",
            help="Activé : liste tous les disjoncteurs aval de la marque pour cette tension, même sans filiation directe avec l'amont.",
        )
        if _afficher_tous_d2:
            items_d2 = [_extraire_champs_bloc(r, "aval") for r in regles_2]
        elif crit_d1:
            regles_2_filtrees = [r for r in regles_2 if _bloc_correspond(_extraire_champs_bloc(r, "amont"), crit_d1)]
            items_d2 = [_extraire_champs_bloc(r, "aval") for r in (regles_2_filtrees or regles_2)]
        else:
            items_d2 = [_extraire_champs_bloc(r, "aval") for r in regles_2]
        crit_d2 = _selectionner_appareil_cascade(items_d2, "2. Disjoncteur Intermédiaire", "n3_d2", autoriser_4p=True)

    with c3:
        tableau_d3 = st.selectbox("Tableau / Localisation", ["TGBT", "TD1", "TD2"], index=2, key="n3_tab_d3")
        _afficher_tous_d3 = st.toggle(
            "Afficher tous les disjoncteurs aval",
            value=False,
            key="n3_d3_afficher_tous",
            help="Activé : liste tous les disjoncteurs aval de la marque pour cette tension, même sans filiation directe.",
        )
        if _afficher_tous_d3:
            items_d3 = [_extraire_champs_bloc(r, "aval") for r in regles_3]
        else:
            regles_3_filtrees = []
            if crit_d2:
                regles_3_filtrees.extend(r for r in regles_3 if _bloc_correspond(_extraire_champs_bloc(r, "amont"), crit_d2))
            if crit_d1:
                regles_3_filtrees.extend(r for r in regles_3 if _bloc_correspond(_extraire_champs_bloc(r, "amont"), crit_d1))
            items_d3 = [_extraire_champs_bloc(r, "aval") for r in (regles_3_filtrees or regles_3)]
        crit_d3 = _selectionner_appareil_cascade(items_d3, "3. Disjoncteur Aval", "n3_d3", autoriser_4p=True)

    def _evaluer_paire(nom_paire: str, pool_regles: list, ue_label: str, crit_am, crit_av, ik_contrainte_ka: float):
        ue_aff = _fmt_ue_affichage(ue_label)
        if not crit_am or not crit_av:
            return {"paire": nom_paire, "ue": ue_aff, "incomplet": True, "ik_ref": ik_contrainte_ka}
        matches = [
            r for r in pool_regles
            if _bloc_correspond(_extraire_champs_bloc(r, "amont"), crit_am)
            and _bloc_correspond(_extraire_champs_bloc(r, "aval"), crit_av)
        ]
        if not matches:
            return {"paire": nom_paire, "ue": ue_aff, "incomplet": False, "trouve": False, "ik_ref": ik_contrainte_ka}

        pdcs = [v for v in (_pdc_num(m) for m in matches) if v is not None]
        pdc_min = min(pdcs) if pdcs else None
        pdc_max = max(pdcs) if pdcs else None
        pages = sorted({str(m.get("page_catalogue") or m.get("page") or m.get("page_code") or "").strip() for m in matches if m.get("page_catalogue") or m.get("page") or m.get("page_code")})
        page_txt = ", ".join(pages) if pages else ""

        ok_ik = None
        if pdc_min is not None:
            ok_ik = pdc_min >= float(ik_contrainte_ka)

        return {
            "paire": nom_paire,
            "ue": ue_aff,
            "incomplet": False,
            "trouve": True,
            "nb": len(matches),
            "pdc_min": pdc_min,
            "pdc_max": pdc_max,
            "ok_ik3": ok_ik,
            "ik_ref": ik_contrainte_ka,
            "page": page_txt,
        }

    def _icu_natif_info(pool_regles: list, blocs: tuple, criteres: dict):
        if not criteres:
            return None, "—"
        vals = []
        for pool in (pool_regles, regles_marque if "regles_marque" in locals() else []):
            for r in pool:
                for b in blocs:
                    if _bloc_correspond(_extraire_champs_bloc(r, b), criteres):
                        bloc_data = r.get(b, {}) or {}
                        for k in ("icu_natif_ka", "icu_ka"):
                            v = bloc_data.get(k)
                            if v is not None and str(v).strip() != "":
                                try:
                                    vals.append(float(str(v).replace(",", ".").strip()))
                                except ValueError:
                                    pass
            if vals:
                break
        vals_uniq = sorted(set(vals))
        if not vals_uniq:
            return None, "—"
        txt = " / ".join(f"{v:g} kA" for v in vals_uniq)
        return min(vals_uniq), txt

    def _render_card(titre: str, sous_titre: str, valeur: str, detail: str, statut: str = "neutre"):
        palette = {
            "ok": ("#10b981", "rgba(16, 185, 129, 0.14)", "#34d399", "rgba(16, 185, 129, 0.16)", "CONFORME"),
            "ko": ("#ef4444", "rgba(239, 68, 68, 0.16)", "#f87171", "rgba(239, 68, 68, 0.18)", "INSUFFISANT"),
            "warn": ("#f59e0b", "rgba(245, 158, 11, 0.14)", "#fbbf24", "rgba(245, 158, 11, 0.16)", "NON RÉPERTORIÉE"),
            "neutre": ("#475569", "rgba(100, 116, 139, 0.10)", "#94a3b8", "rgba(148, 163, 184, 0.12)", ""),
        }
        bord, glow, accent, badge_bg, _ = palette.get(statut, palette["neutre"])
    
        # Extraction numérique pour la jauge (PdC retenu min vs Icc ref)
        _m_pdc = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:[–\-]|à)?\s*(?:\d+(?:[.,]\d+)?)?\s*kA", str(valeur or ""))
        _m_ref = re.search(r"(?:ref\s*|≥\s*|Ref aval\s*:\s*)(\d+(?:[.,]\d+)?)\s*kA", str(detail or ""), flags=re.IGNORECASE)
        gauge_html = ""
        if _m_pdc and _m_ref:
            _pdc_v = float(_m_pdc.group(1).replace(",", "."))
            _ref_v = float(_m_ref.group(1).replace(",", "."))
            if _pdc_v > 0:
                _ratio = (_ref_v / _pdc_v) * 100.0
                _pct_bar = min(max(_ratio, 4.0), 100.0)
                _marge = _pdc_v - _ref_v
                if _marge < 0:
                    _bar_col = "#ef4444"
                    _marge_txt = ""
                elif _ratio >= 85.0:
                    _bar_col = "#f59e0b"
                    _marge_txt = ""
                else:
                    _bar_col = "#10b981"
                    _marge_txt = ""
                gauge_html = (
                    f'<div style="margin:6px 0 10px 0;">'
                    f'  <div style="display:flex;justify-content:space-between;font-size:0.74rem;color:#94a3b8;margin-bottom:4px;font-variant-numeric:tabular-nums;">'
                    f'    <span>Sollicitation : <strong style="color:#e2e8f0;">{_ref_v:.1f} kA</strong> ({_ratio:.0f}%)</span>'
                    f'    <span style="color:{_bar_col};font-weight:700;">{_marge_txt}</span>'
                    f'  </div>'
                    f'  <div style="height:6px;width:100%;background:rgba(148,163,184,0.16);border-radius:999px;overflow:hidden;">'
                    f'    <div style="height:100%;width:{_pct_bar:.1f}%;background:linear-gradient(90deg, {_bar_col}aa, {_bar_col});border-radius:999px;"></div>'
                    f'  </div>'
                    f'</div>'
                )
    
        # Découpage élégant des détails en vignettes (Ik3 / Ik1 / PdC natif) + statut
        parts = [p.strip() for p in str(detail or "").split(" · ") if p.strip()]
        chips_html = ""
        status_line_html = ""
        if parts:
            first = parts[0]
            _m_ik = re.search(r"Ik3=([\d.]+)\s*/\s*Ik1=([\d.]+)\s*kA", first)
            _m_nat = re.search(r"PdC natif\s*:\s*(.+)$", first)
            if _m_ik:
                chips = [
                    ("Ik3", f"{_m_ik.group(1)} kA"),
                    ("Ik1", f"{_m_ik.group(2)} kA"),
                ]
                if _m_nat:
                    chips.append(("PdC natif", _m_nat.group(1).strip()))
                chip_items = "".join(
                    f'<div style="background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.14);border-radius:8px;padding:4px 8px;flex:1;min-width:72px;">'
                    f'  <div style="font-size:0.67rem;color:#64748b;text-transform:uppercase;letter-spacing:0.04em;">{lbl}</div>'
                    f'  <div style="font-size:0.80rem;color:#e2e8f0;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{val}</div>'
                    f'</div>'
                    for lbl, val in chips
                )
                chips_html = f'<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">{chip_items}</div>'
                if len(parts) > 1:
                    status_line_html = f'<div style="color:{accent};font-size:0.82rem;font-weight:700;">{parts[1]}</div>'
            else:
                if len(parts) > 1:
                    status_line_html = (
                        f'<div style="color:#cbd5e1;font-size:0.82rem;">{parts[0]}</div>'
                        f'<div style="color:{accent};font-size:0.82rem;font-weight:700;margin-top:2px;">{parts[1]}</div>'
                    )
                elif not gauge_html:
                    status_line_html = f'<div style="color:#cbd5e1;font-size:0.82rem;">{parts[0]}</div>'
    
        val_color = "#ffffff" if statut != "warn" else "#fde68a"
        val_size = "1.75rem" if len(str(valeur)) <= 12 else "1.35rem"
    
        _card_html = f"""
            <div style="
                position: relative;
                overflow: hidden;
                border: 1px solid rgba(148, 163, 184, 0.16);
                border-top: 3px solid {bord};
                background: radial-gradient(circle at 92% 8%, {glow} 0%, rgba(15, 23, 42, 0.92) 55%, rgba(11, 18, 32, 0.96) 100%);
                border-radius: 14px;
                padding: 15px 16px 13px 16px;
                min-height: 156px;
                display: flex;
                flex-direction: column;
                justify-content: space-between;
                box-shadow: 0 8px 22px rgba(0, 0, 0, 0.28);
                margin-bottom: 10px;
            ">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                    <span style="color:#f1f5f9;font-weight:700;font-size:0.93rem;letter-spacing:0.01em;">{titre}</span>
                    <span style="
                        background:{badge_bg};
                        color:{accent};
                        border:1px solid {bord}55;
                        border-radius:999px;
                        padding:2px 10px;
                        font-size:0.72rem;
                        font-weight:700;
                        white-space:nowrap;
                    ">{sous_titre}</span>
                </div>
                <div style="color:{val_color};font-weight:800;font-size:{val_size};line-height:1.15;margin:10px 0 4px 0;font-variant-numeric:tabular-nums;letter-spacing:-0.01em;">
                    {valeur}
                </div>
                {gauge_html}
                <div style="border-top:1px solid rgba(148, 163, 184, 0.12);padding-top:9px;margin-top:2px;">
                    {chips_html}
                    {status_line_html}
                </div>
            </div>
        """
        st.markdown("".join(l.strip() for l in _card_html.splitlines() if l.strip()), unsafe_allow_html=True)

    # Contrainte aval retenue par niveau : max(Ik3, Ik1) au point considéré
    _icc_par_tableau = {"TGBT": icc_n1, "TD1": icc_n2, "TD2": icc_n3}
    _icc_d1 = _icc_par_tableau.get(tableau_d1, icc_n1)
    _icc_d2 = _icc_par_tableau.get(tableau_d2, icc_n2)
    _icc_d3 = _icc_par_tableau.get(tableau_d3, icc_n3)
    ik3_n1, ik1_n1, ikref_n1 = _icc_d1["ik3_ka"], _icc_d1["ik1_ka"], _icc_d1["ik_contraignant_ka"]
    ik3_n2, ik1_n2, ikref_n2 = _icc_d2["ik3_ka"], _icc_d2["ik1_ka"], _icc_d2["ik_contraignant_ka"]
    ik3_n3, ik1_n3, ikref_n3 = _icc_d3["ik3_ka"], _icc_d3["ik1_ka"], _icc_d3["ik_contraignant_ka"]

    def _est_ue_mono(ue_lbl) -> bool:
        s = str(ue_lbl or "")
        return ("220" in s) or ("230" in s) or ("240" in s)

    if _est_ue_mono(locals().get("tension_1")):
        ikref_n1 = ik1_n1
    if _est_ue_mono(locals().get("tension_2")):
        ikref_n2 = ik1_n2
    if _est_ue_mono(locals().get("tension_3")):
        ikref_n3 = ik1_n3

    ik_ref_n1 = ikref_n1 if ik3_ka is None else max(ikref_n1, float(ik3_ka))
    paires = [
        _evaluer_paire("Paire 1 → 2", regles_2, tension_2, crit_d1, crit_d2, ikref_n2),
        _evaluer_paire("Paire 2 → 3", regles_3, tension_3, crit_d2, crit_d3, ikref_n3),
        _evaluer_paire("Paire 1 → 3", regles_3, tension_3, crit_d1, crit_d3, ikref_n3),
    ]

    # === BLOC 1 : BILAN PAR NIVEAU (ALIGNÉ) ===
    st.markdown("---")

    _loc = locals()
    _sn = float(_loc.get("sn_kva", 1000.0) or 1000.0)
    _ucc = float(_loc.get("ucc_pct", 5.0) or 5.0)
    _u20 = float(_loc.get("u20_v", 400.0) or 400.0)
    _i2n = float(_loc.get("i2n_a", (_sn * 1000.0) / (1.7320508 * max(_u20, 1.0))) or 0.0)
    _t1 = _loc.get("tableau_d1", "TGBT")
    _t2 = _loc.get("tableau_d2", "TD1")
    _t3 = _loc.get("tableau_d3", "TD2")
    _ik3_1 = float(_loc.get("ik3_1", _loc.get("ik3_n1", _loc.get("ik3_tgbt", 0.0))) or 0.0)
    _ik1_1 = min(float(_loc.get("ik1_1", _loc.get("ik1_n1", _loc.get("ik1_tgbt", _ik3_1 * 0.95))) or 0.0), _ik3_1)
    _ik3_2 = float(_loc.get("ik3_2", _loc.get("ik3_n2", _loc.get("ik3_td1", 0.0))) or 0.0)
    _ik1_2 = min(float(_loc.get("ik1_2", _loc.get("ik1_n2", _loc.get("ik1_td1", _ik3_2 * 0.95))) or 0.0), _ik3_2)
    _ik3_3 = float(_loc.get("ik3_3", _loc.get("ik3_n3", _loc.get("ik3_td2", 0.0))) or 0.0)
    _ik1_3 = min(float(_loc.get("ik1_3", _loc.get("ik1_n3", _loc.get("ik1_td2", _ik3_3 * 0.95))) or 0.0), _ik3_3)
    import streamlit.components.v1 as _stc
    _avec_tr = bool(_loc.get("avec_transfo", True))
    _avec_td1 = bool(_loc.get("avec_td1", True))
    _avec_td2 = bool(_loc.get("avec_td2", True)) and _avec_td1
    _svg_parts = []
    _x = 12
    if _avec_tr:
        _svg_parts.append(f'<rect x="{_x}" y="16" width="175" height="138" rx="10" fill="#0b1220" stroke="#38bdf8" stroke-width="2"/>')
        _svg_parts.append(f'<text x="{_x+87}" y="38" text-anchor="middle" fill="#7dd3fc" font-size="12" font-weight="700">TRANSFO HTA/BT</text>')
        _svg_parts.append(f'<circle cx="{_x+87}" cy="72" r="15" fill="none" stroke="#94a3b8" stroke-width="2"/>')
        _svg_parts.append(f'<circle cx="{_x+87}" cy="88" r="15" fill="none" stroke="#38bdf8" stroke-width="2"/>')
        _svg_parts.append(f'<text x="{_x+87}" y="124" text-anchor="middle" fill="#f8fafc" font-size="13" font-weight="700">{_sn:g} kVA · ucc {_ucc:g}%</text>')
        _svg_parts.append(f'<text x="{_x+87}" y="142" text-anchor="middle" fill="#94a3b8" font-size="11.5">{_i2n:.0f} A · {_u20:g} V</text>')
        _x += 175
        _svg_parts.append(f'<line x1="{_x}" y1="85" x2="{_x+66}" y2="85" stroke="#475569" stroke-width="2.5"/>')
        _svg_parts.append(f'<text x="{_x+33}" y="72" text-anchor="middle" fill="#94a3b8" font-size="10.5">Transfo→{_t1}</text>')
        _x += 66
    else:
        _ik3_tps = float(_loc.get("ik3_source_tps_ka", 20.0) or 20.0)
        _svg_parts.append(f'<rect x="{_x}" y="16" width="175" height="138" rx="10" fill="#0b1220" stroke="#38bdf8" stroke-width="2"/>')
        _svg_parts.append(f'<text x="{_x+87}" y="42" text-anchor="middle" fill="#7dd3fc" font-size="11" font-weight="700">TARIF PUISS.</text>')
        _svg_parts.append(f'<text x="{_x+87}" y="58" text-anchor="middle" fill="#7dd3fc" font-size="11" font-weight="700">SURVEILLÉE</text>')
        _svg_parts.append(f'<text x="{_x+87}" y="96" text-anchor="middle" fill="#f8fafc" font-size="15" font-weight="800">Ik3 : {_ik3_tps:g} kA</text>')
        _svg_parts.append(f'<text x="{_x+87}" y="124" text-anchor="middle" fill="#94a3b8" font-size="11.5">Source réseau · {_u20:g} V</text>')
        _x += 175
        _svg_parts.append(f'<line x1="{_x}" y1="85" x2="{_x+66}" y2="85" stroke="#475569" stroke-width="2.5"/>')
        _svg_parts.append(f'<text x="{_x+33}" y="72" text-anchor="middle" fill="#94a3b8" font-size="10.5">Source→{_t1}</text>')
        _x += 66
    # Armoire 1 (TGBT)
    _svg_parts.append(f'<rect x="{_x}" y="16" width="212" height="138" rx="10" fill="#0b1220" stroke="#22c55e" stroke-width="2"/>')
    _svg_parts.append(f'<text x="{_x+106}" y="38" text-anchor="middle" fill="#86efac" font-size="12.5" font-weight="700">{_t1}</text>')
    _svg_parts.append(f'<text x="{_x+106}" y="78" text-anchor="middle" fill="#f8fafc" font-size="15.5" font-weight="800">Ik3 : {_ik3_1:.2f} kA</text>')
    _svg_parts.append(f'<text x="{_x+106}" y="108" text-anchor="middle" fill="#fbbf24" font-size="14.5" font-weight="700">Ik1 : {_ik1_1:.2f} kA</text>')
    _x += 212
    if _avec_td1:
        _svg_parts.append(f'<line x1="{_x}" y1="85" x2="{_x+60}" y2="85" stroke="#475569" stroke-width="2.5"/>')
        _svg_parts.append(f'<text x="{_x+30}" y="72" text-anchor="middle" fill="#94a3b8" font-size="10.5">{_t1}→{_t2}</text>')
        _x += 60
        _svg_parts.append(f'<rect x="{_x}" y="16" width="212" height="138" rx="10" fill="#0b1220" stroke="#a78bfa" stroke-width="2"/>')
        _svg_parts.append(f'<text x="{_x+106}" y="38" text-anchor="middle" fill="#ddd6fe" font-size="12.5" font-weight="700">{_t2}</text>')
        _svg_parts.append(f'<text x="{_x+106}" y="78" text-anchor="middle" fill="#f8fafc" font-size="15.5" font-weight="800">Ik3 : {_ik3_2:.2f} kA</text>')
        _svg_parts.append(f'<text x="{_x+106}" y="108" text-anchor="middle" fill="#fbbf24" font-size="14.5" font-weight="700">Ik1 : {_ik1_2:.2f} kA</text>')
        _x += 212
    if _avec_td2:
        _svg_parts.append(f'<line x1="{_x}" y1="85" x2="{_x+56}" y2="85" stroke="#475569" stroke-width="2.5"/>')
        _svg_parts.append(f'<text x="{_x+28}" y="72" text-anchor="middle" fill="#94a3b8" font-size="10.5">{_t2}→{_t3}</text>')
        _x += 56
        _svg_parts.append(f'<rect x="{_x}" y="16" width="178" height="138" rx="10" fill="#0b1220" stroke="#fb923c" stroke-width="2"/>')
        _svg_parts.append(f'<text x="{_x+89}" y="38" text-anchor="middle" fill="#fdba74" font-size="12.5" font-weight="700">{_t3}</text>')
        _svg_parts.append(f'<text x="{_x+89}" y="78" text-anchor="middle" fill="#f8fafc" font-size="15" font-weight="800">Ik3 : {_ik3_3:.2f} kA</text>')
        _svg_parts.append(f'<text x="{_x+89}" y="108" text-anchor="middle" fill="#fbbf24" font-size="14" font-weight="700">Ik1 : {_ik1_3:.2f} kA</text>')
        _x += 178
    _vw = max(_x + 12, 460)
    _svg_html = (
        '<div style="background:#060a13;border:1px solid #1e293b;border-radius:12px;padding:12px 14px;font-family:system-ui,-apple-system,sans-serif;">'
        f'<svg viewBox="0 0 {_vw} 178" width="100%" style="max-width:100%;display:block;">'
        + "".join(_svg_parts)
        + '</svg></div>'
    )
    with _visuel_slot:
        _stc.html(_svg_html, height=265, scrolling=False)

    st.markdown("#### Bilan par niveau (PdC retenu & Icc aval)")
    b1, b2, b3 = st.columns(3, gap="medium")

    with b1:
        icu1_min, icu1_txt = _icu_natif_info(regles_1, ("amont",), crit_d1)
        icc_txt1 = f"Ik3={ik3_n1:.1f} / Ik1={ik1_n1:.1f} kA" + (f" | PdC natif : {icu1_txt}" if crit_d1 and icu1_txt != "—" else "")
        if not crit_d1:
            _render_card(f"{tableau_d1} (Niveau 1)", _fmt_ue_affichage(tension_1), "—", f"{icc_txt1} · Sélectionnez une gamme", "neutre")
        else:
            st1 = "neutre"
            det1 = f"{icc_txt1} · Icu natif"
            if icu1_min is not None:
                ok1 = icu1_min >= ik_ref_n1
                st1 = "ok" if ok1 else "ko"
                det1 = f"{icc_txt1} · {'✅ OK' if ok1 else '❌ Insuffisant'} (ref {ik_ref_n1:.1f} kA)"
            _render_card(f"{tableau_d1} (Niveau 1)", _fmt_ue_affichage(tension_1), icu1_txt, det1, st1)

    with b2:
        icu2_min, icu2_txt = _icu_natif_info(regles_2, ("aval", "amont"), crit_d2)
        icc_txt2 = f"Ik3={ik3_n2:.1f} / Ik1={ik1_n2:.1f} kA" + (f" | PdC natif : {icu2_txt}" if crit_d2 and icu2_txt != "—" else "")
        p12 = paires[0]
        if not crit_d2:
            _render_card(f"{tableau_d2} (Niveau 2)", _fmt_ue_affichage(tension_2), "—", f"{icc_txt2} · Sélectionnez une gamme", "neutre")
        elif p12.get("trouve") and p12.get("pdc_min") is not None:
            p_min, p_max = p12["pdc_min"], p12["pdc_max"]
            val_txt = f"{p_min:g} kA" if p_min == p_max else f"{p_min:g}–{p_max:g} kA"
            st2 = "ok" if p12["ok_ik3"] is True else ("ko" if p12["ok_ik3"] is False else "neutre")
            det2 = f"{icc_txt2} · {'✅ OK' if p12['ok_ik3'] else '❌ Insuffisant'} (ref {ikref_n2:.1f} kA)"
            _render_card(f"{tableau_d2} (Niveau 2)", "Filiation 1→2", val_txt, det2, st2)
        else:
            if icu2_min is not None:
                ok2 = icu2_min >= ikref_n2
                st2 = "ok" if ok2 else "ko"
                val2 = icu2_txt if icu2_txt != "—" else f"{icu2_min:g} kA"
                det2 = f"{icc_txt2} · Sans filiation · {'✅ OK' if ok2 else '❌ Insuffisant'} (ref {ikref_n2:.1f} kA)"
            else:
                st2 = "neutre"
                val2 = icu2_txt
                det2 = f"{icc_txt2} · Sans filiation · Icu natif non précisé (ref {ikref_n2:.1f} kA)"
            _render_card(f"{tableau_d2} (Niveau 2)", "Icu natif (sans filiation)", val2, det2, st2)

    with b3:
        icu3_min, icu3_txt = _icu_natif_info(regles_3, ("aval",), crit_d3)
        icc_txt3 = f"Ik3={ik3_n3:.1f} / Ik1={ik1_n3:.1f} kA" + (f" | PdC natif : {icu3_txt}" if crit_d3 and icu3_txt != "—" else "")
        candidats = []
        for label_src, pr in (("2→3", paires[1]), ("1→3", paires[2])):
            if pr.get("trouve") and pr.get("pdc_min") is not None:
                candidats.append((pr["pdc_min"], pr["pdc_max"], label_src, pr["ok_ik3"]))
        if not crit_d3:
            _render_card(f"{tableau_d3} (Niveau 3)", _fmt_ue_affichage(tension_3), "—", f"{icc_txt3} · Sélectionnez une gamme", "neutre")
        elif candidats:
            best_min, best_max, best_src, best_ok = max(candidats, key=lambda x: x[0])
            val_txt = f"{best_min:g} kA" if best_min == best_max else f"{best_min:g}–{best_max:g} kA"
            st3 = "ok" if best_ok is True else ("ko" if best_ok is False else "neutre")
            det3 = f"{icc_txt3} · {'✅ OK' if best_ok else '❌ Insuffisant'} (ref {ikref_n3:.1f} kA)"
            _render_card(f"{tableau_d3} (Niveau 3)", f"Filiation {best_src}", val_txt, det3, st3)
        else:
            if icu3_min is not None:
                ok3 = icu3_min >= ikref_n3
                st3 = "ok" if ok3 else "ko"
                val3 = icu3_txt if icu3_txt != "—" else f"{icu3_min:g} kA"
                det3 = f"{icc_txt3} · Sans filiation · {'✅ OK' if ok3 else '❌ Insuffisant'} (ref {ikref_n3:.1f} kA)"
            else:
                st3 = "neutre"
                val3 = icu3_txt
                det3 = f"{icc_txt3} · Sans filiation · Icu natif non précisé (ref {ikref_n3:.1f} kA)"
            _render_card(f"{tableau_d3} (Niveau 3)", "Icu natif (sans filiation)", val3, det3, st3)

    # === BLOC 2 : DÉTAIL DES 3 PAIRES ===
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
    st.markdown("#### Détail des filiations par paire")

    def _nom_appareil_court(crit, tab_nom: str) -> str:
        if not crit or not crit.get("gamme"):
            return f"Non défini ({tab_nom})"
        g = crit.get("gamme", "")
        pf = crit.get("perf", "")
        nom = f"{g} {pf}".strip()
        return f"{nom} ({tab_nom})"

    _paires_meta = [
        (_nom_appareil_court(crit_d1, tableau_d1), _nom_appareil_court(crit_d2, tableau_d2)),
        (_nom_appareil_court(crit_d2, tableau_d2), _nom_appareil_court(crit_d3, tableau_d3)),
        (_nom_appareil_court(crit_d1, tableau_d1), _nom_appareil_court(crit_d3, tableau_d3)),
    ]

    _palette_p = {
        "ok": ("#10b981", "rgba(16, 185, 129, 0.14)", "#34d399", "rgba(16, 185, 129, 0.16)"),
        "ko": ("#ef4444", "rgba(239, 68, 68, 0.16)", "#f87171", "rgba(239, 68, 68, 0.18)"),
        "warn": ("#f59e0b", "rgba(245, 158, 11, 0.14)", "#fbbf24", "rgba(245, 158, 11, 0.16)"),
        "neutre": ("#475569", "rgba(100, 116, 139, 0.10)", "#94a3b8", "rgba(148, 163, 184, 0.12)"),
    }

    cols = st.columns(3, gap="medium")
    _col_map = [1, 2, 2]  # Paire 1->2 sous Niveau 2 ; Paires 2->3 et 1->3 empilées sous Niveau 3
    for idx, res in enumerate(paires):
        with cols[_col_map[idx]]:
            am_lbl, av_lbl = _paires_meta[idx]
            ik_ref_p = res.get("ik_ref", ik3_effectif)
            gauge_html = ""

            if res.get("incomplet"):
                statut = "neutre"
                badge = res["ue"]
                valeur = "En attente"
                verdict = "Sélectionnez les deux disjoncteurs pour vérifier la filiation."
            elif not res.get("trouve"):
                statut = "warn"
                badge = f"{res['ue']} · ABSENTE"
                valeur = "Non répertoriée"
                verdict = "Aucune filiation constructeur — PdC natif retenu."
            else:
                p_min, p_max = res["pdc_min"], res["pdc_max"]
                if p_min is None:
                    valeur = "—"
                elif p_min == p_max:
                    valeur = f"{p_min:g} kA"
                else:
                    valeur = f"{p_min:g} à {p_max:g} kA"

                if p_min is not None and p_min > 0:
                    ratio = (ik_ref_p / p_min) * 100.0
                    pct_bar = min(max(ratio, 4.0), 100.0)
                    marge = p_min - ik_ref_p
                    if marge < 0:
                        bar_col = "#ef4444"
                        marge_txt = ""
                    elif ratio >= 85.0:
                        bar_col = "#f59e0b"
                        marge_txt = ""
                    else:
                        bar_col = "#10b981"
                        marge_txt = ""
                    gauge_html = (
                        f'<div style="margin:6px 0 10px 0;">'
                        f'<div style="display:flex;justify-content:space-between;font-size:0.74rem;color:#94a3b8;margin-bottom:4px;font-variant-numeric:tabular-nums;">'
                        f'<span>Icc aval : <strong style="color:#e2e8f0;">{ik_ref_p:.1f} kA</strong> ({ratio:.0f}%)</span>'
                        f'<span style="color:{bar_col};font-weight:700;">{marge_txt}</span>'
                        f'</div>'
                        f'<div style="height:6px;width:100%;background:rgba(148,163,184,0.16);border-radius:999px;overflow:hidden;">'
                        f'<div style="height:100%;width:{pct_bar:.1f}%;background:linear-gradient(90deg, {bar_col}aa, {bar_col});border-radius:999px;"></div>'
                        f'</div>'
                        f'</div>'
                    )

                if res["ok_ik3"]:
                    statut = "ok"
                    badge = f"{res['ue']} · CONFORME"
                    verdict = f"✅ Filiation conforme (≥ {ik_ref_p:.1f} kA)"
                else:
                    statut = "ko"
                    badge = f"{res['ue']} · HORS PDC"
                    verdict = f"❌ Filiation insuffisante (< {ik_ref_p:.1f} kA)"

            bord, glow, accent, badge_bg = _palette_p[statut]
            val_color = "#ffffff" if statut not in ("warn", "neutre") else ("#fde68a" if statut == "warn" else "#94a3b8")
            val_size = "1.65rem" if len(valeur) <= 12 else "1.30rem"

            chips = [
                ("Amont", am_lbl),
                ("Aval", av_lbl),
                ("Ref aval", f"{ik_ref_p:.1f} kA"),
            ]
            if res.get("trouve") and res.get("page"):
                chips.append(("Page", str(res["page"])))

            chips_html = "".join(
                f'<div style="background:rgba(15,23,42,0.75);border:1px solid rgba(148,163,184,0.14);border-radius:8px;padding:4px 8px;flex:1;min-width:84px;">'
                f'<div style="font-size:0.65rem;color:#64748b;text-transform:uppercase;letter-spacing:0.04em;">{lbl}</div>'
                f'<div style="font-size:0.78rem;color:#e2e8f0;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="{val}">{val}</div>'
                f'</div>'
                for lbl, val in chips
            )

            card_html = (
                f'<div style="position:relative;overflow:hidden;border:1px solid rgba(148,163,184,0.16);border-top:3px solid {bord};'
                f'background:radial-gradient(circle at 92% 8%, {glow} 0%, rgba(15,23,42,0.92) 55%, rgba(11,18,32,0.96) 100%);'
                f'border-radius:14px;padding:15px 16px 13px 16px;min-height:178px;display:flex;flex-direction:column;justify-content:space-between;'
                f'box-shadow:0 8px 22px rgba(0,0,0,0.28);margin-bottom:10px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">'
                f'<span style="color:#f1f5f9;font-weight:700;font-size:0.93rem;">{res["paire"]}</span>'
                f'<span style="background:{badge_bg};color:{accent};border:1px solid {bord}55;border-radius:999px;padding:2px 10px;font-size:0.71rem;font-weight:700;white-space:nowrap;">{badge}</span>'
                f'</div>'
                f'<div style="color:{val_color};font-weight:800;font-size:{val_size};line-height:1.15;margin:10px 0 4px 0;font-variant-numeric:tabular-nums;">{valeur}</div>'
                f'{gauge_html}'
                f'<div style="border-top:1px solid rgba(148,163,184,0.12);padding-top:9px;margin-top:4px;">'
                f'<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">{chips_html}</div>'
                f'<div style="color:{accent};font-size:0.80rem;font-weight:700;">{verdict}</div>'
                f'</div>'
                f'</div>'
            )
            st.markdown(card_html, unsafe_allow_html=True)
            if res.get("trouve") and res.get("page"):
                _pages_codes = [c.strip() for c in re.split(r"[,;/]+", str(res["page"])) if c.strip()]
                _pdfs_trouves = []
                for _pc in _pages_codes:
                    _fp = _trouver_pdf_page(_pc, locals().get("marque_sel") or locals().get("fabricant"))
                    if _fp and _fp.exists() and _fp not in [x[1] for x in _pdfs_trouves]:
                        _pdfs_trouves.append((_pc, _fp))
                if _pdfs_trouves:
                    with st.expander(f"📄 Voir PDF catalogue ({res['page']})", expanded=False):
                        for _pc, _fp in _pdfs_trouves:
                            try:
                                import fitz  # PyMuPDF
                                with fitz.open(_fp) as _doc:
                                    for _i, _pg in enumerate(_doc):
                                        _pix = _pg.get_pixmap(dpi=160)
                                        st.image(_pix.tobytes("png"), caption=f"{_fp.name} (p. {_i + 1})", use_container_width=True)
                            except Exception:
                                st.info(f"Aperçu indisponible pour {_fp.name} (installez `pymupdf`).")
                            st.download_button(
                                label=f"⬇️ Télécharger {_fp.name}",
                                data=_fp.read_bytes(),
                                file_name=_fp.name,
                                mime="application/pdf",
                                key=f"dl_pdf_n3_{idx}_{_pc}",
                                use_container_width=True,
                            )

def main() -> None:
    regles = charger_regles()

    # === BARRE LATÉRALE COCKPIT (Paramètres + Amont + Aval) ===
    with st.sidebar:
        st.caption("Version 1.0")
        st.markdown('<div class="cockpit-sec-title">0. Paramètres installation</div>', unsafe_allow_html=True)

        marques_dispo = sorted({r.get('fabricant') for r in regles if r.get('fabricant')}, key=_cle_tri_naturel)
        if st.session_state.get('filtre_marque') in ('Tous', '— Choisir un fabricant —'):
            del st.session_state['filtre_marque']
        if not marques_dispo:
            st.selectbox('Marque / Fabricant', options=['Aucun'], disabled=True, key='filtre_marque')
            marque_choisie = None
        else:
            options_marque = [None] + marques_dispo
            marque_choisie = st.selectbox(
                'Marque / Fabricant *',
                options=options_marque,
                index=0,
                format_func=lambda v: '— Choisir un fabricant —' if v is None else str(v),
                key='filtre_marque',
            )

        tension_choisie = UE_PLACEHOLDER
        ik3_ka = None
        regles_marque = []

        if marque_choisie:
            regles_marque = [r for r in regles if r.get('fabricant') == marque_choisie]
            tensions_dispo = []
            for r in regles_marque:
                t_lbl = _norm_ue_label(r.get('tension_label'))
                if t_lbl and t_lbl not in tensions_dispo:
                    tensions_dispo.append(t_lbl)
            _ue_options = [UE_PLACEHOLDER] + _sort_ue_options(tensions_dispo)

            if st.session_state.get("_last_marque_par_defaut") != marque_choisie:
                st.session_state["_last_marque_par_defaut"] = marque_choisie
                m_low = str(marque_choisie).casefold()
                cibles_ue = (
                    ["380-415 V", "380-415", "≤ 380-415 V CA", "380-415 V CA"]
                    if "schneider" in m_low
                    else ["400-415 V", "400-415", "400-415 V CA"]
                    if "legrand" in m_low
                    else ["400/415 V", "400-415 V", "400/415", "400-415", "400 V"]
                    if ("hager" in m_low or "abb" in m_low)
                    else []
                )
                ue_choisie_def = next((u for u in cibles_ue if u in _ue_options), None)
                if ue_choisie_def is None:
                    mot_cle = (
                        "380-415"
                        if "schneider" in m_low
                        else "400-415"
                        if "legrand" in m_low
                        else "400"
                        if ("hager" in m_low or "abb" in m_low)
                        else ""
                    )
                    if mot_cle:
                        ue_choisie_def = next((u for u in _ue_options if u != UE_PLACEHOLDER and mot_cle in u), None)
                if ue_choisie_def:
                    st.session_state["sel_tension_ue"] = ue_choisie_def
                elif st.session_state.get("sel_tension_ue") not in _ue_options:
                    st.session_state["sel_tension_ue"] = UE_PLACEHOLDER

                options_ik3 = [None] + list(range(1, 101))
                st.session_state["sel_ik3_ka"] = 20 if 20 in options_ik3 else None

            if st.session_state.get("sel_tension_ue") not in _ue_options:
                st.session_state["sel_tension_ue"] = UE_PLACEHOLDER

            tension_choisie = st.selectbox(
                "Tension assignée d'emploi (Ue) *",
                options=_ue_options,
                format_func=lambda v: v if v == UE_PLACEHOLDER else _fmt_ue_affichage(v),
                key='sel_tension_ue',
            )

            options_ik3 = [None] + list(range(1, 101))
            if st.session_state.get("sel_ik3_ka") not in options_ik3:
                st.session_state["sel_ik3_ka"] = None

            ik3_ka = st.selectbox(
                "Ik3 présumé (kA)",
                options=options_ik3,
                format_func=lambda v: "Choisir Ik3..." if v is None else f"{v} kA",
                help="Sélectionnez Ik3 de 1 kA en 1 kA.",
                key="sel_ik3_ka",
            )

    # === ZONE PRINCIPALE : EN-TÊTE ===
    st.title("Calculateur de Filiation BT — Pouvoir de Coupure Renforcé")

    if not regles:
        st.info(
            "Aucune règle chargée dans `filiation_*.json`. "
            "Ajoutez une page via `ajouter_page.py` / `gerer_page.py` puis rechargez."
        )
        return

    if not marque_choisie:
        st.info("Sélectionnez un **fabricant** dans la barre latérale à gauche pour démarrer.")
        return

    if tension_choisie == UE_PLACEHOLDER:
        st.info("Sélectionnez une **Tension assignée d'emploi (Ue)** dans la barre latérale à gauche pour continuer.")
        st.stop()

    regles_filtrees_base = [
        r for r in regles_marque if tension_choisie is None or _norm_ue_label(_norm_ue_label(r.get("tension_label"))) == tension_choisie
    ]

    with st.sidebar:
        mode_3_niveaux = st.checkbox(
            "Vérification 3 niveaux (Bêta)",
            value=False,
            key="chk_mode_3_niveaux",
        )

    if mode_3_niveaux:
        _executer_verification_3_niveaux(regles_marque, tension_defaut=tension_choisie, ik3_ka=ik3_ka)
        return

    # === FILTRES AMONT & AVAL DANS LA BARRE LATÉRALE ===
    with st.sidebar:
        st.markdown('<div class="cockpit-sec-title">1. Disjoncteur Amont</div>', unsafe_allow_html=True)

        gammes_am = sorted(
            {_norm_gamme(r.get("amont", {}).get("gamme")) for r in regles_filtrees_base if _norm_gamme(r.get("amont", {}).get("gamme"))},
            key=_cle_tri_naturel,
        )
        gamme_am = _selectbox_optionnel("Gamme", gammes_am, key="am_gamme")
        pool_am_1 = [
            r for r in regles_filtrees_base if gamme_am is None or _norm_gamme(r.get("amont", {}).get("gamme")) == gamme_am
        ]

        pole_am = None
        poles_am = []
        if gamme_am is not None:
            poles_am = sorted(
                {str(r.get("amont", {}).get("pole") or "").strip() for r in pool_am_1 if str(r.get("amont", {}).get("pole") or "").strip()},
                key=_cle_tri_naturel,
            )
            if len(poles_am) >= 2:
                pole_am = _selectbox_optionnel("Pôles", poles_am, key="am_pole")
            elif len(poles_am) == 1:
                st.selectbox("Pôles", options=poles_am, index=0, disabled=True, key="am_pole_unique")
                pole_am = poles_am[0]

        pool_am_1p = [
            r for r in pool_am_1 if pole_am is None or str(r.get("amont", {}).get("pole") or "").strip() == pole_am
        ]

        perf_am = None
        perfs_am = []
        decl_am = None
        decl_am_opts = []
        if marque_choisie == "Hager":
            if gamme_am is not None and (pole_am is not None or len(poles_am) < 2):
                decl_am_opts = sorted(
                    {_norm_decl_amont(r.get("amont", {}).get("declencheur")) for r in pool_am_1p if _norm_decl_amont(r.get("amont", {}).get("declencheur"))},
                    key=_cle_tri_naturel,
                )
                if len(decl_am_opts) == 1:
                    decl_am = decl_am_opts[0]
                    st.selectbox("Déclencheur", options=[decl_am], index=0, disabled=True, key="am_decl_lock")
                elif len(decl_am_opts) >= 2:
                    decl_am = _selectbox_optionnel("Déclencheur", decl_am_opts, key="am_decl")

            pool_am_2 = [
                r for r in pool_am_1p if decl_am is None or _norm_decl_amont(r.get("amont", {}).get("declencheur")) == decl_am
            ]

            if gamme_am is not None and (pole_am is not None or len(poles_am) < 2):
                perfs_am = sorted({r.get("amont", {}).get("perf") for r in pool_am_2 if r.get("amont", {}).get("perf")}, key=_cle_tri_naturel)
                if len(perfs_am) >= 2:
                    perf_am = _selectbox_optionnel("Niveau de coupure", perfs_am, key="am_perf")

            pool_am_3 = [r for r in pool_am_2 if perf_am is None or r.get("amont", {}).get("perf") == perf_am]
        else:
            if gamme_am is not None and (pole_am is not None or len(poles_am) < 2):
                perfs_am = sorted({r.get("amont", {}).get("perf") for r in pool_am_1p if r.get("amont", {}).get("perf")}, key=_cle_tri_naturel)
                if len(perfs_am) >= 2:
                    perf_am = _selectbox_optionnel("Niveau de coupure", perfs_am, key="am_perf")

            pool_am_2 = [r for r in pool_am_1p if perf_am is None or r.get("amont", {}).get("perf") == perf_am]

            if gamme_am is not None and (perf_am is not None or len(perfs_am) < 2):
                decl_am_opts = sorted(
                    {_norm_decl_amont(r.get("amont", {}).get("declencheur")) for r in pool_am_2 if _norm_decl_amont(r.get("amont", {}).get("declencheur"))},
                    key=_cle_tri_naturel,
                )
                if len(decl_am_opts) >= 2:
                    decl_am = _selectbox_optionnel("Déclencheur", decl_am_opts, key="am_decl")

            pool_am_3 = [
                r for r in pool_am_2 if decl_am is None or _norm_decl_amont(r.get("amont", {}).get("declencheur")) == decl_am
            ]

        courbe_am = None
        courbes_am = sorted(
            {str(r.get("amont", {}).get("courbe")).strip() for r in pool_am_3 if r.get("amont", {}).get("courbe")},
            key=_cle_tri_naturel,
        )
        if marque_choisie in ("Hager", "ABB") and len(courbes_am) == 1:
            courbe_am = courbes_am[0]
            st.selectbox("Courbe", options=[courbe_am], index=0, disabled=True, key="am_courbe_lock")
        elif courbes_am:
            courbe_am = _selectbox_optionnel("Courbe", courbes_am, key="am_courbe")

        pool_am_3b = [
            r for r in pool_am_3 if courbe_am is None or str(r.get("amont", {}).get("courbe")).strip() == courbe_am
        ]

        calibre_am = None
        calibres_am = []
        if gamme_am is not None and (decl_am is not None or len(decl_am_opts) < 2):
            calibres_am = sorted(
                {
                    _fmt_calibre_amont(r.get("amont", {}))
                    for r in pool_am_3b
                    if r.get("amont", {}).get("calibre_label") or r.get("amont", {}).get("calibre_a") is not None
                },
                key=_cle_tri_tranche,
            )
            calibres_am = [x for x in calibres_am if x and x != "—"]
            if len(calibres_am) >= 2:
                calibre_am = _selectbox_optionnel("Calibre (In)", calibres_am, key="am_calibre")
            elif marque_choisie in ("Hager", "ABB") and len(calibres_am) == 1:
                calibre_am = calibres_am[0]
                st.selectbox("Calibre (In)", options=[calibre_am], index=0, disabled=True, key="am_calibre_lock")

        pool_am_4 = [
            r for r in pool_am_3b if calibre_am is None or _fmt_calibre_amont(r.get("amont", {})) == calibre_am
        ]

        reglage_ir = None
        reglages_ir = []
        if gamme_am is not None and (calibre_am is not None or len(calibres_am) < 2):
            reglages_ir = sorted(
                {
                    _norm_ir_label(r["amont"].get("reglage_ir_label") or _fmt_calibre_a(r["amont"].get("reglage_ir_a")))
                    for r in pool_am_4
                    if r.get("amont", {}).get("reglage_ir_label") or r.get("amont", {}).get("reglage_ir_a") is not None
                },
                key=_cle_tri_tranche,
            )
            reglages_ir = [x for x in reglages_ir if x]
            if len(reglages_ir) >= 2:
                reglage_ir = _selectbox_optionnel("Réglage / calibre associé (Ir)", reglages_ir, key="am_ir")

        pool_am_5 = [
            r
            for r in pool_am_4
            if reglage_ir is None
            or _norm_ir_label(r.get("amont", {}).get("reglage_ir_label") or _fmt_calibre_a(r.get("amont", {}).get("reglage_ir_a")))
            == reglage_ir
        ]
        st.caption(f"Icu natif amont : **{_resume_icu_pool(pool_am_5, 'amont', 'icu_ka')}**")
        if gamme_am in ("DPX³ 160", "DPX³ 250"):
            st.caption("Déclencheur : **différentiel ou non différentiel**")

        st.markdown('<div class="cockpit-sec-title aval">2. Disjoncteur Aval</div>', unsafe_allow_html=True)

        afficher_tous_av = st.toggle(
            "Afficher tous les disjoncteurs aval",
            value=False,
            key="av_afficher_tous",
            help="Activé : liste tous les disjoncteurs aval du fabricant (même sans filiation avec l'amont).",
        )
        if afficher_tous_av:
            pool_av_amont = list(regles_filtrees_base)
            if marque_choisie == "Hager":
                vus_av = {
                    (
                        r.get("aval", {}).get("gamme"),
                        r.get("aval", {}).get("perf"),
                        r.get("aval", {}).get("declencheur"),
                    )
                    for r in regles_filtrees_base
                }
                for r in regles_filtrees_base:
                    am = r.get("amont", {})
                    cle = (am.get("gamme"), am.get("perf"), am.get("declencheur"))
                    if cle[0] and cle not in vus_av:
                        vus_av.add(cle)
                        pool_av_amont.append({
                            "fabricant": "Hager",
                            "tension_label": r.get("tension_label"),
                            "amont": {},
                            "aval": {
                                "gamme": am.get("gamme"),
                                "perf": am.get("perf"),
                                "declencheur": am.get("declencheur"),
                                "icu_natif_ka": am.get("icu_ka"),
                            },
                            "pdc_filiation_ka": None,
                        })
        else:
            pool_av_amont = pool_am_5
        gammes_av_base = sorted(
            {_gamme_aval_sans_lettre(r) for r in pool_av_amont if _gamme_aval_sans_lettre(r)},
            key=_cle_tri_naturel,
        )
        gamme_av_base = _selectbox_optionnel("Gamme", gammes_av_base, key="av_gamme_base")

        pool_av_1 = [
            r for r in pool_av_amont if gamme_av_base is None or _gamme_aval_sans_lettre(r) == gamme_av_base
        ]

        pole_av = None
        poles_av = []
        if gamme_av_base is not None:
            poles_av = sorted(
                {str(r.get("aval", {}).get("pole") or "").strip() for r in pool_av_1 if str(r.get("aval", {}).get("pole") or "").strip()},
                key=_cle_tri_naturel,
            )
            if len(poles_av) >= 2:
                pole_av = _selectbox_optionnel("Pôles", poles_av, key="av_pole")
            elif len(poles_av) == 1:
                st.selectbox("Pôles", options=poles_av, index=0, disabled=True, key="av_pole_unique")
                pole_av = poles_av[0]

        pool_av_1p = [
            r for r in pool_av_1 if pole_av is None or str(r.get("aval", {}).get("pole") or "").strip() == pole_av
        ]

        if marque_choisie in ("Hager", "ABB"):
            courbe_av = None
            lettres_av = []
            lettre_av = None
            decl_av = None
            if gamme_av_base is not None and (pole_av is not None or len(poles_av) < 2):
                decls_av = sorted(
                    {
                        str(r.get("aval", {}).get("declencheur") or "").strip()
                        for r in pool_av_1p
                        if str(r.get("aval", {}).get("declencheur") or "").strip()
                    },
                    key=_cle_tri_naturel,
                )
                if len(decls_av) == 1:
                    decl_av = decls_av[0]
                    st.selectbox("Déclencheur", options=[decl_av], index=0, disabled=True, key="av_decl_lock")
                elif len(decls_av) >= 2:
                    decl_av = _selectbox_optionnel("Déclencheur", decls_av, key="av_decl")
                pool_av_1b = [r for r in pool_av_1p if decl_av is None or r.get("aval", {}).get("declencheur") == decl_av]
                if decl_av is not None or not decls_av:
                    lettres_av = sorted(
                        {r.get("aval", {}).get("perf") for r in pool_av_1b if r.get("aval", {}).get("perf")},
                        key=_cle_tri_naturel,
                    )
                    lettre_av = _selectbox_optionnel("Niveau de coupure", lettres_av, key="av_lettre") if lettres_av else None
                    if not lettres_av:
                        courbes_av = sorted(
                            {str(r.get("aval", {}).get("courbe")).strip() for r in pool_av_1b if r.get("aval", {}).get("courbe")},
                            key=_cle_tri_naturel,
                        )
                        if len(courbes_av) == 1:
                            courbe_av = courbes_av[0]
                            st.selectbox("Courbe", options=[courbe_av], index=0, disabled=True, key="av_courbe_lock")
                        elif len(courbes_av) >= 2:
                            courbe_av = _selectbox_optionnel("Courbe", courbes_av, key="av_courbe")
            else:
                pool_av_1b = pool_av_1p

            pool_av_2 = [
                r for r in pool_av_1b
                if (lettre_av is None or r.get("aval", {}).get("perf") == lettre_av)
                and (courbe_av is None or str(r.get("aval", {}).get("courbe")).strip() == courbe_av)
            ]
        else:
            if gamme_av_base is not None and (pole_av is not None or len(poles_av) < 2):
                if marque_choisie == "Legrand":
                    lettres_av = []
                    lettre_av = None
                    courbes_av = sorted(
                        {str(r.get("aval", {}).get("courbe")).strip() for r in pool_av_1p if r.get("aval", {}).get("courbe")},
                        key=_cle_tri_naturel,
                    )
                    courbe_av = _selectbox_optionnel("Courbe", courbes_av, key="av_courbe") if courbes_av else None
                else:
                    courbe_av = None
                    lettres_av = sorted(
                        {r.get("aval", {}).get("perf") for r in pool_av_1p if r.get("aval", {}).get("perf")},
                        key=_cle_tri_naturel,
                    )
                    lettre_av = _selectbox_optionnel("Niveau de coupure", lettres_av, key="av_lettre")
            else:
                lettres_av = []
                lettre_av = None
                courbe_av = None

            pool_av_1b = [
                r
                for r in pool_av_1p
                if (lettre_av is None or r.get("aval", {}).get("perf") == lettre_av)
                and (courbe_av is None or str(r.get("aval", {}).get("courbe")).strip() == courbe_av)
            ]

            if lettre_av is not None or courbe_av is not None or (marque_choisie == "Legrand" and gamme_av_base is not None):
                decls_av = sorted(_options_decl_aval_pertinentes(pool_av_1b), key=_cle_tri_naturel)
                decl_av = _selectbox_optionnel("Déclencheur", decls_av, key="av_decl") if decls_av else None
            else:
                decl_av = None

            pool_av_2 = [r for r in pool_av_1b if decl_av is None or r.get("aval", {}).get("declencheur") == decl_av]

        if lettre_av is not None or courbe_av is not None or (marque_choisie == "Legrand" and gamme_av_base is not None) or (decl_av is not None and not lettres_av) or (marque_choisie == "ABB" and gamme_av_base is not None and not lettres_av and not any(r.get("aval", {}).get("courbe") for r in pool_av_2)):
            _pages_am = {r.get("page_catalogue") for r in pool_am_5 if r.get("page_catalogue")}
            _pool_tranches = (
                [r for r in pool_av_2 if r.get("page_catalogue") in _pages_am] or pool_av_2
                if afficher_tous_av
                else pool_av_2
            )
            tranches_av = sorted(
                {r.get("aval", {}).get("tranche_label") for r in _pool_tranches if r.get("aval", {}).get("tranche_label")},
                key=_cle_tri_tranche,
            )
            if len(tranches_av) >= 2:
                tranche_av = _selectbox_optionnel("Calibre / tranche", tranches_av, key="av_tranche")
            elif len(tranches_av) == 1:
                st.selectbox("Calibre / tranche", options=tranches_av, index=0, disabled=True, key="av_tranche_unique")
                tranche_av = tranches_av[0]
            else:
                tranche_av = None
        else:
            tranche_av = None

        pool_av_3 = [
            r for r in pool_av_2 if tranche_av is None or r.get("aval", {}).get("tranche_label") == tranche_av
        ]
        if gamme_av_base is not None:
            st.caption(f"Icu natif aval : **{_resume_icu_pool(pool_av_3, 'aval', 'icu_natif_ka')}**")

    # === FILTRAGE FINAL DES RÈGLES ===
    resultats: List[dict] = []
    lignes_affichage: List[dict] = []
    pages_candidates: List[str] = []

    for r in regles_filtrees_base:
        am = r.get("amont", {})
        av = r.get("aval", {})
        page_code = r.get("page_catalogue")

        match_am_famille = (gamme_am is None or _norm_gamme(_norm_gamme(am.get("gamme"))) == gamme_am) and (
            perf_am is None or am.get("perf") == perf_am
        )
        match_av_famille = (
            (gamme_av_base is None or _gamme_aval_sans_lettre(r) == gamme_av_base)
            and (lettre_av is None or av.get("perf") == lettre_av)
            and (courbe_av is None or str(av.get("courbe") or "").strip() == courbe_av)
        )
        if page_code and match_am_famille and match_av_famille and page_code not in pages_candidates:
            pages_candidates.append(page_code)

        if gamme_am is not None and _norm_gamme(_norm_gamme(am.get("gamme"))) != gamme_am:
            continue
        if pole_am is not None and str(am.get("pole") or "").strip() != pole_am:
            continue
        if perf_am is not None and am.get("perf") != perf_am:
            continue
        if decl_am is not None and _norm_decl_amont(am.get("declencheur")) != decl_am:
            continue
        if courbe_am is not None and str(am.get("courbe") or "").strip() != courbe_am:
            continue
        if calibre_am is not None and _fmt_calibre_amont(am) != calibre_am:
            continue
        ir_aff = _norm_ir_label(am.get("reglage_ir_label") or _fmt_calibre_a(am.get("reglage_ir_a")))
        if reglage_ir is not None and ir_aff != reglage_ir:
            continue

        if gamme_av_base is not None and _gamme_aval_sans_lettre(r) != gamme_av_base:
            continue
        if pole_av is not None and str(av.get("pole") or "").strip() != pole_av:
            continue
        if lettre_av is not None and av.get("perf") != lettre_av:
            continue
        if courbe_av is not None and str(av.get("courbe") or "").strip() != courbe_av:
            continue
        if decl_av is not None and av.get("declencheur") != decl_av:
            continue
        if tranche_av is not None and av.get("tranche_label") != tranche_av:
            continue

        resultats.append(r)

    # === BANDEAU KPI COCKPIT ===
    pdc_vals = [float(r["pdc_filiation_ka"]) for r in resultats if r.get("pdc_filiation_ka") is not None]
    pdc_max = max(pdc_vals) if pdc_vals else None
    pdc_min = min(pdc_vals) if pdc_vals else None

    if ik3_ka is None:
        ik3_cls, ik3_val, ik3_sub = "neutral", "Non saisi", "Sélectionner Ik3 à gauche"
    elif not pdc_vals:
        _icu_av_vals = [
            float(r.get("aval", {}).get("icu_natif_ka"))
            for r in (pool_av_3 if "pool_av_3" in locals() else [])
            if r.get("aval", {}).get("icu_natif_ka") is not None
        ]
        _icu_am_vals = [
            float(r.get("amont", {}).get("icu_ka"))
            for r in (pool_am_5 if "pool_am_5" in locals() else [])
            if r.get("amont", {}).get("icu_ka") is not None
        ]
        if _icu_av_vals and all(v >= ik3_ka for v in _icu_av_vals):
            _icu_av_min = min(_icu_av_vals)
            _note_am = ""
            if _icu_am_vals and min(_icu_am_vals) < ik3_ka:
                _note_am = f" · Icu amont {_fmt_ka(min(_icu_am_vals))} < {ik3_ka} kA"
            ik3_cls, ik3_val, ik3_sub = (
                "ok",
                "Icu aval OK",
                f"Icu natif aval {_fmt_ka(_icu_av_min)} ≥ {ik3_ka} kA (sans filiation){_note_am}",
            )
        else:
            ik3_cls, ik3_val, ik3_sub = "ko", "Aucune règle", f"Ik3 demandé : {ik3_ka} kA"
    else:
        nb_ok = sum(1 for v in pdc_vals if v >= ik3_ka)
        if nb_ok == len(pdc_vals):
            ik3_cls, ik3_val, ik3_sub = "ok", "Conforme", f"{round(nb_ok / len(pdc_vals) * 100)} % conforme ({nb_ok}/{len(pdc_vals)} · Ik3 = {ik3_ka} kA)"
        elif nb_ok > 0:
            ik3_cls, ik3_val, ik3_sub = "neutral", "Partiel", f"{nb_ok}/{len(pdc_vals)} ≥ {ik3_ka} kA"
        else:
            ik3_cls, ik3_val, ik3_sub = "ko", "Non conforme", f"Max {_fmt_ka(pdc_max)} < {ik3_ka} kA"

    if len(resultats) != 1:
        k1, k2, k3 = st.columns(3, gap="medium")
        with k1:
            st.markdown(
                f'<div class="kpi-card"><div class="kpi-label">Combinaisons trouvées</div>'
                f'<div class="kpi-val">{len(resultats)}</div>'
                f'<div class="kpi-sub">{marque_choisie} · {tension_choisie}</div></div>',
                unsafe_allow_html=True,
            )
        with k2:
            pdc_txt = _fmt_ka(pdc_max) if pdc_max is not None else "—"
            pdc_sub = f"Plage : {_fmt_ka(pdc_min)} à {_fmt_ka(pdc_max)}" if (pdc_min is not None and pdc_min != pdc_max) else "Pouvoir de coupure renforcé"
            st.markdown(
                f'<div class="kpi-card neutral"><div class="kpi-label">PdC Filiation max</div>'
                f'<div class="kpi-val">{pdc_txt}</div>'
                f'<div class="kpi-sub">{pdc_sub}</div></div>',
                unsafe_allow_html=True,
            )
        with k3:
            st.markdown(
                f'<div class="kpi-card {ik3_cls}"><div class="kpi-label">Statut Ik3</div>'
                f'<div class="kpi-val">{ik3_val}</div>'
                f'<div class="kpi-sub">{ik3_sub}</div></div>',
                unsafe_allow_html=True,
            )
    st.divider()
    st.subheader(f"Résultats ({len(resultats)} combinaison(s) trouvée(s))")

    pages_a_afficher: List[str] = []

    if not resultats:
        st.error(
            "❌ **Aucune filiation** pour cette combinaison "
            "(case vide sur la page du catalogue ou combinaison non couverte)."
        )
        _icu_am_ko = [
            float(r.get("amont", {}).get("icu_ka"))
            for r in (pool_am_5 if "pool_am_5" in locals() else [])
            if r.get("amont", {}).get("icu_ka") is not None and ik3_ka is not None and float(r.get("amont", {}).get("icu_ka")) < ik3_ka
        ]
        if _icu_am_ko:
            st.warning(
                f"⚠️ **Icu amont insuffisant** : l'appareil amont a un Icu natif de **{_fmt_ka(min(_icu_am_ko))}**, "
                f"inférieur à l'Ik3 présumé de **{ik3_ka} kA** (à vérifier selon les règles d'installation / filiation)."
            )
        _icu_av_ko = [
            float(r.get("aval", {}).get("icu_natif_ka"))
            for r in (pool_av_3 if "pool_av_3" in locals() else [])
            if r.get("aval", {}).get("icu_natif_ka") is not None and ik3_ka is not None and float(r.get("aval", {}).get("icu_natif_ka")) < ik3_ka
        ]
        if _icu_av_ko:
            st.warning(
                f"⚠️ **Icu aval insuffisant** : l'appareil aval a un Icu natif de **{_fmt_ka(min(_icu_av_ko))}**, "
                f"inférieur à l'Ik3 présumé de **{ik3_ka} kA** (aucune filiation pour compenser)."
            )
        pages_a_afficher = pages_candidates or _lister_pages_disponibles(pool_am_5) or _lister_pages_disponibles(regles_filtrees_base)
    else:

        lignes_affichage: List[Dict[str, str]] = []
        for r in resultats:
            am = r.get("amont", {})
            av = r.get("aval", {})
            pdc_fil = r.get("pdc_filiation_ka")
            page_code = r.get("page_catalogue")
            if page_code and page_code not in pages_a_afficher:
                pages_a_afficher.append(page_code)

            if ik3_ka is None:
                statut_ik3 = "⏳ Saisir Ik3"
            elif pdc_fil is not None and ik3_ka <= float(pdc_fil):
                statut_ik3 = f"✅ OK (≤ {_fmt_num(pdc_fil)} kA)"
            else:
                statut_ik3 = f"❌ Hors PdC ({_fmt_num(pdc_fil)} kA)"

            lignes_affichage.append(
                {
                    "Statut Ik3": statut_ik3,
                    "Page": page_code or "—",
                    "Tension": _norm_ue_label(_norm_ue_label(r.get("tension_label"))) or "—",
                    "Amont": (
                        " ".join(
                            p
                            for p in [
                                (
                                    f"{str(am.get('gamme') or '').strip()} ({str(am.get('declencheur')).strip()})"
                                    if str(am.get("gamme") or "").strip() in ("DPX³ 160", "DPX³ 250")
                                    and am.get("declencheur")
                                    and str(am.get("declencheur")).strip().casefold() != "tous"
                                    else str(am.get("gamme") or "").strip()
                                ),
                                str(am.get("perf") or "").strip(),
                                (
                                    f"({str(am.get('declencheur')).strip()})"
                                    if str(am.get("gamme") or "").strip() not in ("DPX³ 160", "DPX³ 250")
                                    and am.get("declencheur")
                                    and str(am.get("declencheur")).strip().casefold() != "tous"
                                    else ""
                                ),
                            ]
                            if p
                        )
                    ),
                    "Icu amont (kA)": _fmt_num(am.get("icu_ka")),
                    "In amont": _fmt_calibre_amont(am),
                    "Ir / Réglage": _norm_ir_label(am.get("reglage_ir_label") or _fmt_calibre_a(am.get("reglage_ir_a"))),
                    "Gamme aval": (
                        (
                            f"{av.get('gamme', '—')} {av.get('perf')}"
                            if av.get("perf") and not str(av.get("gamme", "")).endswith(str(av.get("perf")))
                            else av.get("gamme", "—")
                        )
                        + (f" ({av['declencheur']})" if av.get("declencheur") and str(av.get("declencheur")).lower() not in ("tous", "toutes") else "")
                    ),
                    "Calibre aval": av.get("tranche_label", "—"),
                    "Icu natif aval (kA)": _fmt_num(av.get("icu_natif_ka")),
                    "PdC filiation (kA)": _fmt_num(pdc_fil),
                }
            )

        
    if (gamme_am in ("iDT40N", "iC60", "C120") or (gamme_am == "iDT40" and perf_am == "N")) and gamme_av_base == "iDT40" and lettre_av == "T":
        st.info("**Notice technique — Filiation 3 niveaux :** Lorsque l'iDT40T est placé au troisième niveau, en aval d'un NSX au premier niveau et d'un iDT40N, iC60 ou C120 au deuxième niveau, son pouvoir de coupure est renforcé de 10 à 20 kA.")
    if (gamme_am == "iC60" and perf_am in ("N", "H")) or (gamme_av_base == "iC60" and lettre_av in ("N", "H")):
        st.info("**Note technique — Reflex iC60N/H :** Filiation Reflex iC60N/H = iC60N/H — Pouvoir de coupure renforcée = 20 kA eff.")
    if resultats:
        _afficher_carte_filiation_visuelle(lignes_affichage, ik3_ka=ik3_ka)
    if len(lignes_affichage) == 1:
        with st.expander("Voir le détail tabulaire", expanded=False):
            st.dataframe(
                lignes_affichage,
                width="stretch",
                hide_index=True,
                column_config={
                    "Amont": st.column_config.TextColumn("Amont", width="medium"),
                },
            )
    else:
        st.dataframe(
            lignes_affichage,
            width="stretch",
            hide_index=True,
            column_config={
                "Amont": st.column_config.TextColumn("Amont", width="medium"),
            },
        )

    # Ouverture / visualisation du PDF de référence (même quand aucune valeur n'existe dans la case)
    if pages_a_afficher:
        st.divider()
        st.subheader("3. Document PDF de référence")
        page_sel = st.selectbox(
            "Page catalogue à consulter",
            options=pages_a_afficher,
            key="pdf_page_sel",
        )
        pdf_path = _trouver_pdf_page(page_sel)
        if pdf_path is None:
            st.info(f"Aucun fichier PDF trouvé dans `pages_pdf/` pour la page **{page_sel}**.")
        else:
            _paires_double_page = {
                "Hager_142": ("Hager_142", "Hager_143"),
                "Hager_143": ("Hager_142", "Hager_143"),
                "Hager_144": ("Hager_144", "Hager_145"),
                "Hager_145": ("Hager_144", "Hager_145"),
                "Hager_146": ("Hager_146", "Hager_147"),
                "Hager_147": ("Hager_146", "Hager_147"),
            }
            _paire = _paires_double_page.get(str(page_sel or "").strip())
            _pdf_g = _trouver_pdf_page(_paire[0], "Hager") if _paire else None
            _pdf_d = _trouver_pdf_page(_paire[1], "Hager") if _paire else None

            if _pdf_g and _pdf_d:
                afficher_pdf = st.checkbox(
                    f"Afficher la double page intégrée ({_pdf_g.name} + {_pdf_d.name})",
                    value=False,
                    key="chk_afficher_pdf",
                )
                if afficher_pdf:
                    col_g, col_d = st.columns(2)
                    with col_g:
                        st.caption(f"Page gauche : **{_pdf_g.name}**")
                        _afficher_pdf_integre(_pdf_g)
                    with col_d:
                        st.caption(f"Page droite : **{_pdf_d.name}**")
                        _afficher_pdf_integre(_pdf_d)
                else:
                    c_dl1, c_dl2 = st.columns(2)
                    with c_dl1:
                        st.download_button(
                            label=f"Ouvrir / télécharger {_pdf_g.name}",
                            data=_pdf_g.read_bytes(),
                            file_name=_pdf_g.name,
                            mime="application/pdf",
                            key="btn_dl_pdf_g",
                        )
                    with c_dl2:
                        st.download_button(
                            label=f"Ouvrir / télécharger {_pdf_d.name}",
                            data=_pdf_d.read_bytes(),
                            file_name=_pdf_d.name,
                            mime="application/pdf",
                            key="btn_dl_pdf_d",
                        )
            else:
                afficher_pdf = st.checkbox(
                    f"Afficher le PDF intégré ({pdf_path.name})",
                    value=False,
                    key="chk_afficher_pdf",
                )
                if afficher_pdf:
                    _afficher_pdf_integre(pdf_path)
                else:
                    st.download_button(
                        label=f"Ouvrir / télécharger {pdf_path.name}",
                        data=pdf_path.read_bytes(),
                        file_name=pdf_path.name,
                        mime="application/pdf",
                        key="btn_dl_pdf_rapide",
                    )


if __name__ == "__main__":
    main()
