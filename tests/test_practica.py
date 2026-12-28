"""Generación, corrección y uso del modo práctica."""

from fractions import Fraction
import random

import pytest
import sympy as sp

from motor import resolver_ejercicio
from motor.errores import ErrorDeEntrada
from motor.practica import TEMAS_PRACTICA, comprobar_respuesta, generar_ejercicio


def _respuesta(ejercicio):
    if ejercicio.criterio == "valor":
        return str(ejercicio.esperado)
    if ejercicio.criterio == "raices":
        return "; ".join(map(str, reversed(ejercicio.esperado)))
    if ejercicio.criterio == "sistema":
        x, y = ejercicio.esperado
        return f"y={y}; x={x}"
    if ejercicio.criterio == "primitiva":
        return str(sp.integrate(ejercicio.esperado, sp.Symbol("x"))) + " + C"
    return str(ejercicio.esperado)


@pytest.mark.parametrize("tema", TEMAS_PRACTICA)
def test_ejercicios_aceptan_respuestas_equivalentes(tema):
    rng = random.Random(41)
    for _ in range(12):
        ejercicio = generar_ejercicio(tema, rng)
        assert comprobar_respuesta(ejercicio, _respuesta(ejercicio))
        assert ejercicio.entrada and ejercicio.pista and ejercicio.instruccion


@pytest.mark.parametrize("tema", TEMAS_PRACTICA)
def test_respuestas_incorrectas_no_se_aceptan(tema):
    ejercicio = generar_ejercicio(tema, random.Random(12))
    if ejercicio.criterio == "sistema":
        x, y = ejercicio.esperado
        respuesta = f"x={x+1}; y={y}"
    elif ejercicio.criterio == "raices":
        respuesta = "100; 101"
    else:
        respuesta = "999"
    assert not comprobar_respuesta(ejercicio, respuesta)


def test_fracciones_y_decimales_equivalentes():
    from dataclasses import replace
    ejercicio = generar_ejercicio("Fracciones", random.Random(1))
    ejercicio = replace(ejercicio, esperado=Fraction(1, 2))
    assert comprobar_respuesta(ejercicio, "0,5")
    assert comprobar_respuesta(ejercicio, "2/4")
    with pytest.raises(ErrorDeEntrada):
        comprobar_respuesta(ejercicio, "1/0")


def test_sistema_y_raices_requieren_todas_las_respuestas():
    sistema = generar_ejercicio("Sistemas 2×2", random.Random(1))
    raices = generar_ejercicio("Cuadráticas", random.Random(1))
    with pytest.raises(ErrorDeEntrada):
        comprobar_respuesta(sistema, "x=2")
    with pytest.raises(ErrorDeEntrada):
        comprobar_respuesta(raices, "2")
    assert not comprobar_respuesta(raices, "2; 2")


def test_entrada_invalida_y_tema_desconocido():
    with pytest.raises(ErrorDeEntrada):
        generar_ejercicio("Desconocido")
    ejercicio = generar_ejercicio("Aritmética", random.Random(2))
    with pytest.raises(ErrorDeEntrada):
        comprobar_respuesta(ejercicio, "")


@pytest.mark.parametrize("tema", TEMAS_PRACTICA)
def test_ejercicios_generados_tienen_solucion_paso_a_paso(tema):
    rng = random.Random(17)
    for _ in range(4):
        ejercicio = generar_ejercicio(tema, rng)
        solucion = resolver_ejercicio(ejercicio.entrada)
        assert solucion.pasos
        assert solucion.resultado
