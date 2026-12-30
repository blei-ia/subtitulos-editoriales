---
name: subtitulos-editoriales
description: Subtitula videos hablados con un estilo editorial sobrio (Montserrat, dos pesos, un solo color de acento, entradas con enfoque) y entrega una carpeta con el video final y los editables para Premiere Pro y After Effects. Usar cuando pidan subtitular un video, reel, entrevista o testimonio, "ponle los subtítulos editoriales", o subtítulos que después se puedan editar en Premiere.
---

# Subtítulos editoriales

Entra un video hablado. Sale una carpeta con el video subtitulado, una secuencia para Premiere con cada subtítulo en su propio clip, el SRT, los textos para After Effects y las fuentes.

`SKILL` es la carpeta de este archivo. En macOS y Linux el comando puede ser `python3`.

## Flujo

1. **Diagnóstico** (solo la primera vez): `python SKILL/scripts/subtitular.py diagnostico`. Si falta algo, pide permiso e instálalo.
2. **Preparar:** `python SKILL/scripts/subtitular.py preparar "video.mp4" --idioma es --nombres "nombres propios y términos del video"`. Crea `video - Subtitulado/` junto al original, transcribe y deja un guion borrador. Tarda: ejecútalo en segundo plano si puedes. Con `--salida` eliges otra carpeta.
3. **Mejorar el guion.** Es el paso que más cambia el resultado. Lee `3 - GUION/palabras.json` completo y corrige `3 - GUION/guion.json` según [el diseño](referencias/diseno.md): ortografía, nombres, grupos de palabras, tipo de bloque y acentos. Si no sabes cómo se escribe un nombre, pregúntalo.
4. **Mirar:** `python SKILL/scripts/subtitular.py fotos "CARPETA"`. Abre `3 - GUION/hoja-revision.jpg`. Ningún texto puede tapar caras, manos ni productos. Corrige y repite; `--bloques 4,9,12` muestra solo esos.
5. **Revisar:** `python SKILL/scripts/subtitular.py revisar "CARPETA"`. Corrige todo ERROR. Lee cada AVISO: «Texto distinto a lo oído» debe ser una corrección tuya, no un olvido.
6. **Entregar:** `python SKILL/scripts/subtitular.py entregar "CARPETA"`. En segundo plano si el video pasa de 30 s. Después ejecuta `revisar` otra vez y mira tres cuadros del MP4 final.
7. **Responder** con la ruta de la carpeta, qué archivo abrir en Premiere y cualquier palabra dudosa.

Para una prueba rápida, `entregar "CARPETA" --borrador` hace solo un MP4 liviano.

## Reglas

- El video y el audio originales no se tocan. No agregues música, efectos, zooms ni cortes si no los piden.
- Transcribe lo que la persona dice. Quita muletillas, pero no cambies el sentido ni agregues palabras.
- Para corregir algo ya entregado, cambia `guion.json` y repite `entregar`: rehace el video y los editables juntos. Avisa antes si la persona ya movió clips en Premiere, porque sus cambios viven en su proyecto y no vuelven al guion.
- Los archivos dentro de `2 - PREMIERE/Medios` no se renombran: la secuencia los busca por su ruta.

## Referencias

- [Diseño y formato del guion](referencias/diseno.md): leer siempre antes del paso 3.
- [Premiere y After Effects](referencias/premiere.md): leer cuando pregunten cómo editar o algo no abra.
