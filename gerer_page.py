import json
from datetime import date
from pathlib import Path

FICHIER_REGLES = Path(__file__).parent / "filiation_schneider.json"


def charger_base() -> dict:
    if not FICHIER_REGLES.exists():
        return {
            "fabricant": "Schneider Electric",
            "catalogue_ref": "fraed219034fr (09-2026)",
            "pages": {},
            "regles": [],
        }
    base = json.loads(FICHIER_REGLES.read_text(encoding="utf-8"))
    base.setdefault("pages", {})
    base.setdefault("regles", [])
    return base


def sauvegarder_base(base: dict) -> None:
    FICHIER_REGLES.write_text(json.dumps(base, indent=2, ensure_ascii=False), encoding="utf-8")


def verrouiller_page(page_code: str, verrouiller: bool = True, valider: bool = True) -> None:
    base = charger_base()
    etat = base["pages"].setdefault(page_code, {})
    etat["verrouillee"] = verrouiller
    if valider:
        etat["validee"] = True
        etat.setdefault("date_validation", date.today().isoformat())
    sauvegarder_base(base)
    statut = "VERROUILLÉE" if verrouiller else "DÉVERROUILLÉE"
    print(f"Page {page_code} : {statut}.")


def remplacer_regles_page(page_code: str, nouvelles_regles: list[dict], reverrouiller: bool = True) -> None:
    base = charger_base()
    etat = base["pages"].get(page_code, {})
    if etat.get("verrouillee", False):
        raise PermissionError(
            f"La page {page_code} est verrouillée. Déverrouille-la d'abord avec verrouiller_page('{page_code}', verrouiller=False, valider=etat.get('validee', False))."
        )
    base["regles"] = [r for r in base["regles"] if r.get("page_catalogue") != page_code]
    for r in nouvelles_regles:
        r["page_catalogue"] = page_code
        r.setdefault("niveaux", 2)
    base["regles"].extend(nouvelles_regles)
    base["pages"][page_code] = {
        "validee": True,
        "verrouillee": reverrouiller,
        "date_validation": date.today().isoformat(),
    }
    sauvegarder_base(base)
    print(f"Page {page_code} mise à jour ({len(nouvelles_regles)} règle(s)), verrouillée={reverrouiller}.")


def statut_pages() -> None:
    base = charger_base()
    codes = sorted(set(base["pages"].keys()) | {r.get("page_catalogue") for r in base["regles"] if r.get("page_catalogue")})
    for code in codes:
        etat = base["pages"].get(code, {})
        nb = sum(1 for r in base["regles"] if r.get("page_catalogue") == code)
        print(
            f"- {code} : {nb} règle(s) | validée={etat.get('validee', False)} | verrouillée={etat.get('verrouillee', False)}"
        )


if __name__ == "__main__":
    statut_pages()
