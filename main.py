"""
PROGRAMA PRINCIPAL
Simulación de la ventanilla de recepción de memoriales
Plataforma de Atención al Público - Tribunal Departamental de Justicia de La Paz
Simulación de Sistemas (INF-391) - Carrera de Informática, UMSA

Equivalente ProModel: abrir el modelo, Simulación > Correr (F10) para cada
escenario y revisar los resultados en el Output Viewer.

Escenarios: c = 2, 3 y 4 ventanillas, 30 réplicas cada uno. Todos usan las
mismas semillas (1000 + 7·r), por lo que reciben la misma secuencia de
usuarios: las diferencias se deben solo al número de ventanillas.

Uso:  python main.py
"""
import os

import matplotlib
matplotlib.use("Agg")                 # genera los gráficos sin abrir ventanas
import matplotlib.pyplot as plt

from reportes import exportar, fila_comparativa, imprimir_reporte, imprimir_tabla, resumir
from simulacion import OpcionesSimulacion, correr, modelo_ventanilla

ESCENARIOS = (2, 3, 4)
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados")

# Estilo de los gráficos (una sola serie por gráfico)
AZUL = "#2a78d6"
TINTA = "#0b0b0b"
TINTA_2 = "#52514e"
REJILLA = "#e4e3df"


def imprimir_modelo(modelo):
    """Muestra las tablas de construcción del modelo, como las ventanas de ProModel."""
    print("=" * 100)
    print(f" MODELO: {modelo.nombre}")
    print("=" * 100)
    imprimir_tabla("Construir > Locaciones", [
        {"Nombre": l.nombre, "Cap.": "inf" if l.es_infinita else l.capacidad,
         "Unidades": l.unidades, "Reglas": "FIFO"} for l in modelo.locaciones])
    imprimir_tabla("Construir > Entidades", [{"Nombre": e} for e in modelo.entidades])
    imprimir_tabla("Construir > Arribos", [a.fila_tabla() for a in modelo.arribos])
    imprimir_tabla("Construir > Proceso y Enrutamiento", [p.fila_tabla() for p in modelo.procesos])


def _estilo(ax, titulo, etiqueta_y):
    ax.set_title(titulo, loc="left", fontsize=12, color=TINTA, fontweight="bold")
    ax.set_ylabel(etiqueta_y, color=TINTA_2)
    ax.set_xlabel("Número de ventanillas (c)", color=TINTA_2)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(REJILLA)
    ax.tick_params(colors=TINTA_2)


def graficar(resumenes, carpeta):
    """Gráficos de la espera media (con IC 95 %) y de la utilización por escenario."""
    etiquetas = [f"c = {r['c']}" for r in resumenes]
    replicas = resumenes[0]["replicas"]
    archivos = []

    # 1) Espera media con intervalo de confianza del 95 %
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    wq = [r["wq"] for r in resumenes]
    ic = [r["ic_wq"] for r in resumenes]
    ax.bar(etiquetas, wq, width=0.5, color=AZUL, yerr=ic, capsize=6,
           error_kw={"ecolor": TINTA_2, "elinewidth": 1.2})
    for x, (v, e) in enumerate(zip(wq, ic)):
        ax.text(x, v + e + max(wq) * 0.02, f"{v:.2f} ± {e:.2f}", ha="center",
                va="bottom", fontsize=9, color=TINTA)
    _estilo(ax, "Espera media en la fila por escenario", "Espera media Wq (min)")
    ax.set_ylim(0, max(w + e for w, e in zip(wq, ic)) * 1.18)
    fig.text(0.01, 0.01, f"Barras de error: IC 95 % (t de Student), {replicas} réplicas por escenario",
             fontsize=8, color=TINTA_2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    ruta = os.path.join(carpeta, "espera_media_ic95.png")
    fig.savefig(ruta)
    plt.close(fig)
    archivos.append(ruta)

    # 2) Utilización de las ventanillas
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=150)
    util = [fila_comparativa(r)["% Utilización Ventanilla"] for r in resumenes]
    ax.bar(etiquetas, util, width=0.5, color=AZUL)
    for x, v in enumerate(util):
        ax.text(x, v + 1.5, f"{v:.1f} %", ha="center", va="bottom", fontsize=9, color=TINTA)
    _estilo(ax, "Utilización de las ventanillas por escenario", "% Utilización")
    ax.set_ylim(0, 105)
    fig.text(0.01, 0.01, f"Promedio de {replicas} réplicas; utilización = contenido promedio / capacidad",
             fontsize=8, color=TINTA_2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    ruta = os.path.join(carpeta, "utilizacion.png")
    fig.savefig(ruta)
    plt.close(fig)
    archivos.append(ruta)
    return archivos


def main():
    os.makedirs(CARPETA, exist_ok=True)
    opciones = OpcionesSimulacion(tiempo_sim=480, replicas=30, semilla_base=1000)
    imprimir_modelo(modelo_ventanilla(3))

    resumenes = []
    for c in ESCENARIOS:
        modelo = modelo_ventanilla(c)
        resultados = correr(modelo, opciones)          # Simulación > Correr
        res = resumir(modelo.nombre, resultados, opciones, c=c)
        imprimir_reporte(res)                          # Output Viewer
        resumenes.append(res)

    print("\n" + "=" * 100)
    print(" COMPARACIÓN DE ESCENARIOS")
    print("=" * 100)
    imprimir_tabla(f"Promedio de {opciones.replicas} réplicas por escenario",
                   [fila_comparativa(r) for r in resumenes],
                   ["Ventanillas (c)", "Espera media Wq (min)", "IC 95 % ±", "Espera máxima (min)",
                    "Contenido prom. Fila (Lq)", "Tiempo en sistema W (min)",
                    "% Utilización Ventanilla", "Usuarios atendidos", "Admitidos", "Observados",
                    "Cierre real"])

    archivos = exportar(resumenes, os.path.join(CARPETA, "resultados.xlsx"))
    archivos += graficar(resumenes, CARPETA)
    print("\nArchivos generados:")
    for a in archivos:
        print("  -", os.path.relpath(a))


if __name__ == "__main__":
    main()
