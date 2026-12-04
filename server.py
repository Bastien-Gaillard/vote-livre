#!/usr/bin/env python3
"""Site de vote des couvertures — serveur autonome, sans dépendance (Python 3.8+).

Sert le dossier public/ et enregistre les votes dans votes.json.
Lancement :  python3 server.py            (port 8080)
             PORT=80 python3 server.py    (port 80, en root)
"""
import json, os, re, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ICI = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(ICI, "public")
VOTES = os.path.join(ICI, "votes.json")
PORT = int(os.environ.get("PORT", "8080"))
PAYS = ("NZ", "KR", "JP", "PH")
ID_OK = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
verrou = threading.Lock()


def lire():
    try:
        with open(VOTES, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def ecrire(data):
    tmp = VOTES + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, VOTES)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=PUBLIC, **k)

    def envoyer_json(self, code, obj):
        corps = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/votes":
            with verrou:
                return self.envoyer_json(200, lire())
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/vote":
            return self.envoyer_json(404, {"erreur": "introuvable"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > 20000:
                raise ValueError
            v = json.loads(self.rfile.read(n))
            vid = str(v.get("id", ""))
            if not ID_OK.match(vid):
                raise ValueError
            likes = [str(x) for x in v.get("likes", []) if ID_OK.match(str(x))][:300]
            fav_in = v.get("fav") or {}
            fav = {p: str(fav_in[p]) for p in PAYS if fav_in.get(p) and ID_OK.match(str(fav_in[p]))}
            nom = str(v.get("name", "")).strip()[:40]
        except (ValueError, TypeError, AttributeError):
            return self.envoyer_json(400, {"erreur": "vote invalide"})
        with verrou:
            data = lire()
            data[vid] = {"name": nom, "likes": likes, "fav": fav}
            ecrire(data)
        return self.envoyer_json(200, {"ok": True})

    def log_message(self, fmt, *args):
        pass  # silencieux


if __name__ == "__main__":
    print(f"Site de vote sur http://0.0.0.0:{PORT}  (votes dans {VOTES})")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
