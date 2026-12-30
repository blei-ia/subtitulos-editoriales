# Subtítulos editoriales

**Le das un video hablado a tu agente de IA y te devuelve una carpeta lista: el video subtitulado y los editables para Premiere Pro.** Funciona con Claude Code, Codex, Antigravity y otros agentes que puedan ejecutar comandos.

![Subtítulos que entran desenfocados y se aclaran al ritmo de la voz](docs/demo.gif)

![Seis formas de componer una frase, con letra fina, letra gruesa y un color de acento](docs/tipos.jpg)

## Qué recibes

```text
Mi video - Subtitulado/
├── 1 - VIDEO FINAL/      el video subtitulado, listo para publicar
├── 2 - PREMIERE/
│   ├── ABRIR EN PREMIERE.xml           cada subtítulo en su propio clip
│   ├── Subtitulos.srt                  texto y tiempos
│   ├── Textos para After Effects.jsx   texto editable con su animación
│   ├── Fuentes/
│   └── Medios/
├── 3 - GUION/            texto, diseño y tiempos que usa el agente
└── LEEME.txt             cómo editar, paso a paso
```

En Premiere puedes **mover, cortar, borrar o alargar** cada subtítulo sin perder el diseño. Cada clip trae un segundo de reserva al final.

## Instalar

Abre tu agente y pega esto:

```text
Instala esta skill en tu carpeta de skills: https://github.com/blei-ia/subtitulos-editoriales
Después ejecuta su diagnóstico y pídeme permiso para instalar lo que falte.
```

Abre una sesión nueva y pide:

```text
Subtitula este video con subtitulos-editoriales: C:\ruta\entrevista.mp4
Nombres que se dicen: Dra. Ana Ruiz, Clínica Norte.
```

<details>
<summary>Instalarla a mano</summary>

```bash
git clone https://github.com/blei-ia/subtitulos-editoriales
cd subtitulos-editoriales
python -m pip install -r requirements.txt
python scripts/subtitular.py diagnostico
```

Pon la carpeta donde tu agente guarda sus skills (en Claude Code, `~/.claude/skills/`). Si tu agente no usa skills, ábrelo dentro de esta carpeta: leerá `AGENTS.md`.

Necesitas [Python](https://www.python.org) 3.10 o más nuevo y [FFmpeg](https://ffmpeg.org/download.html). La primera transcripción descarga un modelo de voz de alrededor de 1,5 GB. Después todo corre en tu computadora, sin claves.
</details>

## Corregir

| Quiero… | Cómo |
|---|---|
| Cambiar una palabra o un color | «En el bloque 12 pon *magnificación* y vuelve a entregar» |
| Mover o alargar un subtítulo | En Premiere, sobre el clip de la pista V2 |
| Escribir los textos a mano | El `.jsx` en After Effects, o el `.srt` en Premiere (sin diseño) |
| Otro color de marca | «Usa #4FB3FF como acento» |

Los clips de Premiere son video con transparencia: se mueven, pero su texto no se escribe encima. [Más sobre la edición](referencias/premiere.md).

## Probarla sin grabar nada

```bash
python ejemplo/fondo.py
python scripts/subtitular.py preparar ejemplo/demo.mp4 --palabras ejemplo/palabras.json --salida demo
cp ejemplo/guion.json "demo/3 - GUION/guion.json"
python scripts/subtitular.py entregar demo
```

## Bueno saber

- Probada en Windows con video vertical, horizontal, girado, HDR y de cuadros variables. El XML se verificó con un lector independiente (OpenTimelineIO). **Todavía no se comprobó dentro de Premiere ni de After Effects**: si algo no abre, `Medios/Subtitulos completos.mov` se pone encima del original y funciona como respaldo.
- Los clips con transparencia pesan: calcula unos 10 MB por segundo de video, más el original.
- El audio se copia sin tocarlo cuando es AAC.

Código con licencia [MIT](LICENSE). Montserrat, con licencia [SIL OFL](fuentes/OFL.txt).
