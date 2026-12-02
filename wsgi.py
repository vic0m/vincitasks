from app import create_app

app = create_app()

if __name__ == "__main__":
    # Serveur de développement uniquement (en production : gunicorn, voir Dockerfile).
    # Écoute locale et sans débogueur Werkzeug, qui permettrait d'exécuter du code à distance.
    app.run(host="127.0.0.1", port=8000, debug=False)
