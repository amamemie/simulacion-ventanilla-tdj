"""
SIMULACIÓN
Equivalente ProModel: menú Simulación > Opciones y Simulación > Correr (F10).

Contiene:
  * OpcionesSimulacion: la ventana "Opciones de simulación" (tiempo de
    simulación, número de réplicas, semilla).
  * Modelo: el conjunto de tablas construidas (Locaciones, Entidades, Arribos,
    Proceso y Enrutamiento) más la lógica de inicialización.
  * correr(): el motor de eventos discretos (SimPy). Interpreta las tablas
    igual que ProModel: hace arribar entidades, ejecuta la Operación de cada
    locación y las mueve según el Enrutamiento hasta EXIT.
"""
from dataclasses import dataclass, field

import simpy

from arribos import arribos_ventanilla
from entidades import Entidad, RegistroEntidad
from generadores import B, Congruencial
from locaciones import locaciones_ventanilla
from proceso import EXIT, proceso_ventanilla

JORNADA = 480        # min: de 8:00 a 16:00
REPLICAS = 30
SEMILLA_BASE = 1000  # semilla de la réplica r = 1000 + 7·r
PASO_SEMILLA = 7


@dataclass
class OpcionesSimulacion:
    """Ventana Simulación > Opciones de ProModel.

    tiempo_sim      : campo "Tiempo Sim" en minutos. Es el tiempo durante el cual
                      se generan arribos.
    replicas        : campo "Número de réplicas".
    semilla_base    : semilla de la réplica 0; la réplica r usa base + 7·r.
    vaciar_sistema  : si es True, al terminar tiempo_sim ya no entra nadie pero se
                      atiende a quienes siguen en la fila (cierre de la ventanilla).
                      Si es False, la corrida se corta en tiempo_sim, como ProModel.
    trazar          : guarda el historial de las locaciones (para la animación).
    """
    tiempo_sim: float = JORNADA
    replicas: int = REPLICAS
    semilla_base: int = SEMILLA_BASE
    vaciar_sistema: bool = True
    trazar: bool = False

    def semilla(self, r):
        """Semilla de la réplica r: 1000 + 7·r (igual en todos los escenarios)."""
        return self.semilla_base + PASO_SEMILLA * r


@dataclass
class Modelo:
    """Modelo construido, como el archivo .MOD de ProModel."""
    nombre: str
    locaciones: list
    entidades: list               # nombres de las entidades (Construir > Entidades)
    arribos: list
    procesos: list
    inicializacion: object = None  # lógica de inicialización: f(modelo)
    variables: dict = field(default_factory=dict)  # variables globales
    gen: object = None

    def __post_init__(self):
        self.loc = {l.nombre: l for l in self.locaciones}
        self.tabla_proceso = {(p.entidad, p.locacion): p for p in self.procesos}


# ------------------------------------------------- MOTOR DE EVENTOS (SimPy)
def _generar_arribos(env, modelo, arribo, t_fin_arribos, contador):
    """Ejecuta una fila de la tabla de Arribos."""
    yield env.timeout(arribo.primera_vez)                      # Primera vez
    n = 0
    while n < arribo.ocurrencias:                              # Ocurrencias
        for _ in range(arribo.cantidad):                       # Cant. por arribo
            contador[0] += 1
            ent = Entidad(contador[0], arribo.entidad, env.now)
            if arribo.logica:                                  # Lógica de arribo
                arribo.logica(ent, modelo)
            env.process(_recorrer(env, modelo, ent, arribo.locacion))
        n += 1
        dt = arribo.frecuencia.muestra(modelo.gen)             # Frecuencia
        if env.now + dt >= t_fin_arribos:                      # nadie entra después del cierre
            return
        yield env.timeout(dt)


def _recorrer(env, modelo, ent, nombre_loc):
    """Mueve una entidad por el modelo según la tabla de Proceso y Enrutamiento."""
    loc = modelo.loc[nombre_loc]
    solicitud = loc.solicitar()
    if solicitud is not None:
        yield solicitud
    loc.entrar(ent, solicitud)
    while True:
        proc = modelo.tabla_proceso[(ent.nombre, loc.nombre)]
        if proc.operacion is not None:                         # columna Operación
            yield from proc.operacion(env, ent, modelo)
        destino = proc.ruta.destino                            # Enrutamiento
        if destino == EXIT:
            loc.salir(ent)
            ent.t_fin = env.now
            modelo.registros[ent.nombre].salida(ent)
            return
        dest = modelo.loc[destino]
        # Regla "Primero disponible": la entidad espera en su locación actual
        # hasta que el destino tenga una unidad libre (cola FIFO).
        solicitud = dest.solicitar()
        if solicitud is not None:
            yield solicitud
        loc.salir(ent)
        unidad = dest.entrar(ent, solicitud)
        if not dest.es_infinita:
            ent.ventanilla = unidad + 1
        loc = dest


def correr_replica(modelo, opciones, r):
    """Corre una réplica y devuelve sus estadísticas (una corrida de ProModel)."""
    env = simpy.Environment()
    modelo.gen = Congruencial(opciones.semilla(r))
    modelo.variables = {}
    modelo.registros = {nombre: RegistroEntidad(nombre) for nombre in modelo.entidades}
    for loc in modelo.locaciones:
        loc.preparar(env, trazar=opciones.trazar)
    if modelo.inicializacion:                                  # lógica de inicialización
        modelo.inicializacion(modelo)
    contador = [0]
    for arribo in modelo.arribos:
        env.process(_generar_arribos(env, modelo, arribo, opciones.tiempo_sim, contador))

    if opciones.vaciar_sistema:
        env.run()                                              # hasta que salga el último
        duracion = max(env.now, opciones.tiempo_sim)
    else:
        env.run(until=opciones.tiempo_sim)
        duracion = opciones.tiempo_sim

    filas_loc, filas_unid = [], []
    for loc in modelo.locaciones:
        fila, unidades = loc.estadisticas(duracion)
        filas_loc.append(fila)
        filas_unid.extend(unidades)
    return {
        "replica": r,
        "semilla": opciones.semilla(r),
        "duracion": duracion,
        "variables": dict(modelo.variables),
        "locaciones": filas_loc,
        "unidades": filas_unid,
        "entidades": [modelo.registros[n].estadisticas() for n in modelo.entidades],
        "salidas": {n: modelo.registros[n].salidas for n in modelo.entidades},
        "historial": {l.nombre: l.historial for l in modelo.locaciones} if opciones.trazar else None,
    }


def correr(modelo, opciones):
    """Simulación > Correr: ejecuta todas las réplicas indicadas en las opciones."""
    return [correr_replica(modelo, opciones, r) for r in range(opciones.replicas)]


# ------------------------------------------------- MODELO DE LA VENTANILLA
def inicializacion_ventanilla(modelo, beta_a=2, beta_b=8):
    """Lógica de inicialización: genera la proporción diaria de observados.

    Equivalente ProModel: Construir > Información general > Lógica de
    inicialización, con  p_observado = B(2, 8).
    """
    modelo.variables["p_observado"] = B(beta_a, beta_b).muestra(modelo.gen)


def modelo_ventanilla(c, media_llegadas=2.5, servicio=None,
                      revision=None, registro=None, beta_ab=(2, 8)):
    """Construye el modelo de la ventanilla de memoriales con c ventanillas.

    servicio: Distribucion alternativa para la prueba M/M/c (sin observados).
    revision, registro: Distribucion de la revisión y del registro
                        (por defecto T(1,2,4) y ER(3,1)).
    beta_ab: parámetros (a, b) de la Beta de la proporción de observados.
    """
    extra = {k: v for k, v in (("revision", revision), ("registro", registro)) if v is not None}
    return Modelo(
        nombre=f"Ventanilla de memoriales (c = {c})",
        locaciones=locaciones_ventanilla(c),
        entidades=["Usuario"],
        arribos=arribos_ventanilla(media_llegadas, servicio, **extra),
        procesos=proceso_ventanilla(),
        inicializacion=(lambda m: inicializacion_ventanilla(m, *beta_ab)) if servicio is None else None,
    )
