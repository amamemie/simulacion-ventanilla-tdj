"""
PROCESO Y ENRUTAMIENTO
Equivalente ProModel: menú Construir > Proceso.

ProModel muestra dos ventanas que se llenan fila por fila:
  * Proceso:      Entidad | Locación | Operación
  * Enrutamiento: Salida  | Destino  | Regla | Lógica de movimiento

Modelo de la ventanilla:

  Proceso                                   Enrutamiento
  Entidad  Locación    Operación            Salida   Destino     Regla
  -------  ----------  -------------------  -------  ----------  -------------------
  Usuario  Fila        (ninguna)            Usuario  Ventanilla  Primero disponible
  Usuario  Ventanilla  WAIT t_revision      Usuario  EXIT        Primero disponible
                       IF admitido THEN
                           WAIT t_registro
"""

EXIT = "EXIT"                          # destino especial de ProModel: sale del sistema
PRIMERO_DISPONIBLE = "Primero disponible"


class Ruta:
    """Fila de la ventana Enrutamiento de ProModel."""

    def __init__(self, salida, destino, regla=PRIMERO_DISPONIBLE, logica_movimiento=""):
        self.salida = salida                    # entidad que sale
        self.destino = destino                  # locación destino o EXIT
        self.regla = regla                      # regla de selección del destino
        self.logica_movimiento = logica_movimiento


class Proceso:
    """Fila de la ventana Proceso de ProModel, con su enrutamiento.

    operacion: función generadora operacion(env, entidad, modelo) que contiene
    las sentencias de la columna Operación (WAIT, IF...). None si no hay operación.
    texto_operacion: lo que se escribiría en la columna Operación de ProModel.
    """

    def __init__(self, entidad, locacion, operacion=None, texto_operacion="", ruta=None):
        self.entidad = entidad
        self.locacion = locacion
        self.operacion = operacion
        self.texto_operacion = texto_operacion
        self.ruta = ruta

    def fila_tabla(self):
        """Devuelve la fila de Proceso + Enrutamiento como en ProModel."""
        return {
            "Entidad": self.entidad,
            "Locación": self.locacion,
            "Operación": self.texto_operacion or "",
            "Salida": self.ruta.salida,
            "Destino": self.ruta.destino,
            "Regla": self.ruta.regla,
        }


# ------------------------------------------------- OPERACIONES DEL MODELO
def operacion_ventanilla(env, usuario, modelo):
    """Operación del Usuario en la Ventanilla.

    Equivalente ProModel (columna Operación):
        WAIT t_revision
        IF observado = 0 THEN WAIT t_registro

    Si el usuario tiene un tiempo de servicio alternativo (pruebas M/M/c),
    se hace un único WAIT con ese tiempo.
    """
    usuario.t_inicio = env.now
    if usuario.t_servicio is not None:
        yield env.timeout(usuario.t_servicio)           # WAIT e(6) (prueba)
        return
    yield env.timeout(usuario.t_revision)               # WAIT revisión T(1,2,4)
    if not usuario.observado:                           # IF admitido THEN
        yield env.timeout(usuario.t_registro)           #   WAIT registro ER(3,3)
    # si queda observado sale sin registrarse


def proceso_ventanilla():
    """Tabla de Proceso y Enrutamiento del modelo de la ventanilla."""
    return [
        Proceso("Usuario", "Fila", operacion=None, texto_operacion="",
                ruta=Ruta("Usuario", "Ventanilla", PRIMERO_DISPONIBLE)),
        Proceso("Usuario", "Ventanilla", operacion=operacion_ventanilla,
                texto_operacion="WAIT t_revision; IF observado = 0 THEN WAIT t_registro",
                ruta=Ruta("Usuario", EXIT, PRIMERO_DISPONIBLE)),
    ]
