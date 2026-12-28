"""Cobertura del cálculo diferencial e integral paso a paso."""

import pytest
import sympy as sp

from motor.calculo import resolver_derivada, resolver_integral
from motor.errores import ErrorDeEntrada, ErrorMatematico
from motor import resolver_ejercicio


def _integral_sympy(resultado):
    """Convierte la respuesta visual del motor a una expresión simbólica comparable."""
    if hasattr(resultado, "resultado"):
        resultado = resultado.resultado
    texto = (resultado.replace("·", "*").replace("×", "*")
             .replace("−", "-").replace("^", "**"))
    letras = {letra: sp.Symbol(letra) for letra in "xyztabc"}
    letras.update({
        "C": sp.Symbol("C"), "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
        "exp": sp.exp, "log": sp.log, "Abs": sp.Abs, "sqrt": sp.sqrt,
        "pi": sp.pi,
    })
    return sp.sympify(texto, locals=letras)


@pytest.mark.parametrize(("entrada", "variable"), [
    ("x**3 + 2*x**2 - 5*x + 7", "x"),
    ("x**(-2)", "x"),
    ("sin(3*x**2) + cos(x)", "x"),
    ("exp(x) + ln(x)", "x"),
    ("x*exp(x)", "x"),
    ("x*y + y**2", "y"),
])
def test_derivadas_se_comparan_con_sympy(entrada, variable):
    sol = resolver_derivada(entrada, variable)
    x = sp.Symbol(variable)
    expresion = sp.sympify(entrada.replace("^", "**"), locals={
        "x": sp.Symbol("x"), "y": sp.Symbol("y"), "sin": sp.sin,
        "cos": sp.cos, "exp": sp.exp, "ln": sp.log,
    })

    assert sol.tipo == "derivada"
    assert sol.pasos
    assert sp.simplify(_integral_sympy(sol.resultado) - sp.diff(expresion, x)) == 0


@pytest.mark.parametrize(("entrada", "variable"), [
    ("3*x**2 + 2*x + 1", "x"),
    ("x**(-2)", "x"),
    ("sin(x) + cos(x)", "x"),
    ("exp(2*x)", "x"),
    ("1/x", "x"),
    ("2*x*cos(x**2)", "x"),  # sustitución u = x²
    ("x*t**2", "t"),         # integrar respecto a una variable distinta
])
def test_integrales_elementales_se_verifican_derivando(entrada, variable):
    sol = resolver_integral(entrada, variable)
    x = sp.Symbol(variable)
    expresion = sp.sympify(entrada.replace("^", "**"), locals={
        "x": sp.Symbol("x"), "y": sp.Symbol("y"), "t": sp.Symbol("t"),
        "sin": sp.sin, "cos": sp.cos, "exp": sp.exp,
    })
    resultado = _integral_sympy(sol.resultado)

    assert sol.tipo == "integral"
    assert sol.pasos
    assert resultado.has(sp.Symbol("C"))
    assert sp.simplify(sp.diff(resultado, x) - expresion) == 0


def test_acepta_variable_en_la_sintaxis_del_ejercicio():
    sol = resolver_integral("integrar y**2 respecto a y")
    assert sp.simplify(sp.diff(_integral_sympy(sol.resultado), sp.Symbol("y")) - sp.Symbol("y")**2) == 0


def test_acepta_dx_en_la_sintaxis_del_ejercicio():
    sol = resolver_integral("integrar cos(x) dx")
    assert sp.simplify(sp.diff(_integral_sympy(sol.resultado), sp.Symbol("x")) - sp.cos(sp.Symbol("x"))) == 0


def test_despachador_enruta_derivadas_e_integrales():
    derivada = resolver_ejercicio("derivar x**2")
    integral = resolver_ejercicio("integrar cos(x) dx")
    assert derivada.tipo == "derivada"
    assert integral.tipo == "integral"


def test_pide_variable_si_hay_dos_simbolos():
    with pytest.raises(ErrorDeEntrada, match="Indica la variable"):
        resolver_derivada("x*y")


def test_error_de_entrada_en_derivada_mal_formada():
    with pytest.raises(ErrorDeEntrada):
        resolver_derivada("x +", "x")


def test_error_de_entrada_si_la_variable_es_inconsistente():
    with pytest.raises(ErrorDeEntrada, match="no coincide"):
        resolver_integral("integrar x**2 respecto a x", "y")


def test_error_matematico_si_no_hay_una_primitiva_manual_disponible():
    with pytest.raises(ErrorMatematico, match="regla paso a paso"):
        resolver_integral("exp(sin(x))", "x")


def test_producto_y_cadena_muestran_factores_y_derivadas():
    sol = resolver_derivada("x*exp(x**2)", "x")
    producto = next(p for p in sol.pasos if p.regla == "producto_detalle")
    cadena = next(p for p in sol.pasos if p.regla == "cadena_detalle")
    assert "u'v+uv'" in producto.latex
    assert r"\frac{du}{dx}" in cadena.latex
    assert "2 x" in cadena.latex
    x = sp.Symbol("x")
    assert sp.simplify(_integral_sympy(sol.resultado) - sp.diff(x * sp.exp(x**2), x)) == 0


def test_sustitucion_muestra_diferencial_y_cambio_de_variable():
    sol = resolver_integral("2*x*cos(x**2)", "x")
    detalle = next(p for p in sol.pasos if p.regla == "sustitucion_detalle")
    assert r"\frac{du}{dx}=2 x" in detalle.latex
    assert r"\int" in detalle.latex
    assert r"\cos" in detalle.latex
    vuelta = next(p for p in sol.pasos if p.regla == "volver_sustitucion")
    assert vuelta.numero > detalle.numero
    assert "x^{2}" in vuelta.latex
    assert [p.numero for p in sol.pasos] == list(range(1, len(sol.pasos) + 1))


def test_integracion_por_partes_muestra_eleccion_y_diferenciales():
    sol = resolver_integral("x*exp(x)", "x")
    detalle = next(p for p in sol.pasos if p.regla == "partes_detalle")
    assert "dv=" in detalle.latex and "du=" in detalle.latex
    assert r"\int u\,dv=uv-\int v\,du" in detalle.latex
