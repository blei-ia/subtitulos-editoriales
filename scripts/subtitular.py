#!/usr/bin/env python3
"""Subtítulos editoriales: video subtitulado + paquete editable para Premiere.

  diagnostico                      revisa lo que hace falta instalar
  preparar VIDEO [--idioma es]     transcribe y deja un guion borrador
  fotos CARPETA [--bloques 1,8]    hoja de cuadros para revisar antes de exportar
  revisar CARPETA                  busca errores en el guion y en la entrega
  entregar CARPETA [--borrador]    exporta todo
"""
import argparse, difflib, json, os, re, shutil, subprocess, sys, unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import premiere
from nucleo import FUENTES, TIPOS, Dibujo, Lienzo, bloques, corre, fps_estandar, fuente, mide, nombre_seguro, texto

for flujo in (sys.stdout, sys.stderr):
    flujo.reconfigure(encoding="utf-8", errors="replace")

FINAL, PREM, GUION = "1 - VIDEO FINAL", "2 - PREMIERE", "3 - GUION"
SUELTAS = set("a al ante con de del desde e el en es esa ese esta este la las le les lo los me mi mis muy ni no o para "
              "pero por que se si sin son su sus tan te tu un una unas unos y ya the an and at by for from in is it my of "
              "on or our that this to with your".split())


def pela(t):
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^\w%]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def lee(p):
    return json.loads(Path(p).read_text("utf-8-sig"))


def guarda(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf8")


def abre(carpeta):
    c = Path(carpeta)
    g = lee(c / GUION / "guion.json")
    v = c / PREM / "Medios" / g["video"]
    info = mide(v)
    info["cuadros"] = info["cuadros"] or round(info["dur"] * info["fps"])
    for i, b in enumerate(g["bloques"], 1):
        b["id"] = i
    return c, g, v, info


# ---------- preparar ----------

def normaliza(origen, destino_dir):
    """Copia el original intacto si es seguro para editar; si no, lo pasa a cuadros constantes."""
    i = mide(origen)
    variable = i["fps_medio"] and abs(i["fps"] / i["fps_medio"] - 1) > .002
    hdr = i["transfer"] in ("smpte2084", "arib-std-b67")
    motivos = [m for m, si in (("cuadros variables", variable), ("video girado", i["giro"]), ("color HDR", hdr),
                               ("inicio desfasado", abs(i["inicio"]) > .02), ("medidas impares", i["w"] % 2 or i["h"] % 2),
                               ("códec " + i["codec"], i["codec"] not in ("h264", "hevc", "prores", "mpeg4"))) if si]
    if not motivos and origen.suffix.lower() in (".mp4", ".mov", ".m4v"):
        d = destino_dir / ("Original" + origen.suffix.lower())
        shutil.copy2(origen, d)
        return d
    d = destino_dir / "Original.mp4"
    vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    if hdr:
        vf += (",zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
               "zscale=t=bt709:m=bt709:r=tv")
    f = fps_estandar(i["fps_medio"] or i["fps"])
    print("Convierto el original (%s) a %.3f cuadros por segundo..." % (", ".join(motivos) or "contenedor", f))
    corre(["ffmpeg", "-y", "-v", "error", "-i", origen, "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf + ",format=yuv420p",
           "-r", str(f), "-fps_mode", "cfr", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000", d])
    return d


def cortes(video):
    r = corre(["ffmpeg", "-v", "info", "-i", video, "-an", "-vf",
               "scale=320:-2,select='gt(scene,0.065)',metadata=print", "-f", "null", "-"])
    return [round(float(x), 3) for x in re.findall(r"pts_time:([\d.]+)", r.stderr.decode("utf8", "replace"))]


def transcribe(video, idioma, modelo, pistas):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise SystemExit("Falta faster-whisper: python -m pip install -r requirements.txt")
    audio = np.frombuffer(corre(["ffmpeg", "-v", "error", "-i", video, "-map", "0:a:0", "-ac", "1", "-ar", "16000",
                                 "-f", "f32le", "-"]).stdout, np.float32)
    try:
        m = WhisperModel(modelo, compute_type="int8", local_files_only=True)
    except Exception:
        print("Descargo el modelo de transcripción «%s» (solo la primera vez)..." % modelo)
        m = WhisperModel(modelo, compute_type="int8")
    seg, inf = m.transcribe(audio, language=idioma, word_timestamps=True, vad_filter=True,
                            condition_on_previous_text=False, initial_prompt=pistas or None)
    pal = [{"p": w.word.strip(), "a": w.start, "b": w.end} for s in seg for w in (s.words or []) if w.word.strip()]
    if not pal:
        raise SystemExit("No encontré voz en el video.")
    # Whisper suele adelantar las palabras al silencio previo: se corrigen con la energía real, cada 10 ms
    n = len(audio) // 160
    db = 20 * np.log10(np.sqrt((audio[:n * 160].reshape(n, 160) ** 2).mean(1)) + 1e-7)
    piso = max(np.percentile(db, 95) - 28, np.percentile(db, 5) + 4)
    previo = 0
    for w in pal:
        a, b = int(max(w["a"], previo) * 100), int(w["b"] * 100)
        voz = np.nonzero(db[a:max(a, b - 4)] > piso)[0]
        if len(voz):
            a += int(voz[0])
        w["a"] = round(a / 100, 3)
        w["b"] = round(max(w["b"], w["a"] + .05), 3)
        previo = w["a"]
    return pal, inf.language


def borrador(pal, cts, fin):
    """Primer guion automático. El agente lo mejora después leyendo el sentido."""
    frases, act = [], []
    for i, w in enumerate(pal):
        if act and (re.search(r"[.,;:!?…]$", act[-1]["p"]) or w["a"] - act[-1]["b"] > .3
                    or any(act[-1]["a"] + .05 < c <= w["a"] + .12 for c in cts)):
            frases.append(act); act = []
        act.append(w)
    frases.append(act)
    une = lambda ws: " ".join(w["p"] for w in ws)
    sueltas = lambda w: pela(w["p"]) in SUELTAS
    ciclo, ic, planas, ult, sal = ["A1", "A2", "A5", "A8", "A1", "A2"], 0, 0, -9, []

    def pon(tipo, grupos, color=None):
        ls = [{"texto": une(g), "t": g[0]["a"]} for g in grupos]
        if color is not None: ls[color]["color"] = "acento"
        sal.append({"tipo": tipo, "entra": grupos[0][0]["a"], "sale": grupos[-1][-1]["b"], "lineas": ls})

    for f in frases:
        i = 0
        while i < len(f):
            r = f[i:]
            if planas >= 2 and len(r) >= 2:
                j = next((k for k, w in enumerate(r[:4]) if len(pela(w["p"])) >= 6 and not sueltas(w)), None)
                if j and r[j]["b"] - r[0]["a"] >= .6:
                    tipo = ciclo[ic % len(ciclo)]
                    g = [r[:j], [r[j]]]
                    if tipo == "A8":
                        tipo = "A1"
                    if tipo == "A5" and len(une(r[:j + 1])) > 15:
                        tipo = "A2"
                    col = None
                    if r[0]["a"] - ult > 4.5:
                        col, ult = 1, r[0]["a"]
                    pon(tipo, g, col)
                    ic += 1; planas = 0; i += j + 1
                    continue
            n = 1
            while n < min(3, len(r)) and len(une(r[:n + 1])) <= 17: n += 1
            while n > 1 and n < len(r) and sueltas(r[n - 1]): n -= 1
            if planas == 1 and len(r) - n >= 1 and r[n]["a"] - r[0]["a"] < .7:
                m = n + 1
                while m < min(n + 3, len(r)) and len(une(r[n:m + 1])) <= 17: m += 1
                while m > n + 1 and m < len(r) and sueltas(r[m - 1]): m -= 1
                pon("B2", [r[:n], r[n:m]]); i += m
            else:
                pon("B1", [r[:n]]); i += n
            planas += 1
    # Un bloque de una palabra fugaz se une al siguiente (o al anterior) en vez de parpadear
    i = 0
    while i < len(sal):
        b = sal[i]
        fin_b = sal[i + 1]["entra"] if i + 1 < len(sal) else b["sale"]
        if b["tipo"] == "B1" and fin_b - b["entra"] < .22 and len(sal) > 1:
            j = i + 1 if i + 1 < len(sal) and sal[i + 1]["entra"] - b["entra"] < .22 else i - 1
            if j > i:
                o = sal[j]; o["entra"] = b["entra"]
                o["lineas"][0].update(texto=b["lineas"][0]["texto"] + " " + o["lineas"][0]["texto"], t=b["entra"])
                del sal[i]
                continue
            if j >= 0:
                sal[j]["lineas"][-1]["texto"] += " " + b["lineas"][0]["texto"]; sal[j]["sale"] = b["sale"]
                del sal[i]
                continue
        i += 1
    ajusta(sal, cts, fin)
    return sal


def ajusta(bs, cts, fin):
    """Sin huecos raros, sin parpadeos y sin cruzar un corte de cámara."""
    for i, b in enumerate(bs):
        for c in cts:
            if b["entra"] < c <= b["entra"] + .12:
                b["entra"] = c
                for l in b["lineas"]: l["t"] = max(l["t"], c)
    for i, b in enumerate(bs):
        sig = bs[i + 1]["entra"] if i + 1 < len(bs) else fin
        s = sig if sig - b["sale"] < .35 else b["sale"] + .2
        for c in cts:
            if b["entra"] + .15 < c and abs(c - s) < .2: s = c
        b["sale"] = round(max(min(s, sig, fin), min(b["entra"] + .04, sig)), 3)


def preparar(a):
    v = Path(a.video).resolve()
    if not v.is_file():
        raise SystemExit("No existe: %s" % v)
    c = Path(a.salida).resolve() if a.salida else v.parent / (v.stem + " - Subtitulado")
    if (c / GUION / "guion.json").exists() and not a.rehacer:
        raise SystemExit("Ya hay un guion en «%s». Usa --rehacer para empezar de cero." % c)
    for d in (FINAL, PREM + "/Medios", GUION):
        (c / d).mkdir(parents=True, exist_ok=True)
    o = normaliza(v, c / PREM / "Medios")
    info = mide(o)
    if a.palabras:
        pal, idioma = lee(a.palabras), a.idioma
    elif not info["audio"]:
        raise SystemExit("El video no tiene audio. Pásame los tiempos con --palabras archivo.json")
    else:
        print("Transcribo la voz...")
        pal, idioma = transcribe(o, a.idioma, a.modelo, a.nombres)
    cts = cortes(o)
    guarda(c / GUION / "palabras.json", pal)
    guarda(c / GUION / "cortes.json", cts)
    g = {"nombre": a.nombre or v.stem, "video": o.name, "idioma": idioma,
         "estilo": {"acento": a.acento, "escala": 1.0, "zona_segura": True}, "bloques": borrador(pal, cts, info["dur"])}
    guarda(c / GUION / "guion.json", g)
    print("Listo: %d palabras, %d bloques, %d cortes de cámara.\nGuion: %s"
          % (len(pal), len(g["bloques"]), len(cts), c / GUION / "guion.json"))


# ---------- fotos ----------

def fotos(a):
    c, g, v, info = abre(a.carpeta)
    L, lista = bloques(g, info)
    if a.bloques:
        pide = {int(x) for x in a.bloques.split(",")}
        sel = [x for x in lista if x[0]["id"] in pide]
    else:
        paso = max(1, -(-len(lista) // a.max))
        sel = lista[::paso]
    an = 270 if info["h"] > info["w"] else 480
    al = round(an * info["h"] / info["w"])

    def una(x):
        cue, d = x
        k = d.fin - d.ini - 1 if len(cue["lineas"]) > 1 else (d.fin - d.ini) // 2
        n = d.ini + k
        r = corre(["ffmpeg", "-v", "error", "-ss", "%.4f" % max(0, (n - .5) / info["fps"]), "-i", v, "-frames:v", "1",
                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        im = Image.frombytes("RGB", (info["w"], info["h"]), r.stdout).convert("RGBA")
        im.alpha_composite(Image.fromarray(d.cuadro(k, False)), (d.x0, d.y0))
        if not a.sin_guias:
            ImageDraw.Draw(im).rectangle(L.caja, outline=(255, 80, 80), width=max(2, info["w"] // 360))
        im = im.convert("RGB").resize((an, al), Image.LANCZOS)
        hoja = Image.new("RGB", (an, al + 26), "#111")
        hoja.paste(im, (0, 26))
        ImageDraw.Draw(hoja).text((6, 5), "%d · %s · %.2f s" % (cue["id"], cue["tipo"], n / info["fps"]),
                                  font=fuente(False, 14), fill="#eee")
        return hoja

    with ThreadPoolExecutor(4) as ex:
        ims = list(ex.map(una, sel))
    col = min(a.columnas, len(ims))
    H = Image.new("RGB", (col * (an + 6), -(-len(ims) // col) * (al + 32)), "#111")
    for i, im in enumerate(ims):
        H.paste(im, (i % col * (an + 6), i // col * (al + 32)))
    sal = Path(a.archivo) if a.archivo else c / GUION / "hoja-revision.jpg"
    H.save(sal, quality=90)
    print("Hoja con %d bloques: %s" % (len(ims), sal))


# ---------- revisar ----------

def errores(c, g, info):
    mal, avisos, bs = [], [], g["bloques"]
    N = info["cuadros"] / float(info["fps"])
    for i, b in enumerate(bs):
        q = "Bloque %d «%s»" % (b["id"], texto(b)[:34])
        if b["tipo"] not in TIPOS: mal.append(q + ": tipo desconocido " + b["tipo"]); continue
        if b["sale"] <= b["entra"]: mal.append(q + ": termina antes de empezar")
        if b["sale"] > N + .05: mal.append(q + ": sale después del final del video")
        if i and b["entra"] < bs[i - 1]["sale"] - .001: mal.append(q + ": se encima con el anterior")
        ts = [l.get("t", b["entra"]) for l in b["lineas"]]
        if ts != sorted(ts) or ts[0] < b["entra"] - .001 or ts[-1] >= b["sale"]:
            mal.append(q + ": el tiempo de una línea queda fuera del bloque")
        if b["sale"] - b["entra"] < .2: avisos.append(q + ": dura %.2f s, casi no se lee" % (b["sale"] - b["entra"]))
        if b["tipo"][0] == "A" and b["sale"] - ts[-1] < .25: avisos.append(q + ": la última línea casi no se ve")
        if i > 2 and all(x["tipo"] == "B1" for x in bs[i - 3:i + 1]): avisos.append(q + ": cuatro B1 seguidos")
        if i and b["tipo"][0] == "A" and b["tipo"] == bs[i - 1]["tipo"]: avisos.append(q + ": repite %s" % b["tipo"])
    if not mal:
        L = Lienzo(info["w"], info["h"], g.get("estilo"))
        for b in bs:
            ls = L.lineas(b)
            if ls[0]["reduccion"] < .8:
                avisos.append("Bloque %d «%s»: texto largo, se achicó al %d %%" % (b["id"], texto(b)[:34], ls[0]["reduccion"] * 100))
    p = c / GUION / "palabras.json"
    if p.exists():
        oidas = [pela(w["p"]) for w in lee(p)]
        puestas = [pela(x) for b in bs if b["tipo"] != "MARCA" for x in texto(b).split()]
        oidas, puestas = [x for x in oidas if x], [x for x in puestas if x]
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, oidas, puestas, False).get_opcodes():
            if op != "equal":
                avisos.append("Texto distinto a lo oído: «%s» → «%s»" % (" ".join(oidas[i1:i2]), " ".join(puestas[j1:j2])))
    return mal, avisos


def revisar(a):
    c, g, v, info = abre(a.carpeta)
    mal, avisos = errores(c, g, info)
    vid = next((c / FINAL).glob("*.mp4"), None)
    if vid:
        i = mide(vid)
        if "BORRADOR" not in vid.name:
            if i["cuadros"] != info["cuadros"]: mal.append("El video final tiene %d cuadros y el original %d" % (i["cuadros"], info["cuadros"]))
            import xml.etree.ElementTree as ET
            from urllib.parse import unquote, urlparse
            x = next((c / PREM).glob("*.xml"), None)
            if not x: mal.append("Falta el XML de Premiere")
            else:
                for u in ET.parse(x).iter("pathurl"):
                    r = unquote(urlparse(u.text).path)
                    r = Path(r[1:] if re.match(r"/[A-Za-z]:", r) else r)
                    if not r.exists(): mal.append("El XML apunta a un archivo que no está: %s" % r.name)
                n = len(list((c / PREM / "Medios" / "Subtitulos").glob("*.mov")))
                if n != len(g["bloques"]): mal.append("Hay %d clips y %d bloques" % (n, len(g["bloques"])))
            if vid.stat().st_mtime < (c / GUION / "guion.json").stat().st_mtime:
                mal.append("El guion cambió después de exportar: vuelve a ejecutar entregar")
    print("\n".join(["ERROR  " + m for m in mal] + ["AVISO  " + m for m in avisos]) or "Todo en orden.")
    print("%d errores, %d avisos." % (len(mal), len(avisos)))
    if mal: sys.exit(1)


# ---------- entregar ----------

def tubo(cmd):
    return subprocess.Popen([str(x) for x in cmd], stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def cierra(p, que):
    p.stdin.close()
    e = p.stderr.read()
    if p.wait(): raise SystemExit("Falló %s:\n%s" % (que, e.decode("utf8", "replace")[-1800:]))


PRORES = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "8", "-q:v", "9",
          "-vendor", "apl0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
A_YUV = "scale=out_color_matrix=bt709:out_range=tv,format=yuva444p10le"


def entregar(a):
    c, g, v, info = abre(a.carpeta)
    mal, _ = errores(c, g, info)
    if mal:
        raise SystemExit("Corrige el guion antes de exportar:\n" + "\n".join(mal))
    L, lista = bloques(g, info)
    W, H, N, fps = info["w"], info["h"], info["cuadros"], info["fps"]
    y0, y1 = min(d.y0 for _, d in lista) // 2 * 2, -(-max(d.y1 for _, d in lista) // 2) * 2
    y1 = min(y1, H)
    banda, vacio = y1 - y0, bytes(W * (y1 - y0) * 4)

    def franja(d, i, salida=True):
        b = np.zeros((banda, W, 4), np.uint8)
        b[d.y0 - y0:d.y1 - y0, d.x0:d.x1] = d.cuadro(i, salida)
        return b

    entra = ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (W, banda), "-r", str(fps), "-i", "-"]
    base = nombre_seguro(g["nombre"]) if not re.match(r"^[\w \-.,()]+$", g["nombre"]) else g["nombre"]
    prem, med = c / PREM, c / PREM / "Medios"
    for viejo in (c / FINAL).glob("*.mp4"): viejo.unlink()
    fin = c / FINAL / (base + (" - BORRADOR.mp4" if a.borrador else " - subtitulado.mp4"))
    completo = med / "Subtitulos completos.mov"

    filtro = "[1:v]%s[s];" % A_YUV
    if a.borrador:
        filtro += "[0:v][s]overlay=0:%d:format=auto:eof_action=pass,scale=trunc(iw*2/3/2)*2:-2,format=yuv420p[f]" % y0
        salidas = ["-map", "[f]", "-map", "0:a:0?", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-c:a", "aac", fin]
    else:
        au = info["audio"]
        copia = au and au["codec"] == "aac"
        filtro += ("[s]split[s1][s2];[0:v][s1]overlay=0:%d:format=auto:eof_action=pass,format=yuv420p[f];"
                   "[s2]pad=%d:%d:0:%d:color=black@0,format=yuva444p10le[m]" % (y0, W, H, y0))
        salidas = ["-map", "[f]", "-map", "0:a:0?", "-c:v", "libx264", "-crf", "16", "-preset", "medium",
                   "-c:a"] + (["copy"] if copia else ["aac", "-b:a", "256k"]) + ["-movflags", "+faststart", fin,
                   "-map", "[m]"] + PRORES + [completo]
    print("Exporto el video subtitulado (%d cuadros)..." % N, flush=True)
    p = tubo(["ffmpeg", "-y", "-v", "error", "-i", v] + entra + ["-filter_complex", filtro] + salidas)
    try:
        it, act = iter(lista), None
        sig = next(it, None)
        for n in range(N):
            if act and n >= act.fin: act = None
            if sig and n >= sig[1].ini:
                act, sig = sig[1], next(it, None)
            p.stdin.write(franja(act, n - act.ini).tobytes() if act else vacio)
    except (BrokenPipeError, OSError):
        pass
    cierra(p, "la exportación del video")
    if a.borrador:
        print("Borrador: %s" % fin)
        return

    # Un clip por bloque, con una cola quieta para poder alargarlo en Premiere
    cola = round(a.cola * fps)
    dirc = med / "Subtitulos"
    dirc.mkdir(exist_ok=True)
    for viejo in dirc.glob("*.mov"): viejo.unlink()
    print("Exporto %d clips editables..." % len(lista), flush=True)

    def clip(x):
        cue, d = x
        largo = d.fin - d.ini + cola
        arch = dirc / ("%03d_%s.mov" % (cue["id"], nombre_seguro(texto(cue))))
        q = tubo(["ffmpeg", "-y", "-v", "error"] + entra + ["-vf", "%s,pad=%d:%d:0:%d:color=black@0,format=yuva444p10le"
                 % (A_YUV, W, H, y0), "-threads", "2"] + PRORES + [arch])
        for i in range(largo): q.stdin.write(franja(d, i, False).tobytes())
        cierra(q, "el clip %s" % arch.name)
        return cue, d, arch, largo

    with ThreadPoolExecutor(max(2, min(4, (os.cpu_count() or 4) // 2))) as ex:
        clips = list(ex.map(clip, lista))

    premiere.xml(prem / "ABRIR EN PREMIERE.xml", base, info, v, clips)
    premiere.srt(prem / "Subtitulos.srt", lista, fps)
    premiere.jsx(prem / "Textos para After Effects.jsx", base, info, L.s, lista)
    premiere.tabla(c / GUION / "tiempos.csv", lista, fps)
    (prem / "Fuentes").mkdir(exist_ok=True)
    for f in FUENTES.iterdir(): shutil.copy2(f, prem / "Fuentes" / f.name)
    leeme = (Path(__file__).resolve().parent.parent / "referencias" / "LEEME-entrega.txt").read_text("utf8")
    (c / "LEEME.txt").write_text(leeme.replace("{NOMBRE}", base).replace("{MEDIDAS}", "%d x %d a %.5g cuadros por segundo"
                                 % (W, H, float(fps))).replace("{COLA}", "%g" % a.cola), "utf-8-sig")
    peso = sum(f.stat().st_size for f in c.rglob("*") if f.is_file()) / 1e6
    print("Entrega lista (%d MB): %s" % (peso, c))


def diagnostico(_):
    ok = True
    def di(bien, que, arreglo=""):
        nonlocal ok
        ok &= bool(bien)
        print(("OK     " if bien else "FALTA  ") + que + ("" if bien else "  →  " + arreglo))
    di(sys.version_info >= (3, 10), "Python %d.%d" % sys.version_info[:2], "instala Python 3.10 o más nuevo")
    for m in ("numpy", "PIL", "faster_whisper"):
        try: __import__(m); di(True, m)
        except ImportError: di(False, m, "python -m pip install -r requirements.txt")
    for x in ("ffmpeg", "ffprobe"):
        di(shutil.which(x), x, "Windows: winget install Gyan.FFmpeg | Mac: brew install ffmpeg")
    if shutil.which("ffmpeg"):
        e = corre(["ffmpeg", "-hide_banner", "-encoders"]).stdout.decode("utf8", "replace")
        for x in ("libx264", "prores_ks"): di(x in e, "códec " + x, "instala una versión completa de FFmpeg")
    di(all((FUENTES / ("Montserrat-%s.ttf" % x)).exists() for x in ("Regular", "Bold")), "fuentes Montserrat", "vuelve a descargar la skill")
    print("Todo listo." if ok else "Instala lo que falta y repite.")
    sys.exit(0 if ok else 1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("diagnostico").set_defaults(f=diagnostico)
    q = s.add_parser("preparar"); q.set_defaults(f=preparar)
    q.add_argument("video"); q.add_argument("--salida"); q.add_argument("--nombre")
    q.add_argument("--idioma", help="es, en, pt... (si no, se detecta)")
    q.add_argument("--modelo", default="medium"); q.add_argument("--nombres", default="", help="nombres propios y términos que se dicen")
    q.add_argument("--acento", default="#ECC894"); q.add_argument("--palabras", help="tiempos ya hechos: [{p,a,b}]")
    q.add_argument("--rehacer", action="store_true")
    q = s.add_parser("fotos"); q.set_defaults(f=fotos)
    q.add_argument("carpeta"); q.add_argument("--bloques"); q.add_argument("--max", type=int, default=24)
    q.add_argument("--columnas", type=int, default=6); q.add_argument("--sin-guias", action="store_true"); q.add_argument("--archivo")
    q = s.add_parser("revisar"); q.set_defaults(f=revisar); q.add_argument("carpeta")
    q = s.add_parser("entregar"); q.set_defaults(f=entregar); q.add_argument("carpeta")
    q.add_argument("--borrador", action="store_true", help="solo un MP4 liviano para revisar")
    q.add_argument("--cola", type=float, default=1.0, help="segundos extra al final de cada clip")
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
