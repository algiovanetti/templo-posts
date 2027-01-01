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

VERDE=(52,199,89)
def fundo_quiz(n):
    """Gramado listrado, com um tom por pergunta."""
    a, b = [((24,122,72),(20,106,62)), ((22,92,140),(18,78,122)), ((150,72,36),(132,62,30))][(n-1) % 3]
    im = Image.new("RGB", (W, H), a); d = ImageDraw.Draw(im)
    for y in range(0, H, 320): d.rectangle((0, y, W, y+159), fill=b)
    return im

def cena_quiz(base, c, estado, frac_timer=None, k=999):
    """estado: 'pergunta' | 'timer' | 'resposta'"""
    im = base.copy(); d = ImageDraw.Draw(im)
    num = c.get("numero")
    if num:
        t = f"PERGUNTA {num}"; f0 = OSW(58)
        d.text(((W-d.textlength(t, font=f0))/2, 250), t, font=f0, fill=GOLD)
    f = ANTON(110); linhas = []
    for par in c["tela"].split("\n"):
        l = ""
        for w in par.split():
            t = (l+" "+w).strip()
            if d.textlength(t, font=f) <= W-240: l = t
            else: linhas.append(l); l = w
        linhas.append(l)
    y = 370
    for l in linhas:
        d.text(((W-d.textlength(l, font=f))/2, y), l, font=f, fill=CREAM); y += 122
    y += 60; fo = OSW(66)
    for i, o in enumerate(c["opcoes"]):
        entra = min(1.0, max(0.0, (k - 8 - i*6) / 8)); dx = int((1-entra)**2 * W)
        certa = estado == "resposta" and i == c["certa"]
        errada = estado == "resposta" and i != c["certa"]
        fill = VERDE if certa else (30,48,40)
        d.rounded_rectangle((120+dx, y, W-120+dx, y+130), radius=24, fill=fill, outline=GOLD if not errada else (60,80,70), width=4)
        letra = "ABC"[i]
        d.ellipse((150+dx, y+25, 230+dx, y+105), fill=GOLD if not errada else (60,80,70))
        d.text((190+dx-d.textlength(letra, font=OSW(50))/2, y+30), letra, font=OSW(50), fill=DARK)
        d.text((260+dx, y+22), o, font=fo, fill=CREAM if not errada else (110,130,120))
        y += 160
    if estado == "timer" and frac_timer is not None:
        bw = int((W-240) * (1-frac_timer))
        d.rounded_rectangle((120, y+20, W-120, y+50), radius=15, fill=(30,48,40))
        if bw > 0: d.rounded_rectangle((120, y+20, 120+bw, y+50), radius=15, fill=GOLD)
        seg = str(max(1, 3-int(frac_timer*3)))
        fs = ANTON(120); d.text(((W-d.textlength(seg, font=fs))/2, y+70), seg, font=fs, fill=GOLD)
    return im

# --- cenas com ícone: fundo colorido em movimento, desenho animado e texto entrando linha a linha ---
ICONES = os.path.join(os.path.dirname(__file__), "..", "icones")
PALETAS = [((233,191,90),(221,175,70)), ((24,122,72),(20,106,62)), ((22,92,140),(18,78,122)), ((176,70,44),(156,60,38)), ((104,40,84),(90,34,74))]
PASSO = 320
def listras(n):
    """Faixas diagonais, largas o bastante para deslizar um período inteiro sem emenda."""
    a, b = PALETAS[n % len(PALETAS)]; lw = W + PASSO
    im = Image.new("RGB", (lw, H), a); d = ImageDraw.Draw(im)
    for x in range(-H - PASSO, lw + PASSO, PASSO):
        d.polygon([(x, H), (x+PASSO//2, H), (x+PASSO//2+H, 0), (x+H, 0)], fill=b)
    return im

def salto(t):
    """Entrada com leve passagem do ponto (0 a 1)."""
    t = min(1.0, max(0.0, t)) - 1; return 1 + 2.7*t**3 + 1.7*t**2

def render_viva(ff, c, dfala, ordem, marca, anterior):
    import math
    escuro = ordem % len(PALETAS) == 0; cor = DARK if escuro else CREAM
    bg = listras(ordem); ic = Image.open(os.path.join(ICONES, c["icone"] + ".png")).convert("RGBA").resize((540, 540), Image.LANCZOS)
    if escuro:  # desenhos dourados somem no fundo dourado: disco claro atrás
        disco = Image.new("RGBA", (680, 680), (0,0,0,0)); ImageDraw.Draw(disco).ellipse((4, 4, 676, 676), fill=CREAM)
        pq = ic.resize((470, 470), Image.LANCZOS); disco.alpha_composite(pq, (105, 105)); ic = disco
    med = ImageDraw.Draw(bg); linhas = c["tela"].split("\n"); size = 190; f = ANTON(size)
    while max(med.textlength(l, font=f) for l in linhas) > W-170 or len(linhas)*size*1.12 > 500: size -= 6; f = ANTON(size)
    alt = int(size*1.12); y0 = 820 + (500 - alt*len(linhas))//2; camadas = []
    for l in linhas:
        cam = Image.new("RGBA", (W, alt+50), (0,0,0,0)); ImageDraw.Draw(cam).text(((W-med.textlength(l, font=f))/2, 0), l, font=f, fill=cor); camadas.append(cam)
    n = int(dfala*FPS); partes = pedacos(c["fala"]); tot = sum(map(len, partes)); acc = 0; lim = []
    for p in partes: acc += len(p); lim.append(acc/tot)
    giro = {}; t = "@TEMPLODASMEMORIAS"; mx = (W-med.textlength(t, font=marca))/2; fr = anterior
    for k in range(n):
        dx = (k*3) % PASSO; fr = bg.crop((PASSO-dx, 0, PASSO-dx+W, H)); d = ImageDraw.Draw(fr)
        fase = (k//2) % 45; ang = round(5*math.sin(2*math.pi*fase/45), 2); e = salto((k+3)/14)
        if k < 11:
            lado = max(8, int(ic.width*e)); im = ic.resize((lado, lado), Image.BILINEAR)
        else:
            if fase not in giro: giro[fase] = ic.rotate(ang, Image.BICUBIC)
            im = giro[fase]
        fr.paste(im, ((W-im.width)//2, 500-im.height//2 + int(14*math.sin(2*math.pi*k/70))), im)
        for j, cam in enumerate(camadas):
            e = min(1.0, max(0.0, (k+4-j*4)/9))
            if e > 0: fr.paste(cam, (0, y0 + j*alt + int((1-e)**2*260)), cam)
        legenda(fr, partes[next(i for i, v in enumerate(lim) if k/max(1, n-1) <= v+1e-9)])
        d.text((mx, H-200), t, font=marca, fill=cor)
        if anterior is not None and k < 6: fr = Image.blend(anterior, fr, (k+1)/6)
        ff.stdin.write(fr.tobytes())
    return fr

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

def render_quiz(ff, base, c, dfala, marca, anterior):
    def marcar(im):
        d = ImageDraw.Draw(im); t = "@TEMPLODASMEMORIAS"
        d.text(((W-d.textlength(t, font=marca))/2, H-200), t, font=marca, fill=GOLD); return im
    fases = [("pergunta", dfala), ("timer", 3.0), ("resposta", 1.8)]
    ultimo = None; k_total = 0; base = fundo_quiz(c.get("numero", 1))
    for estado, dur_f in fases:
        n = int(dur_f*FPS); fixa = None
        for k in range(n):
            if estado == "timer":
                if k % 3 == 0: fixa = marcar(cena_quiz(base, c, "timer", k/n))
            elif estado == "pergunta" and k < 30:
                fixa = marcar(cena_quiz(base, c, estado, k=k))
            elif fixa is None:
                fixa = marcar(cena_quiz(base, c, estado))
            fr = fixa
            if anterior is not None and k_total < 8:
                fr = Image.blend(anterior, fixa, (k_total+1)/8)
            ff.stdin.write(fr.tobytes()); ultimo = fixa; k_total += 1
    return ultimo

async def tts(texto, voz, arq):
    import edge_tts
    for tentativa in range(4):
        try:
            await asyncio.wait_for(edge_tts.Communicate(texto, voz, rate="+8%").save(arq), timeout=40)
            return
        except Exception as e:
            print(f"Voz falhou (tentativa {tentativa+1}): {e!r}", flush=True)
            await asyncio.sleep(5)
    sys.exit("O serviço de voz não respondeu.")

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
            b = os.path.join(tmp, f"{i}-corte.wav")  # tira o silêncio que a voz deixa no começo e no fim
            corte = "silenceremove=start_periods=1:start_threshold=-45dB,areverse"
            subprocess.run(["ffmpeg","-y","-nostdin","-loglevel","error","-i",a,"-af",f"{corte},{corte}",b], check=True)
            audios.append(b); duracoes.append(dur(b) + 0.35)
    video = os.path.join(tmp, "v.mp4")
    ff = subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
                           "-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","20",video], stdin=subprocess.PIPE)
    marca = OSWR(34); anterior = None
    for i, c in enumerate(r["cenas"]):
        if "opcoes" in c:
            anterior = render_quiz(ff, base, c, duracoes[i], marca, anterior); continue
        if "icone" in c:
            anterior = render_viva(ff, c, duracoes[i], c.get("cor", i), marca, anterior); continue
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
    json.dump([round(int(x*FPS)/FPS, 3) for x in duracoes], open(os.path.splitext(saida)[0] + ".tempos.json", "w"))
    if sem_voz:
        os.replace(video, saida); return
    lista = os.path.join(tmp, "a.txt")
    with open(lista, "w") as fl:
        for i, a in enumerate(audios):
            fala_n = int(duracoes[i]*FPS); wav = os.path.join(tmp, f"{i}.wav"); cmd = ["ffmpeg","-y","-loglevel","error","-nostdin","-i",a]
            if "opcoes" in r["cenas"][i]:
                t0 = fala_n/FPS; total = (fala_n + 90 + 54)/FPS
                sons = [(t0+x, 880, 0.07) for x in (0, 1, 2)] + [(t0+3, 1047, 0.18), (t0+3.16, 1568, 0.45)]
                fc = []
                for n, (ini, hz, dd) in enumerate(sons):
                    cmd += ["-f","lavfi","-i",f"sine=f={hz}:r=44100:d={dd}"]
                    ms = int(ini*1000); fc.append(f"[{n+1}:a]volume=1.6,afade=t=out:st=0:d={dd},adelay={ms}:all=1[s{n}]")
                fc.append("[0:a]aresample=44100[v];[v]" + "".join(f"[s{n}]" for n in range(len(sons))) + f"amix=inputs={len(sons)+1}:duration=longest:normalize=0,apad[o]")
                cmd += ["-filter_complex", ";".join(fc), "-map", "[o]"]
            else:
                total = fala_n/FPS; cmd += ["-af", "apad"]
            subprocess.run(cmd + ["-t",f"{total:.5f}","-ar","44100","-ac","1",wav], check=True)
            fl.write(f"file '{wav}'\n")
    audio = os.path.join(tmp, "a.m4a")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",lista,"-ar","44100","-c:a","aac","-b:a","128k",audio], check=True)
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",video,"-i",audio,"-c:v","copy","-c:a","aac","-shortest","-movflags","+faststart",saida], check=True)

if __name__ == "__main__":
    main()
