"""
ARRIBOS
Equivalente ProModel: menú Construir > Arribos.

La tabla de Arribos indica cuándo y cuántas entidades llegan al modelo:

| Entidad | Locación | Cant. por arribo | Primera vez | Ocurrencias | Frecuencia  | Lógica |
|---------|----------|------------------|-------------|-------------|-------------|--------|
| Usuario | Fila     | 1                | 0           | inf         | e(2.5) min  | (attr) |
"""
import math

from generadores import E, T, ER

INF = math.inf


class Arribo:
    """Fila de la tabla de Arribos de ProModel.

    Parámetros
    ----------
    entidad     : nombre de la entidad que arriba (columna "Entidad").
    locacion    : nombre de la locación de llegada (columna "Locación").
    cantidad    : entidades por cada arribo (columna "Cantidad por Arribo").
    primera_vez : instante del primer arribo en min (columna "Primera Vez").
    ocurrencias : número de arribos; INF equivale a "inf" (columna "Ocurrencias").
    frecuencia  : Distribucion del tiempo entre arribos (columna "Frecuencia").
    logica      : función logica(entidad, modelo) que asigna atributos al llegar
                  (columna "Lógica"); puede ser None.
    """

    def __init__(self, entidad, locacion, cantidad=1, primera_vez=0.0,
                 ocurrencias=INF, frecuencia=None, logica=None):
        self.entidad = entidad
        self.locacion = locacion
        self.cantidad = cantidad
        self.primera_vez = primera_vez
        self.ocurrencias = ocurrencias
        self.frecuencia = frecuencia
        self.logica = logica

    def fila_tabla(self):
        """Devuelve la fila tal como se vería en la ventana Arribos de ProModel."""
        return {
            "Entidad": self.entidad,
            "Locación": self.locacion,
            "Cant. por arribo": self.cantidad,
            "Primera vez": self.primera_vez,
            "Ocurrencias": "inf" if self.ocurrencias == INF else self.ocurrencias,
            "Frecuencia": str(self.frecuencia),
        }


# ------------------------------------------------- PARÁMETROS DEL MODELO
MEDIA_LLEGADAS = 2.5               # min, e(2.5): 24 usuarios por hora
REVISION = T(1, 2, 4)              # min, revisión de requisitos
REGISTRO = ER(3, 1.0)              # min, registro (k = 3, θ = 1, media 3 min)


def logica_arribo_usuario(usuario, modelo, revision=REVISION, registro=REGISTRO):
    """Lógica de arribo: asigna los atributos del usuario al llegar.

    Equivalente ProModel: la columna "Lógica" de Arribos, donde se asignan
    atributos con sentencias como  t_rev = T(1,2,4).

    Los tiempos se generan al llegar, en orden de arribo, para que cada usuario
    tenga los mismos valores en todos los escenarios (números aleatorios comunes).
    El orden de consumo de R es: revisión, ¿observado?, registro.
    """
    gen = modelo.gen
    usuario.t_revision = revision.muestra(gen)
    usuario.observado = gen.r() < modelo.variables["p_observado"]
    usuario.t_registro = 0.0 if usuario.observado else registro.muestra(gen)


def arribos_ventanilla(media_llegadas=MEDIA_LLEGADAS, servicio=None,
                       revision=REVISION, registro=REGISTRO):
    """Tabla de Arribos del modelo de la ventanilla.

    servicio: Distribucion alternativa para la prueba M/M/c. Si se indica, el
    usuario recibe un único tiempo de operación con esa distribución y no se
    aplica la lógica de observado.
    revision, registro: distribuciones de la operación (por defecto T(1,2,4) y ER(3,1)).
    """
    if servicio is None:
        def logica(usuario, modelo):
            logica_arribo_usuario(usuario, modelo, revision, registro)
    else:
        def logica(usuario, modelo):
            usuario.t_servicio = servicio.muestra(modelo.gen)

    return [Arribo(entidad="Usuario", locacion="Fila", cantidad=1, primera_vez=0.0,
                   ocurrencias=INF, frecuencia=E(media_llegadas), logica=logica)]
