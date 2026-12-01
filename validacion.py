"""
VALIDACIÓN DEL MODELO (PRUEBA)
Equivalente ProModel: comparar los resultados del Output Viewer con las
ecuaciones de líneas de espera, como indica el PDF "Estrategias de Simulación
ProModel": "Los datos del modelo se comparan con los datos reales; si es muy
próximo a lo real, el modelo está bien".

  a) Ejemplo del PDF: prensa M/M/1 con llegadas e(5), servicio e(4), 100 días.
     Se compara con las fórmulas teóricas del M/M/1.
  b) Modelo de la ventanilla configurado como M/M/c: λ = 0,4/min, servicio
     exponencial de media 6 min, c = 3, 100 días (jornadas) continuos.
     Se compara con la fórmula de Erlang C.

Criterio del docente:
  Error relativo = |Real − Modelo| / Real × 100  <  10 %  ->  ACEPTADO

Uso:  python validacion.py
"""
import math

from arribos import Arribo
from generadores import E
from locaciones import INF, Locacion
from proceso import EXIT, PRIMERO_DISPONIBLE, Proceso, Ruta
from reportes import imprimir_tabla
from simulacion import Modelo, OpcionesSimulacion, correr_replica, modelo_ventanilla

CRITERIO = 10.0       # % de error relativo máximo aceptado
SEMILLA = 1000        # semilla de la réplica 0 (1000 + 7·0)


# ------------------------------------------------- FÓRMULAS TEÓRICAS
def teoria_mm1(lam, mu):
    """Ecuaciones de líneas de espera M/M/1 (Taha, 2017)."""
    rho = lam / mu
    return {
        "rho": rho,
        "Lq": rho ** 2 / (1 - rho),            # piezas promedio en la fila
        "Wq": lam / (mu * (mu - lam)),         # tiempo promedio en la fila
        "L": rho / (1 - rho),
        "W": 1 / (mu - lam),
    }


def teoria_mmc(lam, mu, c):
    """Ecuaciones M/M/c con la fórmula de Erlang C."""
    a = lam / mu                               # carga ofrecida
    rho = a / c                                # utilización por servidor
    suma = sum(a ** k / math.factorial(k) for k in range(c))
    ultimo = a ** c / (math.factorial(c) * (1 - rho))
    p0 = 1 / (suma + ultimo)
    pw = ultimo * p0                           # Erlang C: probabilidad de esperar
    wq = pw / (c * mu - lam)
    return {"rho": rho, "P0": p0, "Pw": pw, "Wq": wq, "Lq": lam * wq, "W": wq + 1 / mu}


def error_relativo(real, modelo):
    """Error relativo = |Real − Modelo| / Real × 100."""
    return abs(real - modelo) / real * 100


def comparar(titulo, filas):
    """Imprime la tabla Real vs. Modelo y devuelve True si todas se aceptan."""
    tabla = []
    for indicador, real, modelo in filas:
        err = error_relativo(real, modelo)
        tabla.append({"Indicador": indicador, "Real (teórico)": real, "Modelo": modelo,
                      "Error relativo (%)": err,
                      "Resultado": "ACEPTADO" if err < CRITERIO else "RECHAZADO"})
    imprimir_tabla(titulo, tabla)
    return all(f["Resultado"] == "ACEPTADO" for f in tabla)


# ------------------------------------------------- a) PRENSA M/M/1 DEL PDF
def operacion_prensa(env, pieza, modelo):
    """Operación de la Pieza en la Prensa: WAIT e(4) min."""
    pieza.t_inicio = env.now
    yield env.timeout(E(4).muestra(modelo.gen))


def modelo_prensa():
    """Modelo del ejemplo del PDF, construido con las mismas tablas de ProModel.

    Locaciones: Fila (cap. inf), Prensa (cap. 1)
    Entidades:  Pieza
    Arribos:    Pieza | Fila | 1 | 0 | inf | e(5) min
    Proceso:    Pieza en Fila   -> Prensa (Primero disponible)
                Pieza en Prensa: WAIT e(4) -> EXIT
    """
    return Modelo(
        nombre="Prensa M/M/1 (ejemplo del PDF)",
        locaciones=[Locacion("Fila", INF), Locacion("Prensa", 1)],
        entidades=["Pieza"],
        arribos=[Arribo("Pieza", "Fila", cantidad=1, primera_vez=0, ocurrencias=INF, frecuencia=E(5))],
        procesos=[
            Proceso("Pieza", "Fila", ruta=Ruta("Pieza", "Prensa", PRIMERO_DISPONIBLE)),
            Proceso("Pieza", "Prensa", operacion=operacion_prensa, texto_operacion="WAIT e(4) min",
                    ruta=Ruta("Pieza", EXIT, PRIMERO_DISPONIBLE)),
        ],
    )


def prueba_prensa():
    print("\n" + "=" * 100)
    print(" a) PRUEBA DEL EJEMPLO DEL PDF: PRENSA M/M/1, llegadas e(5), servicio e(4), 100 días")
    print("=" * 100)
    # Simulación > Opciones: Tiempo Sim = 100 días (2400 h), 1 réplica
    opciones = OpcionesSimulacion(tiempo_sim=100 * 24 * 60, replicas=1,
                                  semilla_base=SEMILLA, vaciar_sistema=False)
    r, filas = datos_prueba_prensa(opciones)
    imprimir_tabla("Output Viewer - Locaciones", r["locaciones"])
    imprimir_tabla("Output Viewer - Actividad de entidades",
                   [{k: v for k, v in r["entidades"][0].items()
                     if k not in ("Admitidos", "Observados")}])
    return comparar("Comparación con las ecuaciones M/M/1  (λ = 0,2/min, μ = 0,25/min, ρ = 0,8)", filas)


def datos_prueba_prensa(opciones):
    """Corre la prensa M/M/1 y devuelve (resultado, [(indicador, real, modelo), ...])."""
    r = correr_replica(modelo_prensa(), opciones, 0)
    loc = {f["Nombre"]: f for f in r["locaciones"]}
    t = teoria_mm1(lam=1 / 5, mu=1 / 4)
    return r, [
        ("Contenido promedio en Fila, Lq (piezas)", t["Lq"], loc["Fila"]["Contenido promedio"]),
        ("Tiempo en Fila, Wq (min)", t["Wq"], loc["Fila"]["Tiempo por entrada promedio (min)"]),
        ("% Utilización de la Prensa, ρ", 100 * t["rho"], loc["Prensa"]["% Utilización"]),
    ]


# ------------------------------------------------- b) VENTANILLA COMO M/M/c
def prueba_ventanilla_mmc():
    lam, media_serv, c = 0.4, 6.0, 3
    print("\n" + "=" * 100)
    print(f" b) PRUEBA DEL MODELO DE LA VENTANILLA COMO M/M/{c}: λ = {lam}/min, servicio e({media_serv:g}), "
          f"c = {c}, 100 días")
    print("=" * 100)
    # Mismo modelo de la ventanilla, con servicio exponencial y sin observados.
    # 100 jornadas de 480 min simuladas de forma continua (régimen estable).
    opciones = OpcionesSimulacion(tiempo_sim=100 * 480, replicas=1,
                                  semilla_base=SEMILLA, vaciar_sistema=False)
    r, t, filas = datos_prueba_mmc(opciones, lam, media_serv, c)
    imprimir_tabla("Output Viewer - Locaciones", r["locaciones"] + r["unidades"])
    print(f"\nErlang C: a = λ/μ = {lam * media_serv:.2f}, ρ = {t['rho']:.3f}, "
          f"P0 = {t['P0']:.4f}, P(esperar) = {t['Pw']:.4f}")
    return comparar(f"Comparación con la fórmula de Erlang C (M/M/{c})", filas)


def datos_prueba_mmc(opciones, lam=0.4, media_serv=6.0, c=3):
    """Corre la ventanilla como M/M/c y devuelve (resultado, teoría, filas)."""
    modelo = modelo_ventanilla(c, media_llegadas=1 / lam, servicio=E(media_serv))
    r = correr_replica(modelo, opciones, 0)
    loc = {f["Nombre"]: f for f in r["locaciones"]}
    ent = r["entidades"][0]
    t = teoria_mmc(lam, 1 / media_serv, c)
    return r, t, [
        ("Tiempo medio de espera, Wq (min)", t["Wq"], ent["Tiempo en espera promedio (min)"]),
        ("Contenido promedio en Fila, Lq (usuarios)", t["Lq"], loc["Fila"]["Contenido promedio"]),
        ("% Utilización de la Ventanilla, ρ", 100 * t["rho"], loc["Ventanilla"]["% Utilización"]),
    ]


def main():
    ok_a = prueba_prensa()
    ok_b = prueba_ventanilla_mmc()
    print("\n" + "=" * 100)
    print(f" RESULTADO DE LA VALIDACIÓN (criterio: error relativo < {CRITERIO:g} %)")
    print(f"   a) Prensa M/M/1 ............ {'ACEPTADO' if ok_a else 'RECHAZADO'}")
    print(f"   b) Ventanilla M/M/3 ........ {'ACEPTADO' if ok_b else 'RECHAZADO'}")
    print("=" * 100)
    return ok_a and ok_b


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
