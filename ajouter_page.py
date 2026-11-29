from collections import defaultdict
import json
from pathlib import Path

from gerer_page import charger_base, remplacer_regles_page, sauvegarder_base

FICHIER_JSON = Path(__file__).parent / "filiation_schneider.json"


def _normaliser_regle(r: dict) -> dict:
    r2 = dict(r)
    r2["niveaux"] = 2
    r2["intermediaire"] = None

    if isinstance(r2.get("valeurs_ka"), (list, tuple)) and len(r2["valeurs_ka"]) == 2:
        r2["selectivite_renforcee_ka"] = float(r2["valeurs_ka"][0])
        r2["pdc_filiation_ka"] = float(r2["valeurs_ka"][1])
        del r2["valeurs_ka"]

    return r2


def ajouter_regles_2_niveaux(nouvelles_regles: list[dict], reverrouiller: bool = False) -> None:
    normalisees = [_normaliser_regle(r) for r in nouvelles_regles]
    par_page: dict[str, list[dict]] = defaultdict(list)
    sans_page: list[dict] = []

    for r in normalisees:
        page = r.get("page_catalogue")
        if page:
            par_page[str(page)].append(r)
        else:
            sans_page.append(r)

    for page, regles_page in par_page.items():
        remplacer_regles_page(page, regles_page, reverrouiller=reverrouiller)

    if sans_page:
        base = charger_base()
        regles = base.get("regles", [])
        index_par_id = {r["id"]: i for i, r in enumerate(regles)}
        ajoutes = 0
        mis_a_jour = 0
        for r in sans_page:
            rid = r["id"]
            if rid in index_par_id:
                regles[index_par_id[rid]] = r
                mis_a_jour += 1
            else:
                index_par_id[rid] = len(regles)
                regles.append(r)
                ajoutes += 1
        base["regles"] = regles
        sauvegarder_base(base)
        print(f"OK (sans page_catalogue) : {ajoutes} ajoutée(s), {mis_a_jour} mise(s) à jour.")

    base_finale = json.loads(FICHIER_JSON.read_text(encoding="utf-8"))
    print(f"Total base : {len(base_finale.get('regles', []))} règle(s) à 2 niveaux.")
