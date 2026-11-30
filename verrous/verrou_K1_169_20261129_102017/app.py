import re
import base64
import json
from pathlib import Path
from typing import Dict, List, Optional, Union
import streamlit as st

st.set_page_config(
    page_title="Filiation Disjoncteurs — Multi-marques (2 niveaux)",
    layout="wide",
)

BASE_DIR = Path(__file__).parent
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


def _fmt_ka(val: NumType) -> str:
    if val is None:
        return "—"
    return f"{_fmt_num(val)} kA"


def _gamme_aval_sans_lettre(r: dict) -> str:
    av = r.get("aval", {})
    gamme_brute = (av.get("gamme") or "").strip()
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


def _trouver_pdf_page(page_code: Optional[str]) -> Optional[Path]:
    if not page_code or not DOSSIER_PDF.exists():
        return None
    candidats = [
        DOSSIER_PDF / f"{page_code}.pdf",
        DOSSIER_PDF / f"{page_code.replace('-', '.')}.pdf",
        DOSSIER_PDF / f"{page_code.replace('.', '-')}.pdf",
    ]
    for c in candidats:
        if c.exists() and c.is_file():
            return c
    cible_norm = page_code.lower().replace("-", "").replace(".", "").replace("_", "")
    for f in sorted(DOSSIER_PDF.glob("*.pdf")):
        nom_norm = f.stem.lower().replace("-", "").replace(".", "").replace("_", "")
        if cible_norm and cible_norm in nom_norm:
            return f
    return None


def _lister_pages_disponibles(regles: List[dict]) -> List[str]:
    pages = []
    for r in regles:
        p = r.get("page_catalogue")
        if p and p not in pages:
            pages.append(p)
    if DOSSIER_PDF.exists():
        for f in sorted(DOSSIER_PDF.glob("*.pdf")):
            if f.stem not in pages:
                pages.append(f.stem)
    return pages


def _afficher_pdf_integre(pdf_path: Path, hauteur: int = 720) -> None:
    pdf_bytes = pdf_path.read_bytes()
    b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    html = (
        f'<iframe src="data:application/pdf;base64,{b64}" '
        f'width="100%" height="{hauteur}" style="border: 1px solid #444; border-radius: 6px;"></iframe>'
    )
    st.markdown(html, unsafe_allow_html=True)
    st.download_button(
        label=f"Télécharger / ouvrir {pdf_path.name}",
        data=pdf_bytes,
        file_name=pdf_path.name,
        mime="application/pdf",
        key=f"dl_{pdf_path.name}",
    )


@st.cache_data(show_spinner=False)
def _charger_toutes_bases_cached(signature: tuple) -> List[dict]:
    _ = signature
    toutes_regles: List[dict] = []
    fichiers = sorted(BASE_DIR.glob("filiation_*.json"))
    for fp in fichiers:
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        fab_fichier = (data.get("fabricant") or "Schneider Electric").strip()
        for r in data.get("regles", []):
            regle = dict(r)
            if not regle.get("fabricant"):
                regle["fabricant"] = fab_fichier
            toutes_regles.append(regle)
    return toutes_regles


def charger_regles() -> List[dict]:
    fichiers = sorted(BASE_DIR.glob("filiation_*.json"))
    signature = tuple((f.name, f.stat().st_mtime_ns) for f in fichiers if f.exists())
    return _charger_toutes_bases_cached(signature)


def _selectbox_optionnel(label: str, valeurs: list, fmt_fn=str, key: Optional[str] = None):
    if not valeurs:
        st.selectbox(label, options=["Aucun"], disabled=True, key=key)
        return None
    options = ["Tous"] + valeurs
    choix = st.selectbox(
        label,
        options=options,
        format_func=lambda x: "Tous" if x == "Tous" else fmt_fn(x),
        key=key,
    )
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
    st.title("Vérification de filiation — Amont → Aval")

    regles = charger_regles()

    # 1. Marque, tension du réseau (Ue) et courant de court-circuit présumé (Ik3)
    st.subheader("1. Marque, tension du réseau (Ue) et courant de court-circuit (Ik3)")
    col_marque, col_u, col_ik3 = st.columns([1, 1, 1], gap="large")

    with col_marque:
        marques_dispo = sorted({r.get("fabricant") for r in regles if r.get("fabricant")})
        marque_choisie = _selectbox_optionnel(
            "Marque / Fabricant",
            marques_dispo,
            key="sel_marque",
        )

    regles_marque = [
        r for r in regles if marque_choisie is None or r.get("fabricant") == marque_choisie
    ]

    with col_u:
        tensions_dispo = []
        for r in regles_marque:
            t_lbl = _norm_ue_label(r.get("tension_label"))
            if t_lbl and t_lbl not in tensions_dispo:
                tensions_dispo.append(t_lbl)
        tension_choisie = _selectbox_optionnel(
            "Tension assignée d'emploi (Ue)",
            tensions_dispo,
            key="sel_tension_ue",
        )

    with col_ik3:
        options_ik3 = [None] + list(range(1, 101))
        ik3_ka = st.selectbox(
            "Ik3 (en kA — pas de 1 kA)",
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
        st.subheader("2. Disjoncteur Amont")

        gammes_am = sorted(
            {r.get("amont", {}).get("gamme") for r in regles_filtrees_base if r.get("amont", {}).get("gamme")}
        )
        gamme_am = _selectbox_optionnel("Gamme amont", gammes_am, key="am_gamme")

        pool_am_1 = [
            r for r in regles_filtrees_base if gamme_am is None or r.get("amont", {}).get("gamme") == gamme_am
        ]
        perfs_am = sorted({r.get("amont", {}).get("perf") for r in pool_am_1 if r.get("amont", {}).get("perf")})
        perf_am = _selectbox_optionnel("Performance / coupure amont", perfs_am, key="am_perf")

        pool_am_2 = [r for r in pool_am_1 if perf_am is None or r.get("amont", {}).get("perf") == perf_am]
        decl_am = sorted(
            {r.get("amont", {}).get("declencheur") for r in pool_am_2 if r.get("amont", {}).get("declencheur")}
        )
        decl_am = _selectbox_optionnel("Déclencheur amont", decl_am, key="am_decl")

        pool_am_3 = [r for r in pool_am_2 if decl_am is None or r.get("amont", {}).get("declencheur") == decl_am]
        calibres_am = sorted(
            {
                float(r["amont"]["calibre_a"])
                for r in pool_am_3
                if r.get("amont", {}).get("calibre_a") is not None
            }
        )
        calibre_am = _selectbox_optionnel(
            "Calibre amont (In)", calibres_am, fmt_fn=_fmt_calibre_a, key="am_calibre"
        )

        pool_am_4 = [
            r
            for r in pool_am_3
            if calibre_am is None
            or (r.get("amont", {}).get("calibre_a") is not None and float(r["amont"]["calibre_a"]) == calibre_am)
        ]
        reglages_ir = sorted(
            {
                _norm_ir_label(r["amont"].get("reglage_ir_label") or _fmt_calibre_a(r["amont"].get("reglage_ir_a")))
                for r in pool_am_4
                if r.get("amont", {}).get("reglage_ir_label") or r.get("amont", {}).get("reglage_ir_a") is not None
            },
            key=_cle_tri_tranche,
        )
        reglages_ir = [x for x in reglages_ir if x]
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

    with col_aval:
        st.subheader("3. Disjoncteur Aval")

        # On borne les propositions aval aux règles compatibles avec l'amont déjà filtré
        pool_av_amont = pool_am_5

        gammes_av_base = sorted(
            {_gamme_aval_sans_lettre(r) for r in pool_av_amont if _gamme_aval_sans_lettre(r)}
        )
        gamme_av_base = _selectbox_optionnel("Gamme aval", gammes_av_base, key="av_gamme_base")

        pool_av_1 = [
            r for r in pool_av_amont if gamme_av_base is None or _gamme_aval_sans_lettre(r) == gamme_av_base
        ]
        lettres_av = sorted({r.get("aval", {}).get("perf") for r in pool_av_1 if r.get("aval", {}).get("perf")})
        lettre_av = _selectbox_optionnel("Lettre / performance aval", lettres_av, key="av_lettre")

        pool_av_1b = [r for r in pool_av_1 if lettre_av is None or r.get("aval", {}).get("perf") == lettre_av]
        decls_av = sorted({r.get("aval", {}).get("declencheur") for r in pool_av_1b if r.get("aval", {}).get("declencheur")})
        decl_av = _selectbox_optionnel("Déclencheur aval", decls_av, key="av_decl") if decls_av else None

        pool_av_2 = [r for r in pool_av_1b if decl_av is None or r.get("aval", {}).get("declencheur") == decl_av]
        tranches_av = sorted(
            {r.get("aval", {}).get("tranche_label") for r in pool_av_2 if r.get("aval", {}).get("tranche_label")},
            key=_cle_tri_tranche,
        )
        tranche_av = _selectbox_optionnel("Calibre / tranche aval", tranches_av, key="av_tranche")

        pool_av_3 = [
            r for r in pool_av_2 if tranche_av is None or r.get("aval", {}).get("tranche_label") == tranche_av
        ]
        st.caption(f"Pouvoir de coupure natif aval (Icu) : **{_resume_icu_pool(pool_av_3, 'aval', 'icu_natif_ka')}**")

    # Filtrage final des règles + pages candidates (même si la case précise est vide)
    resultats: List[dict] = []
    pages_candidates: List[str] = []

    for r in regles_filtrees_base:
        am = r.get("amont", {})
        av = r.get("aval", {})
        page_code = r.get("page_catalogue")

        match_am_famille = (gamme_am is None or am.get("gamme") == gamme_am) and (
            perf_am is None or am.get("perf") == perf_am
        )
        match_av_famille = (gamme_av_base is None or _gamme_aval_sans_lettre(r) == gamme_av_base) and (
            lettre_av is None or av.get("perf") == lettre_av
        )
        if page_code and match_am_famille and match_av_famille and page_code not in pages_candidates:
            pages_candidates.append(page_code)

        if gamme_am is not None and am.get("gamme") != gamme_am:
            continue
        if perf_am is not None and am.get("perf") != perf_am:
            continue
        if decl_am is not None and am.get("declencheur") != decl_am:
            continue
        if calibre_am is not None and (am.get("calibre_a") is None or float(am["calibre_a"]) != calibre_am):
            continue
        ir_aff = _norm_ir_label(am.get("reglage_ir_label") or _fmt_calibre_a(am.get("reglage_ir_a")))
        if reglage_ir is not None and ir_aff != reglage_ir:
            continue

        if gamme_av_base is not None and _gamme_aval_sans_lettre(r) != gamme_av_base:
            continue
        if lettre_av is not None and av.get("perf") != lettre_av:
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
                    "Marque": r.get("fabricant", "—"),
                    "Page": page_code or "—",
                    "Tension": _norm_ue_label(_norm_ue_label(r.get("tension_label"))) or "—",
                    "Amont": f"{am.get('gamme', '')} {am.get('perf', '')}".strip(),
                    "Icu amont (kA)": _fmt_num(am.get("icu_ka")),
                    "In amont": _fmt_calibre_a(am.get("calibre_a")),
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
    st.dataframe(lignes_affichage, use_container_width=True, hide_index=True)

    # Ouverture / visualisation du PDF de référence (même quand aucune valeur n'existe dans la case)
    if pages_a_afficher:
        st.divider()
        st.subheader("4. Document PDF de référence")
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
