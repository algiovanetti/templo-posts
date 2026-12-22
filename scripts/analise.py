"""Compara as métricas mais recentes com a coleta anterior e com as médias por formato.
Uso: python scripts/analise.py"""
import json, glob, statistics as st, datetime as dt
BR = dt.timezone(dt.timedelta(hours=-3))
arqs = sorted(glob.glob("relatorios/metricas-*.json"))
hoje = json.load(open(arqs[-1])); ant = json.load(open(arqs[-2])) if len(arqs) > 1 else None
dia = lambda t: dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%S%z").astimezone(BR).strftime("%Y-%m-%d %H:%M")
val = lambda m, k: (m.get("insights") or {}).get(k)
print("Coleta:", arqs[-1], "| anterior:", arqs[-2] if ant else "nenhuma")
s1 = hoje["perfil"].get("followers_count"); s0 = ant["perfil"].get("followers_count") if ant else None
print("Seguidores:", s1, "" if s0 is None else f"({s1-s0:+d} desde a coleta anterior)")
try:
    v = hoje["conta_diaria"]["reach"]["data"][0]["values"][-8:]
    print("Alcance diário da conta (dia terminado em):", ", ".join(f"{x['end_time'][:10]}={x['value']}" for x in v))
except (KeyError, IndexError): print("Alcance diário: indisponível", hoje["conta_diaria"].get("reach"))
velhos = {m["id"]: m for m in ant["midias"]} if ant else {}
print("\nPosts desde 9/12 (alcance, visualizações, curtidas, comentários, salvos, envios, tempo médio s):")
grupos = {}
for m in hoje["midias"]:
    if m["timestamp"] < "2026-12-09": continue
    tipo = "REEL" if m.get("media_product_type") == "REELS" else "CARROSSEL"
    r, o = val(m, "reach"), velhos.get(m["id"])
    d = f" ({r-val(o,'reach'):+d})" if o and r is not None and val(o, "reach") is not None else " (novo)" if ant and not o else ""
    t = val(m, "ig_reels_avg_watch_time")
    print(f"{dia(m['timestamp'])} {tipo:9} {r}{d} | {val(m,'views')} | {m.get('like_count')} | {m.get('comments_count')} | {val(m,'saved')} | {val(m,'shares')} | {round(t/1000,1) if t else '-'} | {m['caption'][:45]!r}")
    if r is not None: grupos.setdefault(tipo, []).append(r)
for g, x in grupos.items(): print(f"Mediana de alcance {g}: {st.median(x)} em {len(x)} posts")
print("\nStories no ar:")
for x in hoje.get("stories", []): print(dia(x["timestamp"]), x["media_type"], x["insights"])
if not hoje.get("stories"): print("nenhum", hoje.get("stories_erro", ""))
