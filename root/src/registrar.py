"""
registrar.py — the roaming clerk's tablet app.

Station holders run the printed checklist and clear the flight to land. The clerk
confirms with this: it re-checks the flight AND runs the global extendability test,
so a flight that is legal but leaves the network unsolvable is refused. That is the
one judgement no station holder can make.

Run:  python3 src/registrar.py           then open http://localhost:8000
      python3 src/registrar.py --reset   start with nothing filed

Cards can be typed either as the badge number PRINTED on the card (A17, C05, F12) or
as the internal id (AC01, CP01, FO01). A runway can be typed as its aerodrome and
designator as printed on the sign (KFOG 09L, KFOG09L, kfog-14, KFOG9L) or as its
internal id (R01).

Filed flights are saved to build/registrar_state.json after every change, so a crash
or restart of the laptop does not lose the room's progress.

STAFF PIN. Because the solution is unique, this app ACCEPTS only flights from the answer
key, so anyone who could reach it could script it to dump the answer. Every page
therefore needs a staff PIN. Set it with  SHIRLEY_PIN=123456 python3 src/registrar.py
or  --pin 123456 ; otherwise a random 6-digit PIN is printed at start-up. Each wrong
PIN costs a 1-second delay for everyone, which makes guessing impractical.
"""
import sys, os, json, re, time, hmac, secrets, http.server, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
from assertions import rebuild
from model import validate
from generate import enumerate_tuples, solve, NOFO
from ortools.sat.python import cp_model

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
STATE = os.path.join(BUILD, "registrar_state.json")
D = json.load(open(os.path.join(BUILD, "game.json") if os.path.exists(os.path.join(BUILD, "game.json")) else os.path.join(BUILD, "deck.json")))   # the game in play
ACS, CAPS, FOS, RWYS = rebuild(D)


def _index(objs, raw):
    """Map both the internal id and the printed badge number to the list index."""
    out = {}
    for i, (o, r) in enumerate(zip(objs, raw)):
        out[o.id] = i
        if r.get("card_no"):
            out[r["card_no"]] = i
    return out


def _norm(x):
    return re.sub(r"[\s\-]", "", x.upper())


AI = _index(ACS, D["aircraft"]); CI = _index(CAPS, D["captains"])
FI = _index(FOS, D["first_officers"])
RI = {r.id: i for i, r in enumerate(RWYS)}
RI.update({_norm(r.ad_id + r.desig): i for i, r in enumerate(RWYS)})
# the same without the designator's leading zero: KFOG4 for runway 04, KFOG9L for 09L
RI.update({_norm(r.ad_id + r.desig.lstrip("0")): i for i, r in enumerate(RWYS)})
T = enumerate_tuples(ACS, CAPS, FOS, RWYS)
FILED = []


def _pin():
    if "--pin" in sys.argv:
        i = sys.argv.index("--pin")
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return os.environ.get("SHIRLEY_PIN") or f"{secrets.randbelow(10**6):06d}"


PIN = _pin()
TOKEN = secrets.token_urlsafe(24)     # cookie value; the PIN itself is never stored
LOGIN = """<!doctype html><meta charset=utf-8><title>SHIRLEY</title>
<style>body{font-family:system-ui;max-width:640px;margin:2rem auto;padding:1rem}
input,button{font-size:1.4rem;padding:.4rem}.no{background:#c00;color:#fff;padding:1rem}</style>
<h1>SHIRLEY</h1>%s<form action=/login method=post><input name=pin type=password
placeholder="staff PIN" autofocus required> <button>ENTER</button></form>"""


def save():
    try:
        json.dump([list(t) for t in FILED], open(STATE, "w"))
    except OSError as e:
        print(f"WARNING: could not save state: {e}")


def load_state():
    if "--reset" in sys.argv or not os.path.exists(STATE):
        return
    FILED[:] = [tuple(t) for t in json.load(open(STATE))]
    print(f"restored {len(FILED)} filed flights from {STATE} (use --reset to clear)")

PAGE = """<!doctype html><meta charset=utf-8><title>SHIRLEY</title>
<style>body{font-family:system-ui;max-width:640px;margin:2rem auto;padding:1rem}
input{font-size:1.4rem;width:7rem;padding:.4rem;text-transform:uppercase}
button{font-size:1.4rem;padding:.5rem 1.5rem}
.ok{background:#0a0;color:#fff;padding:1rem;font-size:1.6rem}
.no{background:#c00;color:#fff;padding:1rem;font-size:1.6rem}
li{font-size:1.1rem}</style>
<h1>SHIRLEY</h1><p><i>Slot Handling, Inbound Runway and Landing Eligibility, Yes/no</i></p>
%s
<form><input name=ac placeholder=A17 required> <input name=rw placeholder="KFOG 09L" required>
<input name=cp placeholder=C05 required> <input name=fo placeholder="F12 / -">
<button>FILE</button></form>
<h3>Filed: %d of 32</h3><ol>%s</ol>
<form action=/recall><input name=ac placeholder=A17 required><button>RECALL</button></form>"""


def extendable(extra=None):
    """True / False, or None when the solver ran out of time without deciding. A
    time-out is NOT a rejection: the flight may well be correct."""
    fixed = list(FILED) + ([extra] if extra else [])
    used_r = {t[1] for t in fixed}; used_c = {t[2] for t in fixed}
    used_f = {t[3] for t in fixed if t[3] != NOFO}; done = {t[0] for t in fixed}
    rest = [t for t in T if t[0] not in done and t[1] not in used_r
            and t[2] not in used_c and (t[3] == NOFO or t[3] not in used_f)]
    if len(done) == len(ACS): return True
    st, sols = solve(rest + fixed, len(ACS), len(RWYS), len(CAPS), len(FOS), limit=1)
    if sols: return True
    if st == cp_model.INFEASIBLE: return False
    return None


def _filed_list():
    return "".join(f"<li>{D['aircraft'][t[0]].get('card_no', ACS[t[0]].id)} "
                   f"{ACS[t[0]].type} &rarr; {RWYS[t[1]].ad_id} "
                   f"{RWYS[t[1]].desig}</li>" for t in FILED)


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, body, cookie=None):
        body = body.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html")
        if cookie:
            self.send_header("Set-Cookie", f"shirley={cookie}; HttpOnly; SameSite=Strict; Path=/")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def _authed(self):
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "shirley" and hmac.compare_digest(v, TOKEN):
                return True
        return False

    def do_POST(self):
        """Only /login is a POST, so the PIN never appears in a URL or browser history."""
        if urllib.parse.urlparse(self.path).path != "/login":
            return self._send(LOGIN % "")
        n = min(int(self.headers.get("Content-Length", 0) or 0), 4096)
        form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
        pin = form.get("pin", [""])[0].strip()
        if hmac.compare_digest(pin.encode(), PIN.encode()):
            return self._send(PAGE % ("", len(FILED), _filed_list()), cookie=TOKEN)
        time.sleep(1)
        return self._send(LOGIN % "<div class=no>WRONG PIN</div>")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if not self._authed():
            return self._send(LOGIN % "")
        q = {k: v[0].strip().upper() for k, v in urllib.parse.parse_qs(u.query).items()}
        if "rw" in q:
            q["rw"] = _norm(q["rw"])
        msg = ""
        if u.path == "/recall" and q.get("ac") in AI:
            before = len(FILED); FILED[:] = [t for t in FILED if t[0] != AI[q["ac"]]]
            msg = f"<div class=ok>RECALLED</div>" if len(FILED) < before else ""
            save()
        elif q.get("ac"):
            try:
                a, r, c = AI[q["ac"]], RI[q["rw"]], CI[q["cp"]]
                f = NOFO if q.get("fo", "-") in ("-", "") else FI[q["fo"]]
            except KeyError:
                msg = "<div class=no>UNKNOWN CARD</div>"
            else:
                fo = None if f == NOFO else FOS[f]
                used = any(t[0] == a or t[1] == r or t[2] == c or (f != NOFO and t[3] == f)
                           for t in FILED)
                if used: msg = "<div class=no>REJECTED</div>"
                elif validate(ACS[a], RWYS[r], CAPS[c], fo): msg = "<div class=no>REJECTED</div>"
                else:
                    ext = extendable((a, r, c, f))
                    if ext is None:
                        msg = ("<div class=no>NOT DECIDED &mdash; the check timed out. "
                               "Nothing was filed. Try again.</div>")
                    elif not ext:
                        msg = "<div class=no>REJECTED</div>"
                    else:
                        FILED.append((a, r, c, f)); save()
                        msg = "<div class=ok>ACCEPTED</div>"
        self._send(PAGE % (msg, len(FILED), _filed_list()))


if __name__ == "__main__":
    load_state()
    print("SHIRLEY on http://localhost:8000")
    print(f"staff PIN: {PIN}" + ("" if ("--pin" in sys.argv or os.environ.get("SHIRLEY_PIN"))
                                 else "   (random; set SHIRLEY_PIN or --pin to choose one)"))
    http.server.HTTPServer(("", 8000), H).serve_forever()
