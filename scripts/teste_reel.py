"""Cria (sem publicar) containers de Reel para testar se o Instagram aceita o link do vídeo."""
import os, json, time, urllib.request, urllib.parse, pathlib, subprocess
API = "https://graph.instagram.com/v23.0"; TOKEN = os.environ["IG_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]; SHA = os.environ["GITHUB_SHA"]
arq = open("pedidos/teste-reel.txt").read().split()[0]
def call(method, path, **p):
    p["access_token"] = TOKEN; data = urllib.parse.urlencode(p)
    req = urllib.request.Request(f"{API}/{path}" + ("?" + data if method == "GET" else ""), data=None if method == "GET" else data.encode(), method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e: return {"erro": e.read().decode()[:400]}
uid = call("GET", "me", fields="user_id")["user_id"]
res = {}
for nome, url in {"jsdelivr": f"https://cdn.jsdelivr.net/gh/{REPO}@{SHA}/{arq}", "raw": f"https://raw.githubusercontent.com/{REPO}/{SHA}/{arq}"}.items():
    head = subprocess.run(["curl", "-sI", url], capture_output=True, text=True).stdout
    ct = [l for l in head.splitlines() if l.lower().startswith("content-type")]
    c = call("POST", f"{uid}/media", media_type="REELS", video_url=url, caption="teste")
    st = None
    if "id" in c:
        for _ in range(30):
            st = call("GET", c["id"], fields="status_code,status"); 
            if st.get("status_code") in ("FINISHED", "ERROR"): break
            time.sleep(10)
    res[nome] = {"url": url, "content_type": ct, "container": c, "status": st}
pathlib.Path("relatorios").mkdir(exist_ok=True)
pathlib.Path("relatorios/teste-reel.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
