"""Régénère la documentation de l'API à partir du code : docs/openapi.json et docs/routes_api.txt.

À relancer après tout ajout ou modification de route :
    .venv/bin/python -m app.exporter_doc_api
"""
import json
from pathlib import Path

from app.main import app

DOCS = Path(__file__).resolve().parents[1] / "docs"


def main() -> None:
    spec = app.openapi()
    (DOCS / "openapi.json").write_text(json.dumps(spec, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    lignes = [f"{methode.upper()} {chemin}" for chemin in sorted(spec["paths"]) for methode in spec["paths"][chemin]]
    (DOCS / "routes_api.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(f"{len(lignes)} routes exportées dans {DOCS}/openapi.json et routes_api.txt")


if __name__ == "__main__":
    main()
