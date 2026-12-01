"""
INTERFAZ GRÁFICA DEL SIMULADOR
Ventanilla de recepción de memoriales - Tribunal Departamental de Justicia de La Paz
Simulación de Sistemas (INF-391) - Carrera de Informática, UMSA

Equivalente ProModel: el entorno completo del programa.
  * Panel izquierdo ........ Simulación > Opciones (parámetros y F10 Correr)
  * Pestaña Modelo ......... Construir > Locaciones / Entidades / Arribos / Proceso
  * Pestaña Layout ......... ventana Layout con la animación de la corrida
  * Pestaña Output Viewer .. tablas de resultados
  * Pestaña Escenarios ..... comparación de c = 2, 3 y 4 ventanillas
  * Pestaña Validación ..... prueba contra la teoría de colas (M/M/1 y M/M/c)
  * Pestaña Datos reales ... prueba contra el sistema real (error relativo y
                             justificación, como el ejemplo "10 panes reales
                             contra 9 simulados")

Uso:  python interfaz.py
"""
import bisect
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import comparacion_real as cr
from generadores import ER, T
from reportes import (COLUMNAS_ENTIDADES, COLUMNAS_LOCACIONES, a_reloj, fila_comparativa,
                      filas_por_replica, resumir)
from simulacion import OpcionesSimulacion, correr, correr_replica, modelo_ventanilla
from validacion import CRITERIO, datos_prueba_mmc, datos_prueba_prensa, error_relativo

CARPETA = os.path.dirname(os.path.abspath(__file__))

# Colores
AZUL = "#2a78d6"
AZUL_OSCURO = "#1c5cab"
VERDE = "#0ca30c"
ROJO = "#e34948"
TINTA = "#0b0b0b"
TINTA_2 = "#52514e"
REJILLA = "#e4e3df"
FONDO = "#fcfcfb"
PANEL = "#f0efec"


def fmt(v, dec=2):
    """Da formato a un valor para mostrarlo en una tabla."""
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, float):
        return f"{v:,.{dec}f}"
    return str(v)


def estilo_ejes(ax, titulo, ylabel, xlabel=None):
    """Estilo común de los gráficos de matplotlib."""
    ax.set_title(titulo, loc="left", fontsize=10, fontweight="bold", color=TINTA)
    ax.set_ylabel(ylabel, color=TINTA_2, fontsize=9)
    if xlabel:
        ax.set_xlabel(xlabel, color=TINTA_2, fontsize=9)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(REJILLA)
    ax.tick_params(colors=TINTA_2, labelsize=8)


class Tabla(ttk.Frame):
    """Treeview con barra de desplazamiento (tabla del Output Viewer)."""

    def __init__(self, padre, columnas, alto=6, anchos=None):
        super().__init__(padre)
        self.columnas = columnas
        self.tree = ttk.Treeview(self, columns=columnas, show="headings", height=alto)
        for i, col in enumerate(columnas):
            self.tree.heading(col, text=col)
            ancho = (anchos or {}).get(col, max(70, min(220, 8 * len(col))))
            self.tree.column(col, width=ancho, anchor="w" if i == 0 else "e", stretch=True)
        sy = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.tag_configure("ok", foreground="#08750b")
        self.tree.tag_configure("mal", foreground="#b42525")

    def llenar(self, filas, etiqueta=None):
        self.tree.delete(*self.tree.get_children())
        for f in filas:
            tags = (etiqueta(f),) if etiqueta else ()
            self.tree.insert("", "end", values=[fmt(f.get(c)) for c in self.columnas], tags=tags)


class Simulador(tk.Tk):
    """Ventana principal del simulador."""

    def __init__(self):
        super().__init__()
        self.title("Simulador — Ventanilla de recepción de memoriales (TDJ La Paz)")
        self.geometry("1360x860")
        self.minsize(1100, 700)
        self.configure(bg=PANEL)
        self._estilos()

        self.resumenes = {}         # c -> resumen de réplicas
        self.c_actual = None
        self.traza = None           # réplica con historial para el Layout
        self.anim_t = 0.0
        self.anim_activa = False
        self.reales_ejemplo = False

        self._panel_opciones()
        self.nb = ttk.Notebook(self)
        self.nb.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=8)
        self._tab_modelo()
        self._tab_layout()
        self._tab_output()
        self._tab_escenarios()
        self._tab_validacion()
        self._tab_reales()

        self.bind("<F10>", lambda e: self.correr())
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self.after(200, self.correr)

    # ================================================================ ESTILOS
    def _estilos(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=PANEL, foreground=TINTA, font=("Segoe UI", 10))
        st.configure("TNotebook", background=PANEL)
        st.configure("TNotebook.Tab", padding=(14, 6), font=("Segoe UI", 10, "bold"))
        st.map("TNotebook.Tab", background=[("selected", FONDO)])
        st.configure("TFrame", background=FONDO)
        st.configure("Panel.TFrame", background=PANEL)
        st.configure("TLabel", background=FONDO)
        st.configure("Panel.TLabel", background=PANEL)
        st.configure("Titulo.TLabel", font=("Segoe UI", 13, "bold"), background=FONDO)
        st.configure("PanelTitulo.TLabel", font=("Segoe UI", 12, "bold"), background=PANEL)
        st.configure("Sub.TLabel", foreground=TINTA_2, background=FONDO, font=("Segoe UI", 9))
        st.configure("PanelSub.TLabel", foreground=TINTA_2, background=PANEL, font=("Segoe UI", 9))
        st.configure("Aviso.TLabel", foreground="white", background=ROJO, font=("Segoe UI", 10, "bold"),
                     padding=6)
        st.configure("TLabelframe", background=PANEL)
        st.configure("TLabelframe.Label", background=PANEL, font=("Segoe UI", 10, "bold"))
        st.configure("Fondo.TLabelframe", background=FONDO)
        st.configure("Fondo.TLabelframe.Label", background=FONDO, font=("Segoe UI", 10, "bold"))
        st.configure("Accion.TButton", font=("Segoe UI", 11, "bold"), foreground="white",
                     background=AZUL, padding=8)
        st.map("Accion.TButton", background=[("active", AZUL_OSCURO)])
        st.configure("Treeview", rowheight=24, font=("Segoe UI", 9), background="white",
                     fieldbackground="white")
        st.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#1f4e79",
                     foreground="white")
        st.map("Treeview.Heading", background=[("active", "#2b5f8f")])

    # ========================================================= PANEL DE OPCIONES
    def _panel_opciones(self):
        p = ttk.Frame(self, style="Panel.TFrame", padding=12)
        p.pack(side="left", fill="y")
        ttk.Label(p, text="Opciones de simulación", style="PanelTitulo.TLabel").pack(anchor="w")
        ttk.Label(p, text="Simulación > Opciones (ProModel)", style="PanelSub.TLabel").pack(anchor="w", pady=(0, 8))

        self.v = {
            "c": tk.IntVar(value=3), "replicas": tk.IntVar(value=30), "semilla": tk.IntVar(value=1000),
            "jornada": tk.DoubleVar(value=480), "media": tk.DoubleVar(value=2.5),
            "tri_a": tk.DoubleVar(value=1), "tri_m": tk.DoubleVar(value=2), "tri_b": tk.DoubleVar(value=4),
            "er_k": tk.IntVar(value=3), "er_t": tk.DoubleVar(value=1.0),
            "beta_a": tk.IntVar(value=2), "beta_b": tk.IntVar(value=8),
        }

        def grupo(titulo, campos):
            g = ttk.LabelFrame(p, text=titulo, padding=8)
            g.pack(fill="x", pady=4)
            for i, (txt, clave, desde, hasta, paso) in enumerate(campos):
                ttk.Label(g, text=txt, style="Panel.TLabel").grid(row=i, column=0, sticky="w", pady=2)
                ttk.Spinbox(g, textvariable=self.v[clave], from_=desde, to=hasta, increment=paso,
                            width=8).grid(row=i, column=1, sticky="e", padx=(8, 0))
            g.columnconfigure(0, weight=1)

        grupo("Corrida", [("Ventanillas (c)", "c", 1, 8, 1),
                          ("Réplicas", "replicas", 1, 200, 1),
                          ("Semilla base (1000 + 7·r)", "semilla", 1, 10 ** 9, 1),
                          ("Horario de arribos (min)", "jornada", 60, 720, 30)])
        grupo("Arribos: e(media)", [("Media entre llegadas (min)", "media", 0.5, 30, 0.1)])
        grupo("Revisión: T(a, m, b)", [("a (mínimo)", "tri_a", 0, 30, 0.5),
                                       ("m (moda)", "tri_m", 0, 30, 0.5),
                                       ("b (máximo)", "tri_b", 0, 60, 0.5)])
        grupo("Registro: Erlang(k, θ)", [("k (fases)", "er_k", 1, 10, 1),
                                         ("θ (min)", "er_t", 0.1, 10, 0.1)])
        grupo("Observados: Beta(a, b)", [("a", "beta_a", 1, 20, 1), ("b", "beta_b", 1, 40, 1)])

        ttk.Button(p, text="▶  Correr simulación  (F10)", style="Accion.TButton",
                   command=self.correr).pack(fill="x", pady=(12, 4))
        ttk.Button(p, text="Restaurar valores del proyecto", command=self._restaurar).pack(fill="x")
        self.lbl_estado = ttk.Label(p, text="", style="PanelSub.TLabel", wraplength=240, justify="left")
        self.lbl_estado.pack(anchor="w", pady=(10, 0))

    def _restaurar(self):
        for k, v in {"c": 3, "replicas": 30, "semilla": 1000, "jornada": 480, "media": 2.5,
                     "tri_a": 1, "tri_m": 2, "tri_b": 4, "er_k": 3, "er_t": 1.0,
                     "beta_a": 2, "beta_b": 8}.items():
            self.v[k].set(v)
        self.correr()

    def _leer_parametros(self):
        try:
            prm = {k: var.get() for k, var in self.v.items()}
        except tk.TclError:
            raise ValueError("Hay un campo con un valor no numérico.")
        if not prm["tri_a"] <= prm["tri_m"] <= prm["tri_b"] or prm["tri_a"] == prm["tri_b"]:
            raise ValueError("La triangular debe cumplir a ≤ m ≤ b y a < b.")
        if prm["c"] < 1 or prm["replicas"] < 1 or prm["media"] <= 0 or prm["er_t"] <= 0 or prm["er_k"] < 1:
            raise ValueError("c, réplicas, media, k y θ deben ser positivos.")
        if prm["beta_a"] < 1 or prm["beta_b"] < 1:
            raise ValueError("Los parámetros de la Beta deben ser enteros ≥ 1.")
        return prm

    def _modelo(self, c, prm):
        return modelo_ventanilla(c, media_llegadas=prm["media"],
                                 revision=T(prm["tri_a"], prm["tri_m"], prm["tri_b"]),
                                 registro=ER(prm["er_k"], prm["er_t"]),
                                 beta_ab=(prm["beta_a"], prm["beta_b"]))

    def _opciones(self, prm, replicas=None, trazar=False):
        return OpcionesSimulacion(tiempo_sim=prm["jornada"], replicas=replicas or prm["replicas"],
                                  semilla_base=prm["semilla"], trazar=trazar)

    # ================================================================ CORRER
    def correr(self):
        """Simulación > Correr: corre c y los escenarios 2, 3, 4, y actualiza todo."""
        try:
            prm = self._leer_parametros()
        except ValueError as e:
            messagebox.showerror("Parámetros inválidos", str(e))
            return
        self._pausar()
        self.lbl_estado.config(text="Simulando…")
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            self.prm = prm
            self.resumenes = {}
            for c in sorted({2, 3, 4, prm["c"]}):
                modelo = self._modelo(c, prm)
                op = self._opciones(prm)
                self.resumenes[c] = resumir(modelo.nombre, correr(modelo, op), op, c=c)
            self.c_actual = prm["c"]
            self._actualizar_modelo()
            self._actualizar_output()
            self._actualizar_escenarios()
            self.spin_replica.config(to=prm["replicas"])
            if self.var_replica.get() > prm["replicas"]:
                self.var_replica.set(1)
            self._preparar_layout()
            if self.filas_reales:
                self.comparar_reales(silencioso=True)
            res = self.resumenes[self.c_actual]
            self.lbl_estado.config(
                text=f"Listo: c = {self.c_actual}, {prm['replicas']} réplicas. "
                     f"Wq = {res['wq']:.2f} ± {res['ic_wq']:.2f} min, cierre {a_reloj(res['duracion'])}")
        finally:
            self.config(cursor="")

    # ================================================================ PESTAÑA MODELO
    def _tab_modelo(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Modelo")
        ttk.Label(f, text="Construcción del modelo (tablas de ProModel)", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(f, text="Sistema M/G/c, FIFO. Los usuarios llegan a la Fila, pasan a la primera ventanilla "
                          "disponible, se revisa el memorial y, si es admitido, se registra.",
                  style="Sub.TLabel").pack(anchor="w", pady=(0, 8))
        self.t_loc = Tabla(f, ["Nombre", "Cap.", "Unidades", "Reglas"], alto=2)
        self.t_ent = Tabla(f, ["Nombre", "Atributos"], alto=1, anchos={"Atributos": 700})
        self.t_arr = Tabla(f, ["Entidad", "Locación", "Cant. por arribo", "Primera vez", "Ocurrencias",
                               "Frecuencia"], alto=1)
        self.t_pro = Tabla(f, ["Entidad", "Locación", "Operación", "Salida", "Destino", "Regla"], alto=2,
                           anchos={"Operación": 380})
        for titulo, t in (("Construir > Locaciones", self.t_loc), ("Construir > Entidades", self.t_ent),
                          ("Construir > Arribos", self.t_arr),
                          ("Construir > Proceso y Enrutamiento", self.t_pro)):
            ttk.Label(f, text=titulo, font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 2))
            t.pack(fill="x")
        self.lbl_logica = ttk.Label(f, text="", style="Sub.TLabel", justify="left")
        self.lbl_logica.pack(anchor="w", pady=(12, 0))

    def _actualizar_modelo(self):
        prm = self.prm
        modelo = self._modelo(self.c_actual, prm)
        self.t_loc.llenar([{"Nombre": l.nombre, "Cap.": "inf" if l.es_infinita else l.capacidad,
                            "Unidades": l.unidades, "Reglas": "FIFO"} for l in modelo.locaciones])
        self.t_ent.llenar([{"Nombre": "Usuario", "Atributos": "t_llegada, t_inicio, t_fin, observado, "
                                                              "ventanilla, t_revision, t_registro"}])
        self.t_arr.llenar([a.fila_tabla() for a in modelo.arribos])
        self.t_pro.llenar([p.fila_tabla() for p in modelo.procesos])
        self.lbl_logica.config(text=(
            f"Lógica de inicialización:  p_observado = B({prm['beta_a']}, {prm['beta_b']})   "
            f"(media {prm['beta_a'] / (prm['beta_a'] + prm['beta_b']):.0%})\n"
            f"Lógica de arribo:  t_revision = T({prm['tri_a']:g}, {prm['tri_m']:g}, {prm['tri_b']:g});  "
            f"observado = R < p_observado;  t_registro = ER({prm['er_k'] * prm['er_t']:g}, {prm['er_k']}) "
            f"si es admitido\n"
            f"Opciones: arribos de 8:00 a {a_reloj(prm['jornada'])}; luego se atiende a quienes siguen "
            f"en la fila.  Réplicas: {prm['replicas']}.  Semilla réplica r = {prm['semilla']} + 7·r."))

    # ================================================================ PESTAÑA LAYOUT
    def _tab_layout(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Layout (animación)")
        ttk.Label(f, text="Layout animado de una jornada", style="Titulo.TLabel").pack(anchor="w")
        ctl = ttk.Frame(f)
        ctl.pack(fill="x", pady=6)
        self.btn_play = ttk.Button(ctl, text="▶ Reproducir", command=self._alternar_anim, width=14)
        self.btn_play.pack(side="left")
        ttk.Button(ctl, text="⟲ Reiniciar", command=self._reiniciar_anim).pack(side="left", padx=6)
        ttk.Label(ctl, text="Réplica (jornada):").pack(side="left", padx=(16, 4))
        self.var_replica = tk.IntVar(value=1)
        self.spin_replica = ttk.Spinbox(ctl, from_=1, to=30, textvariable=self.var_replica, width=5,
                                        command=self._preparar_layout)
        self.spin_replica.pack(side="left")
        self.spin_replica.bind("<Return>", lambda e: self._preparar_layout())
        ttk.Label(ctl, text="Velocidad:").pack(side="left", padx=(16, 4))
        self.var_vel = tk.DoubleVar(value=1.0)
        ttk.Scale(ctl, from_=0.2, to=6, variable=self.var_vel, length=180).pack(side="left")
        self.lbl_vel = ttk.Label(ctl, text="", style="Sub.TLabel")
        self.lbl_vel.pack(side="left", padx=6)
        self.var_vel.trace_add("write", lambda *a: self.lbl_vel.config(
            text=f"{self.var_vel.get():.1f} min/cuadro"))
        self.var_vel.set(1.0)

        self.cv = tk.Canvas(f, bg=FONDO, height=360, highlightthickness=1, highlightbackground=REJILLA)
        self.cv.pack(fill="x", pady=(4, 6))
        self.cv.bind("<Configure>", lambda e: self._dibujar_base())

        self.fig_lay = Figure(figsize=(9, 2.3), dpi=90, facecolor=FONDO)
        self.ax_lay = self.fig_lay.add_subplot(111)
        self.canvas_lay = FigureCanvasTkAgg(self.fig_lay, master=f)
        self.canvas_lay.get_tk_widget().pack(fill="both", expand=True)

    def _preparar_layout(self):
        """Corre la réplica elegida con trazado y prepara la animación."""
        if not self.resumenes:
            return
        try:
            r = max(1, min(int(self.var_replica.get()), self.prm["replicas"])) - 1
        except (tk.TclError, ValueError):
            r = 0
        self._pausar()
        op = self._opciones(self.prm, replicas=1, trazar=True)
        self.traza = correr_replica(self._modelo(self.c_actual, self.prm), op, r)
        h_fila = self.traza["historial"]["Fila"]
        h_vent = self.traza["historial"]["Ventanilla"]
        self._tf = [h[0] for h in h_fila]
        self._tv = [h[0] for h in h_vent]
        self._usuarios = {u.id: u for u in self.traza["salidas"]["Usuario"]}
        self._fines = sorted(u.t_fin for u in self._usuarios.values())
        self._fines_obs = sorted(u.t_fin for u in self._usuarios.values() if u.observado)
        self.anim_t = 0.0

        # Gráfico de la fila a lo largo de la jornada
        ax = self.ax_lay
        ax.clear()
        xs = [t / 60 + 8 for t, *_ in h_fila]
        ys = [n for _, n, _ in h_fila]
        ax.step(xs, ys, where="post", color=AZUL, linewidth=1.6)
        estilo_ejes(ax, f"Personas en la fila durante la jornada (réplica {r + 1}, semilla "
                        f"{self.traza['semilla']})", "Personas", "Hora del día")
        ax.set_xlim(8, max(xs[-1], 8 + self.prm["jornada"] / 60))
        ax.set_ylim(0, max(ys + [1]) * 1.15)
        ax.axvline(8 + self.prm["jornada"] / 60, color=TINTA_2, linestyle=":", linewidth=1)
        self.cursor = ax.axvline(8, color=ROJO, linewidth=1.2)
        self.fig_lay.tight_layout()
        self.canvas_lay.draw_idle()
        self._dibujar_base()

    def _dibujar_base(self):
        """Dibuja las locaciones del layout en el Canvas."""
        if not self.traza:
            return
        cv = self.cv
        cv.delete("all")
        W = max(cv.winfo_width(), 800)
        H = 360
        c = self.c_actual
        self._W = W
        # Fila
        fx0, fx1, fy = 60, W * 0.52, H / 2
        cv.create_text(fx0, fy - 52, text="Fila (cap. inf)", anchor="w", fill=TINTA_2, font=("Segoe UI", 10))
        cv.create_rectangle(fx0, fy - 36, fx1, fy + 36, outline=TINTA_2, dash=(4, 3))
        cv.create_line(10, fy, fx0, fy, arrow="last", fill=TINTA_2, width=2)
        cv.create_text(12, fy + 22, text="Arribos\ne(media)", anchor="nw", fill=TINTA_2, font=("Segoe UI", 8))
        self._fila_cap = int((fx1 - fx0 - 20) // 24)
        self._cuadros = []
        for k in range(self._fila_cap):
            x = fx1 - 14 - k * 24
            self._cuadros.append(cv.create_rectangle(x - 18, fy - 14, x, fy + 14, fill=AZUL, outline="",
                                                     state="hidden"))
        self._txt_mas = cv.create_text(fx0 + 8, fy - 28, text="", anchor="w", font=("Segoe UI", 10, "bold"))
        self._txt_fila = cv.create_text((fx0 + fx1) / 2, fy + 52, text="", font=("Segoe UI", 11))
        # Ventanillas
        vx0, vx1 = W * 0.62, W * 0.87
        alto = min(70, (H - 60) / c - 10)
        total = c * alto + (c - 1) * 10
        y0 = (H - total) / 2
        self._vent = []
        for j in range(c):
            y = y0 + j * (alto + 10)
            cv.create_line(fx1, fy, vx0, y + alto / 2, arrow="last", fill=TINTA_2)
            rect = cv.create_rectangle(vx0, y, vx1, y + alto, fill=VERDE, outline="")
            t1 = cv.create_text((vx0 + vx1) / 2, y + alto * 0.36, text="", fill="white",
                                font=("Segoe UI", 9, "bold"))
            t2 = cv.create_text((vx0 + vx1) / 2, y + alto * 0.72, text="", fill="white", font=("Segoe UI", 9))
            cv.create_line(vx1, y + alto / 2, W - 70, fy, arrow="last", fill=TINTA_2)
            self._vent.append((rect, t1, t2))
        cv.create_text(W - 62, fy, text="EXIT", anchor="w", font=("Segoe UI", 12, "bold"))
        # Reloj y contadores
        self._txt_reloj = cv.create_text(fx0, 30, text="", anchor="w", font=("Consolas", 24, "bold"))
        self._txt_info = cv.create_text(fx0 + 170, 30, text="", anchor="w", fill=TINTA_2, font=("Segoe UI", 10))
        cv.create_text(fx0, H - 16, anchor="w", fill=TINTA_2, font=("Segoe UI", 9),
                       text=f"c = {c} ventanillas  |  p observado del día = "
                            f"{self.traza['variables']['p_observado']:.3f}  |  "
                            f"Verde = LIBRE, Rojo = OCUPADA")
        self._actualizar_cuadro()

    def _estado(self, hist, tiempos, t):
        i = bisect.bisect_right(tiempos, t) - 1
        return hist[max(i, 0)]

    def _actualizar_cuadro(self):
        """Pinta el estado del sistema en el instante anim_t."""
        if not self.traza or not hasattr(self, "_vent"):
            return
        t = self.anim_t
        cv = self.cv
        _, en_fila, _ = self._estado(self.traza["historial"]["Fila"], self._tf, t)
        _, _, ocup = self._estado(self.traza["historial"]["Ventanilla"], self._tv, t)
        for k, item in enumerate(self._cuadros):
            cv.itemconfigure(item, state="normal" if k < en_fila else "hidden")
        cv.itemconfigure(self._txt_mas, text=f"+{en_fila - self._fila_cap}" if en_fila > self._fila_cap else "")
        cv.itemconfigure(self._txt_fila, text=f"En fila: {en_fila}")
        for j, (rect, t1, t2) in enumerate(self._vent):
            if j < len(ocup) and ocup[j]:
                u = self._usuarios[ocup[j][0]]
                fase = "revisión" if t < u.t_inicio + u.t_revision else "registro"
                cv.itemconfigure(rect, fill=ROJO)
                cv.itemconfigure(t1, text=f"Ventanilla {j + 1}: OCUPADA")
                cv.itemconfigure(t2, text=f"Usuario {u.id} · {fase}")
            else:
                cv.itemconfigure(rect, fill=VERDE)
                cv.itemconfigure(t1, text=f"Ventanilla {j + 1}: LIBRE")
                cv.itemconfigure(t2, text="")
        estado = "ABIERTO" if t < self.prm["jornada"] else "CERRADO: atendiendo a la fila"
        cv.itemconfigure(self._txt_reloj, text=a_reloj(t))
        cv.itemconfigure(self._txt_info, text=f"{estado}     Atendidos: {bisect.bisect_right(self._fines, t)}"
                                              f"     Observados: {bisect.bisect_right(self._fines_obs, t)}")

    def _alternar_anim(self):
        if self.anim_activa:
            self._pausar()
        else:
            if self.anim_t >= self.traza["duracion"]:
                self.anim_t = 0.0
            self.anim_activa = True
            self.btn_play.config(text="⏸ Pausar")
            self._paso_anim()

    def _pausar(self):
        self.anim_activa = False
        if hasattr(self, "btn_play"):
            self.btn_play.config(text="▶ Reproducir")

    def _reiniciar_anim(self):
        self._pausar()
        self.anim_t = 0.0
        self._actualizar_cuadro()
        self._mover_cursor()

    def _mover_cursor(self):
        if hasattr(self, "cursor"):
            x = 8 + self.anim_t / 60
            self.cursor.set_xdata([x, x])
            self.canvas_lay.draw_idle()

    def _paso_anim(self):
        if not self.anim_activa:
            return
        self.anim_t = min(self.anim_t + self.var_vel.get(), self.traza["duracion"])
        self._actualizar_cuadro()
        self._mover_cursor()
        if self.anim_t >= self.traza["duracion"]:
            self._pausar()
            return
        self.after(60, self._paso_anim)

    # ================================================================ PESTAÑA OUTPUT VIEWER
    def _tab_output(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Output Viewer")
        self.lbl_out = ttk.Label(f, text="", style="Titulo.TLabel")
        self.lbl_out.pack(anchor="w")
        self.lbl_out2 = ttk.Label(f, text="", style="Sub.TLabel")
        self.lbl_out2.pack(anchor="w", pady=(0, 6))
        ttk.Label(f, text="Locaciones", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.t_out_loc = Tabla(f, COLUMNAS_LOCACIONES, alto=6)
        self.t_out_loc.pack(fill="x")
        ttk.Label(f, text="Actividad de entidades", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.t_out_ent = Tabla(f, COLUMNAS_ENTIDADES, alto=1)
        self.t_out_ent.pack(fill="x")
        ttk.Label(f, text="Detalle por réplica", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        cols = ["Réplica", "Semilla", "p observado", "Usuarios", "Admitidos", "Observados",
                "Espera media (min)", "Espera máxima (min)", "Contenido prom. Fila",
                "% Utilización Ventanilla", "Cierre real"]
        self.t_out_rep = Tabla(f, cols, alto=10)
        self.t_out_rep.pack(fill="both", expand=True)

    def _actualizar_output(self):
        res = self.resumenes[self.c_actual]
        self.lbl_out.config(text=f"Output Viewer — {res['nombre']}")
        self.lbl_out2.config(text=f"Promedio de {res['replicas']} réplicas  |  Espera media Wq = "
                                  f"{res['wq']:.2f} ± {res['ic_wq']:.2f} min (IC 95 %)  |  p observado medio = "
                                  f"{res['p_observado']:.3f}  |  Cierre real medio = {a_reloj(res['duracion'])}")
        self.t_out_loc.llenar(res["locaciones"] + res["unidades"])
        self.t_out_ent.llenar(res["entidades"])
        self.t_out_rep.llenar(filas_por_replica(res))

    # ================================================================ PESTAÑA ESCENARIOS
    def _tab_escenarios(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Escenarios")
        ttk.Label(f, text="Comparación de escenarios (mismas semillas en todos)", style="Titulo.TLabel").pack(anchor="w")
        self.cols_esc = ["Ventanillas (c)", "Espera media Wq (min)", "IC 95 % ±", "Espera máxima (min)",
                         "Contenido prom. Fila (Lq)", "Tiempo en sistema W (min)", "% Utilización Ventanilla",
                         "Usuarios atendidos", "Admitidos", "Observados", "Cierre real"]
        self.t_esc = Tabla(f, self.cols_esc, alto=5)
        self.t_esc.pack(fill="x", pady=6)
        self.fig_esc = Figure(figsize=(10, 3.8), dpi=90, facecolor=FONDO)
        self.canvas_esc = FigureCanvasTkAgg(self.fig_esc, master=f)
        self.canvas_esc.get_tk_widget().pack(fill="both", expand=True)
        self.lbl_esc = ttk.Label(f, text="", style="Sub.TLabel", wraplength=1000, justify="left")
        self.lbl_esc.pack(anchor="w", pady=(6, 0))

    def _actualizar_escenarios(self):
        resumenes = [self.resumenes[c] for c in sorted(self.resumenes)]
        self.t_esc.llenar([fila_comparativa(r) for r in resumenes])
        self.fig_esc.clear()
        ax1, ax2 = self.fig_esc.add_subplot(121), self.fig_esc.add_subplot(122)
        etq = [f"c = {r['c']}" for r in resumenes]
        wq, ic = [r["wq"] for r in resumenes], [r["ic_wq"] for r in resumenes]
        ax1.bar(etq, wq, width=0.55, color=AZUL, yerr=ic, capsize=5,
                error_kw={"ecolor": TINTA_2, "elinewidth": 1.1})
        tope = max(w + e for w, e in zip(wq, ic)) or 1
        for x, (v, e) in enumerate(zip(wq, ic)):
            ax1.text(x, v + e + tope * 0.03, f"{v:.2f} ± {e:.2f}", ha="center", fontsize=8)
        ax1.set_ylim(0, tope * 1.2)
        estilo_ejes(ax1, "Espera media con IC 95 %", "Wq (min)")
        util = [fila_comparativa(r)["% Utilización Ventanilla"] for r in resumenes]
        ax2.bar(etq, util, width=0.55, color=AZUL)
        for x, v in enumerate(util):
            ax2.text(x, v + 2, f"{v:.1f} %", ha="center", fontsize=8)
        ax2.set_ylim(0, 108)
        estilo_ejes(ax2, "Utilización de las ventanillas", "% Utilización")
        self.fig_esc.tight_layout()
        self.canvas_esc.draw_idle()
        mejor = min((r for r in resumenes if r["wq"] <= 5), key=lambda r: r["c"], default=None)
        self.lbl_esc.config(text=(
            f"Con el criterio «espera media ≤ 5 min», el menor número de ventanillas que lo cumple es "
            f"c = {mejor['c']} (Wq = {mejor['wq']:.2f} min, utilización "
            f"{fila_comparativa(mejor)['% Utilización Ventanilla']:.1f} %)." if mejor else
            "Ningún escenario logra una espera media ≤ 5 min."))

    # ================================================================ PESTAÑA VALIDACIÓN
    def _tab_validacion(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Validación teórica")
        ttk.Label(f, text="Prueba del modelo contra la teoría de colas", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(f, text=f"Error relativo = |Real − Modelo| / Real × 100; se acepta si es menor al "
                          f"{CRITERIO:g} %. Una corrida de 100 días con la semilla base.",
                  style="Sub.TLabel").pack(anchor="w")
        ttk.Button(f, text="Ejecutar pruebas", style="Accion.TButton",
                   command=self._ejecutar_validacion).pack(anchor="w", pady=8)
        cols = ["Indicador", "Real (teórico)", "Modelo", "Error relativo (%)", "Resultado"]
        anchos = {"Indicador": 330}
        self.lbl_val_a = ttk.Label(f, text="a) Prensa M/M/1 del PDF: llegadas e(5), servicio e(4), 100 días "
                                           "de 24 h", font=("Segoe UI", 10, "bold"))
        self.lbl_val_a.pack(anchor="w", pady=(6, 2))
        self.t_val_a = Tabla(f, cols, alto=3, anchos=anchos)
        self.t_val_a.pack(fill="x")
        self.lbl_val_b = ttk.Label(f, text="b) Ventanilla como M/M/3: λ = 0,4/min, servicio e(6), 100 jornadas "
                                           "(Erlang C)", font=("Segoe UI", 10, "bold"))
        self.lbl_val_b.pack(anchor="w", pady=(12, 2))
        self.t_val_b = Tabla(f, cols, alto=3, anchos=anchos)
        self.t_val_b.pack(fill="x")
        self.lbl_val = ttk.Label(f, text="", font=("Segoe UI", 12, "bold"))
        self.lbl_val.pack(anchor="w", pady=12)

    def _ejecutar_validacion(self):
        try:
            semilla = self.v["semilla"].get()
        except tk.TclError:
            semilla = 1000
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            op_a = OpcionesSimulacion(tiempo_sim=100 * 24 * 60, replicas=1, semilla_base=semilla,
                                      vaciar_sistema=False)
            _, filas_a = datos_prueba_prensa(op_a)
            op_b = OpcionesSimulacion(tiempo_sim=100 * 480, replicas=1, semilla_base=semilla,
                                      vaciar_sistema=False)
            _, _, filas_b = datos_prueba_mmc(op_b)
        finally:
            self.config(cursor="")

        def filas(datos):
            out = []
            for ind, real, mod in datos:
                e = error_relativo(real, mod)
                out.append({"Indicador": ind, "Real (teórico)": real, "Modelo": mod,
                            "Error relativo (%)": e, "Resultado": "ACEPTADO" if e < CRITERIO else "RECHAZADO"})
            return out

        fa, fb = filas(filas_a), filas(filas_b)
        etiqueta = lambda f: "ok" if f["Resultado"] == "ACEPTADO" else "mal"
        self.t_val_a.llenar(fa, etiqueta)
        self.t_val_b.llenar(fb, etiqueta)
        ok = all(f["Resultado"] == "ACEPTADO" for f in fa + fb)
        self.lbl_val.config(text=f"Semilla {semilla}: " + ("MODELO ACEPTADO en ambas pruebas" if ok else
                                                           "Hay indicadores RECHAZADOS: revisar el modelo"),
                            foreground="#08750b" if ok else "#b42525")

    # ================================================================ PESTAÑA DATOS REALES
    def _tab_reales(self):
        f = ttk.Frame(self.nb, padding=12)
        self.nb.add(f, text="Datos reales")
        ttk.Label(f, text="Prueba con el sistema real: ventanilla observada vs. simulación",
                  style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(f, text="Como en el ejemplo de la panadería (10 panes reales contra 9 simulados → error 10 %): "
                          "se compara lo medido en la ventanilla del TDJ con el promedio de las réplicas.",
                  style="Sub.TLabel", wraplength=900, justify="left").pack(anchor="w")
        self.lbl_aviso = ttk.Label(f, text="", style="Aviso.TLabel")

        cuerpo = ttk.Frame(f)
        cuerpo.pack(fill="both", expand=True, pady=(8, 0))
        self.cuerpo_real = cuerpo
        izq = ttk.LabelFrame(cuerpo, text="Datos observados (promedio por día)", padding=10,
                             style="Fondo.TLabelframe")
        izq.pack(side="left", fill="y", padx=(0, 10))
        self.v_real = {"dias": tk.StringVar()}
        ttk.Label(izq, text="Días observados").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(izq, textvariable=self.v_real["dias"], width=10).grid(row=0, column=1, padx=6)
        for i, (k, (nombre, unidad)) in enumerate(cr.INDICADORES.items(), 1):
            self.v_real[k] = tk.StringVar()
            ttk.Label(izq, text=f"{nombre} ({unidad})", wraplength=200).grid(row=i, column=0, sticky="w", pady=3)
            ttk.Entry(izq, textvariable=self.v_real[k], width=10).grid(row=i, column=1, padx=6)
        ttk.Label(izq, text="Deje vacío lo que no haya medido.", style="Sub.TLabel").grid(
            row=10, column=0, columnspan=2, sticky="w", pady=(4, 8))
        botones = [("Comparar con la simulación ▶", lambda: self.comparar_reales(), "Accion.TButton"),
                   ("Cargar CSV de campo…", self._cargar_csv, None),
                   ("Guardar plantilla CSV…", self._guardar_plantilla, None),
                   ("Cargar ejemplo (ficticio)", self._cargar_ejemplo, None),
                   ("Limpiar", self._limpiar_reales, None)]
        for i, (txt, cmd, estilo) in enumerate(botones, 11):
            b = ttk.Button(izq, text=txt, command=cmd, **({"style": estilo} if estilo else {}))
            b.grid(row=i, column=0, columnspan=2, sticky="ew", pady=2)
        self.lbl_origen = ttk.Label(izq, text="Origen: —", style="Sub.TLabel", wraplength=250, justify="left")
        self.lbl_origen.grid(row=20, column=0, columnspan=2, sticky="w", pady=(10, 0))

        der = ttk.Frame(cuerpo)
        der.pack(side="left", fill="both", expand=True)
        self.lbl_c_real = ttk.Label(der, text="", style="Sub.TLabel", wraplength=700, justify="left")
        self.lbl_c_real.pack(anchor="w")
        cols = ["Indicador", "Real", "Simulado", "IC 95 % ±", "Error relativo (%)", "Real dentro del IC",
                "Resultado"]
        self.t_real = Tabla(der, cols, alto=5, anchos={
            "Indicador": 250, "Real": 70, "Simulado": 75, "IC 95 % ±": 70, "Error relativo (%)": 115,
            "Real dentro del IC": 120, "Resultado": 90})
        self.t_real.pack(fill="x")
        sub = ttk.Notebook(der)
        sub.pack(fill="both", expand=True, pady=(6, 0))
        caja = ttk.Frame(sub, padding=4)
        graf = ttk.Frame(sub, padding=4)
        sub.add(caja, text="Justificación (para el informe)")
        sub.add(graf, text="Gráfico de errores")
        self.fig_real = Figure(figsize=(7, 3.2), dpi=90, facecolor=FONDO)
        self.canvas_real = FigureCanvasTkAgg(self.fig_real, master=graf)
        self.canvas_real.get_tk_widget().pack(fill="both", expand=True)
        self.txt_just = tk.Text(caja, wrap="word", font=("Segoe UI", 9), height=14, relief="flat",
                                bg="white", padx=8, pady=6)
        sb = ttk.Scrollbar(caja, command=self.txt_just.yview)
        self.txt_just.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.txt_just.pack(fill="both", expand=True)
        bb = ttk.Frame(der)
        bb.pack(fill="x", pady=(6, 0))
        ttk.Button(bb, text="Guardar justificación (.txt)…", command=self._guardar_just).pack(side="left")
        ttk.Button(bb, text="Exportar comparación (.xlsx)…", command=self._exportar_reales).pack(side="left", padx=6)
        self.filas_reales = []
        self.csv_ficticio = False   # True si el CSV cargado es de datos ficticios

    def _leer_reales(self):
        reales = {}
        for k, var in self.v_real.items():
            txt = var.get().strip().replace(",", ".")
            if not txt:
                reales[k] = None
                continue
            try:
                val = float(txt)
            except ValueError:
                raise ValueError(f"Valor inválido en «{cr.INDICADORES.get(k, ('Días observados',))[0]}»: {txt}")
            if val <= 0 and k != "pct_observados":
                raise ValueError(f"«{cr.INDICADORES.get(k, ('Días observados',))[0]}» debe ser positivo.")
            reales[k] = int(val) if k == "dias" else val
        return reales

    def comparar_reales(self, silencioso=False):
        if not self.resumenes:
            return
        try:
            reales = self._leer_reales()
        except ValueError as e:
            if not silencioso:
                messagebox.showerror("Datos reales", str(e))
            return
        if all(reales[k] is None for k in cr.INDICADORES):
            if not silencioso:
                messagebox.showinfo("Datos reales", "Ingrese al menos un dato observado, cargue un CSV de "
                                                    "campo o use el ejemplo ficticio.")
            return
        de_ejemplo = (all(reales.get(k) == v for k, v in cr.EJEMPLO_FICTICIO.items())
                      or self.csv_ficticio)
        if not de_ejemplo and "EJEMPLO" in self.lbl_origen.cget("text"):
            self.lbl_origen.config(text="Origen: ingreso manual")
        res = self.resumenes[self.c_actual]
        self.filas_reales = cr.comparar(reales, res["por_replica"])
        self.lbl_c_real.config(text=f"Simulación: c = {self.c_actual} ventanillas, {res['replicas']} réplicas "
                                    f"(cambie c en el panel izquierdo para que coincida con las ventanillas "
                                    f"que funcionaban el día observado).")
        self.t_real.llenar(self.filas_reales, lambda f: "ok" if f["Resultado"] == "ACEPTADO" else "mal")
        if de_ejemplo:
            self.lbl_aviso.config(text="DATOS FICTICIOS — no son datos reales de la ventanilla. "
                                       "Reemplácelos por su observación de campo.")
            self.lbl_aviso.pack(anchor="w", fill="x", pady=(6, 0), before=self.cuerpo_real)
        else:
            self.lbl_aviso.pack_forget()

        # Gráfico: error relativo por indicador con el umbral del 10 %
        self.fig_real.clear()
        ax = self.fig_real.add_subplot(111)
        nombres = [f["Indicador"].replace("Tiempo medio de ", "T. ").replace("Tiempo medio entre ", "T. entre ")
                   for f in self.filas_reales]
        errores = [f["Error relativo (%)"] for f in self.filas_reales]
        colores = [AZUL if e < CRITERIO else ROJO for e in errores]
        y = list(range(len(nombres)))[::-1]
        ax.barh(y, errores, color=colores, height=0.55)
        ax.axvline(CRITERIO, color=TINTA, linestyle="--", linewidth=1)
        ax.text(CRITERIO, -0.75, f" límite {CRITERIO:g} %", fontsize=8, color=TINTA, va="center")
        for yi, e in zip(y, errores):
            ax.text(e + 0.3, yi, f"{e:.1f} %  {'✔' if e < CRITERIO else '✘'}", va="center", fontsize=8)
        ax.set_yticks(y, nombres, fontsize=8)
        ax.set_ylim(-1, len(nombres) - 0.4)
        ax.set_xlim(0, max(errores + [CRITERIO]) * 1.35)
        estilo_ejes(ax, "Error relativo por indicador", "", "Error relativo (%)")
        ax.grid(axis="x", color=REJILLA)
        ax.grid(axis="y", visible=False)
        self.fig_real.tight_layout()
        self.canvas_real.draw_idle()

        texto = cr.justificar(self.filas_reales, reales, res["replicas"], self.c_actual, de_ejemplo)
        self.txt_just.delete("1.0", "end")
        self.txt_just.insert("1.0", texto)
        self.texto_just = texto

    def _cargar_csv(self):
        ruta = filedialog.askopenfilename(title="CSV de observación de campo", initialdir=CARPETA,
                                          filetypes=[("CSV", "*.csv"), ("Todos", "*.*")])
        if not ruta:
            return
        try:
            ind, detalle = cr.leer_csv_campo(ruta)
        except (ValueError, OSError, KeyError) as e:
            messagebox.showerror("CSV de campo", str(e))
            return
        self.csv_ficticio = "ficticio" in os.path.basename(ruta).lower()
        self.v_real["dias"].set(str(ind["dias"]))
        for k in cr.INDICADORES:
            self.v_real[k].set("" if ind[k] is None else f"{ind[k]:.2f}")
        resumen = "\n".join(f"{d['Fecha']}: {d['usuarios_dia']} usuarios, espera {d['espera_media']:.2f} min"
                            for d in detalle)
        self.lbl_origen.config(text=f"Origen: {os.path.basename(ruta)}\n{resumen}")
        self.comparar_reales()

    def _guardar_plantilla(self):
        ruta = filedialog.asksaveasfilename(title="Guardar plantilla", initialdir=CARPETA,
                                            initialfile="datos_campo_plantilla.csv", defaultextension=".csv")
        if ruta:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(cr.PLANTILLA_CSV)
            messagebox.showinfo("Plantilla", "Registre un usuario por línea, por ejemplo:\n\n"
                                             "2026-11-24;08:03;08:03;08:09;Admitido\n\n"
                                             "hora_inicio = cuando el funcionario empieza a atenderlo.")

    def _cargar_ejemplo(self):
        self.csv_ficticio = False
        for k, v in cr.EJEMPLO_FICTICIO.items():
            self.v_real[k].set(str(v))
        self.lbl_origen.config(text="Origen: EJEMPLO FICTICIO (no son datos reales)")
        self.comparar_reales()

    def _limpiar_reales(self):
        self.csv_ficticio = False
        for var in self.v_real.values():
            var.set("")
        self.filas_reales = []
        self.csv_ficticio = False   # True si el CSV cargado es de datos ficticios
        self.t_real.llenar([])
        self.txt_just.delete("1.0", "end")
        self.fig_real.clear()
        self.canvas_real.draw_idle()
        self.lbl_aviso.pack_forget()
        self.lbl_origen.config(text="Origen: —")

    def _guardar_just(self):
        texto = self.txt_just.get("1.0", "end").strip()
        if not texto:
            messagebox.showinfo("Justificación", "Primero realice la comparación.")
            return
        ruta = filedialog.asksaveasfilename(title="Guardar justificación", initialdir=CARPETA,
                                            initialfile="comparacion_datos_reales.txt", defaultextension=".txt")
        if ruta:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(texto)

    def _exportar_reales(self):
        if not self.filas_reales:
            messagebox.showinfo("Exportar", "Primero realice la comparación.")
            return
        ruta = filedialog.asksaveasfilename(title="Exportar comparación", initialdir=CARPETA,
                                            initialfile="comparacion_datos_reales.xlsx", defaultextension=".xlsx")
        if not ruta:
            return
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Real vs Simulado"
        cols = ["Indicador", "Unidad", "Real", "Simulado", "IC 95 % ±", "Error relativo (%)",
                "Real dentro del IC", "Resultado"]
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
        for f in self.filas_reales:
            ws.append([("Sí" if f[c] else "No") if isinstance(f[c], bool) else f[c] for c in cols])
        ws2 = wb.create_sheet("Justificación")
        for linea in self.txt_just.get("1.0", "end").splitlines():
            ws2.append([linea])
        ws.column_dimensions["A"].width = 40
        ws2.column_dimensions["A"].width = 140
        wb.save(ruta)
        messagebox.showinfo("Exportar", f"Guardado en {ruta}")

    def _cerrar(self):
        self.anim_activa = False
        self.quit()
        self.destroy()


if __name__ == "__main__":
    Simulador().mainloop()
