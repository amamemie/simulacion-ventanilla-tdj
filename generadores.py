"""
GENERADORES DE NÚMEROS PSEUDOALEATORIOS Y VARIABLES ALEATORIAS
Simulación de Sistemas (INF-391) - Carrera de Informática, UMSA

Equivalente ProModel: el generador interno de "streams" y las funciones de
distribución que se escriben en los campos de tiempo, por ejemplo e(5), T(1,2,4)
o ER(3,1). Aquí se programan a mano, sin usar los módulos random ni numpy.random.

Se reutilizan los generadores de la versión anterior (simulacion_ventanilla.py):
  * Números pseudoaleatorios: método congruencial lineal mixto (Lehmer, 1951).
  * Variables aleatorias: transformada inversa y método de Erlang (Coss, 1994).
"""
import math


# ------------------------------------------- GENERADOR CONGRUENCIAL LINEAL MIXTO
class Congruencial:
    """Generador congruencial lineal mixto.

    Equivalente ProModel: un "stream" de números aleatorios con su semilla.

    X(n+1) = (a·X(n) + c) mod m,   R = X(n+1) / m

    con m = 2^g, a = 1 + 4k y c primo relativo a m. Estos valores cumplen las
    condiciones de Banks et al. (2010) para obtener el periodo máximo N = m:
      - m = 2^32
      - a = 1 + 4·416131 = 1 664 525
      - c = 1 013 904 223 (impar, por lo tanto primo relativo a 2^32)
    """

    def __init__(self, semilla, g=32, k=416131, c=1013904223):
        self.m = 2 ** g
        self.a = 1 + 4 * k          # a = 1664525
        self.c = c                  # impar -> primo relativo a 2^g
        self.x = semilla % self.m   # X0 = semilla

    def r(self):
        """Devuelve un número pseudoaleatorio uniforme en (0, 1).

        Se descarta R = 0 para que ln(R) y ln(1 - R) estén siempre definidos.
        """
        while True:
            self.x = (self.a * self.x + self.c) % self.m
            u = self.x / self.m
            if u > 0:
                return u


# ------------------------------------------ GENERACIÓN DE VARIABLES ALEATORIAS
def exponencial(media, gen):
    """Exponencial por transformada inversa: x = -β·ln(1 - R).

    Equivalente ProModel: e(media).
    """
    return -media * math.log(1 - gen.r())


def triangular(a, m, b, gen):
    """Triangular (a, m, b) por transformada inversa.

    Equivalente ProModel: T(a, m, b).
      x = a + sqrt(R·(b - a)·(m - a))          si R < (m - a)/(b - a)
      x = b - sqrt((1 - R)·(b - a)·(b - m))    en otro caso
    """
    r = gen.r()
    if r < (m - a) / (b - a):
        return a + math.sqrt(r * (b - a) * (m - a))
    return b - math.sqrt((1 - r) * (b - a) * (b - m))


def erlang(k, theta, gen):
    """Erlang por el método del producto (Coss, 1994): x = -θ·ln(R1·R2·…·Rk).

    Equivalente ProModel: ER(media, k), con media = k·θ.
    """
    prod = 1.0
    for _ in range(k):
        prod *= gen.r()
    return -theta * math.log(prod)


def beta(a, b, gen):
    """Beta(a, b) = Ga / (Ga + Gb), con Ga ~ Erlang(a, 1) y Gb ~ Erlang(b, 1).

    Equivalente ProModel: B(a, b). Es válido para a y b enteros.
    """
    ga, gb = erlang(a, 1.0, gen), erlang(b, 1.0, gen)
    return ga / (ga + gb)


# ------------------------------------------- DISTRIBUCIÓN CON NOTACIÓN PROMODEL
class Distribucion:
    """Expresión de tiempo tal como se escribe en un campo de ProModel.

    Guarda el texto que se mostraría en ProModel (p. ej. "e(2.5) min") y la
    función que genera la muestra a partir de un generador Congruencial.
    """

    def __init__(self, texto, funcion):
        self.texto = texto
        self.funcion = funcion

    def muestra(self, gen):
        """Genera un valor de la distribución con el generador dado."""
        return self.funcion(gen)

    def __repr__(self):
        return self.texto


def E(media):
    """Distribución exponencial con la notación de ProModel: e(media)."""
    return Distribucion(f"e({media:g}) min", lambda g: exponencial(media, g))


def T(a, m, b):
    """Distribución triangular con la notación de ProModel: T(a, m, b)."""
    return Distribucion(f"T({a:g},{m:g},{b:g}) min", lambda g: triangular(a, m, b, g))


def ER(k, theta):
    """Distribución Erlang (k, θ). ProModel la escribe ER(media, k)."""
    return Distribucion(f"ER({k * theta:g},{k}) min", lambda g: erlang(k, theta, g))


def B(a, b):
    """Distribución beta con la notación de ProModel: B(a, b)."""
    return Distribucion(f"B({a:g},{b:g})", lambda g: beta(a, b, g))
