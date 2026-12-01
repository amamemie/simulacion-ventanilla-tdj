"""
LOCACIONES
Equivalente ProModel: menú Construir > Locaciones (Ctrl+L).

Una locación es un lugar físico donde las entidades esperan su turno o son
procesadas. Como en la tabla de Locaciones de ProModel, cada una tiene:
  - Nombre
  - Cap. (capacidad): cuántas entidades admite a la vez; puede ser "inf".
  - Unidades: en cuántas unidades idénticas se divide (Ventanilla.1, .2, ...).
  - Reglas: la cola de entrada es FIFO ("Primero disponible").

Además, la clase recoge las estadísticas que ProModel presenta en el Output
Viewer: total de entradas, tiempo por entrada, contenido promedio y máximo,
y % de utilización.
"""
import math

import simpy

INF = math.inf
# ProModel muestra la capacidad infinita como 999999 en el Output Viewer
CAPACIDAD_INFINITA = 999999


class Locacion:
    """Locación de ProModel (fila de la tabla Construir > Locaciones).

    Parámetros
    ----------
    nombre : str
        Nombre de la locación (columna "Nombre").
    capacidad : int o INF
        Capacidad total (columna "Cap."). INF equivale a escribir "inf".
    unidades : int
        Número de unidades (columna "Unidades"). La capacidad total se reparte
        en partes iguales entre las unidades; por ejemplo, Ventanilla con
        capacidad c y c unidades tiene c ventanillas de capacidad 1.
    """

    def __init__(self, nombre, capacidad=INF, unidades=1):
        if capacidad != INF and capacidad % unidades != 0:
            raise ValueError("La capacidad debe repartirse por igual entre las unidades")
        self.nombre = nombre
        self.capacidad = capacidad
        self.unidades = unidades
        self.cap_unidad = INF if capacidad == INF else capacidad // unidades
        self.env = None

    @property
    def es_infinita(self):
        """True si la capacidad es infinita ("inf" en ProModel)."""
        return self.capacidad == INF

    # ------------------------------------------------------------ preparación
    def preparar(self, env, trazar=False):
        """Reinicia la locación al comenzar una réplica.

        Equivalente ProModel: inicio de la corrida (contadores en cero).
        Si trazar es True, guarda el historial de contenido para la animación.
        """
        self.env = env
        # Recurso SimPy que limita la capacidad; su cola es FIFO, es decir,
        # la regla "Primero disponible" del enrutamiento de ProModel.
        self.recurso = None if self.es_infinita else simpy.Resource(env, capacity=int(self.capacidad))
        self.contenido = 0
        self.contenido_max = 0
        self.entradas = 0
        self.tiempo_total = 0.0         # suma de tiempos de permanencia
        self._area = 0.0                # integral del contenido en el tiempo
        self._t_ultimo = env.now
        self._entrada = {}              # id de entidad -> (tiempo de entrada, unidad, solicitud)
        # Estadísticas por unidad
        self.ocupantes = [[] for _ in range(self.unidades)]
        self.entradas_u = [0] * self.unidades
        self._area_u = [0.0] * self.unidades
        self.trazar = trazar
        self.historial = []             # (t, contenido, ocupantes de cada unidad)
        if trazar:
            self._registrar()

    # --------------------------------------------------------- movimiento
    def solicitar(self):
        """Pide un espacio en la locación (regla "Primero disponible", FIFO).

        Devuelve un evento SimPy que se cumple cuando hay capacidad libre, o
        None si la capacidad es infinita y se puede entrar de inmediato.
        """
        return None if self.recurso is None else self.recurso.request()

    def entrar(self, entidad, solicitud=None):
        """Registra la entrada de una entidad y le asigna la primera unidad libre."""
        self._actualizar_area()
        unidad = next(u for u in range(self.unidades)
                      if len(self.ocupantes[u]) < self.cap_unidad)
        self.ocupantes[unidad].append(entidad.id)
        self.entradas_u[unidad] += 1
        self.contenido += 1
        self.entradas += 1
        self.contenido_max = max(self.contenido_max, self.contenido)
        self._entrada[entidad.id] = (self.env.now, unidad, solicitud)
        if self.trazar:
            self._registrar()
        return unidad

    def salir(self, entidad):
        """Registra la salida de una entidad y libera su espacio."""
        self._actualizar_area()
        t_entrada, unidad, solicitud = self._entrada.pop(entidad.id)
        self.ocupantes[unidad].remove(entidad.id)
        self.contenido -= 1
        self.tiempo_total += self.env.now - t_entrada
        if solicitud is not None:
            self.recurso.release(solicitud)
        if self.trazar:
            self._registrar()

    # --------------------------------------------------------- estadísticas
    def _actualizar_area(self):
        """Acumula el área bajo la curva del contenido (promedio ponderado por tiempo)."""
        dt = self.env.now - self._t_ultimo
        self._area += self.contenido * dt
        for u in range(self.unidades):
            self._area_u[u] += len(self.ocupantes[u]) * dt
        self._t_ultimo = self.env.now

    def _registrar(self):
        self.historial.append((self.env.now, self.contenido,
                               tuple(tuple(o) for o in self.ocupantes)))

    def estadisticas(self, tiempo_programado):
        """Devuelve una fila del reporte "Locaciones" del Output Viewer.

        tiempo_programado: duración (min) sobre la que se calculan los promedios.
        """
        self._actualizar_area()
        T = tiempo_programado
        cont_prom = self._area / T
        util = None if self.es_infinita else 100 * cont_prom / self.capacidad
        fila = {
            "Nombre": self.nombre,
            "Tiempo programado (h)": T / 60,
            "Capacidad": CAPACIDAD_INFINITA if self.es_infinita else self.capacidad,
            "Total entradas": self.entradas,
            "Tiempo por entrada promedio (min)": self.tiempo_total / self.entradas if self.entradas else 0.0,
            "Contenido promedio": cont_prom,
            "Contenido máximo": self.contenido_max,
            "% Utilización": util,
        }
        # Filas por unidad (ProModel las muestra como Ventanilla.1, Ventanilla.2, ...)
        unidades = []
        if self.unidades > 1:
            for u in range(self.unidades):
                prom_u = self._area_u[u] / T
                unidades.append({
                    "Nombre": f"{self.nombre}.{u + 1}",
                    "Tiempo programado (h)": T / 60,
                    "Capacidad": self.cap_unidad,
                    "Total entradas": self.entradas_u[u],
                    "Tiempo por entrada promedio (min)": None,
                    "Contenido promedio": prom_u,
                    "Contenido máximo": None,
                    "% Utilización": 100 * prom_u / self.cap_unidad,
                })
        return fila, unidades


# ------------------------------------------------- LOCACIONES DEL MODELO
def locaciones_ventanilla(c):
    """Tabla de Locaciones del modelo de la ventanilla de memoriales.

    | Nombre     | Cap. | Unidades |
    |------------|------|----------|
    | Fila       | inf  | 1        |
    | Ventanilla | c    | c        |
    """
    return [
        Locacion("Fila", capacidad=INF, unidades=1),
        Locacion("Ventanilla", capacidad=c, unidades=c),
    ]
