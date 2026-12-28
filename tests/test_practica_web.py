"""Flujo de práctica en la interfaz."""

import re

from nicegui.testing import User

from motor import resolver_ejercicio
from web.estilos import CSS


def test_texto_de_respuesta_tiene_contraste_sobre_fondo_blanco():
    regla = re.search(r"\.practica-respuesta \.q-field__native\s*\{([^}]+)\}", CSS).group(1)
    color = re.search(r"(?<![\w-])color:\s*#([0-9a-fA-F]{6})", regla).group(1)
    relleno = re.search(r"-webkit-text-fill-color:\s*#([0-9a-fA-F]{6})", regla).group(1)
    fondo = re.search(r"\.practica-respuesta \.q-field__control\s*\{\s*background:\s*#([0-9a-fA-F]{6})", CSS).group(1)

    def luminancia(hexadecimal):
        canales = [int(hexadecimal[i:i+2], 16)/255 for i in (0, 2, 4)]
        lineales = [c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4 for c in canales]
        return sum(c*p for c, p in zip(lineales, (0.2126, 0.7152, 0.0722)))

    assert relleno == color
    clara, oscura = sorted((luminancia(color), luminancia(fondo)), reverse=True)
    assert (clara+0.05)/(oscura+0.05) >= 4.5


async def test_practica_oculta_solucion_y_corrige(user: User):
    await user.open("/")
    user.find(marker="pestana-practica").click()
    await user.should_see(marker="practica-ejercicio")
    enunciado = user.find(marker="practica-ejercicio").elements.pop().text
    resultado = resolver_ejercicio(enunciado).resultado
    await user.should_not_see(marker="practica-solucion")
    user.find(marker="practica-respuesta").type(resultado)
    assert user.find(marker="practica-respuesta").elements.pop().value == resultado
    user.find("Comprobar respuesta").click()
    await user.should_see("¡Correcto! Tu respuesta coincide.")
    await user.should_see("Aciertos sin ver la solución · 1")
    user.find("Ver solución paso a paso").click()
    await user.should_see(marker="practica-solucion")


async def test_practica_muestra_pista_y_permite_reintentar(user: User):
    await user.open("/")
    user.find(marker="pestana-practica").click()
    user.find("Pista").click()
    await user.should_see("Revisa el orden de las operaciones y los paréntesis.")
    user.find(marker="practica-respuesta").type("-999")
    user.find("Comprobar respuesta").click()
    await user.should_see("Todavía no coincide.")
    await user.should_not_see(marker="practica-solucion")
    user.find("Siguiente ejercicio").click()
    await user.should_not_see("Todavía no coincide.")


async def test_practica_cambia_de_tema_y_muestra_la_solucion(user: User):
    await user.open("/")
    user.find(marker="pestana-practica").click()
    user.find(marker="practica-tema").elements.pop().set_value("Cuadráticas")
    await user.should_see("Escribe las raíces separadas por punto y coma")
    await user.should_not_see(marker="practica-solucion")
    user.find("Ver solución paso a paso").click()
    await user.should_see(marker="practica-solucion")
    await user.should_see("Aciertos sin ver la solución · 0")
