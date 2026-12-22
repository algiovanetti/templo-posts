"""Coleta métricas do perfil e dos posts recentes e salva em relatorios/."""
import os, json, datetime, urllib.request, urllib.parse, pathlib, time

API = "https://graph.instagram.com/v23.0"
TOKEN = os.environ["IG_TOKEN"]

def get(path, **params):
    params["access_token"] = TOKEN
    url = f"{API}/{path}?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"erro": e.read().decode()[:500]}

out = {"coletado_em": datetime.datetime.utcnow().isoformat() + "Z"}
out["perfil"] = get("me", fields="user_id,username,account_type,followers_count,follows_count,media_count")
agora = int(time.time())
out["conta_diaria"] = {}
for m in ["reach", "follower_count"]:
    out["conta_diaria"][m] = get("me/insights", metric=m, period="day", since=agora - 28*86400, until=agora)
out["conta_total_28d"] = {}
for m in ["reach", "views", "accounts_engaged", "total_interactions", "profile_links_taps", "follows_and_unfollows"]:
    out["conta_total_28d"][m] = get("me/insights", metric=m, period="day", metric_type="total_value", since=agora - 28*86400, until=agora)
out["publico"] = {}
for b in ["age", "gender", "city"]:
    out["publico"][b] = get("me/insights", metric="follower_demographics", period="lifetime", metric_type="total_value", breakdown=b, timeframe="this_month")
midias = get("me/media", fields="id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink", limit=60)
lista = []
for m in midias.get("data", []):
    ins = get(f"{m['id']}/insights", metric="reach,views,saved,shares,total_interactions,likes,comments")
    m["insights"] = {d["name"]: d.get("values", [{}])[0].get("value") for d in ins.get("data", [])} if "data" in ins else ins
    if m.get("media_product_type") == "REELS" and len(lista) < 20:
        extra = get(f"{m['id']}/insights", metric="ig_reels_avg_watch_time,ig_reels_video_view_total_time")
        if "data" in extra: m["insights"].update({d["name"]: d.get("values", [{}])[0].get("value") for d in extra["data"]})
        else: m["insights"]["erro_tempo"] = extra.get("erro")
    m["caption"] = (m.get("caption") or "")[:120]
    lista.append(m)
out["midias"] = lista
# Stories só ficam disponíveis por 24h, por isso a coleta é diária.
sts = get("me/stories", fields="id,media_type,timestamp")
out["stories"] = []
for st in sts.get("data", []):
    ins = get(f"{st['id']}/insights", metric="reach,views,replies,shares,total_interactions")
    st["insights"] = {d["name"]: d.get("values", [{}])[0].get("value") for d in ins.get("data", [])} if "data" in ins else ins
    out["stories"].append(st)
if "erro" in sts: out["stories_erro"] = sts["erro"]
pasta = pathlib.Path("relatorios"); pasta.mkdir(exist_ok=True)
(pasta / f"metricas-{datetime.date.today().isoformat()}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print("ok", len(lista), "mídias")
