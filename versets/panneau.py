"""Petit panneau web local (http://localhost:8765) : liste des versets détectés,
bouton « Envoyer » pour valider ceux qui attendent, et saisie manuelle d'une référence."""
from __future__ import annotations

import itertools
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlparse

PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Versets détectés</title>
<style>
:root { --fond:#f6f5f2; --carte:#fff; --texte:#1d1d1f; --doux:#6e6e73; --bord:#e2e0da;
        --vert:#1f7a45; --jaune:#9a6a00; --bleu:#2457c5; --rouge:#b3261e; }
@media (prefers-color-scheme: dark) { :root { --fond:#17171a; --carte:#212126; --texte:#f2f2f4;
        --doux:#a1a1aa; --bord:#33333a; --vert:#5fd08f; --jaune:#f0c04a; --bleu:#7aa2ff; --rouge:#ff8a80; } }
* { box-sizing:border-box } body { margin:0; background:var(--fond); color:var(--texte);
  font:15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
main { max-width:760px; margin:0 auto; padding:20px 16px 60px; }
h1 { font-size:20px; margin:0 0 4px } .sous { color:var(--doux); margin:0 0 16px; font-size:13px }
form { display:flex; gap:8px; margin-bottom:18px } input { flex:1; padding:9px 12px; font:inherit;
  border:1px solid var(--bord); border-radius:8px; background:var(--carte); color:var(--texte) }
button { font:inherit; font-weight:600; border:0; border-radius:8px; padding:9px 14px; cursor:pointer;
  background:var(--bleu); color:#fff } button:disabled { opacity:.45; cursor:default }
.carte { background:var(--carte); border:1px solid var(--bord); border-radius:10px; padding:12px 14px;
  margin-bottom:10px; display:flex; gap:12px; align-items:flex-start }
.carte.attente { border-color:var(--jaune); box-shadow:0 0 0 1px var(--jaune) inset }
.corps { flex:1; min-width:0 } .ref { font-weight:700; font-size:16px }
.type { font-size:12px; font-weight:600; margin-left:6px } .cite { color:var(--vert) } .allusion { color:var(--jaune) }
.texte { color:var(--doux); font-size:13px; margin-top:3px } .etat { font-size:12px; margin-top:4px; color:var(--doux) }
.etat.ok { color:var(--vert) } .etat.err { color:var(--rouge) } .vide { color:var(--doux); text-align:center; padding:30px }
</style></head><body><main>
<h1>Versets détectés</h1>
<p class="sous" id="modes"></p>
<form id="manuel"><input id="saisie" placeholder="Taper une référence, ex. Jean 3:16" autocomplete="off">
<button>Envoyer</button></form>
<div id="liste"><p class="vide">En attente de versets…</p></div>
</main><script>
const liste = document.getElementById('liste');
function esc(s){ return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
async function envoyer(id){ await fetch('/envoyer?id=' + id, {method:'POST'}); rafraichir(); }
document.getElementById('manuel').onsubmit = async e => { e.preventDefault();
  const v = document.getElementById('saisie').value.trim(); if (!v) return;
  await fetch('/manuel?ref=' + encodeURIComponent(v), {method:'POST'});
  document.getElementById('saisie').value = ''; rafraichir(); };
async function rafraichir(){
  try {
    const r = await fetch('/etat'); const d = await r.json();
    document.getElementById('modes').textContent = d.modes;
    if (!d.items.length) return;
    liste.innerHTML = d.items.slice().reverse().map(it => {
      const etat = it.statut === 'envoye' ? '<div class="etat ok">✓ Envoyé à ProPresenter</div>'
        : it.statut === 'envoi' ? '<div class="etat">Envoi…</div>'
        : it.statut === 'erreur' ? '<div class="etat err">⚠ ' + esc(it.erreur) + '</div>'
        : it.statut === 'attente' ? '<div class="etat">En attente de validation</div>' : '';
      const bouton = it.statut === 'envoi' ? '' :
        '<button onclick="envoyer(' + it.id + ')">' + (it.statut === 'envoye' ? 'Renvoyer' : 'Envoyer') + '</button>';
      const type = it.type === 'cite' ? '<span class="type cite">📖 cité</span>'
        : it.type === 'allusion' ? '<span class="type allusion">💡 allusion ' + it.score + '</span>'
        : '<span class="type">✍️ manuel</span>';
      return '<div class="carte ' + (it.statut === 'attente' ? 'attente' : '') + '"><div class="corps">'
        + '<div><span class="ref">' + esc(it.ref) + '</span>' + type + ' <span class="texte">' + esc(it.heure) + '</span></div>'
        + '<div class="texte">' + esc(it.texte) + '</div>' + etat + '</div>' + bouton + '</div>';
    }).join('');
  } catch (e) {}
}
setInterval(rafraichir, 1000); rafraichir();
</script></body></html>"""


class Panneau:
    def __init__(self, envoyer: Callable[[dict], None], modes: str, port: int = 8765):
        self.envoyer, self.modes, self.port = envoyer, modes, port
        self.items: list[dict] = []
        self.ouvert = threading.Event()  # la page a été chargée par un navigateur
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    # --- appelé par le programme -------------------------------------------
    def ajouter(self, type_: str, ref: str, texte: str, statut: str, score: str = "", payload=None) -> dict:
        it = {"id": next(self._ids), "type": type_, "ref": ref, "texte": texte, "statut": statut,
              "score": score, "erreur": "", "heure": time.strftime("%H:%M:%S"), "_payload": payload}
        with self._lock:
            self.items.append(it)
            del self.items[:-200]
        return it

    def maj_par_ref(self, ref_tapee: str, ok: bool, detail: str):
        with self._lock:
            for it in reversed(self.items):
                if it["statut"] == "envoi" and it.get("_tape") == ref_tapee:
                    it["statut"] = "envoye" if ok else "erreur"
                    it["erreur"] = "" if ok else detail
                    break

    # --- serveur ----------------------------------------------------------------
    def demarrer(self):
        panneau = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _repondre(self, code, corps, type_="application/json; charset=utf-8"):
                b = corps.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", type_)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                u = urlparse(self.path)
                if u.path == "/":
                    panneau.ouvert.set()
                    return self._repondre(200, PAGE, "text/html; charset=utf-8")
                if u.path == "/etat":
                    with panneau._lock:
                        items = [{k: v for k, v in it.items() if not k.startswith("_")} for it in panneau.items]
                    return self._repondre(200, json.dumps({"modes": panneau.modes, "items": items}))
                self._repondre(404, "{}")

            def do_POST(self):
                u = urlparse(self.path)
                q = parse_qs(u.query)
                if u.path == "/envoyer":
                    i = int(q.get("id", ["0"])[0])
                    with panneau._lock:
                        it = next((x for x in panneau.items if x["id"] == i), None)
                    if it:
                        panneau.envoyer(it)
                    return self._repondre(200, "{}")
                if u.path == "/manuel":
                    ref = q.get("ref", [""])[0].strip()[:60]
                    if ref:
                        it = panneau.ajouter("manuel", ref, "", "attente", payload=ref)
                        panneau.envoyer(it)
                    return self._repondre(200, "{}")
                self._repondre(404, "{}")

        # Si le port est pris (une autre fenêtre du programme tourne encore), on essaie les suivants.
        for port in range(self.port, self.port + 20):
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", port), H)
                break
            except OSError:
                continue
        else:
            raise SystemExit(f"Impossible d'ouvrir le panneau : ports {self.port} à {self.port + 19} occupés.")
        self.port = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return f"http://localhost:{self.port}"
