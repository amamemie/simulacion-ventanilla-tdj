"""
COMPARACIÓN CON DATOS REALES (PRUEBA CON EL SISTEMA REAL)
Equivalente ProModel: el paso final del PDF, "los datos del modelo se comparan
con los datos reales; si es muy próximo a lo real el modelo está bien, sino es
así se hacen los ajustes necesarios".

Idea (ejemplo de la panadería): si una panadería produce 10 panes al día y la
simulación da 9, el error relativo es |10 − 9| / 10 × 100 = 10 %. Aquí se hace
lo mismo con la ventanilla de memoriales: se miden en la ventanilla real los
usuarios atendidos por día, la espera media, el tiempo de atención, etc., y se
comparan con el promedio de las réplicas simuladas.

Los datos reales se obtienen de dos formas:
  1. Manualmente (promedios observados por día).
  2. Desde un CSV de observación de campo, un registro por usuario:
         fecha;hora_llegada;hora_inicio;hora_fin;resultado
         2026-11-24;08:03;08:03;08:09;Admitido
     (hora_inicio = cuando el funcionario empieza a atenderlo;
      resultado = Admitido u Observado)
"""
import csv
import math

from reportes import intervalo_confianza

CRITERIO = 10.0

# Indicadores: clave -> (nombre, unidad)
INDICADORES = {
    "usuarios_dia":   ("Usuarios atendidos por día", "usuarios"),
    "espera_media":   ("Tiempo medio de espera en fila", "min"),
    "atencion_media": ("Tiempo medio de atención en ventanilla", "min"),
    "pct_observados": ("Memoriales observados", "%"),
    "tel_medio":      ("Tiempo medio entre llegadas", "min"),
}


# ------------------------------------------------- DATOS REALES DESDE CSV
def _a_minutos(hora):
    """'08:15' o '08:15:30' -> minutos desde las 8:00."""
    partes = [float(p) for p in hora.strip().split(":")]
    h, m = partes[0], partes[1]
    s = partes[2] if len(partes) > 2 else 0.0
    return h * 60 + m + s / 60 - 8 * 60


def leer_csv_campo(ruta):
    """Lee el CSV de observación de campo y calcula los indicadores reales.

    Devuelve (indicadores, detalle_por_dia). Los indicadores son el promedio
    de los días observados.
    """
    with open(ruta, encoding="utf-8-sig") as f:
        muestra = f.read(2048)
        f.seek(0)
        delim = ";" if muestra.count(";") >= muestra.count(",") else ","
        filas = list(csv.DictReader(f, delimiter=delim))
    if not filas:
        raise ValueError("El archivo no tiene registros.")
    requeridas = {"fecha", "hora_llegada", "hora_inicio", "hora_fin", "resultado"}
    faltan = requeridas - {k.strip().lower() for k in filas[0].keys()}
    if faltan:
        raise ValueError(f"Faltan columnas en el CSV: {', '.join(sorted(faltan))}")

    dias = {}
    for i, fila in enumerate(filas, 2):
        fila = {k.strip().lower(): (v or "").strip() for k, v in fila.items()}
        try:
            ll, ini, fin = (_a_minutos(fila[k]) for k in ("hora_llegada", "hora_inicio", "hora_fin"))
        except (ValueError, IndexError):
            raise ValueError(f"Hora inválida en la línea {i} del CSV")
        if not (ll <= ini <= fin):
            raise ValueError(f"Línea {i}: debe cumplirse llegada ≤ inicio ≤ fin")
        obs = fila["resultado"].lower().startswith("obs")
        dias.setdefault(fila["fecha"], []).append((ll, ini, fin, obs))

    detalle = []
    for fecha, regs in sorted(dias.items()):
        regs.sort()
        n = len(regs)
        llegadas = [r[0] for r in regs]
        tel = [b - a for a, b in zip(llegadas, llegadas[1:])]
        detalle.append({
            "Fecha": fecha,
            "usuarios_dia": n,
            "espera_media": sum(r[1] - r[0] for r in regs) / n,
            "atencion_media": sum(r[2] - r[1] for r in regs) / n,
            "pct_observados": 100 * sum(r[3] for r in regs) / n,
            "tel_medio": sum(tel) / len(tel) if tel else None,
        })
    indicadores = {"dias": len(detalle)}
    for k in INDICADORES:
        vals = [d[k] for d in detalle if d[k] is not None]
        indicadores[k] = sum(vals) / len(vals) if vals else None
    return indicadores, detalle


# ------------------------------------------------- INDICADORES SIMULADOS
def indicadores_simulados(resultados):
    """Calcula, para cada indicador, la lista de valores por réplica."""
    por_ind = {k: [] for k in INDICADORES}
    for r in resultados:
        ent = r["entidades"][0]
        usuarios = r["salidas"]["Usuario"]
        n = ent["Total salidas"]
        llegadas = sorted(u.t_llegada for u in usuarios)
        tel = [b - a for a, b in zip(llegadas, llegadas[1:])]
        por_ind["usuarios_dia"].append(n)
        por_ind["espera_media"].append(ent["Tiempo en espera promedio (min)"])
        por_ind["atencion_media"].append(ent["Tiempo en operación promedio (min)"])
        por_ind["pct_observados"].append(100 * ent["Observados"] / n)
        por_ind["tel_medio"].append(sum(tel) / len(tel))
    return por_ind


# ------------------------------------------------- COMPARACIÓN
def error_relativo(real, modelo):
    """Error relativo = |Real − Modelo| / Real × 100."""
    return abs(real - modelo) / abs(real) * 100 if real else math.inf


def comparar(reales, resultados):
    """Compara los indicadores reales con los simulados.

    reales: dict con las claves de INDICADORES (None = no medido).
    Devuelve una lista de filas con: indicador, real, simulado, IC, error,
    si el valor real cae dentro del IC 95 % de la simulación y el resultado.
    """
    sim = indicadores_simulados(resultados)
    filas = []
    for clave, (nombre, unidad) in INDICADORES.items():
        real = reales.get(clave)
        if real is None:
            continue
        media, semi = intervalo_confianza(sim[clave])
        err = error_relativo(real, media)
        filas.append({
            "clave": clave,
            "Indicador": nombre,
            "Unidad": unidad,
            "Real": real,
            "Simulado": media,
            "IC 95 % ±": semi,
            "Error relativo (%)": err,
            "Real dentro del IC": media - semi <= real <= media + semi,
            "Resultado": "ACEPTADO" if err < CRITERIO else "RECHAZADO",
        })
    return filas


# ------------------------------------------------- JUSTIFICACIÓN
_CAUSAS = {
    "usuarios_dia": (
        "La demanda del modelo se supuso con llegadas e(2.5) min (24 usuarios por hora). "
        "La demanda real varía según el día: vencimiento de plazos procesales, inicio de "
        "mes, días posteriores a feriados o vacaciones judiciales. Además, el modelo "
        "atiende a todos los que llegan hasta las 16:00, pero en la realidad algunos usuarios "
        "abandonan la fila o no llegan a ser atendidos.",
        "Recalibrar la media del tiempo entre llegadas con el valor observado: "
        "media ≈ 480 / usuarios reales por día = {sugerido:.2f} min."),
    "espera_media": (
        "La espera es el indicador más sensible: cuando la utilización es alta, un pequeño "
        "cambio en la demanda o en el tiempo de atención produce un gran cambio en la "
        "espera (teoría de colas). El modelo tampoco incluye interrupciones del "
        "funcionario (consultas telefónicas, refrigerio, cambio de turno), usuarios con "
        "varios memoriales, atención preferencial (adultos mayores, personas con "
        "discapacidad) ni periodos de mayor afluencia dentro de la jornada.",
        "Medir y ajustar primero la demanda y el tiempo de atención; después incorporar "
        "las interrupciones del funcionario o la variación de llegadas por hora."),
    "atencion_media": (
        "El tiempo de atención del modelo es revisión T(1,2,4) + registro ER(3,1) si el "
        "memorial es admitido (unos 4,9 min en promedio). Son distribuciones supuestas: "
        "en la realidad influyen el tipo de memorial, la cantidad de fojas y anexos, "
        "la experiencia del funcionario y la disponibilidad del sistema informático de "
        "registro.",
        "Ajustar los parámetros de la triangular y de la Erlang con los tiempos "
        "cronometrados en la ventanilla."),
    "pct_observados": (
        "La proporción de observados se modeló con Beta(2, 8), cuya media es 20 %. La "
        "proporción real depende del cumplimiento de requisitos (firmas, timbres, "
        "copias, número de causa), que varía con el tipo de usuario (abogado o litigante "
        "sin patrocinio).",
        "Ajustar a y b de la Beta para que la media a/(a+b) sea igual a la proporción "
        "observada: {sugerido:.3f}."),
    "tel_medio": (
        "El tiempo entre llegadas real no es constante durante el día: suele haber "
        "picos a media mañana y al acercarse el cierre, mientras que el modelo usa una "
        "sola exponencial para toda la jornada.",
        "Usar como media de la exponencial el tiempo entre llegadas observado "
        "({sugerido:.2f} min) o una tasa distinta por franja horaria."),
}


def justificar(filas, reales, replicas, c, de_ejemplo=False):
    """Redacta la justificación de la comparación con el sistema real."""
    dias = reales.get("dias")
    origen = (f"{dias} día(s) de observación en la ventanilla" if dias
              else "los datos observados en la ventanilla")
    lineas = []
    if de_ejemplo:
        lineas += ["*** ATENCIÓN: SE USARON DATOS DE EJEMPLO, NO DATOS REALES. ***",
                   "Reemplácelos por los datos de la observación de campo antes de usar este texto.", ""]
    lineas.append("COMPARACIÓN DEL MODELO CON EL SISTEMA REAL")
    lineas.append("")
    lineas.append(
        f"Se compararon los resultados del modelo de simulación (c = {c} ventanillas, promedio de "
        f"{replicas} réplicas) con {origen}. Se utilizó el error relativo "
        f"E = |Real − Modelo| / Real × 100, con el criterio de aceptación E < {CRITERIO:g} %.")
    lineas.append("")
    for f in filas:
        u = f["Unidad"]
        dentro = ("el valor real se encuentra dentro del intervalo de confianza del 95 % de la "
                  "simulación" if f["Real dentro del IC"] else
                  "el valor real queda fuera del intervalo de confianza del 95 % de la simulación")
        lineas.append(
            f"- {f['Indicador']}: real = {f['Real']:.2f} {u}, simulado = {f['Simulado']:.2f} ± "
            f"{f['IC 95 % ±']:.2f} {u}. Error relativo = |{f['Real']:.2f} − {f['Simulado']:.2f}| / "
            f"{f['Real']:.2f} × 100 = {f['Error relativo (%)']:.1f} % → {f['Resultado']}; {dentro}.")
        if f["Resultado"] == "ACEPTADO":
            lineas.append(
                "  Justificación: la diferencia es menor al 10 %, por lo que el modelo reproduce "
                "este indicador de forma aceptable. La diferencia restante se explica por la "
                "naturaleza aleatoria del sistema: así como una panadería no produce exactamente "
                "lo mismo todos los días, ningún día en la ventanilla es igual a otro, y el valor "
                "simulado es un promedio de muchas jornadas.")
            if not f["Real dentro del IC"]:
                lineas.append(
                    "  Observación: aunque el error es aceptable, el valor real queda fuera del intervalo "
                    "de confianza de la simulación, lo que sugiere una pequeña diferencia sistemática. "
                    "Conviene revisar el parámetro relacionado cuando haya más días de observación.")
        else:
            causa, ajuste = _CAUSAS[f["clave"]]
            sugerido = {"usuarios_dia": 480 / f["Real"] if f["Real"] else 0,
                        "pct_observados": f["Real"] / 100,
                        "tel_medio": f["Real"]}.get(f["clave"], 0)
            lineas.append(f"  Justificación: {causa[0].lower()}{causa[1:]}")
            lineas.append(f"  Ajuste propuesto: {ajuste.format(sugerido=sugerido)}")
        lineas.append("")

    aceptados = sum(f["Resultado"] == "ACEPTADO" for f in filas)
    if filas and aceptados == len(filas):
        conclusion = (f"Los {len(filas)} indicadores comparados tienen un error relativo menor al "
                      f"{CRITERIO:g} %, por lo que el modelo se considera válido para representar la "
                      "ventanilla de recepción de memoriales y puede usarse para evaluar los "
                      "escenarios con 2, 3 y 4 ventanillas.")
    elif filas:
        conclusion = (f"{aceptados} de {len(filas)} indicadores cumplen el criterio. Siguiendo la "
                      "metodología (\"si no es así se hacen los ajustes necesarios\"), se deben "
                      "recalibrar los parámetros señalados y repetir la comparación antes de usar el "
                      "modelo para tomar decisiones.")
    else:
        conclusion = "No se ingresaron datos reales para comparar."
    lineas.append("Conclusión: " + conclusion)
    if dias is not None and dias < 5:
        lineas.append("")
        lineas.append(f"Observación: solo se registraron {dias} día(s). Con pocos días, el promedio "
                      "real también tiene mucha variación; se recomienda observar al menos 5 "
                      "jornadas en días distintos de la semana.")
    return "\n".join(lineas)


# Valores ficticios para probar la interfaz. NO son datos reales.
EJEMPLO_FICTICIO = {
    "dias": 5,
    "usuarios_dia": 182.0,
    "espera_media": 1.6,
    "atencion_media": 5.3,
    "pct_observados": 21.0,
    "tel_medio": 2.6,
}

PLANTILLA_CSV = "fecha;hora_llegada;hora_inicio;hora_fin;resultado\n"
