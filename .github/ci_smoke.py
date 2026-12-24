import json, os, subprocess, sys, time, urllib.request
os.environ["HUB_PORT"] = "3090"
p = subprocess.Popen([sys.executable, "hub_server.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
base = "http://127.0.0.1:3090"
def get(path):
    with urllib.request.urlopen(base + path, timeout=10) as r:
        return r.status, r.read()
try:
    ok = False
    for _ in range(30):
        try:
            get("/"); ok = True; break
        except Exception:
            if p.poll() is not None: break
            time.sleep(0.5)
    if not ok:
        p.terminate()
        print(p.communicate(timeout=10)[0]); sys.exit("server not ready")
    s, b = get("/"); t = b.decode("utf-8", "replace")
    assert s == 200 and "k-logo.png" in t and ("1GfSE7sTKV5Z5h41fDkWTyVrKtwrzLrqsZ" in t or "Kallubi AI Hub" in t), "index check"
    # Since v1.1 all /api endpoints (except /api/health) require login; do the first-run password setup.
    s, b = get("/api/health"); assert s == 200
    req = urllib.request.Request(base + "/api/auth/setup", data=json.dumps({"password": "CiSmokeTestPass!1"}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        cookie = r.headers.get("Set-Cookie", "").split(";", 1)[0]
    assert cookie, "no session cookie from /api/auth/setup"
    with urllib.request.urlopen(urllib.request.Request(base + "/api/status", headers={"Cookie": cookie}), timeout=10) as r:
        s, b = r.status, r.read()
    assert s == 200
    st = json.loads(b)
    print("STATUS keys:", sorted(st.keys()))
    for k in ("version", "platform", "os", "hardware", "cpu", "gpu", "ram", "memory", "disk", "disks", "system"):
        if k in st: print(k.upper(), "=", json.dumps(st[k], ensure_ascii=False)[:1500])
    s, b = get("/sw.js"); assert s == 200
    s, b = get("/static/k-logo.png"); assert s == 200 and b[:8] == b"\x89PNG\r\n\x1a\n", "png"
    print("SMOKE OK")
finally:
    p.terminate()
    try: p.wait(timeout=10)
    except Exception: p.kill()
