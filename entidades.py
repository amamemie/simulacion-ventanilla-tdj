"""
ENTIDADES
Equivalente ProModel: menú Construir > Entidades.

Una entidad es el objeto que se mueve por el sistema (en el PDF, la "Pieza").
En este modelo la entidad es el "Usuario" (abogado o litigante) que lleva un
memorial a la ventanilla.

Los campos de la clase Entidad son los "atributos" de ProModel: valores
propios de cada entidad que se asignan en la lógica de arribo o de proceso.
"""


class Entidad:
    """Entidad de ProModel con sus atributos.

    Atributos
    ---------
    id          : número correlativo de la entidad.
    nombre      : tipo de entidad ("Usuario", "Pieza").
    t_llegada   : instante en que arriba al sistema (min).
    t_inicio    : instante en que inicia la atención en la ventanilla (min).
    t_fin       : instante en que termina la atención y sale (min).
    observado   : True si el memorial queda observado, False si es admitido.
    ventanilla  : número de la ventanilla (unidad) que lo atendió.
    t_revision  : tiempo de revisión de requisitos asignado (min).
    t_registro  : tiempo de registro asignado (min); 0 si queda observado.
    t_servicio  : tiempo de operación alternativo (pruebas M/M/c y M/M/1).
    """

    def __init__(self, id, nombre, t_llegada):
        self.id = id
        self.nombre = nombre
        self.t_llegada = t_llegada
        self.t_inicio = None
        self.t_fin = None
        self.observado = False
        self.ventanilla = None
        self.t_revision = 0.0
        self.t_registro = 0.0
        self.t_servicio = None

    @property
    def estado_memorial(self):
        """Estado del memorial: "Observado" o "Admitido"."""
        return "Observado" if self.observado else "Admitido"

    @property
    def tiempo_en_sistema(self):
        """Tiempo total desde el arribo hasta la salida (EXIT)."""
        return self.t_fin - self.t_llegada

    @property
    def tiempo_espera(self):
        """Tiempo esperando en la Fila hasta que una ventanilla queda libre."""
        return self.t_inicio - self.t_llegada

    @property
    def tiempo_operacion(self):
        """Tiempo en operación dentro de la ventanilla (WAIT)."""
        return self.t_fin - self.t_inicio

    def __repr__(self):
        return f"<{self.nombre} {self.id} llegada={self.t_llegada:.2f}>"


class RegistroEntidad:
    """Acumula las estadísticas de un tipo de entidad.

    Equivalente ProModel: la tabla "Actividad de entidades" del Output Viewer
    (Total salidas, Tiempo en el sistema promedio, Tiempo en espera promedio).
    """

    def __init__(self, nombre):
        self.nombre = nombre
        self.salidas = []

    def salida(self, entidad):
        """Registra una entidad que llegó a EXIT."""
        self.salidas.append(entidad)

    def estadisticas(self):
        """Devuelve una fila del reporte de entidades del Output Viewer."""
        n = len(self.salidas)
        if n == 0:
            return {"Nombre": self.nombre, "Total salidas": 0}
        esperas = [e.tiempo_espera for e in self.salidas]
        return {
            "Nombre": self.nombre,
            "Total salidas": n,
            "Tiempo en el sistema promedio (min)": sum(e.tiempo_en_sistema for e in self.salidas) / n,
            "Tiempo en espera promedio (min)": sum(esperas) / n,
            "Tiempo en operación promedio (min)": sum(e.tiempo_operacion for e in self.salidas) / n,
            "Tiempo en espera máximo (min)": max(esperas),
            "Admitidos": sum(not e.observado for e in self.salidas),
            "Observados": sum(e.observado for e in self.salidas),
        }
