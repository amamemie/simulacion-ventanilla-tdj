# Presentación del proyecto

Diapositivas para la exposición final (11 minutos), armadas según el reparto del grupo:

| Sección | Presenta | Tiempo | Diapositivas |
|---|---|---|---|
| Portada e índice | Chema | ~20 s | 1–2 |
| Marco referencial | Chema | 1 min | 3–5 |
| Marco teórico (mapa conceptual) | Reuz | 1,5 min | 6–8 |
| Descripción informal | Waldo | ~2 min | 9–10 |
| Descripción formal | Dilan | ~2 min | 11–12 |
| Software: estructura, interfaz, resultados y gráficos | Luis | ~2,5 min | 13–16 |
| Pruebas: validación con la teoría de colas | Reuz | ~45 s | 17 |
| Pruebas: comparación con el sistema real | Chema | ~45 s | 18 |
| Conclusiones y recomendaciones | Chema | 0,5 min | 19–20 |
| Cierre y preguntas | — | — | 21 |

Tiempo por persona: Chema ~2¼ min · Reuz ~2¼ min · Waldo ~2 min · Dilan ~2 min · Luis ~2½ min.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `Presentacion_Simulacion_Ventanilla_TDJ.pdf` | Las 21 diapositivas en PDF (16:9), para proyectar o imprimir |
| `Guia_de_estudio.pdf` | Guía de estudio para el grupo (A4, 11 páginas): resumen de cada sección con sus números clave, explicación del código, dónde están las variables aleatorias y preguntas probables. Su fuente es `fuente/guia_estudio.html` |
| `presentacion.html` | La misma presentación como página web; se abre con doble clic en el navegador (necesita la carpeta `img/` al lado) |
| `fuente/` | Archivos fuente de cada diapositiva (`slides/*.html`), estilos (`deck.css`) e índice (`deck.json`). Las notas del orador con el guion de cada presentador están en la etiqueta `<aside>` de cada diapositiva |
| `img/` | Escudo, captura de la interfaz y gráficos usados en las diapositivas |
| `generar.py` | Regenera `presentacion.html` desde `fuente/` (el comando para el PDF está en su encabezado) |

La versión editable en línea, con modo presentación, notas del orador y exportación a PowerPoint, está en Claude: <https://claude.ai/artifact/2vKiB7bBYUg77vxpwpbj99> (privada: hay que compartirla desde su menú Share para que otros la abran).
