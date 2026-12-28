"""Interfaz web de la calculadora paso a paso.

Ejecutar desde la carpeta raíz del proyecto:

    python main.py

y abrir http://localhost:8000  (también acepta /?q=1/2+1/3 para abrir un ejercicio).

Esta capa SOLO dibuja: toda la matemática vive en `motor/`.
Recibe una `Solucion` (ver motor/pasos.py) y la muestra, sin saber de qué tipo es.

Notas para quien retome esto:
  - `pintar()` dibuja un resultado completo. `siguiente()` en cambio solo AÑADE el paso
    nuevo: así no se pierde el foco del teclado ni se repite la animación del margen rojo.
  - Los ejemplos de las tres filas se crean con `_fila_ejemplos()`; para agregar una fila
    basta con una lista nueva y una llamada.
  - Todo texto variable pasa por `escape()` antes de llegar a `_html()`.
"""

import asyncio
import logging
import random
from dataclasses import dataclass, field
from html import escape
from urllib.parse import quote

from nicegui import app, ui
from starlette.responses import PlainTextResponse

from motor import ErrorDeEntrada, ErrorMotor, Solucion, resolver_columnas
from motor.algebra import separar_comando, tiene_comando
from motor.formulario import TEMAS
from motor.formulario import calcular as calcular_formula
from motor.formulario import despejar as despejar_formula
from motor.formulario import formula as buscar_formula
from motor.formulario import latex_formula
from motor import resolver_ejercicio as resolver_auto   # (la de la página se llama igual: ver más abajo)
from motor.practica import TEMAS_PRACTICA, comprobar_respuesta, generar_ejercicio

from .estilos import CSS, HEAD_HTML
from .formulas import mathml, resaltar

log = logging.getLogger("web")

TITULO = "MatrixOps | Tu tutor matemático paso a paso"
MAX_CARACTERES = 200   # un ejercicio escolar nunca es más largo; evita entradas enormes

# Se ejecuta en el clic del navegador para conservar el permiso del portapapeles.
_COPIAR_ENLACE_JS = """async () => {
    const boton = document.querySelector('.boton-enlace');
    const ejercicio = decodeURIComponent(boton?.dataset.ejercicio || '');
    if (!ejercicio) return;
    const enlace = new URL(window.location.href);
    enlace.search = '';
    enlace.hash = '';
    enlace.searchParams.set('q', ejercicio);
    const estado = document.querySelector('.estado-enlace');
    const avisar = (texto) => {
        if (!estado) return;
        estado.textContent = texto;
        clearTimeout(estado._ocultar);
        estado._ocultar = setTimeout(() => { estado.textContent = ''; }, 4000);
    };
    try {
        if (!navigator.clipboard) throw new Error('Portapapeles no disponible');
        await navigator.clipboard.writeText(enlace.href);
        avisar('Enlace copiado');
    } catch (_) {
        const campo = document.createElement('textarea');
        campo.value = enlace.href;
        campo.style.position = 'fixed';
        campo.style.opacity = '0';
        document.body.appendChild(campo);
        campo.select();
        let copiado = false;
        try { copiado = document.execCommand('copy'); } catch (_) {}
        campo.remove();
        if (copiado) avisar('Enlace copiado');
        else window.prompt('Copia el enlace del ejercicio', enlace.href);
    }
}"""

EJEMPLOS = ["2 + 3 × (4 − 1)^2", "1/2 + 1/3", "4/6 + 1/3", "3 1/2 + 2 3/4",
            "20% de 150", "√(16 + 9)", "−3^2", "0.1 + 0.2"]

EJEMPLOS_ECUACIONES = ["2x + 3 = 11", "3x − 5 = 2x + 7", "2(x + 3) = 14", "x/2 + 1 = 5",
                      "x² − 5x + 6 = 0", "x² − 2 = 0"]
EJEMPLOS_SISTEMAS = ["2x + y = 5; x − y = 1", "x + y = 2; 2x + 2y = 4",
                     "x + y = 2; x − y = 0", "x + y = 2; x + y = 5",
                     "2x − y = 1; x + y = 5"]
EJEMPLOS_DESIGUALDADES = ["2x + 3 < 11", "−2x + 1 ≥ 7", "3(x − 1) > 2x + 4", "x/2 − 1 ≤ 3"]
EJEMPLOS_FORMULAS = ["despejar t en v = d/t", "despejar h en A = b·h/2", "despejar w en P = 2l + 2w",
                     "despejar C en F = 9C/5 + 32", "despejar a en F = ma",
                     "despejar r en A = πr²", "despejar v en K = m·v²/2"]
EJEMPLOS_ALGEBRA = ["(x + 3)²", "(2x + 3)(2x − 3)", "(x + 2)(x + 5)", "(3x² + 2x) − (x² − 5x)"]
EJEMPLOS_FACTORIZAR = ["factorizar x² − 9", "factorizar x² + 5x + 6", "factorizar 2x² + 7x + 3",
                       "factorizar ax + ay + bx + by", "factorizar x³ − 8"]
EJEMPLOS_FRACCIONES = ["(x² − 9)/(x − 3)", "1/(x − 1) + 1/(x + 1)", "(x² − 4)/(x + 1) · (x + 1)/(x − 2)"]
EJEMPLOS_RAICES = ["√12", "√50 + √8", "1/√2", "3/(2 + √5)", "8^(1/3)"]
EJEMPLOS_CALCULO = ["derivar x^3 + 2x respecto a x", "derivar sin(x) respecto a x",
                    "integrar 3x^2 + 2x + 1 respecto a x", "integrar cos(x) dx",
                    "integrar x*exp(x) dx", "derivar 3 veces x^4 respecto a x",
                    "integrar de 0 a 1: x^2 dx", "limite (x^2-1)/(x-1) cuando x tiende a 1"]
EJEMPLOS_DIVISION = ["dividir (x^3 - 1) entre (x - 1)", "ruffini (x^3 + 2x + 1) entre (x + 2)",
                     "1/(x - 1) + 1/(x + 1) = 1", "√(x + 1) = x - 1"]
COMANDOS = ("factorizar", "desarrollar", "simplificar")
# Nivel de la calculadora: qué teclas y ejemplos se ven. «Todo» muestra todo (es lo normal).
NIVELES = {"Todo": 9, "Básica": 1, "Ecuaciones": 2, "Álgebra": 3, "Cálculo": 4}
NIVEL_DE_TECLA = {"x": 2, "=": 2, "<": 2, ">": 2, "≤": 2, "≥": 2, "despejar": 2,
                  "²": 3, "³": 3, "simplificar": 3, "factorizar": 3, "desarrollar": 3}
TIEMPO_MAXIMO = 20        # segundos que se espera una solución antes de decir «tarda demasiado»
EJEMPLOS_COLUMNAS = ["4567 + 289", "905 − 267", "123 × 45", "7845 ÷ 12"]
SUGERENCIAS = list(dict.fromkeys([
    "x + 3 = 8", *EJEMPLOS, *EJEMPLOS_ECUACIONES, *EJEMPLOS_SISTEMAS,
    *EJEMPLOS_DESIGUALDADES, *EJEMPLOS_ALGEBRA, *EJEMPLOS_FACTORIZAR,
    *EJEMPLOS_FRACCIONES, *EJEMPLOS_RAICES, *EJEMPLOS_CALCULO, *EJEMPLOS_DIVISION,
    "despejar h en v = √(2*g*h)",
]))

# (texto, es_operador)
TECLAS = [
    ("7", 0), ("8", 0), ("9", 0), ("÷", 1),
    ("4", 0), ("5", 0), ("6", 0), ("×", 1),
    ("1", 0), ("2", 0), ("3", 0), ("−", 1),
    ("0", 0), (".", 0), ("(", 1), (")", 1),
    ("^", 1), ("+", 1), ("⌫", 1), ("C", 1),
    ("√", 1), ("∛", 1), ("∜", 1), ("%", 1),
    ("/", 1), ("de", 1), ("x", 1), ("=", 1),
    ("<", 1), (">", 1), ("≤", 1), ("≥", 1),
    ("²", 1), ("³", 1),
]

# Los lectores de pantalla leen mal los símbolos sueltos: les damos un nombre claro.
ETIQUETAS_TECLAS = {
    "÷": "Dividir", "×": "Multiplicar", "−": "Restar", "+": "Sumar",
    "^": "Elevar a una potencia", "√": "Raíz cuadrada", "∛": "Raíz cúbica", "∜": "Raíz cuarta",
    "%": "Por ciento", "/": "Fracción", "de": "De", "x": "La incógnita x", "=": "Igual",
    "<": "Menor que", ">": "Mayor que", "≤": "Menor o igual que", "≥": "Mayor o igual que",
    "²": "Al cuadrado", "³": "Al cubo",
    "(": "Abrir paréntesis", ")": "Cerrar paréntesis", ".": "Punto decimal",
    "⌫": "Borrar el último símbolo", "C": "Borrar todo",
}


@dataclass
class Estado:
    """Lo que la página recuerda entre un clic y otro (uno por pestaña del navegador)."""
    sol: Solucion | None = None
    error: str | None = None
    visibles: int = 0          # cuántos pasos se muestran ahora
    uno_a_uno: bool = False
    columnas: bool = False
    tipo_error: str | None = None
    historial: list[dict[str, str]] = field(default_factory=list)
    resolviendo: bool = False


def _html(contenido: str, *, tag: str = "div"):
    # sanitize=False es seguro aquí: todo texto variable pasa por escape() (ver formulas.py)
    # y las fórmulas las genera latex2mathml a partir de lo que produce el motor.
    return ui.html(contenido, sanitize=False, tag=tag)


def _js(codigo: str) -> None:
    """Ejecuta JavaScript en el navegador; sin navegador conectado (pruebas) no pasa nada."""
    try:
        ui.run_javascript(codigo)
    except Exception:  # noqa: BLE001
        pass


def _tipo_motor(sol: Solucion) -> tuple[str, str]:
    """Nombres comprensibles para el panel técnico, derivados del tipo real del motor."""
    tipos = {
        "aritmetica": ("Aritmética", "Python · fracciones exactas"),
        "ecuacion_lineal": ("Ecuación lineal", "Python · solucionador lineal"),
        "desigualdad_lineal": ("Desigualdad lineal", "Python · solucionador lineal"),
        "factorizacion": ("Factorización", "SymPy · verificación algebraica"),
        "fraccion_algebraica": ("Fracción algebraica", "SymPy · verificación algebraica"),
        "radicales": ("Radicales", "Motor de radicales · comprobación numérica"),
        "polinomio": ("Expresión algebraica", "SymPy · verificación algebraica"),
        "formula": ("Despeje de fórmula", "SymPy · comprobación de la fórmula"),
        "formula_numerica": ("Cálculo con fórmula", "SymPy · comprobación de la fórmula"),
        "division_polinomios": ("División de polinomios", "SymPy · cociente y resto"),
        "ecuacion_racional": ("Ecuación con fracciones", "SymPy · dominio"),
        "ecuacion_radical": ("Ecuación con radicales", "SymPy · candidatos"),
        "integral_definida": ("Integral definida", "SymPy · teorema fundamental"),
        "limite": ("Límite", "SymPy · límites laterales"),
    }
    return tipos.get(sol.tipo, (sol.tipo.replace("_", " ").capitalize(), "Motor Python"))


_MOVIMIENTO = "matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'"


def _pizarra_html(pz: dict) -> str:
    """La pizarra de una operación en columnas: texto monoespaciado con lo resaltado entre <mark>."""
    marcas: dict[int, list[tuple[int, int]]] = {}
    for linea, a, b in pz["marcas"]:
        marcas.setdefault(linea, []).append((a, b))
    filas = []
    for i, texto in enumerate(pz["lineas"]):
        rangos = marcas.get(i, [])
        html, dentro = [], False
        for col, ch in enumerate(texto):
            marcado = any(a <= col < b for a, b in rangos)
            if marcado and not dentro:
                html.append("<mark>")
            elif dentro and not marcado:
                html.append("</mark>")
            dentro = marcado
            html.append(escape(ch))
        if dentro:
            html.append("</mark>")
        filas.append("".join(html))
    return '<pre class="pizarra" role="img" aria-label="Operación en columnas">' + "\n".join(filas) + "</pre>"


def _mensaje_columnas(texto: str, error: ErrorMotor) -> str:
    """En modo columnas, si el ejercicio sí se puede resolver normal, se lo decimos."""
    try:
        resolver_auto(texto)
    except ErrorMotor:
        return str(error)
    return ("Este ejercicio no es una sola operación entre números positivos, así que no se puede hacer en "
            "columnas. Apaga «En columnas (a mano)» y se resuelve paso a paso.")


def _paso_html(p) -> str:
    # Ecuaciones: encima del resultado se ve la operación escrita en los DOS lados (antes de simplificar)
    previa = (f'<div class="paso-expr paso-previa">{mathml(p.latex_intermedio, p.intermedio)}</div>'
              if p.latex_intermedio else "")
    cuerpo = previa + (_pizarra_html(p.pizarra) if p.pizarra
                       else f'<div class="paso-expr">{mathml(p.latex, p.expresion)}</div>')
    return (
        f'<span class="paso-num">{p.numero}</span>'
        f'<div class="paso-cuerpo">'
        f'<p class="paso-texto">{resaltar(p.explicacion, p.operacion)}</p>'
        f'{cuerpo}'
        f'<details class="porque"><summary>¿Por qué se hace este paso?</summary>'
        f'<p>{escape(p.motivo)}</p></details>'
        f'</div>'
    )


def _final_html(sol: Solucion, *, para_imprimir: bool = False) -> str:
    decimal = ""
    if sol.resultado_decimal:
        signo = "=" if sol.decimal_exacto else "≈"
        decimal = f'<p class="final-decimal">En decimales: {signo} {escape(sol.resultado_decimal)}</p>'
    if sol.nota and para_imprimir:
        decimal += f'<p class="final-decimal">{escape(sol.nota)}</p>'
    elif sol.nota:
        decimal += (f'<details class="porque"><summary>Ver comprobación y notas</summary>'
                    f'<p>{escape(sol.nota)}</p></details>')
    return (
        '<span class="final-marca" aria-hidden="true">✓</span>'
        '<div>'
        '<p class="final-etq">Resultado</p>'
        f'<span class="final-valor">{mathml(sol.resultado_latex, sol.resultado)}</span>'
        f'{decimal}'
        '</div>'
    )


def _fila_ejemplos(etiqueta: str, ejemplos: list[str], al_pulsar, *, rotaciones=None,
                   al_entrar=None, al_salir=None):
    """Una fila de botones de ejemplo con su rótulo («Prueba con:», «Ecuaciones:»...). Devuelve la fila."""
    with ui.element("div").classes("ejemplos") as fila:
        ui.label(etiqueta)
        for ej in dict.fromkeys(ejemplos):
            if rotaciones is None:
                boton = ui.button(ej, on_click=lambda t=ej: al_pulsar(t), color=None)
            else:
                estado = {"texto": ej, "boton": None}
                boton = ui.button(ej, on_click=lambda e=estado: al_pulsar(e["texto"]), color=None)
                estado["boton"] = boton
                rotaciones.append((estado, ejemplos))
                if al_entrar:
                    boton.on("mouseenter", al_entrar)
                if al_salir:
                    boton.on("mouseleave", al_salir)
            boton.classes("ejemplo").props("flat no-caps")
    return fila


def _solucion_en_pantalla(sol: Solucion) -> None:
    """Dibuja un ejercicio resuelto completo (enunciado, todos los pasos y resultado) en el contenedor actual."""
    _html(mathml(sol.latex_inicial, sol.expresion_inicial)).classes("ejercicio")
    with ui.element("ol").classes("pasos"):
        for p in sol.pasos:
            _html(_paso_html(p), tag="li").classes("paso")
    _html(_final_html(sol)).classes("final").props('tabindex="-1"')


def _practica() -> None:
    """Sesión de práctica con respuesta propia y solución opcional."""
    estado = {"ejercicio": None, "acertado": False, "revelado": False, "aciertos": 0, "version": 0}

    def nuevo() -> None:
        anterior = estado["ejercicio"]
        for _ in range(10):
            ejercicio = generar_ejercicio(tema.value)
            if anterior is None or ejercicio.entrada != anterior.entrada:
                break
        estado.update(ejercicio=ejercicio, acertado=False, revelado=False, version=estado["version"] + 1)
        enunciado.set_text(ejercicio.entrada)
        instruccion.set_text(ejercicio.instruccion)
        respuesta.set_value("")
        mensaje.set_text("")
        mensaje.classes(remove="practica-correcta practica-aviso")
        pista.set_text(ejercicio.pista)
        pista.set_visibility(False)
        solucion.clear()
        solucion.set_visibility(False)
        ver_solucion.enable()
        comprobar.enable()

    def revisar() -> None:
        if estado["acertado"]:
            return
        try:
            correcta = comprobar_respuesta(estado["ejercicio"], respuesta.value or "")
        except ErrorMotor as exc:
            mensaje.set_text(str(exc))
            mensaje.classes(remove="practica-correcta", add="practica-aviso")
            return
        if correcta:
            estado["acertado"] = True
            if not estado["revelado"]:
                estado["aciertos"] += 1
                contador.set_text(f"Aciertos sin ver la solución · {estado['aciertos']}")
            mensaje.set_text("¡Correcto! Tu respuesta coincide.")
            mensaje.classes(remove="practica-aviso", add="practica-correcta")
            comprobar.disable()
        else:
            mensaje.set_text("Todavía no coincide. Revisa tu respuesta o consulta la pista.")
            mensaje.classes(remove="practica-correcta", add="practica-aviso")

    async def revelar() -> None:
        version = estado["version"]
        ejercicio = estado["ejercicio"]
        estado["revelado"] = True
        ver_solucion.disable()
        try:
            res = await asyncio.wait_for(asyncio.to_thread(resolver_auto, ejercicio.entrada), timeout=TIEMPO_MAXIMO)
        except (ErrorMotor, asyncio.TimeoutError):
            if version == estado["version"]:
                estado["revelado"] = False
                mensaje.set_text("No se pudo mostrar la solución. Intenta otro ejercicio.")
                mensaje.classes(remove="practica-correcta", add="practica-aviso")
                ver_solucion.enable()
            return
        if version != estado["version"]:
            return
        solucion.clear()
        with solucion:
            _solucion_en_pantalla(res)
        solucion.set_visibility(True)

    with ui.element("section").classes("practica-panel"):
        ui.label("Practica a tu ritmo").classes("practica-titulo")
        ui.label("Elige un tema, responde y comprueba tu trabajo.").classes("practica-texto")
        tema = ui.select(list(TEMAS_PRACTICA), value=TEMAS_PRACTICA[0], label="Tema",
                         on_change=lambda: nuevo()).classes("practica-tema").mark("practica-tema")
        enunciado = ui.label().classes("practica-ejercicio").mark("practica-ejercicio")
        instruccion = ui.label().classes("practica-texto")
        respuesta = ui.input(label="Tu respuesta").classes("practica-respuesta").mark("practica-respuesta")
        respuesta.on("keydown.enter", revisar)
        with ui.row().classes("practica-acciones"):
            comprobar = ui.button("Comprobar respuesta", on_click=revisar, color=None).classes("boton-resolver").props("no-caps")
            ui.button("Pista", on_click=lambda: pista.set_visibility(not pista.visible), color=None).props("flat no-caps")
            ui.button("Siguiente ejercicio", on_click=nuevo, color=None).props("outline no-caps")
        mensaje = ui.label().classes("practica-mensaje").props('role="status" aria-live="polite"').mark("practica-mensaje")
        pista = ui.label().classes("practica-pista")
        contador = ui.label("Aciertos sin ver la solución · 0").classes("practica-texto")
        ver_solucion = ui.button("Ver solución paso a paso", on_click=revelar, color=None).props("flat no-caps")
        solucion = ui.element("div").classes("practica-solucion").mark("practica-solucion")
        nuevo()


def _formulario() -> None:
    """La pestaña «Fórmulas»: elegir tema y fórmula, ver qué significa cada letra, despejar y calcular con números."""
    est: dict = {"tema": TEMAS[0].id, "formula": None, "objetivo": None, "valores": {}}
    cont: dict = {"res": None}

    def poner_tema(id_tema: str) -> None:
        est.update(tema=id_tema, formula=None, objetivo=None, valores={})
        dibujar.refresh()

    def poner_formula(id_formula: str) -> None:
        est.update(formula=id_formula, objetivo=buscar_formula(id_formula).variables[0].letra, valores={})
        dibujar.refresh()

    def poner_objetivo(letra: str) -> None:
        est["objetivo"] = letra               # los números que ya escribió se conservan
        dibujar.refresh()

    async def resolver(modo: str) -> None:
        res = cont["res"]
        if res is None or est["formula"] is None:
            return
        res.clear()
        id_f, obj = est["formula"], est["objetivo"]
        valores = dict(est["valores"])
        try:
            funcion = (lambda: despejar_formula(id_f, obj)) if modo == "despejar" else (lambda: calcular_formula(id_f, obj, valores))
            sol = await asyncio.wait_for(asyncio.to_thread(funcion), timeout=TIEMPO_MAXIMO)
        except asyncio.TimeoutError:
            with res:
                _html("<strong>No se pudo resolver</strong><p>Esto tarda demasiado en resolverse. Prueba de nuevo.</p>"
                      ).classes("error").props('role="alert"')
            return
        except ErrorMotor as e:
            with res:
                _html(f"<strong>No se pudo resolver</strong><p>{escape(str(e))}</p>").classes("error").props('role="alert"')
            return
        with res:
            _solucion_en_pantalla(sol)
        _js("setTimeout(() => { const z = document.querySelector('.zona-formula'); if (z) z.scrollIntoView({"
            f"behavior: {_MOVIMIENTO}, block: 'start'}}); }}, 80);")

    @ui.refreshable
    def dibujar() -> None:
        tema = next(t for t in TEMAS if t.id == est["tema"])
        with ui.element("div").classes("temas"):
            for t in TEMAS:
                (ui.button(f"{t.icono} {t.nombre}", on_click=lambda i=t.id: poner_tema(i), color=None)
                 .classes("tema" + (" activo" if t.id == est["tema"] else "")).props("flat no-caps").mark(f"tema-{t.id}"))
        with ui.element("div").classes("lista-formulas"):
            for f in tema.formulas:
                with (ui.button(on_click=lambda i=f.id: poner_formula(i), color=None)
                      .classes("tarjeta-formula" + (" activa" if f.id == est["formula"] else ""))
                      .props("flat no-caps").mark(f"formula-{f.id}")):
                    ui.label(f.nombre).classes("tarjeta-nombre")
                    ui.label(f.expresion).classes("tarjeta-expr")
        if est["formula"] is None:
            _html('<p class="formulas-intro">Elige una fórmula: verás qué significa cada letra, podrás despejar la que '
                  'necesites y calcular con tus propios números.</p>')
            cont["res"] = None
            return
        f = buscar_formula(est["formula"])
        obj = est["objetivo"]
        with ui.element("section").classes("detalle-formula"):
            _html(f"<h2>{escape(f.nombre)}</h2>")
            _html(mathml(latex_formula(f.id), f.expresion)).classes("formula-grande")
            filas = "".join(
                f'<tr><td class="letra-v">{escape(v.letra)}</td><td>{escape(v.nombre)}</td>'
                f'<td class="unidad-v">{escape(v.unidad)}</td></tr>' for v in f.variables)
            _html(f'<table class="variables" aria-label="Qué significa cada letra">{filas}</table>')
            if f.nota:
                _html(f'<p class="nota-formula">{escape(f.nota)}</p>')
            _html('<p class="pregunta">¿Qué letra quieres hallar?</p>')
            with ui.element("div").classes("letras"):
                for v in f.variables:
                    (ui.button(v.letra, on_click=lambda l=v.letra: poner_objetivo(l), color=None)
                     .classes("letra" + (" activa" if v.letra == obj else "")).props(f'flat no-caps aria-label="Hallar {escape(v.nombre)}"')
                     .mark(f"objetivo-{v.letra}"))
            _html('<p class="pregunta">¿Conoces los valores de las otras letras? Escríbelos y calcula '
                  '(si no, solo despeja).</p>')
            with ui.element("div").classes("datos"):
                for v in [w for w in f.variables if w.letra != obj]:
                    campo = ui.input(label=f"{v.letra} — {v.nombre} ({v.unidad})", value=est["valores"].get(v.letra, ""))
                    campo.props('outlined dense autocomplete="off" inputmode="text" maxlength="24"').mark(f"valor-{v.letra}")
                    campo.on_value_change(lambda e, l=v.letra: est["valores"].__setitem__(l, e.value or ""))
                    campo.on("keydown.enter", lambda: resolver("calcular"))
            with ui.element("div").classes("acciones-formula"):
                (ui.button(f"Despejar {obj}", on_click=lambda: resolver("despejar"), color=None)
                 .classes("boton-resolver").props("unelevated no-caps").mark("btn-despejar"))
                (ui.button(f"Calcular {obj}", on_click=lambda: resolver("calcular"), color=None)
                 .classes("boton-resolver boton-secundario").props("unelevated no-caps").mark("btn-calcular"))
        cont["res"] = ui.element("div").classes("zona-formula").props('aria-live="polite"')

    dibujar()


async def inicio(q: str = "") -> None:
    """La página principal. Se registra en `registrar()`."""
    ui.dark_mode(None)  # sigue el modo claro/oscuro del dispositivo
    ui.add_head_html(HEAD_HTML)
    ui.add_css(CSS)

    est = Estado()
    vista: dict = {"lista": None, "siguiente": None}   # elementos que `siguiente()` necesita tocar
    sugerencia = {"texto": "x + 3 = 8", "timer": None}
    rotaciones_ejemplos: list = []

    def pausar_sugerencias() -> None:
        if sugerencia["timer"] is not None:
            sugerencia["timer"].active = False

    def reanudar_sugerencias() -> None:
        if (sugerencia["timer"] is not None and not est.historial
                and not (entrada.value or "").strip()):
            sugerencia["timer"].active = True

    def rotar_sugerencia() -> None:
        if est.historial or (entrada.value or "").strip():
            pausar_sugerencias()
            return
        opciones = [ejemplo for ejemplo in SUGERENCIAS if ejemplo != sugerencia["texto"]]
        sugerencia["texto"] = random.choice(opciones)
        filas = {}
        for estado, ejemplos in rotaciones_ejemplos:
            filas.setdefault(id(ejemplos), (ejemplos, []))[1].append(estado)
        for ejemplos, estados in filas.values():
            disponibles = list(dict.fromkeys(ejemplos))
            random.shuffle(disponibles)
            for estado in estados:
                opciones_fila = [e for e in disponibles if e != estado["texto"]]
                elegido = random.choice(opciones_fila or disponibles)
                disponibles.remove(elegido)
                estado["texto"] = elegido
                estado["boton"].text = elegido
        guia_live.refresh()

    def fila_ejemplos(etiqueta: str, ejemplos: list[str], al_pulsar):
        return _fila_ejemplos(etiqueta, ejemplos, al_pulsar,
                              rotaciones=rotaciones_ejemplos,
                              al_entrar=pausar_sugerencias, al_salir=reanudar_sugerencias)

    # ----- dibujo ---------------------------------------------------------
    def mostrar_final(sol: Solucion, *, destacado: bool = False) -> None:
        # tabindex=-1: se puede enfocar por código, para que el lector de pantalla lo anuncie
        _html(_final_html(sol)).classes("final final-destacado" if destacado else "final").props('tabindex="-1"')

    def pintar() -> None:
        """Dibuja todo el resultado desde cero (resultado nuevo o cambio de modo)."""
        boton_enlace.set_enabled(est.sol is not None)
        boton_imprimir.set_enabled(est.sol is not None)
        ejercicio_enlace = quote(est.sol.entrada, safe="") if est.sol else ""
        boton_enlace.props(f'data-ejercicio="{ejercicio_enlace}"')
        zona.clear()
        vista["lista"] = vista["siguiente"] = None
        with zona:
            if est.error:
                _html(
                    '<strong>No se pudo resolver</strong>'
                    f'<p>{escape(est.error)}</p>'
                ).classes("error").props('role="alert"')
                return
            sol = est.sol
            if sol is None:
                return
            _html(mathml(sol.latex_inicial, sol.expresion_inicial)).classes("ejercicio")
            if not est.uno_a_uno:
                mostrar_final(sol, destacado=True)
            if sol.pasos:
                _html('<h3 class="procedimiento-titulo">Procedimiento paso a paso</h3>')
                with ui.element("ol").classes("pasos") as lista:
                    for p in sol.pasos[:est.visibles]:
                        _html(_paso_html(p), tag="li").classes("paso")
                vista["lista"] = lista
            else:
                _html('<p class="paso-texto">Ya es un número: no hay nada que resolver.</p>').classes("ejercicio")
            if est.visibles < len(sol.pasos):
                vista["siguiente"] = (
                    ui.button("Siguiente paso", on_click=siguiente, color=None)
                    .classes("siguiente boton-resolver").props("unelevated no-caps")
                )
            elif est.uno_a_uno:
                mostrar_final(sol)

    def imprimir_solucion() -> None:
        if est.sol is None:
            return
        sol = est.sol
        impresion.clear()
        with impresion:
            _html('<h1>MatrixOps</h1><p>Tu tutor matemático paso a paso</p>')
            _html(mathml(sol.latex_inicial, sol.expresion_inicial)).classes("ejercicio")
            with ui.element("ol").classes("pasos"):
                for paso in sol.pasos:
                    _html(_paso_html(paso), tag="li").classes("paso").mark("paso-impresion")
            _html(_final_html(sol, para_imprimir=True)).classes("final")
        _js("setTimeout(() => window.print(), 400);")

    @ui.refreshable
    def motor_live() -> None:
        sol = est.sol
        if est.resolviendo:
            estado = '<div class="motor-espera"><strong>Resolviendo ejercicio…</strong><small>El despachador está seleccionando el solucionador.</small></div>'
            caja = '<div class="motor-resumen"><span class="motor-tipo">Análisis en curso</span><small>Esperando el resultado del motor.</small></div>'
            linea = escape((entrada.value or "").strip())
        elif sol is not None:
            tipo, motor = _tipo_motor(sol)
            pasos = f"{len(sol.pasos)} paso{'s' if len(sol.pasos) != 1 else ''}"
            etapa = "Resultado listo"
            if est.visibles < len(sol.pasos):
                etapa = f"Mostrando {est.visibles} de {len(sol.pasos)} pasos"
            detalle = []
            if sol.nota:
                detalle.append(sol.nota)
            if sol.resultado_decimal:
                signo = "=" if sol.decimal_exacto else "≈"
                detalle.append(f"Decimal {signo} {sol.resultado_decimal}")
            detalles = "".join(f'<small class="motor-detalle">{escape(item)}</small>' for item in detalle)
            estado = (
                '<div class="verificado"><span>✓</span><div><strong>Comprobación completada</strong>'
                f'<small>{escape(etapa)} · {escape(pasos)}</small>{detalles}</div></div>'
            )
            caja = (f'<div class="motor-resumen"><span class="motor-tipo">{escape(tipo)}</span>'
                    f'<span class="motor-pasos">{escape(pasos)}</span><small>{escape(motor)}</small></div>')
            linea = f"{escape(sol.entrada)} → {escape(sol.expresion_inicial)}"
        elif est.error:
            warning = est.tipo_error == "entrada"
            color = "warning" if warning else "error"
            estado = (f'<div class="motor-estado {color}"><strong>{"Revisa la entrada" if warning else "Error al resolver"}</strong>'
                      f'<small>{escape(est.error)}</small></div>')
            caja = '<div class="motor-resumen"><span class="motor-tipo">Sin solución</span><small>Corrige el ejercicio e inténtalo de nuevo.</small></div>'
            linea = "Entrada no interpretada" if warning else "Ejercicio no resuelto"
        else:
            estado = ('<div class="motor-espera"><strong>En espera de un ejercicio</strong>'
                      '<small>Al resolver, aquí verás el tipo, los pasos y el motor.</small></div>')
            caja = '<div class="motor-resumen"><span class="motor-tipo">Listo para resolver</span><small>Python · motor simbólico según el ejercicio</small></div>'
            linea = "ejercicio → expresión → procedimiento → verificación"
        _html(
            '<div class="codigo-card motor-live-card"><div class="codigo-cabecera"><span></span><span></span><span></span><small>actividad del motor</small></div>'
            f'<div class="motor-cadena">{linea}</div>{caja}{estado}</div>'
        )

    @ui.refreshable
    def guia_live() -> None:
        tiene_sol = est.sol is not None
        final_visible = tiene_sol and est.visibles >= len(est.sol.pasos)
        fase = "1" if not tiene_sol else ("3" if final_visible else "2")
        with ui.row().classes("guia-paso guia-tarjeta items-start no-wrap w-full cursor-pointer" +
                              (" activa" if fase == "1" else "")).on("click", enfocar_planteamiento):
            ui.label("01").classes("guia-num shrink-0")
            with ui.column().classes("guia-texto gap-0"):
                ui.label("Plantea").classes("guia-titulo")
                ui.label("Escribe o elige un ejercicio.").classes("guia-descripcion")
        with ui.row().classes("guia-paso guia-tarjeta items-start no-wrap w-full" +
                              (" deshabilitada cursor-default" if not tiene_sol else " cursor-pointer") +
                              (" activa" if fase == "2" else "")).on("click", ir_a_observar):
            ui.label("02").classes("guia-num shrink-0")
            with ui.column().classes("guia-texto gap-0"):
                ui.label("Observa").classes("guia-titulo")
                ui.label("Sigue cada operación explicada.").classes("guia-descripcion")
        with ui.row().classes("guia-paso guia-tarjeta items-start no-wrap w-full" +
                              (" deshabilitada cursor-default" if not tiene_sol else " cursor-pointer") +
                              (" completada" if final_visible else "")).on("click", ir_a_comprobar):
            ui.label("03").classes("guia-num shrink-0")
            with ui.column().classes("guia-texto gap-0"):
                ui.label("Comprueba").classes("guia-titulo")
                ui.label("Ve al resultado verificado.").classes("guia-descripcion")
        with ui.element("div").classes("historial-rapido"):
            _html('<div class="historial-titulo">HISTORIAL DE ESTA SESIÓN</div>')
            if est.historial:
                for item in est.historial[:4]:
                    ui.button(f'{item["entrada"]}  →  {item["resultado"]}',
                              on_click=lambda t=item["entrada"]: usar_ejemplo(t), color=None) \
                        .classes("historial-item").props("flat no-caps").tooltip("Volver a resolver este ejercicio")
            else:
                boton_sugerencia = ui.button(
                    f'Prueba este ejercicio · {sugerencia["texto"]}',
                    on_click=lambda: usar_ejemplo(sugerencia["texto"]), color=None)
                boton_sugerencia.classes("historial-demo").props("flat no-caps")
                boton_sugerencia.on("mouseenter", pausar_sugerencias)
                boton_sugerencia.on("mouseleave", reanudar_sugerencias)
                _html('<small class="historial-ayuda">Sugerencia aleatoria · cambia cada 10 segundos. Pulsa para resolverla.</small>')

    def bajar_al_resultado() -> None:
        """Mantiene visible el resultado sin desplazar el campo innecesariamente."""
        _js("setTimeout(() => { const z = document.querySelector('.zona .final, .zona .error, .zona .pasos'); "
            f"if (z) z.scrollIntoView({{behavior: {_MOVIMIENTO}, block: 'nearest'}}); }}, 80);")

    # ----- acciones -------------------------------------------------------
    async def resolver_ejercicio() -> None:
        texto = (entrada.value or "").strip()[:MAX_CARACTERES]
        if not texto:
            est.sol, est.error, est.tipo_error = None, "Escribe un ejercicio para empezar, por ejemplo 1/2 + 1/3.", "entrada"
            est.resolviendo = False
            pintar()
            motor_live.refresh()
            guia_live.refresh()
            return
        est.error = est.tipo_error = None
        est.sol = None
        est.resolviendo = True
        pintar()
        motor_live.refresh()
        guia_live.refresh()
        try:
            # En un hilo y con tiempo máximo: un ejercicio pesado no congela la página de los demás usuarios.
            funcion = resolver_columnas if est.columnas else resolver_auto
            sol = await asyncio.wait_for(asyncio.to_thread(funcion, texto), timeout=TIEMPO_MAXIMO)
        except asyncio.TimeoutError:
            log.warning("Tardó más de %s s: %r", TIEMPO_MAXIMO, texto)
            est.sol = None
            est.tipo_error = "motor"
            est.error = ("Este ejercicio tarda demasiado en resolverse. Prueba con uno más sencillo "
                         "(menos términos o exponentes más pequeños).")
        except ErrorDeEntrada as e:
            est.sol = None
            est.tipo_error = "entrada"
            est.error = _mensaje_columnas(texto, e) if est.columnas else str(e)
        except ErrorMotor as e:
            est.sol = None
            est.tipo_error = "motor"
            est.error = _mensaje_columnas(texto, e) if est.columnas else str(e)
        except Exception:  # noqa: BLE001 - nunca mostrar trazas técnicas al estudiante
            log.exception("Error inesperado al resolver %r", texto)
            est.sol = None
            est.tipo_error = "motor"
            est.error = "Algo salió mal con esta expresión. Revísala e inténtalo de nuevo."
        else:
            est.sol, est.error = sol, None
            est.tipo_error = None
            est.visibles = 1 if est.uno_a_uno and sol.pasos else len(sol.pasos)
            est.historial = [item for item in est.historial if item["entrada"] != texto]
            est.historial.insert(0, {"entrada": texto, "resultado": sol.resultado})
            del est.historial[4:]
        est.resolviendo = False
        pintar()
        motor_live.refresh()
        guia_live.refresh()
        bajar_al_resultado()

    def siguiente() -> None:
        """Muestra un paso más SIN redibujar todo: el foco y la animación se quedan donde están."""
        sol = est.sol
        if sol is None or vista["lista"] is None or est.visibles >= len(sol.pasos):
            return
        paso = sol.pasos[est.visibles]
        est.visibles += 1
        with vista["lista"]:
            _html(_paso_html(paso), tag="li").classes("paso")
        if est.visibles >= len(sol.pasos):
            vista["siguiente"].delete()
            vista["siguiente"] = None
            with zona:
                mostrar_final(sol)
            _js(f"const f = document.querySelector('.final'); if (f) {{ f.focus({{preventScroll: true}}); "
                f"f.scrollIntoView({{behavior: {_MOVIMIENTO}, block: 'nearest'}}); }}")
        else:
            _js("const p = document.querySelector('.pasos > li:last-child'); if (p) "
                f"p.scrollIntoView({{behavior: {_MOVIMIENTO}, block: 'nearest'}});")
        motor_live.refresh()
        guia_live.refresh()

    def cambiar_modo(e) -> None:
        est.uno_a_uno = bool(e.value)
        if est.sol is not None:
            est.visibles = 1 if e.value and est.sol.pasos else len(est.sol.pasos)
            pintar()
            motor_live.refresh()
            guia_live.refresh()

    async def cambiar_columnas(e) -> None:
        nuevo = bool(e.value)
        if nuevo == est.columnas:      # lo cambió `usar_ejemplo`, que ya resuelve por su cuenta
            return
        est.columnas = nuevo
        if (entrada.value or "").strip():
            await resolver_ejercicio()

    async def usar_ejemplo(texto: str, *, columnas: bool = False) -> None:
        """Pone el ejemplo en el campo, ajusta el modo (normal o columnas) y resuelve UNA sola vez."""
        pausar_sugerencias()
        entrada.value = texto
        est.columnas = columnas
        modo_columnas.value = columnas   # `cambiar_columnas` ve que ya coincide y no vuelve a resolver
        await resolver_ejercicio()

    def al_editar(e) -> None:
        """Al cambiar el campo, invalida la solución anterior y vuelve a la fase Plantea."""
        if (e.value or "").strip() or est.historial:
            pausar_sugerencias()
        if est.sol is not None or est.error is not None:
            est.sol = est.error = est.tipo_error = None
            est.visibles = 0
            est.resolviendo = False
            pintar()
            motor_live.refresh()
            guia_live.refresh()

    def enfocar_planteamiento() -> None:
        _js("const i = document.querySelector('.entrada input'); if (i) { i.focus(); i.scrollIntoView({behavior: 'smooth', block: 'center'}); }")

    async def ir_a_observar() -> None:
        if est.sol is None:
            if (entrada.value or "").strip():
                est.uno_a_uno = True
                modo_uno.value = True
                await resolver_ejercicio()
            else:
                enfocar_planteamiento()
            return
        if est.sol.pasos and est.visibles >= len(est.sol.pasos):
            est.uno_a_uno = True
            modo_uno.value = True
            est.visibles = 1
            pintar()
            motor_live.refresh()
            guia_live.refresh()
        _js("const p = document.querySelector('.pasos'); if (p) p.scrollIntoView({behavior: 'smooth', block: 'start'});")

    def ir_a_comprobar() -> None:
        if est.sol is None:
            enfocar_planteamiento()
            ui.notify("Resuelve un ejercicio para ver su comprobación.", type="info")
            return
        if est.visibles < len(est.sol.pasos):
            est.visibles = len(est.sol.pasos)
            pintar()
            motor_live.refresh()
            guia_live.refresh()
        _js("const f = document.querySelector('.final'); if (f) f.scrollIntoView({behavior: 'smooth', block: 'center'});")

    def ir_a_algebra() -> None:
        pestanas.value = pestana_calculadora
        elegir_nivel("Álgebra")

    def ir_a_formulas() -> None:
        pestanas.value = pestana_formulas

    def ir_a_calculo() -> None:
        pestanas.value = pestana_calculadora
        elegir_nivel("Cálculo")

    def pulsar(tecla: str) -> None:
        actual = entrada.value or ""
        if tecla == "C":
            entrada.value = ""
        elif tecla == "⌫":
            entrada.value = actual[:-1]
        elif tecla == "de":
            entrada.value = actual.rstrip() + " de "
        elif tecla == "espacio":
            entrada.value = actual + " "
        elif tecla in COMANDOS:
            # «factorizar x² − 9»: el comando va al principio; si ya había otro, se cambia
            resto = separar_comando(actual)[1] if tiene_comando(actual) else actual.strip()
            entrada.value = f"{tecla} {resto}" if resto else f"{tecla} "
        elif tecla == "despejar":
            # «despejar t en v = d/t»; si ya escribió la fórmula, queda «v = d/t, despejar »
            entrada.value = (actual.rstrip() + ", " if actual.strip() else "") + "despejar "
        else:
            entrada.value = actual + tecla

    # ----- pantalla -------------------------------------------------------
    teclas_nivel: list = []     # (tecla, nivel mínimo): se ocultan según el nivel elegido
    filas_nivel: list = []      # (fila de ejemplos, nivel mínimo)

    botones_nivel: dict = {}

    def elegir_nivel(nombre: str) -> None:
        tope = NIVELES[nombre]
        for elemento, nivel in teclas_nivel + filas_nivel:
            elemento.set_visibility(nivel <= tope)
        for n, boton in botones_nivel.items():
            if n == nombre:
                boton.classes(add="activo")
            else:
                boton.classes(remove="activo")

    with ui.element("main").classes("hoja"):
        _html(
            '<header class="marca-cabecera">'
            '<div class="marca-simbolo" aria-hidden="true"><span>∑</span><i>✓</i></div>'
            '<div class="marca-texto"><h1 class="titulo"><span>MATRIX</span><b>OPS</b></h1>'
            '<p class="subtitulo">Tu tutor matemático paso a paso</p>'
            '<p class="lema">COMPRENDE <i>•</i> APRENDE <i>•</i> RESUELVE</p></div>'
            '<div class="marca-sello"><span class="sello-punto"></span>MATEMÁTICAS CON PROCEDIMIENTO</div>'
            '</header>'
        )

        with ui.element("div").classes("workspace-grid"):
            with ui.element("details").classes("panel-lateral panel-motor detalle-opcional"):
                _html("Herramientas matemáticas", tag="summary")
                _html(
                    '<div class="panel-kicker">MOTOR MATEMÁTICO</div>'
                    '<h2>Del ejercicio a la comprensión</h2>'
                    '<p class="panel-copy">Actividad real del despachador y los solucionadores.</p>'
                    '<div class="motor-badges"><span>Python</span><span>SymPy</span></div>'
                )
                with ui.element("details").classes("detalle-opcional"):
                    _html("Ver actividad del motor", tag="summary")
                    motor_live()
                _html('<h3>Módulos</h3>')
                with ui.row().classes("modulos modulos-botones flex-wrap gap-2"):
                    (ui.label("Álgebra").classes("modulo-chip cursor-pointer")
                     .props('role="button" tabindex="0"').on("click", ir_a_algebra)
                     .on("keydown.enter", ir_a_algebra).on("keydown.space", ir_a_algebra))
                    (ui.label("Física · fórmulas").classes("modulo-chip cursor-pointer")
                     .props('role="button" tabindex="0"').on("click", ir_a_formulas)
                     .on("keydown.enter", ir_a_formulas).on("keydown.space", ir_a_formulas))
                    (ui.label("Cálculo").classes("modulo-chip cursor-pointer")
                     .props('role="button" tabindex="0"').on("click", ir_a_calculo)
                     .on("keydown.enter", ir_a_calculo).on("keydown.space", ir_a_calculo))
                _html('<h3>Estructura de una expresión</h3>')
                with ui.element("div").classes("arbol arbol-clickable cursor-pointer").props(
                        'role="button" tabindex="0" aria-label="Ejemplo interactivo de la expresión (2 + 3) por 4"') \
                        .on("click", lambda: usar_ejemplo("(2 + 3) * 4")):
                    _html(
                        '<span class="arbol-prompt">Pulsa para probar</span>'
                        '<svg class="arbol-svg" viewBox="0 0 220 94" role="img" aria-label="Árbol de la expresión (2 + 3) por 4">'
                        '<g class="arbol-lineas"><path d="M110 26 V34 M55 34 H165 M55 34 V43 M165 34 V43 M55 64 V72 M40 72 H70 M40 72 V80 M70 72 V80 M165 64 V80"/></g>'
                        '<rect class="arbol-caja raiz" x="98" y="3" width="24" height="23" rx="5"/><text class="arbol-operador" x="110" y="20" text-anchor="middle">×</text>'
                        '<rect class="arbol-caja" x="18" y="43" width="74" height="21" rx="5"/><text class="arbol-expresion" x="55" y="57" text-anchor="middle">(2 + 3)</text>'
                        '<rect class="arbol-caja" x="128" y="43" width="74" height="21" rx="5"/><text class="arbol-expresion" x="165" y="57" text-anchor="middle">4</text>'
                        '<text class="arbol-hoja" x="40" y="91" text-anchor="middle">2</text><text class="arbol-hoja" x="70" y="91" text-anchor="middle">3</text><text class="arbol-hoja" x="165" y="91" text-anchor="middle">4</text></svg>'
                        '<span class="arbol-cta">Probar: (2 + 3) × 4</span>'
                    ).classes("arbol-content")

            with ui.element("section").classes("panel-central"):
                _html('<div class="centro-encabezado"><div><div class="panel-kicker">ÁREA DE RESOLUCIÓN</div>'
                      '<h2>Aprende resolviendo</h2></div><span class="estado-en-linea"><i></i> Motor listo</span></div>')

                with ui.tabs().classes("pestanas").props("align=left no-caps") as pestanas:
                    pestana_calculadora = ui.tab("Calculadora").mark("pestana-calculadora")
                    pestana_formulas = ui.tab("Fórmulas").mark("pestana-formulas")
                    pestana_practica = ui.tab("Práctica").mark("pestana-practica")
                with ui.tab_panels(pestanas, value=pestana_calculadora).classes("paneles"):
                    with ui.tab_panel(pestana_calculadora):

                        entrada = ui.input(label="Tu ejercicio", placeholder="Ej.: 2 + 3 × (4 − 1)^2").classes("entrada").mark("entrada-calculadora")
                        entrada.props(f'borderless stack-label autocomplete="off" inputmode="text" maxlength="{MAX_CARACTERES}"')
                        entrada.on("keydown.enter", resolver_ejercicio)
                        entrada.on_value_change(al_editar)
                        entrada.on("focus", pausar_sugerencias)

                        with ui.element("div").classes("fila-accion"):
                            ui.button("Resolver", on_click=resolver_ejercicio, color=None).classes("boton-resolver").props("unelevated no-caps")
                            boton_enlace = (ui.button("Copiar enlace", icon="link", color=None)
                                            .classes("boton-enlace").props("flat no-caps")
                                            .mark("copiar-enlace"))
                            boton_enlace.on("click", js_handler=_COPIAR_ENLACE_JS)
                            boton_enlace.disable()
                            ui.label("").classes("estado-enlace").props('role="status" aria-live="polite"')
                            boton_imprimir = (ui.button("Imprimir / PDF", icon="print", on_click=imprimir_solucion, color=None)
                                              .classes("boton-enlace").props("flat no-caps").mark("imprimir-solucion"))
                            boton_imprimir.disable()
                            modo_uno = ui.switch("Un paso a la vez", on_change=cambiar_modo).mark("un-paso")
                            modo_columnas = ui.switch("En columnas (a mano)", on_change=cambiar_columnas)
                            modo_columnas.mark("modo-columnas")

                        # El resultado aparece junto al campo y los controles principales.
                        zona = ui.element("div").classes("zona").props('aria-live="polite"')

                        with ui.element("div").classes("fila-nivel"):
                            ui.label("Nivel:")
                            with ui.element("div").classes("niveles"):
                                for nombre in NIVELES:
                                    botones_nivel[nombre] = (
                                        ui.button(nombre, on_click=lambda n=nombre: elegir_nivel(n), color=None)
                                        .classes("nivel" + (" activo" if nombre == "Todo" else "")).props("flat no-caps")
                                        .mark(f"nivel-{nombre}"))

                        with ui.element("div").classes("teclado"):
                            for texto, es_op in TECLAS:
                                boton = ui.button(texto, on_click=lambda t=texto: pulsar(t), color=None).props("flat no-caps")
                                boton.classes("tecla op" if es_op else "tecla").mark(f"tecla-{texto}")
                                teclas_nivel.append((boton, NIVEL_DE_TECLA.get(texto, 1)))
                                if texto in ETIQUETAS_TECLAS:
                                    boton.props(f'aria-label="{ETIQUETAS_TECLAS[texto]}"')
                            for comando in ("simplificar",):
                                b = ui.button(comando, on_click=lambda c=comando: pulsar(c), color=None).props("flat no-caps")
                                b.classes("tecla tecla-ancha op").mark(f"tecla-{comando}")
                                teclas_nivel.append((b, NIVEL_DE_TECLA[comando]))
                            ancho = ui.button("espacio", on_click=lambda: pulsar("espacio"), color=None).props("flat no-caps")
                            ancho.classes("tecla tecla-ancha").mark("tecla-espacio")
                            teclas_nivel.append((ancho, 1))
                            despejar = ui.button("despejar", on_click=lambda: pulsar("despejar"), color=None).props("flat no-caps")
                            despejar.classes("tecla tecla-ancha op").mark("tecla-despejar")
                            teclas_nivel.append((despejar, 2))
                            for comando in ("factorizar", "desarrollar"):
                                b = ui.button(comando, on_click=lambda c=comando: pulsar(c), color=None).props("flat no-caps")
                                b.classes("tecla tecla-ancha op").mark(f"tecla-{comando}")
                                teclas_nivel.append((b, NIVEL_DE_TECLA[comando]))

                        with ui.element("details").classes("detalle-opcional ejemplos-plegados"):
                            _html("Ver ejemplos de ejercicios", tag="summary")
                            filas_nivel.append((fila_ejemplos("Prueba con:", EJEMPLOS, usar_ejemplo), 1))
                            filas_nivel.append((fila_ejemplos("Ecuaciones:", EJEMPLOS_ECUACIONES, usar_ejemplo), 2))
                            filas_nivel.append((fila_ejemplos("Sistemas:", EJEMPLOS_SISTEMAS, usar_ejemplo), 2))
                            filas_nivel.append((fila_ejemplos("Desigualdades:", EJEMPLOS_DESIGUALDADES, usar_ejemplo), 2))
                            filas_nivel.append((fila_ejemplos("Fórmulas:", EJEMPLOS_FORMULAS, usar_ejemplo), 2))
                            filas_nivel.append((fila_ejemplos("Álgebra:", EJEMPLOS_ALGEBRA, usar_ejemplo), 3))
                            filas_nivel.append((fila_ejemplos("Factorizar:", EJEMPLOS_FACTORIZAR, usar_ejemplo), 3))
                            filas_nivel.append((fila_ejemplos("Fracciones:", EJEMPLOS_FRACCIONES, usar_ejemplo), 3))
                            filas_nivel.append((fila_ejemplos("Raíces:", EJEMPLOS_RAICES, usar_ejemplo), 3))
                            filas_nivel.append((fila_ejemplos("Álgebra avanzada:", EJEMPLOS_DIVISION, usar_ejemplo), 3))
                            filas_nivel.append((fila_ejemplos("Cálculo:", EJEMPLOS_CALCULO, usar_ejemplo), 4))
                            filas_nivel.append((fila_ejemplos("A mano:", EJEMPLOS_COLUMNAS,
                                                              lambda t: usar_ejemplo(t, columnas=True)), 1))

                    with ui.tab_panel(pestana_formulas):
                        _formulario()
                    with ui.tab_panel(pestana_practica):
                        _practica()

            with ui.element("aside").classes("panel-lateral panel-guia"):
                _html(
                    '<div class="panel-kicker">GUÍA DE APRENDIZAJE</div><h2>Entiende cada paso</h2>'
                    '<p class="panel-copy">Avanza con el ejercicio: plantea, observa y comprueba.</p>'
                )
                guia_live()

        with ui.element("section").classes("recursos-estudio"):
            _html('<div class="recursos-titulo"><div class="panel-kicker">RINCÓN DE ESTUDIO</div>'
                  '<h2>Aprender también es practicar</h2></div>'
                  '<div class="recurso"><span class="recurso-icono">▤</span><div><strong>Álgebra de Baldor</strong><small>Una referencia clásica para practicar álgebra.</small></div></div>'
                  '<div class="recurso"><span class="recurso-icono">✎</span><div><strong>Cuaderno de fórmulas</strong><small>Escribe, compara y conserva tus procedimientos.</small></div></div>'
                  '<div class="recurso"><span class="recurso-icono">⌁</span><div><strong>Física básica</strong><small>Explora fórmulas y despeja sus variables.</small></div></div>'
                  '<div class="frase-estudio">“Estudia, aprende, logra más.”</div>')

    impresion = ui.element("section").classes("impresion-hoja").mark("hoja-impresion")
    sugerencia["timer"] = ui.timer(10.0, rotar_sugerencia, immediate=False)

    if q:
        entrada.value = q[:MAX_CARACTERES]
        await resolver_ejercicio()


async def _calentar() -> None:
    """Carga SymPy y el motor al arrancar, para que la primera persona no espere ~0,5 s de más."""
    try:
        for ejemplo in ("despejar t en v = d/t", "(x + 1)²", "√12"):
            await asyncio.to_thread(resolver_auto, ejemplo)
    except Exception:  # noqa: BLE001 - calentar es opcional: si falla, el primer ejercicio simplemente tarda más
        log.exception("No se pudo calentar el motor")


def registrar() -> None:
    """Conecta las páginas con sus direcciones. Lo llama main.py (y las pruebas)."""
    ui.page("/", title=TITULO)(inicio)
    app.on_startup(_calentar)

    @app.get("/salud")
    def salud() -> PlainTextResponse:
        """Dirección que consulta Render (o cualquier servicio) para saber si la aplicación está viva."""
        return PlainTextResponse("ok")
