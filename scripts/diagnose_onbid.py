"""Time single Onbid requests per phase. Never prints the key or a request URL."""
import collections, http.client, json, os, re, socket, ssl, sys, time, urllib.parse
HOST = os.environ.get("DIAG_HOST", "apis.data.go.kr"); PATH = "/B010003/OnbidRlstListSrvc2/getRlstCltrList2"
KEY = os.environ["ONBID_SERVICE_KEY"].strip()
ALL = "0007,0010,0005,0002,0003,0006,0008,0011,0013"
CASES = [
    ("gateway only (bad key)", dict(key="invalid", page=1, rows=1, div=ALL)),
    ("page 1, 1 row", dict(page=1, rows=1, div=ALL)),
    ("page 1, 10 rows", dict(page=1, rows=10, div=ALL)),
    ("page 1, 100 rows", dict(page=1, rows=100, div=ALL)),
    ("page 20, 100 rows", dict(page=20, rows=100, div=ALL)),
    ("page 40, 100 rows", dict(page=40, rows=100, div=ALL)),
    ("page 1, 100 rows, one type", dict(page=1, rows=100, div="0007")),
    ("page 1, 500 rows", dict(page=1, rows=500, div=ALL)),
]
ROUNDS = 6
def clean(text):
    for k in (KEY, urllib.parse.quote_plus(KEY), urllib.parse.quote(KEY, safe="")): text = text.replace(k, "***")
    return re.sub(r"\s+", " ", re.sub(r"(?i)servicekey=[^&\s<\"']*", "serviceKey=***", text))[:220]
def one(page, rows, div, key=KEY):
    q = urllib.parse.urlencode({"serviceKey": key, "pageNo": page, "numOfRows": rows, "resultType": "json", "prptDivCd": div, "bidDivCd": "0001", "pvctTrgtYn": "N", "dspsMthodCd": "0001"})
    t0 = time.monotonic(); conn_s = None; info = ""
    c = http.client.HTTPSConnection(HOST, timeout=60, context=ssl.create_default_context())
    try:
        c.connect(); conn_s = time.monotonic() - t0; ip = c.sock.getpeername()[0]
        c.request("GET", PATH + "?" + q, headers={"User-Agent": "k3Dmap-onbid-batch/1.0"})
        r = c.getresponse(); first = time.monotonic() - t0; body = r.read(); total = time.monotonic() - t0
        text = body.decode("utf-8", "replace"); out = str(r.status)
        if r.status == 200:
            try:
                p = json.loads(text); b = p.get("response", p).get("body", {}); info = f"totalCount={b.get('totalCount')} bytes={len(body)}" if b else clean(text)
            except ValueError: out = "200-notjson"; info = clean(text)
        else: info = f"server={r.getheader('Server')} via={r.getheader('Via')} body={clean(text)}"
        return out, conn_s, first, total, ip, info
    except (OSError, http.client.HTTPException) as e:
        return type(e).__name__, conn_s, None, time.monotonic() - t0, "-", ""
    finally: c.close()
res = collections.defaultdict(list); seen = set(); start = time.monotonic()
print("addresses:", sorted({a[4][0] for a in socket.getaddrinfo(HOST, 443, socket.AF_INET)}))
for rnd in range(1, ROUNDS + 1):
    for name, kw in CASES:
        if time.monotonic() - start > 33 * 60: break
        out, conn, first, total, ip, info = one(**kw); res[name].append((out, total))
        show = info if (out, name) not in seen or out == "200" else ""; seen.add((out, name))
        print(f"r{rnd} {name:28} {out:20} connect={conn and round(conn, 2)}s total={total:.1f}s ip={ip} {show}", flush=True); time.sleep(1)
print("--- summary")
for name, rows in res.items():
    ok = sorted(t for o, t in rows if o.startswith(("200", "4"))); bad = collections.Counter(o for o, _ in rows if not o.startswith(("200", "4")))
    print(f"{name:28} answered {len(ok)}/{len(rows)}  answer times {[round(t, 1) for t in ok]}  failed {dict(bad)} {[round(t, 1) for o, t in rows if not o.startswith(('200', '4'))]}")
