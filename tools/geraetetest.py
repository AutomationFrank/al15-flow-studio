#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AL15 Hybrid (Prototyp) - Geraetetest: Flows auf den AL15 deployen und messen

    python geraetetest.py --host 192.168.0.10 --flows flows.json --seconds 60 --label bus

1. Liest die aktiven Flows aus Node-RED (Admin-API, https://<host>:1880) und deployt die neuen
   Flows komplett. Erhalten bleibt nur 'global-config' (globale Umgebungsvariablen inkl.
   Credentials) - wie "Auf AL15 uebertragen" im Flow Builder.
2. Misst <seconds> lang:
   - global.AL15 aus Node-RED (Context-API): Werte je Port, quality, Alter der Zeitstempel,
     Poll-Diagnose (period, eff, rtt, ok, err, events, lastError)
   - Antwortzeit des IoT-Core vom PC aus (getdatamulti, 1 Adresse, alle 0,5 s) als Lastindikator
3. Schreibt messung_<label>.json neben dieses Skript und eine Zusammenfassung auf die Konsole.

Nur Python-Standardbibliothek. Keine Zugangsdaten noetig, solange Node-RED ohne adminAuth laeuft.
"""
import argparse
import json
import os
import ssl
import statistics
import threading
import time
import urllib.error
import urllib.request

CTX = ssl._create_unverified_context()


def call(url, data=None, headers=None, method=None, timeout=15):
    h = {"Accept": "application/json"}
    h.update(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, body, h, method=method)
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        txt = r.read().decode("utf-8")
        return json.loads(txt) if txt else None


def deploy(nr, flows):
    cur = call(nr + "/flows", headers={"Node-RED-API-Version": "v2"})
    keep = [n for n in cur["flows"] if n.get("type") == "global-config"]
    ids = set(n["id"] for n in keep)
    new = [n for n in flows if n.get("type") != "global-config" and n.get("id") not in ids] + keep
    call(nr + "/flows", {"flows": new, "rev": cur["rev"]},
         {"Node-RED-API-Version": "v2", "Node-RED-Deployment-Type": "full"}, "POST")
    return len(new), len(keep)


def global_al15(nr, key="AL15"):
    r = call(nr + "/context/global/" + key)
    r = r or {}
    m = r.get("memory") if "memory" in r else r
    try:
        return json.loads(m.get("msg") or "null")
    except ValueError:
        return None


def summarize(al15, _pc_ms=None):
    """Alter relativ zur Geraetezeit: juengster Zeitstempel in global.AL15 (Uhr des AL15 kann falsch gehen)."""
    vals, ages, bad = 0, [], []
    tss = [int(e["ts"]) for k, v in (al15 or {}).items() if k.startswith("Port") and isinstance(v, dict)
           for e in (v.get("in") or {}).values() if e.get("ts")]
    tss += [int(s["lastTs"]) for s in ((al15 or {}).get("poll") or {}).values() if s.get("lastTs")]
    now_ms = max(tss) if tss else 0
    for k, v in (al15 or {}).items():
        if not (k.startswith("Port") and isinstance(v, dict)):
            continue
        for name, e in (v.get("in") or {}).items():
            vals += 1
            if e.get("quality") != "good":
                bad.append("%s.%s" % (k, name))
            if e.get("ts"):
                ages.append(now_ms - int(e["ts"]))
    poll = {}
    for cls, s in ((al15 or {}).get("poll") or {}).items():
        poll[cls] = {k: s.get(k) for k in ("transport", "period", "eff", "rtt", "rttMax", "ok", "err",
                                          "skipped", "timeouts", "events", "lastError") if s.get(k) is not None}
    def flat(d, depth=0):
        out = {}
        for k, v in (d or {}).items():
            if isinstance(v, dict) and "value" in v:
                out[k] = v.get("value")
            elif isinstance(v, dict) and depth == 0:
                out.update(("%s.%s" % (k, kk), vv) for kk, vv in flat(v, 1).items())
            elif not isinstance(v, (dict, list)):
                out[k] = v
        return out
    return {"values": vals, "bad": bad, "age_ms_max": max(ages) if ages else None,
            "age_ms_median": int(statistics.median(ages)) if ages else None, "poll": poll,
            "logic": flat((al15 or {}).get("Logic")), "calc": flat((al15 or {}).get("CalculatedValues"))}


def device_values(host, adrs):
    """Werte direkt vom IoT-Core (z. B. pdout, das die Logik schreibt)."""
    if not adrs:
        return {}
    r = call("https://%s/" % host, {"code": "request", "cid": 7, "adr": "/getdatamulti",
                                    "data": {"datatosend": adrs}}, timeout=5)
    return {a.split("/")[-1]: (v or {}).get("data") for a, v in ((r or {}).get("data") or {}).items()}


def pages_ok(nr, paths):
    """Dashboard-Seiten abrufen (HTTP-Code je Pfad)."""
    res = {}
    for p in paths:
        try:
            with urllib.request.urlopen(urllib.request.Request(nr + p), context=CTX, timeout=10) as r:
                res[p] = r.status
        except urllib.error.HTTPError as ex:
            res[p] = ex.code
        except Exception as ex:
            res[p] = str(ex)[:40]
    return res


def probe_loop(host, stop, out):
    req = {"code": "request", "cid": 9, "adr": "/getdatamulti",
           "data": {"datatosend": ["/iolinkmaster/port[1]/mode"]}}
    while not stop.is_set():
        t0 = time.time()
        try:
            call("https://%s/" % host, req, timeout=5)
            out.append((time.time() - t0) * 1000)
        except Exception:
            out.append(None)
        stop.wait(max(0, 0.5 - (time.time() - t0)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--flows", required=True)
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--label", default="test")
    ap.add_argument("--nr-port", default="1880")
    ap.add_argument("--no-deploy", action="store_true")
    ap.add_argument("--device-adr", nargs="*", default=[],
                    help="Adressen, die zusaetzlich direkt am IoT-Core gelesen werden (z. B. pdout der Logikziele)")
    ap.add_argument("--pages", nargs="*", default=[],
                    help="Dashboard-Pfade, die am Ende abgerufen werden, z. B. /dashboard/logic")
    a = ap.parse_args()
    nr = "https://%s:%s" % (a.host, a.nr_port)
    if not a.no_deploy:
        with open(a.flows, "r", encoding="utf-8") as fh:
            flows = json.load(fh)
        n, k = deploy(nr, flows)
        print("deployt: %d Nodes (%d global-config behalten)" % (n, k))
    rtts, stop = [], threading.Event()
    th = threading.Thread(target=probe_loop, args=(a.host, stop, rtts), daemon=True)
    th.start()
    samples, t_end = [], time.time() + a.seconds
    while time.time() < t_end:
        time.sleep(5)
        try:
            s = summarize(global_al15(nr), int(time.time() * 1000))
        except Exception as ex:
            s = {"error": str(ex)}
        s["t"] = round(a.seconds - (t_end - time.time()))
        try:
            s["device"] = device_values(a.host, a.device_adr)
        except Exception as ex:
            s["device"] = {"error": str(ex)}
        samples.append(s)
        print("  t=%3ss  Werte %s  bad %s  Alter med/max %s/%s ms  %s" % (
            s["t"], s.get("values"), len(s.get("bad") or []), s.get("age_ms_median"), s.get("age_ms_max"),
            " | ".join("%s ok=%s err=%s rtt=%s ev=%s" % (c, p.get("ok"), p.get("err"), p.get("rtt"), p.get("events"))
                       for c, p in (s.get("poll") or {}).items()) or s.get("error", "")))
        if s.get("logic") or s.get("calc") or s.get("device"):
            print("         Logik %s  Calc %s  Geraet %s" % (s.get("logic"), s.get("calc"), s.get("device")))
    stop.set()
    th.join(2)
    ok = [r for r in rtts if r is not None]
    probe = {"n": len(rtts), "fail": len(rtts) - len(ok),
             "median_ms": round(statistics.median(ok), 1) if ok else None,
             "p95_ms": round(sorted(ok)[int(len(ok) * 0.95) - 1], 1) if len(ok) >= 20 else None,
             "max_ms": round(max(ok), 1) if ok else None}
    print("IoT-Core vom PC: %s" % probe)
    pages = pages_ok(nr, a.pages)
    if pages:
        print("Dashboard-Seiten: %s" % pages)
    res = {"label": a.label, "flows": os.path.basename(a.flows), "seconds": a.seconds,
           "time": time.strftime("%Y-%m-%d %H:%M:%S"), "probe": probe, "pages": pages, "samples": samples}
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "messung_%s.json" % a.label)
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1, ensure_ascii=False)
    print("-> %s" % dst)


if __name__ == "__main__":
    main()
