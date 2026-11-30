#!/usr/bin/env bash
set -euo pipefail

DOSSIER="/Users/sylvaingraber/Documents/Dossier technique électrique"
cd "$DOSSIER"

echo "=== 1. Vérification des fichiers essentiels ==="
for f in "app.py" "filiation_schneider.json" "filiation_legrand.json"; do
  if [[ -f "$f" ]]; then
    echo "  [OK] $f ($(du -h "$f" | cut -f1))"
  else
    echo "  [MANQUANT] $f"
  fi
done

echo ""
echo "=== 2. Recherche des fichiers volumineux (> 50 Mo) ==="
find . -maxdepth 3 -not -path '*/.*' -not -path './.venv*' -not -path './backups*' -type f -size +50M -exec du -h {} + || true

echo ""
echo "=== 3. Génération de requirements.txt ==="
if [[ -x ".venv/bin/python" ]]; then
  .venv/bin/python - <<'PY'
import importlib.metadata as md
from pathlib import Path

# Paquets utiles typiques pour app.py (Streamlit + éventuels imports)
candidats = ["streamlit", "pandas", "numpy", "pypdf", "pdfplumber", "pymupdf", "fitz", "openpyxl"]
installes = {dist.metadata["Name"].lower(): dist.version for dist in md.distributions() if dist.metadata.get("Name")}

lignes = []
for pkg in candidats:
    key = pkg.lower()
    if key in installes and pkg != "fitz":
        lignes.append(f"{pkg}=={installes[key]}")

if not lignes:
    lignes = ["streamlit"]

Path("requirements.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
print("  requirements.txt généré :")
for l in lignes:
    print("   -", l)
PY
else
  echo "streamlit" > requirements.txt
  echo "  requirements.txt créé avec streamlit"
fi

echo ""
echo "=== 4. Création / mise à jour de .gitignore ==="
cat <<'GITIGNORE' > .gitignore
.venv/
venv/
__pycache__/
*.py[cod]
*.egg-info/
.DS_Store
backups/
*.bak
.streamlit/secrets.toml
GITIGNORE
echo "  [OK] .gitignore à jour"

echo ""
echo "=== 5. Initialisation Git & commit local ==="
if [[ ! -d ".git" ]]; then
  git init
  git branch -M main
fi

git add -A
if git diff --cached --quiet; then
  echo "  Aucun changement à committer."
else
  git commit -m "Préparation déploiement Streamlit Community Cloud"
  echo "  [OK] Commit effectué sur la branche main"
fi

echo ""
echo "=== 6. Étapes suivantes pour share.streamlit.io ==="
if git remote get-url origin >/dev/null 2>&1; then
  echo "Remote 'origin' détecté : $(git remote get-url origin)"
  echo "Pour pousser :"
  echo "  git push -u origin main"
else
  echo "Aucun remote 'origin' configuré."
  if command -v gh >/dev/null 2>&1; then
    echo "Tu as GitHub CLI ('gh'). Tu peux créer et pousser le dépôt en une commande :"
    echo "  gh repo create filiation-bt-streamlit --private --source=. --remote=origin --push"
  else
    echo "1. Crée un dépôt sur https://github.com/new (ex: filiation-bt-streamlit)"
    echo "2. Puis lance :"
    echo "   git remote add origin https://github.com/<TON_COMPTE>/filiation-bt-streamlit.git"
    echo "   git push -u origin main"
  fi
fi
echo "3. Va sur https://share.streamlit.io -> 'Create app' -> sélectionne ton dépôt, branche 'main' et fichier 'app.py' -> 'Deploy'."
