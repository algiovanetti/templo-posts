"""Publica no Instagram o carrossel agendado para hoje (fila/AAAA-MM-DD/).
Roda no GitHub Actions. Requer o secret IG_TOKEN e o repositório público."""
import os, sys, json, time, datetime, urllib.request, urllib.parse, pathlib

API = "https://graph.instagram.com/v23.0"
TOKEN = os.environ["IG_TOKEN"]
TIPO = os.environ.get("TIPO") or "feed"
REPO = os.environ["GITHUB_REPOSITORY"]
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
RAW = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}"

def call(method, path, **params):
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Erro da API em {path}: {e.read().decode()}")

def wait_ready(cid):
    for _ in range(30):
        st = call("GET", cid, fields="status_code").get("status_code")
        if st == "FINISHED": return
        if st == "ERROR": sys.exit(f"Container {cid} com erro")
        time.sleep(5)
    sys.exit(f"Container {cid} não ficou pronto")

def main():
    if os.environ.get("DATA") == "teste":
        me = call("GET", "me", fields="user_id,username")
        print("Token OK. Conta:", me.get("username")); return
    hoje = os.environ.get("DATA") or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date().isoformat()
    pasta = pathlib.Path("fila") / hoje
    if not pasta.is_dir():
        print(f"Nada agendado para {hoje}."); return
    if TIPO == "story":
        return publicar_stories(pasta)
    if (pasta / "publicado.json").exists():
        print("Já publicado."); return
    if (pasta / "reel.mp4").exists():
        return publicar_reel(pasta)
    slides = sorted(pasta.glob("slide-*.jpg"), key=lambda p: int(p.stem.split("-")[1]))
    legenda = (pasta / "legenda.txt").read_text(encoding="utf-8").strip()
    me = call("GET", "me", fields="user_id,username")
    uid = me["user_id"]
    print("Conta:", me.get("username"))
    if len(slides) == 1:
        c = call("POST", f"{uid}/media", image_url=f"{RAW}/{slides[0].as_posix()}", caption=legenda)["id"]
    else:
        filhos = []
        for s in slides[:10]:
            cid = call("POST", f"{uid}/media", image_url=f"{RAW}/{s.as_posix()}", is_carousel_item="true")["id"]
            wait_ready(cid); filhos.append(cid)
        c = call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(filhos), caption=legenda)["id"]
    wait_ready(c)
    pub = call("POST", f"{uid}/media_publish", creation_id=c)
    (pasta / "publicado.json").write_text(json.dumps({"media_id": pub["id"], "em": datetime.datetime.utcnow().isoformat()+"Z"}))
    print("Publicado:", pub["id"])

def wait_ready_video(cid):
    for _ in range(60):
        st = call("GET", cid, fields="status_code,status").get("status_code")
        if st == "FINISHED": return
        if st == "ERROR": sys.exit(f"Reel {cid} com erro: {call('GET', cid, fields='status')}")
        time.sleep(10)
    sys.exit(f"Reel {cid} não ficou pronto")

def publicar_reel(pasta):
    legenda = (pasta / "legenda.txt").read_text(encoding="utf-8").strip()
    uid = call("GET", "me", fields="user_id")["user_id"]
    params = dict(media_type="REELS", video_url=f"{RAW}/{(pasta / 'reel.mp4').as_posix()}", caption=legenda, share_to_feed="true")
    if (pasta / "capa.jpg").exists():
        params["cover_url"] = f"{RAW}/{(pasta / 'capa.jpg').as_posix()}"
    c = call("POST", f"{uid}/media", **params)["id"]
    wait_ready_video(c)
    pub = call("POST", f"{uid}/media_publish", creation_id=c)
    (pasta / "publicado.json").write_text(json.dumps({"media_id": pub["id"], "tipo": "reel", "em": datetime.datetime.utcnow().isoformat()+"Z"}))
    print("Reel publicado:", pub["id"])

def publicar_stories(pasta):
    marca = pasta / "stories-publicados.json"
    if marca.exists():
        print("Stories já publicados."); return
    stories = sorted(list(pasta.glob("story-*.jpg")) + list(pasta.glob("story-*.mp4")), key=lambda p: int(p.stem.split("-")[1]))
    if not stories:
        print("Nenhum story para hoje."); return
    uid = call("GET", "me", fields="user_id")["user_id"]
    ids = []
    for s in stories:
        if s.suffix == ".mp4":
            c = call("POST", f"{uid}/media", video_url=f"{RAW}/{s.as_posix()}", media_type="STORIES")["id"]
            wait_ready_video(c)
        else:
            c = call("POST", f"{uid}/media", image_url=f"{RAW}/{s.as_posix()}", media_type="STORIES")["id"]
            wait_ready(c)
        ids.append(call("POST", f"{uid}/media_publish", creation_id=c)["id"])
    marca.write_text(json.dumps({"media_ids": ids, "em": datetime.datetime.utcnow().isoformat()+"Z"}))
    print("Stories publicados:", ids)

if __name__ == "__main__":
    main()
