"""Generación y corrección de ejercicios de práctica de MatrixOps."""

from dataclasses import dataclass
from fractions import Fraction
import random
import re

from .errores import ErrorDeEntrada

TEMAS_PRACTICA = (
    "Aritmética", "Fracciones", "Ecuaciones lineales", "Cuadráticas",
    "Sistemas 2×2", "Derivadas", "Integrales",
)


@dataclass(frozen=True)
class EjercicioPractica:
    tema: str
    entrada: str
    instruccion: str
    criterio: str
    esperado: object
    pista: str


def _termino(coeficiente: int, variable: str) -> str:
    if not coeficiente:
        return ""
    magnitud = abs(coeficiente)
    cuerpo = ("" if magnitud == 1 and variable else str(magnitud)) + variable
    return (" + " if coeficiente > 0 else " - ") + cuerpo


def _polinomio(terminos: list[tuple[int, str]]) -> str:
    texto = "".join(_termino(c, v) for c, v in terminos)
    return texto[3:] if texto.startswith(" + ") else ("-" + texto[3:] if texto.startswith(" - ") else texto or "0")


def generar_ejercicio(tema: str, rng=None) -> EjercicioPractica:
    """Genera un ejercicio con una respuesta conocida, usando un generador opcional."""
    rng = rng or random
    if tema not in TEMAS_PRACTICA:
        raise ErrorDeEntrada("Elige uno de los temas de práctica disponibles.")
    if tema == "Aritmética":
        a, b, c = rng.randint(2, 12), rng.randint(2, 9), rng.randint(1, 9)
        if rng.choice((True, False)):
            entrada, valor = f"{a} + {b} * {c}", a + b * c
        else:
            entrada, valor = f"({a} + {b}) * {c}", (a + b) * c
        return EjercicioPractica(tema, entrada, "Escribe el resultado numérico.", "valor",
                                 Fraction(valor), "Revisa el orden de las operaciones y los paréntesis.")
    if tema == "Fracciones":
        a, b, c, d = (rng.randint(1, 8), rng.randint(2, 10), rng.randint(1, 8), rng.randint(2, 10))
        return EjercicioPractica(tema, f"{a}/{b} + {c}/{d}", "Escribe una fracción o un decimal equivalente.",
                                 "valor", Fraction(a, b) + Fraction(c, d),
                                 "Busca un denominador común antes de sumar.")
    if tema == "Ecuaciones lineales":
        a, b, x = rng.randint(2, 9), rng.randint(-9, 9), rng.randint(-6, 9)
        entrada = f"{_polinomio([(a, 'x'), (b, '')])} = {a*x+b}"
        return EjercicioPractica(tema, entrada, "Escribe el valor de x.", "valor", Fraction(x),
                                 "Aísla el término con x y divide por su coeficiente.")
    if tema == "Cuadráticas":
        r, s = rng.sample(range(-6, 8), 2)
        entrada = _polinomio([(1, "x^2"), (-(r+s), "x"), (r*s, "")]) + " = 0"
        return EjercicioPractica(tema, entrada, "Escribe las raíces separadas por punto y coma, por ejemplo 2; 3.",
                                 "raices", (Fraction(r), Fraction(s)),
                                 "Busca dos números cuyo producto y suma coincidan con los coeficientes.")
    if tema == "Sistemas 2×2":
        x, y = rng.randint(-5, 7), rng.randint(-5, 7)
        entrada = f"2x + y = {2*x+y}; x - y = {x-y}"
        return EjercicioPractica(tema, entrada, "Escribe ambas incógnitas, por ejemplo x=2; y=3.",
                                 "sistema", (Fraction(x), Fraction(y)),
                                 "Suma las ecuaciones para eliminar y.")
    import sympy as sp
    x = sp.Symbol("x")
    a, b, c = rng.randint(2, 8), rng.randint(1, 7), rng.randint(1, 9)
    if tema == "Derivadas":
        pol = a*x**3 + b*x**2 + c*x
        entrada = f"derivar {a}x^3 + {b}x^2 + {c}x respecto a x"
        return EjercicioPractica(tema, entrada, "Escribe la derivada respecto a x.", "expresion",
                                 sp.diff(pol, x), "Multiplica cada coeficiente por el exponente y resta uno al exponente.")
    pol = a*x**2 + b*x + c
    entrada = f"integrar {a}x^2 + {b}x + {c} dx"
    return EjercicioPractica(tema, entrada, "Escribe la primitiva. Puedes añadir + C.", "primitiva",
                             pol, "Aumenta cada exponente en uno y divide por el nuevo exponente.")


def _numero(texto: str) -> Fraction:
    texto = texto.strip().replace("−", "-")
    if not re.fullmatch(r"[+-]?(?:\d+(?:[.,]\d+)?|[.,]\d+)(?:\s*/\s*[+-]?\d+)?", texto):
        raise ErrorDeEntrada("Escribe un número o una fracción, por ejemplo 3 o 5/2.")
    partes = texto.replace(",", ".").split("/")
    try:
        valor = Fraction(partes[0].strip())
        return valor / int(partes[1]) if len(partes) == 2 else valor
    except (ValueError, ZeroDivisionError) as exc:
        raise ErrorDeEntrada("La fracción no es válida. El denominador debe ser distinto de cero.") from exc


def comprobar_respuesta(ejercicio: EjercicioPractica, respuesta: str) -> bool:
    """Acepta formas equivalentes y comunica entradas incompletas mediante ErrorDeEntrada."""
    if not isinstance(respuesta, str) or not respuesta.strip() or len(respuesta) > 120:
        raise ErrorDeEntrada("Escribe una respuesta de hasta 120 caracteres.")
    texto = respuesta.strip()
    if ejercicio.criterio == "valor":
        texto = re.sub(r"^x\s*=\s*", "", texto, flags=re.IGNORECASE)
        return _numero(texto) == ejercicio.esperado
    if ejercicio.criterio == "raices":
        partes = [re.sub(r"^x(?:[₁₂12])?\s*=\s*", "", p.strip(), flags=re.IGNORECASE)
                  for p in texto.split(";")]
        if len(partes) != 2:
            raise ErrorDeEntrada("Escribe las dos raíces separadas por punto y coma.")
        return set(map(_numero, partes)) == set(ejercicio.esperado)
    if ejercicio.criterio == "sistema":
        valores = {}
        for parte in texto.split(";"):
            m = re.fullmatch(r"\s*([xy])\s*=\s*(.+?)\s*", parte, flags=re.IGNORECASE)
            if not m or m.group(1).lower() in valores:
                raise ErrorDeEntrada("Escribe x e y, por ejemplo x=2; y=3.")
            valores[m.group(1).lower()] = _numero(m.group(2))
        if set(valores) != {"x", "y"}:
            raise ErrorDeEntrada("Falta una incógnita. Escribe x=…; y=…")
        return (valores["x"], valores["y"]) == ejercicio.esperado
    import sympy as sp
    from .calculo import _leer_expresion
    expresion = _leer_expresion(texto, {})
    x = sp.Symbol("x")
    if ejercicio.criterio == "primitiva":
        return sp.simplify(sp.diff(expresion, x) - ejercicio.esperado) == 0
    return sp.simplify(expresion - ejercicio.esperado) == 0
