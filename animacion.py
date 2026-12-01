"""
ANIMACIÓN DEL LAYOUT
Equivalente ProModel: la ventana Layout durante la corrida, donde se ven las
entidades en la Fila y las locaciones cambiando de estado.

Se simula una jornada (8:00 a cierre) con c = 3 ventanillas, guardando el
historial de las locaciones, y luego se reproduce con matplotlib.animation:
  * la Fila se dibuja como cuadros que crecen y se reducen;
  * cada ventanilla cambia de color: verde = LIBRE, rojo = OCUPADA.

Uso:
  python animacion.py                    # muestra la animación en una ventana
  python animacion.py --gif              # guarda resultados/animacion_c3.gif
  python animacion.py --c 2 --gif        # otro número de ventanillas
"""
import argparse
import bisect
import os

import matplotlib

from simulacion import OpcionesSimulacion, correr_replica, modelo_ventanilla

LIBRE = "#0ca30c"
OCUPADA = "#e34948"
USUARIO = "#2a78d6"
TINTA = "#0b0b0b"
TINTA_2 = "#52514e"
FONDO = "#fcfcfb"
MAX_VISIBLES = 16           # cuadros de la fila que se dibujan; el resto se indica con +n


def simular_jornada(c, semilla_base, replica):
    """Corre una jornada con trazado del historial (Simulación > Correr con animación)."""
    opciones = OpcionesSimulacion(tiempo_sim=480, replicas=1, semilla_base=semilla_base, trazar=True)
    return correr_replica(modelo_ventanilla(c), opciones, replica)


def estado_en(historial, tiempos, t):
    """Devuelve el último estado registrado de una locación hasta el instante t."""
    i = bisect.bisect_right(tiempos, t) - 1
    return historial[max(i, 0)]


def construir_animacion(resultado, c, paso=2.0):
    """Arma la figura del layout y la FuncAnimation de la jornada."""
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation
    from matplotlib.patches import FancyArrowPatch, Rectangle

    hist_fila = resultado["historial"]["Fila"]
    hist_vent = resultado["historial"]["Ventanilla"]
    t_fila = [h[0] for h in hist_fila]
    t_vent = [h[0] for h in hist_vent]
    usuarios = {u.id: u for u in resultado["salidas"]["Usuario"]}
    fines = sorted(u.t_fin for u in usuarios.values())
    fines_obs = sorted(u.t_fin for u in usuarios.values() if u.observado)
    duracion = resultado["duracion"]
    p_obs = resultado["variables"]["p_observado"]

    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=90)
    fig.patch.set_facecolor(FONDO)
    ax.set_facecolor(FONDO)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 60)
    ax.axis("off")
    ax.set_title("Layout — Ventanilla de recepción de memoriales (TDJ La Paz)",
                 loc="left", fontsize=13, fontweight="bold", color=TINTA)

    # Locación Fila (como el "Box" del PDF)
    ax.add_patch(Rectangle((4, 22), 54, 14, fill=False, ec=TINTA_2, lw=1.2, ls="--"))
    ax.text(4, 37.5, "Fila (cap. inf)", fontsize=10, color=TINTA_2)
    ax.add_patch(FancyArrowPatch((0, 29), (4, 29), arrowstyle="-|>", mutation_scale=14, color=TINTA_2))
    ax.text(0, 20, "Arribos\ne(2.5) min", fontsize=8, color=TINTA_2, va="top")
    cuadros = []
    for k in range(MAX_VISIBLES):
        # el primero de la fila queda a la derecha, junto a las ventanillas
        x = 54.5 - k * 3.2
        r = Rectangle((x, 27), 2.6, 4, color=USUARIO, visible=False)
        ax.add_patch(r)
        cuadros.append(r)
    txt_mas = ax.text(5, 32.5, "", fontsize=9, color=TINTA, fontweight="bold")
    txt_fila = ax.text(31, 18.5, "", ha="center", fontsize=10, color=TINTA)

    # Locación Ventanilla con c unidades
    alto = min(12, 48 / c)
    ventanillas, textos_v, textos_u = [], [], []
    for j in range(c):
        y = 52 - (j + 1) * (alto + 2) + 2
        ax.add_patch(FancyArrowPatch((58.5, 29), (66, y + alto / 2), arrowstyle="-|>",
                                     mutation_scale=10, color=TINTA_2, lw=0.8))
        rect = Rectangle((66, y), 18, alto, color=LIBRE)
        ax.add_patch(rect)
        ventanillas.append(rect)
        textos_v.append(ax.text(75, y + alto * 0.62, "", ha="center", va="center",
                                fontsize=9, color="white", fontweight="bold"))
        textos_u.append(ax.text(75, y + alto * 0.22, "", ha="center", va="center",
                                fontsize=8, color="white"))
        ax.add_patch(FancyArrowPatch((84, y + alto / 2), (91, 29), arrowstyle="-|>",
                                     mutation_scale=10, color=TINTA_2, lw=0.8))
    ax.text(91.5, 29, "EXIT", va="center", fontsize=11, fontweight="bold", color=TINTA)

    # Reloj y contadores (como la barra de estado de ProModel)
    txt_reloj = ax.text(4, 52, "", fontsize=20, fontweight="bold", color=TINTA, family="monospace")
    txt_info = ax.text(4, 46, "", fontsize=9, color=TINTA_2)
    ax.text(4, 4, f"c = {c} ventanillas  |  semilla {resultado['semilla']}  |  "
                  f"p observado del día = {p_obs:.3f}", fontsize=8, color=TINTA_2)
    ax.add_patch(Rectangle((66, 3), 2.5, 2.5, color=LIBRE))
    ax.text(69.5, 4.2, "Libre", fontsize=8, va="center", color=TINTA_2)
    ax.add_patch(Rectangle((76, 3), 2.5, 2.5, color=OCUPADA))
    ax.text(79.5, 4.2, "Ocupada", fontsize=8, va="center", color=TINTA_2)

    tiempos = [k * paso for k in range(int(duracion // paso) + 2)]
    tiempos[-1] = duracion

    def actualizar(i):
        t = tiempos[i]
        _, en_fila, _ = estado_en(hist_fila, t_fila, t)
        _, _, ocupantes = estado_en(hist_vent, t_vent, t)
        for k, r in enumerate(cuadros):
            r.set_visible(k < en_fila)
        txt_mas.set_text(f"+{en_fila - MAX_VISIBLES}" if en_fila > MAX_VISIBLES else "")
        txt_fila.set_text(f"En fila: {en_fila}")
        for j in range(c):
            if ocupantes[j]:
                u = usuarios[ocupantes[j][0]]
                ventanillas[j].set_color(OCUPADA)
                textos_v[j].set_text(f"Ventanilla {j + 1}\nOCUPADA")
                fase = "revisión" if t < u.t_inicio + u.t_revision else "registro"
                textos_u[j].set_text(f"Usuario {u.id} · {fase}")
            else:
                ventanillas[j].set_color(LIBRE)
                textos_v[j].set_text(f"Ventanilla {j + 1}\nLIBRE")
                textos_u[j].set_text("")
        hh, mm = divmod(int(8 * 60 + t), 60)
        estado = "ABIERTO" if t < 480 else "CERRADO: atendiendo a la fila"
        txt_reloj.set_text(f"{hh:02d}:{mm:02d}")
        txt_info.set_text(f"{estado}\nAtendidos: {bisect.bisect_right(fines, t)}   "
                          f"Observados: {bisect.bisect_right(fines_obs, t)}")
        return cuadros + ventanillas + textos_v + textos_u + [txt_mas, txt_fila, txt_reloj, txt_info]

    anim = FuncAnimation(fig, actualizar, frames=len(tiempos), interval=80, blit=False)
    return fig, anim


def main():
    parser = argparse.ArgumentParser(description="Animación del layout de la ventanilla")
    parser.add_argument("--c", type=int, default=3, help="número de ventanillas (por defecto 3)")
    parser.add_argument("--replica", type=int, default=0, help="réplica r; semilla = 1000 + 7·r")
    parser.add_argument("--paso", type=float, default=2.0, help="minutos simulados por cuadro")
    parser.add_argument("--gif", nargs="?", const="", default=None,
                        help="guarda la animación como .gif (ruta opcional)")
    args = parser.parse_args()

    if args.gif is not None:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import PillowWriter

    resultado = simular_jornada(args.c, 1000, args.replica)
    fig, anim = construir_animacion(resultado, args.c, args.paso)
    if args.gif is not None:
        ruta = args.gif or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "resultados", f"animacion_c{args.c}.gif")
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        anim.save(ruta, writer=PillowWriter(fps=12))
        print(f"Animación guardada en {os.path.relpath(ruta)}")
    else:
        plt.show()


if __name__ == "__main__":
    main()
