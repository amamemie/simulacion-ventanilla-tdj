# Simulación de la ventanilla de recepción de memoriales

**Plataforma de Atención al Público — Tribunal Departamental de Justicia de La Paz**
Simulación de Sistemas (INF-391) · Carrera de Informática · UMSA

Modelo de colas **M/G/c** con disciplina FIFO, programado en Python con la misma
estructura de construcción que ProModel (Locaciones, Entidades, Arribos, Proceso
y Enrutamiento, Opciones de simulación y Output Viewer), según el documento
*Estrategias de Simulación — ProModel*. El motor de eventos discretos es SimPy y
los números aleatorios se generan con un generador propio, sin `random` ni `numpy.random`.

## Sistema simulado

| Elemento | Valor |
|---|---|
| Horario de arribos | 8:00 a 16:00 (480 min). Después del cierre no entra nadie, pero se atiende a quienes siguen en la fila |
| Tiempo entre llegadas | Exponencial, media 2,5 min → `e(2.5)` |
| Revisión de requisitos | Triangular (1, 2, 4) min → `T(1,2,4)` |
| Proporción de observados *p* | Beta(2, 8), generada una vez por día |
| Registro (si es admitido) | Erlang (k = 3, θ = 1) min |
| Escenarios | c = 2, 3 y 4 ventanillas, 30 réplicas cada uno |
| Semillas | réplica r → 1000 + 7·r, iguales en todos los escenarios |

## Instalación y ejecución

Requiere Python 3.10 o superior.

```bash
python -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate
pip install -r requirements.txt

python interfaz.py                 # interfaz gráfica (todo en una ventana)
python main.py                     # 3 escenarios, reportes, Excel y gráficos
python validacion.py               # pruebas M/M/1 (PDF) y M/M/3 (Erlang C)
python animacion.py                # animación del layout en una ventana (c = 3)
python animacion.py --gif          # guarda resultados/animacion_c3.gif
```

Opciones de la animación: `--c 2` (otro número de ventanillas), `--replica 5`
(otra jornada, semilla 1000 + 7·5) y `--paso 1` (minutos simulados por cuadro).

## Interfaz gráfica (`interfaz.py`)

| Zona | Equivalente ProModel | Qué muestra |
|---|---|---|
| Panel izquierdo | Simulación > Opciones | c, réplicas, semilla, horario y parámetros de las distribuciones. **Correr (F10)** |
| Modelo | Construir > Locaciones, Entidades, Arribos, Proceso | Tablas del modelo con los parámetros actuales |
| Layout (animación) | Ventana Layout | Fila que crece y se reduce, ventanillas verde/rojo, reloj y gráfico de la fila durante el día |
| Output Viewer | Output Viewer | Locaciones, actividad de entidades y detalle por réplica |
| Escenarios | — | Comparación de c = 2, 3, 4 con gráficos de espera (IC 95 %) y utilización |
| Validación teórica | Prueba | M/M/1 del PDF y M/M/3 con Erlang C |
| Datos reales | Prueba con el sistema real | Real vs. simulado, error relativo, gráfico y **justificación lista para el informe** |

### Comparación con datos reales

Es el paso final de la metodología: «los datos del modelo se comparan con los
datos reales; si es muy próximo a lo real el modelo está bien, sino es así se
hacen los ajustes necesarios». Funciona como el ejemplo de la panadería: si la
panadería hace 10 panes al día y la simulación da 9, el error es
|10 − 9| / 10 × 100 = 10 %. Aquí se compara lo medido en la ventanilla del TDJ:

- usuarios atendidos por día,
- tiempo medio de espera en la fila,
- tiempo medio de atención en la ventanilla,
- % de memoriales observados,
- tiempo medio entre llegadas.

**Cómo recolectar los datos:** use la plantilla `datos_campo_plantilla.csv` y
anote un usuario por línea durante varias jornadas (se recomiendan al menos 5,
en días distintos de la semana):

```
fecha;hora_llegada;hora_inicio;hora_fin;resultado
2026-11-24;08:03;08:03;08:09;Admitido
2026-11-24;08:05;08:09;08:12;Observado
```

`hora_inicio` es cuando el funcionario empieza a atenderlo. Cárguelo con
**Cargar CSV de campo…**, o escriba los promedios a mano. Ajuste c en el panel
izquierdo al número de ventanillas que funcionaban el día observado.

La interfaz calcula el error relativo de cada indicador, indica si el valor real
cae dentro del IC 95 % de la simulación, redacta la justificación (causas
probables de la diferencia y ajuste propuesto de los parámetros) y la exporta a
.txt o .xlsx. El botón **Cargar ejemplo (ficticio)** solo sirve para probar la
pantalla: esos valores **no son datos reales** y la interfaz lo indica en rojo.

`datos_campo_FICTICIO.csv` contiene 5 jornadas inventadas (1011 registros) para
probar la carga de CSV. Tampoco son datos reales: al cargar un archivo cuyo nombre
contiene «ficticio», la interfaz muestra el mismo aviso en rojo y la justificación
empieza con una advertencia. No deben usarse en el informe.

### Archivos generados en `resultados/`

| Archivo | Contenido |
|---|---|
| `resultados.xlsx` | Hoja **Comparativo** y una hoja por escenario (`c = 2`, `c = 3`, `c = 4`) con las tablas del Output Viewer y el detalle por réplica. Si no está openpyxl, se generan archivos CSV |
| `espera_media_ic95.png` | Espera media en la fila por escenario con su IC del 95 % |
| `utilizacion.png` | % de utilización de las ventanillas por escenario |
| `animacion_c3.gif` | Animación de una jornada con 3 ventanillas |

## Estructura del proyecto

```
simulacion/
├── generadores.py   # Congruencial mixto + exponencial, triangular, Erlang, Beta
├── locaciones.py    # Construir > Locaciones
├── entidades.py     # Construir > Entidades
├── arribos.py       # Construir > Arribos
├── proceso.py       # Construir > Proceso y Enrutamiento
├── simulacion.py    # Simulación > Opciones y motor de eventos (SimPy)
├── reportes.py      # Output Viewer: tablas en consola + Excel/CSV
├── main.py          # Escenarios c = 2, 3, 4 y gráficos
├── validacion.py    # Pruebas contra la teoría de colas
├── animacion.py     # Layout animado (GIF)
├── interfaz.py      # Interfaz gráfica (tkinter + matplotlib)
├── comparacion_real.py       # Comparación con datos reales y justificación
├── datos_campo_plantilla.csv # Plantilla para la observación de campo
├── datos_campo_FICTICIO.csv  # Datos inventados solo para probar la interfaz
├── resultados/               # Excel, gráficos, GIF y capturas de pantalla
├── presentacion/             # Diapositivas de la exposición (PDF, HTML y fuentes)
├── informe/                  # Informe final (.docx y .pdf)
│   └── versiones_anteriores/ # Borradores previos del informe
└── material_clase/           # PDFs de la asignatura usados como referencia
```

## Equivalencias ProModel → Python

| ProModel | Python | Descripción |
|---|---|---|
| **Locaciones** (Construir > Locaciones) | `locaciones.py` → clase `Locacion(nombre, capacidad, unidades)` | `Fila` (cap. inf) y `Ventanilla` (cap. c, c unidades). Recoge entradas, contenido y utilización |
| **Entidades** (Construir > Entidades) | `entidades.py` → clase `Entidad`, `RegistroEntidad` | `Usuario` con atributos: llegada, inicio y fin de atención, observado/admitido, ventanilla |
| **Arribos** (Construir > Arribos) | `arribos.py` → clase `Arribo` | Entidad `Usuario`, Locación `Fila`, Cantidad 1, Primera vez 0, Ocurrencias inf, Frecuencia `e(2.5) min`. La columna Lógica asigna los atributos |
| **Proceso** (ventana Proceso) | `proceso.py` → clase `Proceso`, `operacion_ventanilla()` | `Usuario` en `Fila`: sin operación. `Usuario` en `Ventanilla`: `WAIT t_revision; IF observado = 0 THEN WAIT t_registro` |
| **Enrutamiento** (ventana Enrutamiento) | `proceso.py` → clase `Ruta` | `Fila → Ventanilla` y `Ventanilla → EXIT`, regla *Primero disponible* (cola FIFO de `simpy.Resource`) |
| **Lógica de inicialización** (Información general) | `simulacion.inicializacion_ventanilla()` | Genera `p_observado = B(2, 8)` al inicio de cada día |
| **Opciones de simulación** (Simulación > Opciones) | `simulacion.py` → `OpcionesSimulacion` | Tiempo Sim, número de réplicas, semilla (1000 + 7·r) |
| **Correr** (F10) | `simulacion.correr()` | Motor SimPy que interpreta las tablas de Arribos y de Proceso/Enrutamiento |
| **Output Viewer** (tablas) | `reportes.py` | Locaciones: tiempo programado, capacidad, total de entradas, tiempo por entrada, contenido promedio y máximo, % de utilización. Entidades: total de salidas, tiempo en el sistema y en espera |
| **Layout** (animación) | `animacion.py` | Fila como cuadros y ventanillas verde/rojo |
| Funciones `e()`, `T()`, `ER()`, `B()` y streams | `generadores.py` | Congruencial mixto y transformada inversa / método de Erlang |

## Generadores de números aleatorios

- **Congruencial lineal mixto:** X(n+1) = (a·X(n) + c) mod m, con m = 2³²,
  a = 1 + 4·416131 = 1 664 525 y c = 1 013 904 223. Cumple las condiciones de
  Banks et al. (2010) para el periodo máximo: c es primo relativo a m, y a − 1
  es múltiplo de 4.
- **Exponencial** (transformada inversa): x = −β·ln(1 − R).
- **Triangular** (transformada inversa): x = a + √(R(b−a)(m−a)) si R < (m−a)/(b−a);
  x = b − √((1−R)(b−a)(b−m)) en otro caso.
- **Erlang** (método del producto, Coss, 1994): x = −θ·ln(R₁·R₂·…·Rₖ).
- **Beta(a, b)** = Gₐ / (Gₐ + G_b), con Gₐ y G_b variables Erlang de escala 1.

**Números aleatorios comunes:** la lógica de arribo genera la revisión, el estado
del memorial y el registro de cada usuario en el momento de su llegada, en orden
de arribo. Así, con la misma semilla, cada escenario recibe exactamente los mismos
usuarios, y las diferencias se deben solo al número de ventanillas.

## Notas del modelo

- La primera llegada ocurre en t = 0 (columna *Primera vez* de Arribos).
- Las estadísticas de cada réplica se calculan sobre la duración real de la
  jornada, desde las 8:00 hasta que sale el último usuario. Esa duración es el
  «Tiempo programado» del reporte.
- El IC del 95 % usa t de Student con n − 1 = 29 grados de libertad (t = 2,045).
- **Validación:** se usa una sola corrida de 100 días, igual que en el PDF.
  Con ρ = 0,8 la autocorrelación es alta, así que el error de una corrida depende
  de la semilla. Con la semilla 1000 ambas pruebas se aceptan, pero otras semillas
  pueden dar errores mayores; por ejemplo, la réplica r = 8 da cerca del 20 % en
  la prensa M/M/1.
