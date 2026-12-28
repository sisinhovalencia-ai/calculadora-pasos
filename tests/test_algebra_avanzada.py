import pytest
import sympy as sp

from motor import resolver_ejercicio
from motor.errores import ErrorDeEntrada


@pytest.mark.parametrize("metodo", ["dividir", "ruffini"])
@pytest.mark.parametrize(("a", "b"), [
    ("x^3 - 1", "x - 1"), ("x^3 + 2*x + 1", "x + 2"), ("2*x^2 + 3", "x - 2"),
])
def test_division_con_pasos(metodo, a, b):
    sol = resolver_ejercicio(f"{metodo} ({a}) entre ({b})")
    x = sp.Symbol("x")
    q, r = sp.div(sp.sympify(a.replace("^", "**"), locals={"x": x}),
                  sp.sympify(b, locals={"x": x}))
    assert sol.tipo == "division_polinomios"
    assert sol.resultado_latex == rf"Q={sp.latex(q)},\quad R={sp.latex(r)}"
    assert sol.pasos[-1].regla == "comprobar"


def test_division_no_monico_y_ruffini_invalido():
    assert resolver_ejercicio("dividir (x^2 + 1) entre (2x + 1)").tipo == "division_polinomios"
    with pytest.raises(ErrorDeEntrada, match="mónico"):
        resolver_ejercicio("ruffini (x^2 + 1) entre (2x + 1)")


@pytest.mark.parametrize(("texto", "tipo", "esperado"), [
    ("3/x = 2", "racional", sp.FiniteSet(sp.Rational(3, 2))),
    ("1/(x - 1) + 1/(x + 1) = 1", "racional", sp.FiniteSet(1-sp.sqrt(2), 1+sp.sqrt(2))),
    ("x^(-1) = 2", "racional", sp.FiniteSet(sp.Rational(1, 2))),
    ("x/x = 2", "racional", sp.S.EmptySet),
    ("√(x + 1) = x - 1", "radical", sp.FiniteSet(3)),
    ("√(x + 1) = -2", "radical", sp.S.EmptySet),
    ("x^(1/2) = 3", "radical", sp.FiniteSet(9)),
])
def test_ecuaciones_con_dominio_y_comprobacion(texto, tipo, esperado):
    sol = resolver_ejercicio(texto)
    assert sol.tipo == "ecuacion_" + tipo
    assert sp.sympify(sol.resultado) == esperado
    assert any(p.regla == "dominio" for p in sol.pasos)


def test_radical_descarta_candidatos_extra():
    sol = resolver_ejercicio("√(x + 1) = x - 1")
    assert any(p.regla == "descartar" for p in sol.pasos)


def test_raiz_cubica_real_con_candidato_negativo():
    sol = resolver_ejercicio("∛(x + 1) = -2")
    assert sp.sympify(sol.resultado) == sp.FiniteSet(-9)
