# Diseño y formato del guion

## Formato

```json
{
  "nombre": "Entrevista",
  "video": "Original.mp4",
  "estilo": {"acento": "#ECC894", "escala": 1.0, "zona_segura": true},
  "bloques": [
    {"tipo": "B1", "entra": 0.21, "sale": 0.64, "lineas": [{"texto": "Hola,", "t": 0.21}]},
    {"tipo": "A1", "entra": 0.64, "sale": 1.94, "lineas": [
      {"texto": "mucha", "t": 0.64},
      {"texto": "más precisión", "t": 0.92, "color": "acento"}]}
  ]
}
```

- `entra`, `sale` y `t` van en segundos. `t` es el momento en que empieza a oírse la primera palabra de esa línea: cópialo de `palabras.json` (`p` palabra, `a` inicio, `b` final).
- Opcionales por bloque: `"zona": "arriba"` cuando la cara o el producto ocupan el centro, o `"y": 0.55` (altura de 0 a 1).
- En `estilo`: `escala` agranda o achica todo, `centro_x` y `base_y` (de 0 a 1) mueven el conjunto, `base` cambia el blanco.
- Con `zona_segura`, en vertical el texto queda dentro de lo que TikTok, Reels y Shorts dejan libre.

## Tipos de bloque

**Lectura** (letra fina, aparece suave). Más o menos el 55 % del video.

| Tipo | Líneas | Cuándo |
|---|---|---|
| `B1` | 1 | 1 a 3 palabras que conectan ideas |
| `B2` | 2 | Una frase corriente algo más larga |

**Impacto** (fino + grueso, sube y se enfoca). Para lo que la persona quiere que se recuerde.

| Tipo | Líneas | Forma | Cuándo |
|---|---|---|---|
| `A1` | 2 | fina arriba, GRUESA abajo, centradas | Nombres, cargos, datos |
| `A2` | 2 | fina arriba a la izquierda, GRUESA ancha abajo | Modificador corto y frase ancha |
| `A3` | 3 | fina y dos GRUESAS | Una promesa en tres golpes |
| `A4` | 3 | fina al costado, dos GRUESAS apiladas | «sin / con / por» y dos palabras |
| `A5` | 2 | fina y GRUESA en la misma línea | Golpe rápido de dos palabras |
| `A6` | 3 o 4 | escalera en diagonal | Enumeraciones |
| `A7` | 1 o 2 | todo GRUESO | Una palabra que se sostiene sola |
| `A8` | 2 | GRUESA arriba, fina abajo a la derecha | Cierre o contraste |
| `MARCA` | 1 o 2 | nombre grande y bajada | Cuando se menciona la marca |

Cada tipo exige esa cantidad de líneas, en el orden en que se dicen.

## Criterio

1. **Agrupa por sentido y respiración.** No dejes «de», «la» o «que» colgando al final de un bloque.
2. **No más de tres `B1` seguidos**, ni el mismo tipo `A` dos veces seguidas.
3. **Un solo color de acento**, en una palabra cada 4 a 6 segundos: cifras, productos, la idea de la frase. Si todo destaca, nada destaca.
4. **El dato va en la línea gruesa.** Las palabras de enlace van en la fina.
5. **Tiempo para leer.** Un bloque `A` necesita al menos 0,6 s y su última línea 0,3 s. Si se habla más rápido, usa `B1`.
6. **El texto nunca se adelanta a la voz** ni pasa de un plano al siguiente: los cortes están en `cortes.json`.
7. **Sin huecos cortos.** Si faltan menos de 0,35 s para el siguiente bloque, estira `sale` hasta que se toquen.
8. Mayúsculas y puntuación normales. Sin cajas, contornos ni emojis.
