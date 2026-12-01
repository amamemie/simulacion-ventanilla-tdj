"""
REPORTES
Equivalente ProModel: Output Viewer (Ver > Tablas).

Presenta los resultados con el formato de las tablas del Output Viewer:
  * Locaciones: Nombre | Tiempo programado (h) | Capacidad | Total entradas |
                Tiempo por entrada promedio (min) | Contenido promedio |
                Contenido máximo | % Utilización
  * Actividad de entidades: Nombre | Total salidas | Tiempo en el sistema
                promedio (min) | Tiempo en espera promedio (min) | ...

Con varias réplicas, ProModel muestra el promedio de las réplicas; aquí se hace
lo mismo y se añade el intervalo de confianza del 95 % de la espera media.
Los resultados se imprimen en consola y se exportan a Excel (o a CSV si
openpyxl no está instalado).
"""
import csv
import math
import os

# Valores críticos t de Student (dos colas, 95 %) según los grados de libertad
_T_95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
         8: 2.306, 9: 2.262, 10: 2.228, 15: 2.131, 20: 2.086, 25: 2.060,
         29: 2.045, 30: 2.042, 40: 2.021, 60: 2.000, 120: 1.980}


def t_student_95(gl):
    """Valor crítico t(0.975, gl). Usa el valor tabulado más cercano por debajo."""
    if gl > 120:
        return 1.960
    return _T_95[max(k for k in _T_95 if k <= gl)]


def intervalo_confianza(valores):
    """Media e intervalo de confianza del 95 %: media ± t·s/√n."""
    n = len(valores)
    media = sum(valores) / n
    if n < 2:
        return media, 0.0
    s = math.sqrt(sum((v - media) ** 2 for v in valores) / (n - 1))
    return media, t_student_95(n - 1) * s / math.sqrt(n)


def a_reloj(minutos, apertura=8 * 60):
    """Convierte minutos desde la apertura (8:00) a hora del día hh:mm."""
    total = int(round(apertura + minutos))
    return f"{total // 60:02d}:{total % 60:02d}"


# ------------------------------------------------- RESUMEN DE RÉPLICAS
def _promediar_filas(listas):
    """Promedia, campo por campo, filas homólogas de varias réplicas."""
    promedio = []
    for filas in zip(*listas):
        fila = {}
        for clave, valor in filas[0].items():
            valores = [f[clave] for f in filas]
            if all(v == valor for v in valores):
                fila[clave] = valor                  # constante (p. ej. capacidad)
            elif isinstance(valor, (int, float)) and not isinstance(valor, bool):
                fila[clave] = sum(valores) / len(valores)
            else:
                fila[clave] = valor
        promedio.append(fila)
    return promedio


def resumir(nombre, resultados, opciones, c=None):
    """Resume las réplicas de un escenario (promedio de réplicas del Output Viewer)."""
    esperas = [r["entidades"][0]["Tiempo en espera promedio (min)"] for r in resultados]
    wq, ic = intervalo_confianza(esperas)
    ws, ic_ws = intervalo_confianza(
        [r["entidades"][0]["Tiempo en el sistema promedio (min)"] for r in resultados])
    return {
        "nombre": nombre,
        "c": c,
        "opciones": opciones,
        "replicas": len(resultados),
        "locaciones": _promediar_filas([r["locaciones"] for r in resultados]),
        "unidades": _promediar_filas([r["unidades"] for r in resultados]) if resultados[0]["unidades"] else [],
        "entidades": _promediar_filas([r["entidades"] for r in resultados]),
        "wq": wq, "ic_wq": ic,
        "ws": ws, "ic_ws": ic_ws,
        "duracion": sum(r["duracion"] for r in resultados) / len(resultados),
        "p_observado": (sum(r["variables"].get("p_observado", 0) for r in resultados) / len(resultados)),
        "por_replica": resultados,
    }


def fila_comparativa(res):
    """Fila de la tabla comparativa de escenarios."""
    loc = {f["Nombre"]: f for f in res["locaciones"]}
    ent = res["entidades"][0]
    return {
        "Ventanillas (c)": res["c"],
        "Espera media Wq (min)": res["wq"],
        "IC 95 % ±": res["ic_wq"],
        "IC inferior": res["wq"] - res["ic_wq"],
        "IC superior": res["wq"] + res["ic_wq"],
        "Espera máxima (min)": ent["Tiempo en espera máximo (min)"],
        "Contenido prom. Fila (Lq)": loc["Fila"]["Contenido promedio"],
        "Tiempo en sistema W (min)": res["ws"],
        "% Utilización Ventanilla": loc["Ventanilla"]["% Utilización"],
        "Usuarios atendidos": ent["Total salidas"],
        "Admitidos": ent["Admitidos"],
        "Observados": ent["Observados"],
        "Cierre real": a_reloj(res["duracion"]),
    }


def filas_por_replica(res):
    """Detalle de cada réplica de un escenario."""
    filas = []
    for r in res["por_replica"]:
        loc = {f["Nombre"]: f for f in r["locaciones"]}
        ent = r["entidades"][0]
        filas.append({
            "Réplica": r["replica"] + 1,
            "Semilla": r["semilla"],
            "p observado": r["variables"].get("p_observado"),
            "Usuarios": ent["Total salidas"],
            "Admitidos": ent.get("Admitidos"),
            "Observados": ent.get("Observados"),
            "Espera media (min)": ent["Tiempo en espera promedio (min)"],
            "Espera máxima (min)": ent["Tiempo en espera máximo (min)"],
            "Contenido prom. Fila": loc["Fila"]["Contenido promedio"],
            "% Utilización Ventanilla": loc["Ventanilla"]["% Utilización"],
            "Cierre real": a_reloj(r["duracion"]),
        })
    return filas


# ------------------------------------------------- CONSOLA
def _fmt(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.2f}"
    return str(v)


def imprimir_tabla(titulo, filas, columnas=None):
    """Imprime una tabla con bordes, al estilo del Output Viewer."""
    if not filas:
        return
    columnas = columnas or list(filas[0].keys())
    celdas = [[_fmt(f.get(c)) for c in columnas] for f in filas]
    anchos = [max(len(c), *(len(fila[i]) for fila in celdas)) for i, c in enumerate(columnas)]
    linea = "+" + "+".join("-" * (a + 2) for a in anchos) + "+"
    print(f"\n{titulo}")
    print(linea)
    print("| " + " | ".join(c.ljust(a) for c, a in zip(columnas, anchos)) + " |")
    print(linea.replace("-", "="))
    for fila in celdas:
        print("| " + " | ".join(v.rjust(a) if i else v.ljust(a)
                                 for i, (v, a) in enumerate(zip(fila, anchos))) + " |")
    print(linea)


COLUMNAS_LOCACIONES = ["Nombre", "Tiempo programado (h)", "Capacidad", "Total entradas",
                       "Tiempo por entrada promedio (min)", "Contenido promedio",
                       "Contenido máximo", "% Utilización"]
COLUMNAS_ENTIDADES = ["Nombre", "Total salidas", "Tiempo en el sistema promedio (min)",
                      "Tiempo en espera promedio (min)", "Tiempo en operación promedio (min)",
                      "Admitidos", "Observados"]


def imprimir_reporte(res):
    """Imprime el reporte de un escenario como el Output Viewer de ProModel."""
    op = res["opciones"]
    print("\n" + "=" * 100)
    print(f" OUTPUT VIEWER  |  {res['nombre']}")
    print(f" Tiempo Sim (arribos): {op.tiempo_sim / 60:g} h   Réplicas: {res['replicas']}   "
          f"Semillas: {op.semilla(0)}, {op.semilla(1)}, ... {op.semilla(res['replicas'] - 1)}   "
          f"(valores promedio de las réplicas)")
    print("=" * 100)
    imprimir_tabla("Locaciones", res["locaciones"] + res["unidades"], COLUMNAS_LOCACIONES)
    imprimir_tabla("Actividad de entidades", res["entidades"],
                   [c for c in COLUMNAS_ENTIDADES if c in res["entidades"][0]])
    if res["replicas"] > 1:
        print(f"Espera media Wq = {res['wq']:.2f} ± {res['ic_wq']:.2f} min (IC 95 %, "
              f"t = {t_student_95(res['replicas'] - 1)})   |   "
              f"p observado medio = {res['p_observado']:.3f}   |   "
              f"Cierre real medio = {a_reloj(res['duracion'])}")


# ------------------------------------------------- EXPORTACIÓN
def exportar(resumenes, ruta_xlsx):
    """Exporta a Excel: una hoja por escenario y una hoja comparativa.

    Si openpyxl no está instalado, genera archivos CSV en la misma carpeta.
    Devuelve la lista de archivos creados.
    """
    comparativo = [fila_comparativa(r) for r in resumenes]
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        return _exportar_csv(resumenes, comparativo, os.path.dirname(ruta_xlsx))
    return [_exportar_xlsx(resumenes, comparativo, ruta_xlsx)]


def _exportar_xlsx(resumenes, comparativo, ruta):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    azul = PatternFill("solid", fgColor="1F4E79")
    celeste = PatternFill("solid", fgColor="DDEBF7")
    blanco = Font(bold=True, color="FFFFFF")
    borde = Border(*(Side(style="thin", color="9BC2E6"),) * 4)

    def escribir_tabla(ws, fila0, titulo, filas, columnas=None):
        columnas = columnas or list(filas[0].keys())
        ws.cell(fila0, 1, titulo).font = Font(bold=True, size=12, color="1F4E79")
        for j, col in enumerate(columnas, 1):
            celda = ws.cell(fila0 + 1, j, col)
            celda.fill, celda.font, celda.border = azul, blanco, borde
            celda.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
        for i, f in enumerate(filas):
            for j, col in enumerate(columnas, 1):
                v = f.get(col)
                celda = ws.cell(fila0 + 2 + i, j, v)
                celda.border = borde
                if isinstance(v, float):
                    celda.number_format = "0.000" if col == "p observado" else "#,##0.00"
                if j == 1:
                    celda.fill = celeste
        return fila0 + 3 + len(filas)

    def ajustar(ws, ancho=16):
        for j in range(1, ws.max_column + 1):
            ws.column_dimensions[get_column_letter(j)].width = ancho
        ws.column_dimensions["A"].width = 18

    wb = Workbook()
    wb.remove(wb.active)
    for res in resumenes:
        ws = wb.create_sheet(f"c = {res['c']}")
        op = res["opciones"]
        ws.cell(1, 1, res["nombre"]).font = Font(bold=True, size=14)
        ws.cell(2, 1, f"Tiempo Sim (arribos): {op.tiempo_sim / 60:g} h  |  Réplicas: {res['replicas']}  |  "
                      f"Semilla réplica r = {op.semilla_base} + 7·r  |  Valores promedio de las réplicas")
        fila = escribir_tabla(ws, 4, "Locaciones", res["locaciones"] + res["unidades"], COLUMNAS_LOCACIONES)
        fila = escribir_tabla(ws, fila, "Actividad de entidades", res["entidades"],
                              [c for c in COLUMNAS_ENTIDADES if c in res["entidades"][0]])
        ws.cell(fila, 1, f"Espera media Wq = {res['wq']:.2f} ± {res['ic_wq']:.2f} min (IC 95 %)").font = Font(bold=True)
        escribir_tabla(ws, fila + 2, "Detalle por réplica", filas_por_replica(res))
        ajustar(ws)
        ws.row_dimensions[5].height = 45
    ws = wb.create_sheet("Comparativo", 0)
    ws.cell(1, 1, "Comparación de escenarios — Ventanilla de recepción de memoriales").font = Font(bold=True, size=14)
    escribir_tabla(ws, 3, f"Promedio de {resumenes[0]['replicas']} réplicas por escenario", comparativo)
    ajustar(ws)
    ws.row_dimensions[4].height = 45
    wb.save(ruta)
    return ruta


def _exportar_csv(resumenes, comparativo, carpeta):
    archivos = []

    def guardar(nombre, filas):
        ruta = os.path.join(carpeta, nombre)
        with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(filas)
        archivos.append(ruta)

    guardar("comparativo.csv", comparativo)
    for res in resumenes:
        guardar(f"escenario_c{res['c']}_locaciones.csv", res["locaciones"] + res["unidades"])
        guardar(f"escenario_c{res['c']}_entidades.csv", res["entidades"])
        guardar(f"escenario_c{res['c']}_replicas.csv", filas_por_replica(res))
    return archivos
