"""Flujo de práctica en la interfaz."""

from nicegui.testing import User

from motor import resolver_ejercicio


async def test_practica_oculta_solucion_y_corrige(user: User):
    await user.open("/")
    user.find(marker="pestana-practica").click()
    await user.should_see(marker="practica-ejercicio")
    enunciado = user.find(marker="practica-ejercicio").elements.pop().text
    resultado = resolver_ejercicio(enunciado).resultado
    await user.should_not_see(marker="practica-solucion")
    user.find(marker="practica-respuesta").type(resultado)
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
