"""Gera um Reel vertical (1080x1920) a partir de um roteiro JSON em reels/.
Narração com edge-tts, arte tipográfica com zoom lento e legendas sincronizadas.
Uso: python scripts/reel.py reels/arquivo.json saida.mp4 [--sem-voz]"""
import sys, json, os, subprocess, tempfile, random, asyncio
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
F = os.path.join(os.path.dirname(__file__), "..", "fontes")
DARK=(16,30,24); GREEN=(28,52,42); GOLD=(214,184,128); CREAM=(243,233,210)
def fnt(n, s): return ImageFont.truetype(os.path.join(F, n), s)
ANTON=lambda s: fnt("anton-latin-400-normal.ttf", s)
OSW=lambda s: fnt("oswald-latin-700-normal.ttf", s)
OSWR=lambda s: fnt("oswald-latin-400-normal.ttf", s)

def fundo():
    im = Image.new("RGB", (W, H), DARK)
    n = Image.effect_noise((W, H), 18).convert("L")
    im = Image.composite(Image.new("RGB", (W, H), GREEN), im, n.point(lambda v: int(v*0.35)))
    v = Image.new("L", (W//4, H//4), 0); ImageDraw.Draw(v).ellipse((-60, -50, W//4+60, H//4+50), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(40)).resize((W, H))
    im = Image.composite(im, Image.new("RGB", (W, H), (5,10,8)), v)
    d = ImageDraw.Draw(im); lc = (40,66,54)
    d.rectangle((90, 140, W-90, H-140), outline=lc, width=3)
    d.line((90, H//2, W-90, H//2), fill=lc, width=3)
    d.ellipse((W//2-170, H//2-170, W//2+170, H//2+170), outline=lc, width=3)
    d.rectangle((W//2-260, 140, W//2+260, 420), outline=lc, width=3)
    d.rectangle((W//2-260, H-420, W//2+260, H-140), outline=lc, width=3)
    return im

def cena(base, tela):
    im = base.copy(); d = ImageDraw.Draw(im)
    linhas = tela.split("\n"); size = 200
    f = ANTON(size)
    while max(d.textlength(l, font=f) for l in linhas) > W-160 or len(linhas)*size*1.08 > 900:
        size -= 8; f = ANTON(size)
    y = (H - len(linhas)*int(size*1.08))//2 - 160
    for l in linhas:
        d.text(((W-d.textlength(l, font=f))/2, y), l, font=f, fill=CREAM); y += int(size*1.08)
    c = GOLD; yy = y + 70
    d.line((W/2-160, yy, W/2-30, yy), fill=c, width=3); d.line((W/2+30, yy, W/2+160, yy), fill=c, width=3)
    d.regular_polygon((W/2, yy, 12), 4, fill=c)
    return im

def legenda(img, texto):
    d = ImageDraw.Draw(img); f = OSW(64)
    palavras = texto.split(); linhas = []; l = ""
    for p in palavras:
        t = (l+" "+p).strip()
        if d.textlength(t, font=f) <= W-200: l = t
        else: linhas.append(l); l = p
    linhas.append(l)
    y = 1390
    for l in linhas:
        w = d.textlength(l, font=f); x = (W-w)/2
        d.rounded_rectangle((x-24, y-10, x+w+24, y+88), radius=14, fill=(0,0,0))
        d.text((x, y), l, font=f, fill=GOLD); y += 104

def pedacos(fala, n=4):
    p = fala.split(); return [" ".join(p[i:i+n]) for i in range(0, len(p), n)]

async def tts(texto, voz, arq):
    import edge_tts
    await edge_tts.Communicate(texto, voz, rate="+8%").save(arq)

def dur(arq):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",arq]).strip())

def main():
    roteiro, saida = sys.argv[1], sys.argv[2]; sem_voz = "--sem-voz" in sys.argv
    r = json.load(open(roteiro, encoding="utf-8")); tmp = tempfile.mkdtemp()
    base = fundo(); audios = []; duracoes = []
    for i, c in enumerate(r["cenas"]):
        if sem_voz:
            duracoes.append(max(2.0, len(c["fala"])/15))
        else:
            a = os.path.join(tmp, f"{i}.mp3"); asyncio.run(tts(c["fala"], r["voz"], a))
            audios.append(a); duracoes.append(dur(a) + 0.35)
    video = os.path.join(tmp, "v.mp4")
    ff = subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
                           "-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","20",video], stdin=subprocess.PIPE)
    marca = OSWR(34); anterior = None
    for i, c in enumerate(r["cenas"]):
        img = cena(base, c["tela"]); d = ImageDraw.Draw(img)
        t = "@TEMPLODASMEMORIAS"; d.text(((W-d.textlength(t, font=marca))/2, H-200), t, font=marca, fill=GOLD)
        n = int(duracoes[i]*FPS); parts = pedacos(c["fala"]); tot = sum(len(p) for p in parts); lim = []; acc = 0
        for p in parts: acc += len(p); lim.append(acc/tot)
        quadros = {}
        for k in range(n):
            frac = k/max(1, n-1); z = 1.0 + 0.06*frac
            if k % 2 == 0 or k == 0:
                cw, ch = int(W/z), int(H/z); x0, y0 = (W-cw)//2, (H-ch)//2
                fr = img.crop((x0, y0, x0+cw, y0+ch)).resize((W, H), Image.BILINEAR)
                idx = next(j for j, v in enumerate(lim) if frac <= v + 1e-9)
                legenda(fr, parts[idx])
                if anterior is not None and k < 10:
                    fr = Image.blend(anterior, fr, (k+1)/10)
                last_img = fr; last = fr.tobytes()
            ff.stdin.write(last)
        anterior = last_img
    ff.stdin.close(); ff.wait()
    if sem_voz:
        os.replace(video, saida); return
    lista = os.path.join(tmp, "a.txt"); sil = os.path.join(tmp, "s.mp3")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","lavfi","-i","anullsrc=r=24000:cl=mono","-t","0.35","-q:a","9",sil], check=True)
    with open(lista, "w") as fl:
        for a in audios: fl.write(f"file '{a}'\nfile '{sil}'\n")
    audio = os.path.join(tmp, "a.m4a")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",lista,"-ar","44100","-c:a","aac","-b:a","128k",audio], check=True)
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",video,"-i",audio,"-c:v","copy","-c:a","aac","-shortest","-movflags","+faststart",saida], check=True)

if __name__ == "__main__":
    main()
