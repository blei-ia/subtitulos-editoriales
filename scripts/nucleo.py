"""Medidas, composición y dibujo de los subtítulos. No depende de ningún editor."""
import json, math, re, subprocess
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
FUENTES = RAIZ / "fuentes"
TIPOS = ("B1", "B2", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "MARCA")
ESTILO = {"acento": "#ECC894", "base": "#FFFFFF", "escala": 1.0, "zona_segura": True}


def corre(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, **kw)
    if r.returncode:
        raise SystemExit("Falló %s:\n%s" % (cmd[0], r.stderr.decode("utf8", "replace")[-1800:]))
    return r


def mide(video):
    """Datos del video, con el ancho y el alto como se ven (rotación aplicada)."""
    r = corre(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video])
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        raise SystemExit("El archivo no tiene video.")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    giro = next((int(s["rotation"]) for s in v.get("side_data_list", []) if "rotation" in s), 0)
    w, h = v["width"], v["height"]
    if giro % 180:
        w, h = h, w
    r_fps, avg = Fraction(v["r_frame_rate"]), Fraction(v.get("avg_frame_rate") or "0/1")
    dur = float(v.get("duration") or d["format"]["duration"])
    return {"w": w, "h": h, "fps": r_fps, "fps_medio": avg, "dur": dur, "giro": giro,
            "inicio": float(v.get("start_time") or 0), "cuadros": int(v.get("nb_frames") or 0),
            "codec": v["codec_name"], "transfer": v.get("color_transfer", ""),
            "audio": a and {"codec": a["codec_name"], "canales": a.get("channels", 2),
                            "hz": int(a.get("sample_rate", 48000))}}


def fps_estandar(f):
    """Acerca una tasa rara a la estándar más próxima."""
    lista = [Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
             Fraction(50), Fraction(60000, 1001), Fraction(60)]
    return min(lista, key=lambda x: abs(x - f))


@lru_cache(maxsize=None)
def fuente(negrita, px):
    return ImageFont.truetype(str(FUENTES / ("Montserrat-Bold.ttf" if negrita else "Montserrat-Regular.ttf")), px)


def ancho(texto, negrita, px):
    return fuente(negrita, max(1, round(px))).getlength(texto)


class Lienzo:
    """Convierte cada bloque del guion en líneas con posición exacta."""

    def __init__(self, w, h, estilo=None):
        self.w, self.h = w, h
        e = self.e = {**ESTILO, **(estilo or {})}
        vertical = h > w * 1.2
        self.s = min(w, h) / 720 * (1 if vertical else .85) * e["escala"]
        if vertical and e["zona_segura"]:
            # Lo que las apps dejan libre en 1080x1920: x 120-888, y 288-1248
            self.caja = (w * .111, h * .15, w * .822, h * .65)
        else:
            self.caja = (w * .06, h * .06, w * .94, h * .94)
        self.cx = e.get("centro_x", (self.caja[0] + self.caja[2]) / 2 / w) * w
        self.y = {"medio": e.get("base_y", .597 if vertical else .87) * h,
                  "arriba": (.2 if vertical else .16) * h}

    def color(self, c):
        return {"acento": self.e["acento"], "base": self.e["base"], None: self.e["base"]}.get(c, c)

    def lineas(self, cue):
        tipo, s = cue["tipo"], self.s
        it = [dict(l) for l in cue["lineas"]]
        n = len(it)
        y = cue["y"] * self.h if "y" in cue else self.y[cue.get("zona", "medio")]
        if tipo == "B1": tam, ys, neg = [39], [0], [0]
        elif tipo == "B2": tam, ys, neg = [37] * n, [-22 + 46 * i for i in range(n)], [0] * n
        elif tipo == "A1": tam, ys, neg = [37, 68], [-28, 30], [0, 1]
        elif tipo == "A2": tam, ys, neg = [37, 64], [-24, 32], [0, 1]
        elif tipo == "A3": tam, ys, neg = [37, 62, 62], [-52, 2, 56], [0, 1, 1]
        elif tipo == "A4": tam, ys, neg = [38, 62, 62], [15, 2, 58], [0, 1, 1]
        elif tipo == "A5": tam, ys, neg = [38, 64], [6, 6], [0, 1]
        elif tipo == "A6":
            paso = 52 if n > 3 else 56
            tam = [62 if i == n - 1 else 54 if i == n - 2 else 38 for i in range(n)]
            ys = [round((i - (n - 1) / 2) * paso) for i in range(n)]
            neg = [int(i >= n - 2) for i in range(n)]
        elif tipo == "A7": tam, ys, neg = ([68], [8], [1]) if n == 1 else ([62] * n, [-26 + 64 * i for i in range(n)], [1] * n)
        elif tipo == "A8": tam, ys, neg = [64, 37], [-12, 36], [1, 0]
        elif tipo == "MARCA": tam, ys, neg = [80, 26][:n], [0, 40][:n], [1, 0][:n]
        else: raise SystemExit("Tipo desconocido: %s" % tipo)
        if len(tam) != n:
            raise SystemExit("Bloque %s: %s lleva %d líneas y tiene %d." % (cue.get("id"), tipo, len(tam), n))
        if tipo in ("A1", "A2", "A3") and re.search("[gjpqy,]", it[0]["texto"]):
            ys[0] -= 7  # que la cola de la letra no toque la línea grande
        tope = self.caja[2] - self.caja[0]
        k = s
        for _ in range(40):  # achica hasta que entre
            w = [ancho(l["texto"], neg[i], tam[i] * k) for i, l in enumerate(it)]
            x = self._equis(tipo, w, k)
            izq, der = min(x), max(a + b for a, b in zip(x, w))
            if der - izq <= tope: break
            k *= .965
        corre_x = self.cx - (izq + der) / 2
        corre_x += max(0, self.caja[0] - izq - corre_x) - max(0, der + corre_x - self.caja[2])
        yy = [y + v * k for v in ys]
        arriba = min(v - tam[i] * k * .78 for i, v in enumerate(yy))
        abajo = max(v + tam[i] * k * .22 for i, v in enumerate(yy))
        corre_y = max(0, self.caja[1] - arriba) - max(0, abajo - self.caja[3])
        sal = []
        for i, l in enumerate(it):
            sal.append({"texto": l["texto"], "t": float(l.get("t", cue["entra"])), "px": round(tam[i] * k),
                        "negrita": bool(neg[i]), "x": x[i] + corre_x, "y": yy[i] + corre_y, "w": w[i],
                        "color": self.color(l.get("color")), "reduccion": k / s})
        return sal

    def _equis(self, tipo, w, k):
        c = self.cx
        centro = [c - a / 2 for a in w]
        if tipo == "A2":
            return [centro[1] if w[1] > w[0] else centro[0], centro[1]]
        if tipo == "A3":
            return [min(centro[1], centro[2]) - 14 * k, centro[1], centro[2]]
        if tipo == "A4":
            x0 = c - (w[0] + 22 * k + max(w[1:])) / 2
            return [x0, x0 + w[0] + 22 * k, x0 + w[0] + 22 * k]
        if tipo == "A5":
            x0 = c - (w[0] + 14 * k + w[1]) / 2
            return [x0, x0 + w[0] + 14 * k]
        if tipo == "A6":
            return [c + i * 42 * k for i in range(len(w))]
        if tipo == "A8":
            return [centro[0], max(centro[0] + w[0] - w[1], centro[0])]
        return centro


class Dibujo:
    """Dibuja un bloque cuadro a cuadro, en alfa recto."""

    def __init__(self, lienzo, cue, fps, ini, fin, sigue):
        self.L, self.fps, self.ini, self.fin = lienzo, float(fps), ini, fin
        self.modo = "M" if cue["tipo"] == "MARCA" else cue["tipo"][0]
        self.b2 = cue["tipo"] == "B2"
        self.lineas = lienzo.lineas(cue)
        self.funde = not sigue and fin - ini > 9 and self.modo != "B"
        s = lienzo.s
        m = math.ceil(80 * s)
        self.x0 = max(0, int(min(l["x"] for l in self.lineas)) - m)
        self.x1 = min(lienzo.w, int(max(l["x"] + l["w"] for l in self.lineas)) + m)
        self.y0 = max(0, int(min(l["y"] - l["px"] for l in self.lineas)) - m)
        self.y1 = min(lienzo.h, int(max(l["y"] + l["px"] * .3 for l in self.lineas)) + m)
        for l in self.lineas:
            l["n"] = max(ini, min(fin - 1, round(l["t"] * self.fps))) - ini
            vida = max(.18, (fin - ini - l["n"]) / self.fps)
            l["enfoque"] = min(.5, max(.16, vida * .36)) if self.modo == "A" else 0
            l["mueve"] = min(.27, max(.14, vida * .28)) if self.modo == "A" else 0
            l["m"], l["som"] = self._mascaras(l)
        self.quieto = max(l["n"] + math.ceil(max(l["enfoque"], l["mueve"], .14) * self.fps) + 1 for l in self.lineas)
        self._fijo = None

    def _mascaras(self, l):
        t = (self.x1 - self.x0, self.y1 - self.y0)
        m = Image.new("L", t)
        # +0.5 px de precisión basta: la posición final siempre cae en píxel entero
        ImageDraw.Draw(m).text((round(l["x"]) - self.x0, round(l["y"]) - self.y0), l["texto"],
                               font=fuente(l["negrita"], l["px"]), fill=255, anchor="ls")
        s = self.L.s
        som = Image.new("L", t)
        som.paste(m, (0, round(2.5 * s)))
        return m, som.filter(ImageFilter.GaussianBlur(5 * s))

    def cuadro(self, i, salida=True):
        """RGBA (numpy) del cuadro i del bloque; i puede pasar del final (cola)."""
        quieto = i >= self.quieto
        if quieto and self._fijo is not None:
            a = self._fijo
        else:
            a = self._compone(i)
            if quieto: self._fijo = a
        queda = self.fin - self.ini - i
        if salida and self.funde and queda <= 3:
            a = a.copy()
            a[..., 3] = (a[..., 3] * (max(0, queda) / 4)).astype(np.uint8)
        return a

    def _compone(self, i):
        al, an = self.y1 - self.y0, self.x1 - self.x0
        A = np.zeros((al, an), np.float32)
        C = np.zeros((al, an, 3), np.float32)  # premultiplicado
        s = self.L.s
        for l in self.lineas:
            k = i - l["n"]
            if k < 0: continue
            t = k / self.fps
            m, som, dy = l["m"], l["som"], 0
            if self.modo == "A":
                op = min(1, (k + 1) / max(1, round(.067 * self.fps)))
                if t < l["mueve"]: dy = 28 * s * (1 - t / l["mueve"]) ** 4
                b = 11 * s * l["enfoque"] / .5 * (1 - t / l["enfoque"]) if t < l["enfoque"] else 0
                if b > .15:
                    m, som = (z.filter(ImageFilter.GaussianBlur(b)) for z in (m, som))
            else:
                p = min(1, (k + 1) / max(1, round(.133 * self.fps)))
                op = 1 - (1 - p) ** 2
                if self.b2 and l["n"]: dy = 7 * s * (1 - p) ** 2
            if dy > .05:
                m, som = (z.transform(z.size, Image.AFFINE, (1, 0, 0, 0, 1, -dy), Image.BILINEAR) for z in (m, som))
            ms = np.asarray(som, np.float32) / 255 * .48 * op
            C *= (1 - ms)[..., None]; A = ms + A * (1 - ms)
            mt = np.asarray(m, np.float32) / 255 * op
            rgb = np.array([int(l["color"][j:j + 2], 16) for j in (1, 3, 5)], np.float32)
            C = C * (1 - mt)[..., None] + rgb * mt[..., None]; A = mt + A * (1 - mt)
        sal = np.zeros((al, an, 4), np.uint8)
        sal[..., :3] = np.clip(C / np.maximum(A, 1e-4)[..., None] + .5, 0, 255)
        sal[..., 3] = np.clip(A * 255 + .5, 0, 255)
        return sal


def bloques(guion, info):
    """Tiempos en cuadros + dibujo listo para cada bloque."""
    fps, L = info["fps"], Lienzo(info["w"], info["h"], guion.get("estilo"))
    cues = guion["bloques"]
    sal = []
    for i, c in enumerate(cues):
        ini, fin = round(c["entra"] * fps), min(round(c["sale"] * fps), info["cuadros"])
        sigue = i + 1 < len(cues) and round(cues[i + 1]["entra"] * fps) - fin <= 2
        if fin <= ini:
            raise SystemExit("El bloque %s termina antes de empezar." % c["id"])
        sal.append((c, Dibujo(L, c, fps, ini, fin, sigue)))
    return L, sal


def texto(cue, sep=" "):
    return sep.join(l["texto"] for l in cue["lineas"])


def nombre_seguro(t):
    import unicodedata
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:32] or "texto"
