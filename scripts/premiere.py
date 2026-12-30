"""Archivos editables: secuencia XML para Premiere, SRT y capas de texto para After Effects."""
import csv, json, math
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from nucleo import texto


def _tasa(fps):
    return "<rate><timebase>%d</timebase><ntsc>%s</ntsc></rate>" % (round(fps), "TRUE" if fps.denominator != 1 else "FALSE")


def _url(p):
    r = Path(p).resolve().as_posix()
    return "file://localhost/" + quote(r.lstrip("/"), safe="/:")


def xml(destino, nombre, info, original, clips):
    """clips: lista de (cue, dibujo, archivo, cuadros_del_archivo)."""
    R, w, h, N = _tasa(info["fps"]), info["w"], info["h"], info["cuadros"]
    au = info["audio"]
    ch = min(2, au["canales"]) if au else 0
    car = ("<samplecharacteristics>%s<width>%d</width><height>%d</height><anamorphic>FALSE</anamorphic>"
           "<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance>%s</samplecharacteristics>")
    enlace = "".join('<link><linkclipref>%s</linkclipref><mediatype>%s</mediatype><trackindex>%d</trackindex>'
                     '<clipindex>1</clipindex></link>' % x for x in
                     [("base-v", "video", 1)] + [("base-a%d" % (c + 1), "audio", c + 1) for c in range(ch)])
    f_audio = ("<audio><samplecharacteristics><depth>16</depth><samplerate>%d</samplerate></samplecharacteristics>"
               "<channelcount>%d</channelcount></audio>" % (au["hz"], au["canales"])) if au else ""
    o = ['<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">',
         '<sequence id="secuencia"><name>%s</name><duration>%d</duration>%s' % (escape(nombre), N, R),
         '<timecode>%s<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>' % R,
         '<media><video><format>%s</format>' % (car % (R, w, h, "<colordepth>24</colordepth>")),
         '<track><clipitem id="base-v"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>0</start>'
         '<end>%d</end><in>0</in><out>%d</out><file id="f-base"><name>%s</name><pathurl>%s</pathurl>%s<duration>%d</duration>'
         '<media><video>%s</video>%s</media></file>%s</clipitem></track>'
         % (escape(original.name), N, R, N, N, escape(original.name), escape(_url(original)), R, N, car % (R, w, h, ""), f_audio, enlace),
         "<track>"]
    for c, d, arch, largo in clips:
        o.append('<clipitem id="sub-%03d"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start>'
                 '<end>%d</end><in>0</in><out>%d</out><alphatype>straight</alphatype><file id="f-%03d"><name>%s</name>'
                 '<pathurl>%s</pathurl>%s<duration>%d</duration><media><video>%s</video></media></file></clipitem>'
                 % (c["id"], escape("%03d %s" % (c["id"], texto(c))), largo, R, d.ini, d.fin, d.fin - d.ini, c["id"],
                    escape(arch.name), escape(_url(arch)), R, largo, car % (R, w, h, "")))
    o.append("</track></video>")
    if ch:
        o.append("<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth>"
                 "<samplerate>%d</samplerate></samplecharacteristics></format>" % au["hz"])
        for k in range(1, ch + 1):
            o.append('<track><clipitem id="base-a%d"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s'
                     '<start>0</start><end>%d</end><in>0</in><out>%d</out><file id="f-base"/><sourcetrack><mediatype>audio'
                     '</mediatype><trackindex>%d</trackindex></sourcetrack>%s</clipitem><outputchannelindex>%d'
                     '</outputchannelindex></track>' % (k, escape(original.name), N, R, N, N, k, enlace, k))
        o.append("</audio>")
    o.append("</media></sequence></xmeml>")
    Path(destino).write_text("\n".join(o), "utf8")


def srt(destino, lista, fps):
    def t(n):
        ms = round(n / fps * 1000)
        return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)
    s = "\n".join("%d\n%s --> %s\n%s\n" % (i, t(d.ini), t(d.fin), texto(c, "\n")) for i, (c, d) in enumerate(lista, 1))
    Path(destino).write_text(s, "utf-8-sig")


def tabla(destino, lista, fps):
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bloque", "tipo", "entra_s", "sale_s", "entra_cuadro", "sale_cuadro", "texto"])
        for c, d in lista:
            w.writerow([c["id"], c["tipo"], "%.3f" % (d.ini / fps), "%.3f" % (d.fin / fps), d.ini, d.fin, texto(c)])


JSX = r"""// Crea una composicion con cada linea como texto editable y animado.
// After Effects: Archivo > Secuencias de comandos > Ejecutar archivo de secuencia de comandos
(function () {
  var D = __DATOS__;
  app.beginUndoGroup("Subtitulos editables");
  try {
    if (!app.project) app.newProject();
    var F = D.fps, comp = app.project.items.addComp(D.nombre, D.w, D.h, 1, D.cuadros / F, F), falta = false;
    for (var i = 0; i < D.capas.length; i++) {
      var c = D.capas[i], t0 = c.n / F, vida = c.fin - c.n, k;
      var capa = comp.layers.addText(c.texto);
      capa.name = c.bloque + "  " + c.texto;
      capa.startTime = t0; capa.inPoint = t0; capa.outPoint = c.fin / F;
      var src = capa.property("ADBE Text Properties").property("ADBE Text Document"), doc = src.value;
      doc.resetCharStyle(); doc.resetParagraphStyle();
      doc.justification = ParagraphJustification.LEFT_JUSTIFY;
      doc.font = c.fuente; doc.fontSize = c.px; doc.applyFill = true; doc.applyStroke = false; doc.fillColor = c.color;
      src.setValue(doc);
      if (src.value.font != c.fuente) falta = true;
      var tr = capa.property("ADBE Transform Group"), pos = tr.property("ADBE Position"), op = tr.property("ADBE Opacity");
      tr.property("ADBE Anchor Point").setValue([0, 0]);
      var fx = capa.property("ADBE Effect Parade"), som = fx.addProperty("ADBE Drop Shadow");
      som.property(2).setValue(122); som.property(3).setValue(180);
      som.property(4).setValue(2.5 * D.s); som.property(5).setValue(10 * D.s);
      if (c.modo == "A") {
        var m = Math.max(1, Math.min(Math.round(c.mueve * F), vida - 1));
        for (k = 0; k <= m; k++) pos.setValueAtTime(t0 + k / F, [c.x, c.y + 28 * D.s * Math.pow(1 - k / m, 4)]);
        op.setValueAtTime(t0, 50); op.setValueAtTime(t0 + 1 / F, 100);
        var b = fx.addProperty("ADBE Gaussian Blur 2").property(1);
        b.setValueAtTime(t0, 22 * D.s * c.enfoque); b.setValueAtTime(t0 + Math.min(c.enfoque, vida / F), 0);
      } else {
        pos.setValue([c.x, c.y]);
        for (k = 0; k < 4; k++) op.setValueAtTime(t0 + k / F, 100 * (1 - Math.pow(1 - (k + 1) / 4, 2)));
      }
    }
    comp.openInViewer();
    alert(D.capas.length + " capas de texto listas." + (falta ? "\nFalta instalar Montserrat (carpeta Fuentes)." : ""));
  } catch (e) { alert("Linea " + e.line + ": " + e.toString()); }
  finally { app.endUndoGroup(); }
})();
"""


def jsx(destino, nombre, info, s, lista):
    capas = []
    for c, d in lista:
        for l in d.lineas:
            capas.append({"bloque": "%03d" % c["id"], "texto": l["texto"], "n": d.ini + l["n"], "fin": d.fin,
                          "x": round(l["x"]), "y": round(l["y"]), "px": l["px"], "modo": d.modo,
                          "fuente": "Montserrat-Bold" if l["negrita"] else "Montserrat-Regular",
                          "color": [round(int(l["color"][j:j + 2], 16) / 255, 4) for j in (1, 3, 5)],
                          "enfoque": round(l["enfoque"], 3), "mueve": round(l["mueve"], 3)})
    datos = {"nombre": nombre, "w": info["w"], "h": info["h"], "fps": round(float(info["fps"]), 5),
             "cuadros": info["cuadros"], "s": round(s, 4), "capas": capas}
    # json.dumps escapa las tildes: el archivo queda en ASCII y Adobe lo lee igual en cualquier idioma
    Path(destino).write_text(JSX.replace("__DATOS__", json.dumps(datos)), "ascii")
