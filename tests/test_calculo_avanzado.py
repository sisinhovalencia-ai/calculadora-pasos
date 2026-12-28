import pytest
import sympy as sp

from motor import resolver_ejercicio
from motor.errores import ErrorDeEntrada, ErrorMatematico


@pytest.mark.parametrize(("texto", "resultado", "tipo"), [
    ("integrar de 0 a 1: x^2 dx", "1/3", "integral_definida"),
    ("integrar de 1 a 0: 2*x dx", "-1", "integral_definida"),
    ("integrar de 2 a 2: x dx", "0", "integral_definida"),
    ("derivar 3 veces x^4 respecto a x", "24·x", "derivada"),
    ("limite (x^2-1)/(x-1) cuando x tiende a 1", "2", "limite"),
    ("limite (2*x+1)/(x+2) cuando x tiende a infinito", "2", "limite"),
    ("limite 1/x cuando x tiende a 0", "No existe", "limite"),
    ("limite 1/x cuando x tiende a 0 por derecha", "oo", "limite"),
    ("limite sin(1/x) cuando x tiende a 0", "No existe", "limite"),
])
def test_calculo_avanzado(texto, resultado, tipo):
    sol = resolver_ejercicio(texto)
    assert sol.tipo == tipo
    assert sol.resultado == resultado
    assert sol.pasos
    assert [p.numero for p in sol.pasos] == list(range(1, len(sol.pasos)+1))


def test_integral_definida_rechaza_discontinuidad():
    with pytest.raises(ErrorMatematico, match="discontinuidad"):
        resolver_ejercicio("integrar de -1 a 1: 1/x dx")


def test_orden_y_variable_invalidos():
    with pytest.raises(ErrorDeEntrada, match="orden"):
        resolver_ejercicio("derivar 7 veces x^4 respecto a x")
    with pytest.raises(ErrorDeEntrada, match="variable"):
        resolver_ejercicio("limite x+y cuando x tiende a 0")
