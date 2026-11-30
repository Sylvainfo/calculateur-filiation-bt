import re
import base64
import json
from pathlib import Path
from typing import Dict, List, Optional, Union
import streamlit as st

UE_PLACEHOLDER = "— Choisir une tension (Ue) —"


# === CARTE VISUELLE FILIATION ===
def _afficher_carte_filiation_visuelle(resultats, ik3_ka=None):
    """Affiche un résumé compact en 3 colonnes lorsqu'une combinaison unique matche."""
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
    icu_am_f = _to_float(row.get("Icu amont (kA)"))
    aval_gamme = str(row.get("Gamme aval", "")).strip() or "—"
    aval_cal = str(row.get("Calibre aval", "")).strip()
    icu_av_f = _to_float(row.get("Icu natif aval (kA)"))
    pdc_f = _to_float(row.get("PdC filiation (kA)"))
    page = str(row.get("Page", "")).strip()

    if ik3_ka is None:
        for k in ("Statut Ik3", "statut_ik3"):
            st_val = str(row.get(k, "") or "")
            if "ik3 =" in st_val.lower():
                try:
                    after_eq = st_val.lower().split("ik3 =", 1)[1]
                    ik3_ka = _to_float(after_eq.split("ka", 1)[0])
                except Exception:
                    pass

    aval_label = f"{aval_gamme} ({aval_cal})" if aval_cal and aval_cal != "—" else aval_gamme
    pdc_txt = f"{pdc_f:g} kA" if pdc_f is not None else "—"
    gain_txt = (
        f"+{(pdc_f - icu_av_f):g} kA vs natif"
        if (pdc_f is not None and icu_av_f is not None and pdc_f > icu_av_f)
        else (f"Icu natif {icu_av_f:g} kA" if icu_av_f is not None else "")
    )

    with st.container(border=True):
        c_am, c_mid, c_av = st.columns([1.1, 1.3, 1.1])

        with c_am:
            st.caption("AMONT")
            st.markdown(f"**{amont}**")
            if icu_am_f is not None:
                st.caption(f"Icu natif : {icu_am_f:g} kA")

        with c_mid:
            titre_fil = f"FILIATION · {page}" if page else "FILIATION"
            st.caption(titre_fil)
            st.markdown(f"### {pdc_txt}")
            if gain_txt:
                st.caption(gain_txt)
            if pdc_f is not None and ik3_ka is not None:
                if pdc_f >= float(ik3_ka):
                    st.badge(f"OK pour Ik3 = {float(ik3_ka):g} kA", color="green")
                else:
                    st.badge(f"Hors PdC pour Ik3 = {float(ik3_ka):g} kA", color="red")

        with c_av:
            st.caption("AVAL")
            st.markdown(f"**{aval_label}**")
            if icu_av_f is not None:
                st.caption(f"Icu natif : {icu_av_f:g} kA")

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
    layout="wide",
)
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
    for d in [BASE_DIR / "Schneider" / "pages_pdf", BASE_DIR / "Legrand" / "pages_pdf", BASE_DIR / "pages_pdf"]:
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


def main() -> None:
    st.title("Calculateur de Filiation BT — Pouvoir de Coupure Renforcé")

    regles = charger_regles()

    # 1. Marque, tension du réseau (Ue) et courant de court-circuit présumé (Ik3)
    col_marque, col_u, col_ik3 = st.columns([1, 1, 1], gap="large")

    with col_marque:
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

    if not marque_choisie:
        _c_fab, _, _ = st.columns(3)
        with _c_fab:
            st.info('Veuillez sélectionner un **fabricant** pour afficher les tensions, disjoncteurs et règles de filiation.')
        return

    regles_marque = [r for r in regles if r.get('fabricant') == marque_choisie]

    with col_u:
        tensions_dispo = []
        for r in regles_marque:
            t_lbl = _norm_ue_label(r.get('tension_label'))
            if t_lbl and t_lbl not in tensions_dispo:
                tensions_dispo.append(t_lbl)
        _ue_options = [UE_PLACEHOLDER] + _sort_ue_options(tensions_dispo)
        tension_choisie = st.selectbox(
            "Tension assignée d'emploi (Ue) *",
            options=_ue_options,
            index=0,
            key='sel_tension_ue',
        )
        if tension_choisie == UE_PLACEHOLDER:
            st.info("Sélectionnez une **Tension assignée d'emploi (Ue)** pour continuer.")
            st.stop()

    with col_ik3:
        options_ik3 = [None] + list(range(1, 101))
        ik3_ka = st.selectbox(
            "Ik3 (en kA)",
            options=options_ik3,
            index=0,
            format_func=lambda v: "Choisir Ik3..." if v is None else f"{v} kA",
            help="Sélectionnez Ik3 de 1 kA en 1 kA à la souris.",
            key="sel_ik3_ka",
        )

    if not regles:
        st.info(
            "Aucune règle chargée dans `filiation_*.json`. "
            "Ajoutez une page via `ajouter_page.py` / `gerer_page.py` puis rechargez."
        )
        return

    regles_filtrees_base = [
        r for r in regles_marque if tension_choisie is None or _norm_ue_label(_norm_ue_label(r.get("tension_label"))) == tension_choisie
    ]

    st.divider()

    # 2. Blocs séparés : Disjoncteur Amont / Disjoncteur Aval
    col_amont, col_aval = st.columns(2, gap="large")

    with col_amont:
        st.subheader("1. Disjoncteur Amont")

        gammes_am = sorted({_norm_gamme(r.get("amont", {}).get("gamme")) for r in regles_filtrees_base if _norm_gamme(r.get("amont", {}).get("gamme"))}, key=_cle_tri_naturel)
        gamme_am = _selectbox_optionnel("Gamme amont", gammes_am, key="am_gamme")
        pool_am_1 = [
            r for r in regles_filtrees_base if gamme_am is None or _norm_gamme(r.get("amont", {}).get("gamme")) == gamme_am
        ]

        perf_am = None
        perfs_am = []
        if gamme_am is not None:
            perfs_am = sorted({r.get("amont", {}).get("perf") for r in pool_am_1 if r.get("amont", {}).get("perf")}, key=_cle_tri_naturel)
            if len(perfs_am) >= 2:
                perf_am = _selectbox_optionnel("Niveau de coupure amont", perfs_am, key="am_perf")

        pool_am_2 = [r for r in pool_am_1 if perf_am is None or r.get("amont", {}).get("perf") == perf_am]

        decl_am = None
        decl_am_opts = []
        if gamme_am is not None and (perf_am is not None or len(perfs_am) < 2):
            decl_am_opts = sorted(
                {_norm_decl_amont(r.get("amont", {}).get("declencheur")) for r in pool_am_2 if _norm_decl_amont(r.get("amont", {}).get("declencheur"))},
                key=_cle_tri_naturel,
            )
            if len(decl_am_opts) >= 2:
                decl_am = _selectbox_optionnel("Déclencheur amont", decl_am_opts, key="am_decl")

        pool_am_3 = [
            r
            for r in pool_am_2
            if decl_am is None or _norm_decl_amont(r.get("amont", {}).get("declencheur")) == decl_am
        ]

        courbe_am = None
        courbes_am = sorted(
            {
                str(r.get("amont", {}).get("courbe")).strip()
                for r in pool_am_3
                if r.get("amont", {}).get("courbe")
            },
            key=_cle_tri_naturel,
        )
        if courbes_am:
            courbe_am = _selectbox_optionnel("Courbe amont", courbes_am, key="am_courbe")

        pool_am_3b = [
            r
            for r in pool_am_3
            if courbe_am is None or str(r.get("amont", {}).get("courbe")).strip() == courbe_am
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
                calibre_am = _selectbox_optionnel(
                    "Calibre amont (In)", calibres_am, key="am_calibre"
                )

        pool_am_4 = [
            r
            for r in pool_am_3b
            if calibre_am is None or _fmt_calibre_amont(r.get("amont", {})) == calibre_am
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
                reglage_ir = _selectbox_optionnel(
                    "Réglage / calibre associé amont (Ir)", reglages_ir, key="am_ir"
                )

        pool_am_5 = [
            r
            for r in pool_am_4
            if reglage_ir is None
            or _norm_ir_label(r.get("amont", {}).get("reglage_ir_label") or _fmt_calibre_a(r.get("amont", {}).get("reglage_ir_a")))
            == reglage_ir
        ]
        st.caption(f"Pouvoir de coupure natif amont (Icu) : **{_resume_icu_pool(pool_am_5, 'amont', 'icu_ka')}**")
        if gamme_am in ("DPX³ 160", "DPX³ 250"):
            st.caption("Déclencheur : **différentiel ou non différentiel**")

    with col_aval:
        st.subheader("2. Disjoncteur Aval")

        # On borne les propositions aval aux règles compatibles avec l'amont déjà filtré
        pool_av_amont = pool_am_5

        gammes_av_base = sorted(
            {_gamme_aval_sans_lettre(r) for r in pool_av_amont if _gamme_aval_sans_lettre(r)},
            key=_cle_tri_naturel,
        )
        gamme_av_base = _selectbox_optionnel("Gamme aval", gammes_av_base, key="av_gamme_base")

        pool_av_1 = [
            r for r in pool_av_amont if gamme_av_base is None or _gamme_aval_sans_lettre(r) == gamme_av_base
        ]

        if gamme_av_base is not None:
            if marque_choisie == "Legrand":
                lettres_av = []
                lettre_av = None
                courbes_av = sorted(
                    {
                        str(r.get("aval", {}).get("courbe")).strip()
                        for r in pool_av_1
                        if r.get("aval", {}).get("courbe")
                    },
                    key=_cle_tri_naturel,
                )
                courbe_av = (
                    _selectbox_optionnel("Courbe aval", courbes_av, key="av_courbe")
                    if courbes_av
                    else None
                )
            else:
                courbe_av = None
                lettres_av = sorted(
                    {r.get("aval", {}).get("perf") for r in pool_av_1 if r.get("aval", {}).get("perf")},
                    key=_cle_tri_naturel,
                )
                lettre_av = _selectbox_optionnel("Niveau de coupure aval", lettres_av, key="av_lettre")
        else:
            lettres_av = []
            lettre_av = None
            courbe_av = None

        pool_av_1b = [
            r
            for r in pool_av_1
            if (lettre_av is None or r.get("aval", {}).get("perf") == lettre_av)
            and (courbe_av is None or str(r.get("aval", {}).get("courbe")).strip() == courbe_av)
        ]

        if lettre_av is not None or courbe_av is not None or (marque_choisie == "Legrand" and gamme_av_base is not None):
            decls_av = sorted(_options_decl_aval_pertinentes(pool_av_1b), key=_cle_tri_naturel)
            decl_av = _selectbox_optionnel("Déclencheur aval", decls_av, key="av_decl") if decls_av else None
        else:
            decl_av = None

        pool_av_2 = [r for r in pool_av_1b if decl_av is None or r.get("aval", {}).get("declencheur") == decl_av]

        if lettre_av is not None or courbe_av is not None or (marque_choisie == "Legrand" and gamme_av_base is not None) or (decl_av is not None and not lettres_av):
            tranches_av = sorted(
                {r.get("aval", {}).get("tranche_label") for r in pool_av_2 if r.get("aval", {}).get("tranche_label")},
                key=_cle_tri_tranche,
            )
            tranche_av = (
                _selectbox_optionnel("Calibre / tranche aval", tranches_av, key="av_tranche")
                if len(tranches_av) >= 2
                else None
            )
        else:
            tranche_av = None

        pool_av_3 = [
            r for r in pool_av_2 if tranche_av is None or r.get("aval", {}).get("tranche_label") == tranche_av
        ]
        if gamme_av_base is not None:
            st.caption(f"Pouvoir de coupure natif aval (Icu) : **{_resume_icu_pool(pool_av_3, 'aval', 'icu_natif_ka')}**")

    # Filtrage final des règles + pages candidates (même si la case précise est vide)
    resultats: List[dict] = []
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
        if lettre_av is not None and av.get("perf") != lettre_av:
            continue
        if courbe_av is not None and str(av.get("courbe") or "").strip() != courbe_av:
            continue
        if decl_av is not None and av.get("declencheur") != decl_av:
            continue
        if tranche_av is not None and av.get("tranche_label") != tranche_av:
            continue

        resultats.append(r)

    st.divider()
    st.subheader(f"Résultats ({len(resultats)} combinaison(s) trouvée(s))")

    pages_a_afficher: List[str] = []

    if not resultats:
        st.error(
            "❌ **Aucune filiation** pour cette combinaison "
            "(case vide sur la page du catalogue ou combinaison non couverte)."
        )
        pages_a_afficher = pages_candidates or _lister_pages_disponibles(regles_filtrees_base)
    else:
        if ik3_ka is not None:
            nb_ok = sum(
                1
                for r in resultats
                if r.get("pdc_filiation_ka") is not None and ik3_ka <= float(r["pdc_filiation_ka"])
            )
            nb_ko = len(resultats) - nb_ok
            c1, c2, c3 = st.columns(3)
            c1.metric("Combinaisons trouvées", len(resultats))
            c2.metric("Filiation OK (Ik3 ≤ PdC)", nb_ok)
            c3.metric("Hors PdC filiation", nb_ko)

            if nb_ok == len(resultats):
                st.success(f"✅ **Filiation OK** pour Ik3 = {_fmt_num(ik3_ka)} kA sur l'ensemble des lignes affichées.")
            elif nb_ok == 0:
                st.error(f"❌ **Hors PdC filiation** pour Ik3 = {_fmt_num(ik3_ka)} kA.")
            else:
                st.warning(
                    f"⚠️ **Résultat mixte** pour Ik3 = {_fmt_num(ik3_ka)} kA : "
                    f"{nb_ok} OK / {nb_ko} hors PdC filiation."
                )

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
                    "Gamme aval": f"{av.get('gamme', '—')} ({av['declencheur']})" if av.get("declencheur") else av.get("gamme", "—"),
                    "Calibre aval": av.get("tranche_label", "—"),
                    "Icu natif aval (kA)": _fmt_num(av.get("icu_natif_ka")),
                    "PdC filiation (kA)": _fmt_num(pdc_fil),
                }
            )

        
    if (gamme_am in ("iDT40N", "iC60", "C120") or (gamme_am == "iDT40" and perf_am == "N")) and gamme_av_base == "iDT40" and lettre_av == "T":
        st.info("**Notice technique — Filiation 3 niveaux :** Lorsque l'iDT40T est placé au troisième niveau, en aval d'un NSX au premier niveau et d'un iDT40N, iC60 ou C120 au deuxième niveau, son pouvoir de coupure est renforcé de 10 à 20 kA.")
    if (gamme_am == "iC60" and perf_am in ("N", "H")) or (gamme_av_base == "iC60" and lettre_av in ("N", "H")):
        st.info("**Note technique — Reflex iC60N/H :** Filiation Reflex iC60N/H = iC60N/H — Pouvoir de coupure renforcée = 20 kA eff.")
    _afficher_carte_filiation_visuelle(lignes_affichage)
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
