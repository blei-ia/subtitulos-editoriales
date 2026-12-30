# Premiere y After Effects

## Qué se puede editar y dónde

| Quiero… | Uso | Conserva el diseño |
|---|---|---|
| Mover, cortar, borrar o alargar un subtítulo | `ABRIR EN PREMIERE.xml` | Sí |
| Cambiar palabras o colores | El agente: `guion.json` y `entregar` | Sí |
| Cambiar palabras a mano, con animación | El `.jsx` en After Effects | Sí |
| Cambiar palabras a mano, dentro de Premiere | `Subtitulos.srt` | No, solo texto y tiempos |

En la secuencia, los subtítulos son video con transparencia: se mueven libremente, pero su texto no se escribe encima. Dilo así, sin prometer texto editable en el XML.

## Abrir

1. Instalar las dos fuentes de `Fuentes`.
2. Archivo > Importar > `ABRIR EN PREMIERE.xml` y abrir la secuencia.
3. Guardar como proyecto de Premiere. Los cambios se guardan ahí.

V1 lleva el original, V2 un clip por subtítulo y A1/A2 el audio. Cada clip trae un segundo de reserva al final (`--cola 2` para más).

## Texto vivo en Premiere

Apagar V2, importar el SRT y arrastrarlo al segundo cero. En las versiones que lo ofrecen, «Gráficos y títulos > Actualizar subtítulo a gráfico» vuelve cada subtítulo un gráfico editable.

## Texto vivo con animación

En After Effects: Archivo > Secuencias de comandos > Ejecutar archivo de secuencia de comandos > el `.jsx`. Crea una composición con una capa de texto por línea. Se lleva a Premiere guardando el proyecto y usando Adobe Dynamic Link.

## Si algo falla

| Qué pasa | Qué hacer |
|---|---|
| Pide ubicar los medios | Señalar `Medios`. Ocurre si la carpeta se movió o llegó de otra computadora |
| El XML no importa | `Medios/Original` en V1 y `Medios/Subtitulos completos.mov` encima, desde cero |
| Borde oscuro raro en las letras | Clic derecho en el clip > Modificar > Interpretar material > alfa directo |
| Letra distinta en After Effects | Instalar Montserrat y reiniciar el programa |
| Otro editor | DaVinci Resolve importa el XML. En CapCut o Final Cut, usar `Subtitulos completos.mov` |
