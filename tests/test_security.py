"""Tests de non-régression de sécurité (TP Jour 3C).

Chaque test échoue sur le code d'origine (commit 01118d6) et passe sur le code corrigé :
si une faille réapparaît, la CI (tests requis sur main) bloque la fusion.
"""

import ast
from pathlib import Path

WSGI = Path(__file__).resolve().parent.parent / "wsgi.py"


# ---------------------------------------------------------------- injection SQL (B608)
def test_recherche_injection_sql_ne_renvoie_rien(client):
    """?q=' OR '1'='1 ne doit renvoyer aucune tâche (avant : toutes les tâches)."""
    client.post("/tasks", json={"title": "Tâche confidentielle"})
    resp = client.get("/tasks/search?q=' OR '1'='1")
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_recherche_apostrophe_ne_provoque_pas_d_erreur(client):
    """Une apostrophe est une donnée, pas du SQL (avant : erreur de syntaxe SQL, 500)."""
    client.post("/tasks", json={"title": "L'audit du RSSI"})
    resp = client.get("/tasks/search?q=L'audit")
    assert resp.status_code == 200
    assert [t["title"] for t in resp.get_json()] == ["L'audit du RSSI"]


# --------------------------------------------------- désérialisation YAML (B506)
def test_import_yaml_refuse_objet_python(client):
    """!!python/object/apply:os.system doit être refusé (400), jamais exécuté."""
    charge = "!!python/object/apply:os.system ['echo VULNERABLE']"
    assert client.post("/tasks/import", data=charge).status_code == 400


def test_import_yaml_refuse_document_non_liste(client):
    assert client.post("/tasks/import", data="titre: pas une liste").status_code == 400


# ----------------------------------------------- serveur de développement (B104, B201)
def _appel_app_run():
    """Retourne les arguments nommés de l'appel app.run(...) de wsgi.py."""
    for noeud in ast.walk(ast.parse(WSGI.read_text(encoding="utf-8"))):
        if (
            isinstance(noeud, ast.Call)
            and isinstance(noeud.func, ast.Attribute)
            and noeud.func.attr == "run"
        ):
            return {k.arg: ast.literal_eval(k.value) for k in noeud.keywords}
    return {}


def test_serveur_dev_sans_debug():
    """Le débogueur Werkzeug permet d'exécuter du code à distance."""
    assert _appel_app_run().get("debug") is not True


def test_serveur_dev_pas_sur_toutes_les_interfaces():
    assert _appel_app_run().get("host", "127.0.0.1") not in ("0.0.0.0", "::")
