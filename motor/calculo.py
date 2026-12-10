"""Derivadas e integrales elementales con explicación paso a paso.

La integración usa `integral_steps` para identificar las reglas del método
manual de SymPy y `manualintegrate` para calcular la primitiva. La derivación
usa `diff` y presenta las reglas aplicadas en lenguaje pedagógico.
"""

from __future__ import annotations

import re

from .errores import ErrorDeEntrada, ErrorMatematico
from .formulas import _a_sympy
from .parser import parsear
from .pasos import Paso, Solucion

_FUNCIONES = {
    "sin": "sin", "sen": "sin", "cos": "cos", "tan": "tan",
    "cot": "cot", "sec": "sec", "csc": "csc", "asin": "asin",
    "acos": "acos", "atan": "atan", "exp": "exp", "ln": "log",
    "log": "log", "sqrt": "sqrt",
}
_POOL = "abcdefghijklmnopqrstuvwxyz"


def _normalizar_funciones(texto: str, simbolos: dict) -> str:
    """Reemplaza llamadas permitidas por variables temporales del parser seguro."""
    patron = re.compile(r"\b(" + "|".join(_FUNCIONES) + r")\s*\(", re.IGNORECASE)
    while True:
        m = patron.search(texto)
        if not m:
            return texto
        inicio, apertura = m.start(), m.end() - 1
        profundidad, cierre = 1, apertura + 1
        while cierre < len(texto) and profundidad:
            if texto[cierre] == "(":
                profundidad += 1
            elif texto[cierre] == ")":
                profundidad -= 1
            cierre += 1
        if profundidad:
            raise ErrorDeEntrada(f"Falta cerrar el paréntesis de {m.group(1)}(…).")
        argumento = texto[apertura + 1:cierre - 1].strip()
        if not argumento:
            raise ErrorDeEntrada(f"Escribe el argumento dentro de {m.group(1)}(…).")
        usada = set(texto.lower()) | set(simbolos)
        temporal = next((letra for letra in _POOL if letra not in usada), None)
        if temporal is None:
            raise ErrorDeEntrada("La expresión tiene demasiadas letras para procesar sus funciones.")
        expresion_arg = _leer_expresion(argumento, simbolos)
        import sympy as sp
        nombre = _FUNCIONES[m.group(1).lower()]
        simbolos[temporal] = getattr(sp, nombre)(expresion_arg)
        texto = texto[:inicio] + temporal + texto[cierre:]


def _leer_expresion(texto: str, simbolos: dict):
    import sympy as sp
    preparado = _normalizar_funciones(texto, simbolos)
    arbol, _ = parsear(preparado, variables=True)
    variables = {}
    expresion = _a_sympy(arbol, variables)
    reemplazos = {variables[n]: valor for n, valor in simbolos.items() if n in variables}
    return sp.sympify(expresion).subs(reemplazos, simultaneous=True)


def _extraer(texto: str, operacion: str):
    if not isinstance(texto, str) or not texto.strip():
        raise ErrorDeEntrada(f"Escribe una expresión después de «{operacion}».")
    fuente = texto.strip()
    prefijo = re.match(r"^(?:derivar|derivada|diferenciar|integrar|integral)\b\s*", fuente, re.IGNORECASE)
    if prefijo:
        fuente = fuente[prefijo.end():]
    variable = None
    m = re.search(r"\s+(?:con\s+)?respecto\s+(?:a|de)\s+([A-Za-z])\s*$", fuente, re.IGNORECASE)
    if m:
        variable = m.group(1)
        fuente = fuente[:m.start()].strip()
    elif operacion == "integrar":
        m = re.search(r"\s+d([A-Za-z])\s*$", fuente)
        if m:
            variable = m.group(1)
            fuente = fuente[:m.start()].strip()
    if not fuente:
        raise ErrorDeEntrada("Escribe la expresión que quieres resolver.")
    simbolos = {}
    expresion = _leer_expresion(fuente, simbolos)
    presentes = sorted(expresion.free_symbols, key=str)
    if variable is None:
        if len(presentes) > 1:
            raise ErrorDeEntrada("Indica la variable, por ejemplo: «derivar x*y respecto a x».")
        variable = str(presentes[0]) if presentes else "x"
    simbolo = next((s for s in expresion.free_symbols if str(s) == variable), None)
    if simbolo is None:
        simbolo = __import__("sympy").Symbol(variable)
    return fuente, expresion, simbolo


def _texto(expr) -> str:
    import sympy as sp
    s = sp.sstr(expr, order="lex").replace("**", "^")
    return s.replace("*", "·")


def _paso(numero: int, regla: str, explicacion: str, motivo: str, operacion: str,
          parcial, expresion, sp) -> Paso:
    return Paso(numero, regla, explicacion, motivo, operacion, _texto(parcial),
                _texto(expresion), sp.latex(expresion))


def _regla_derivada(expr, x, sp) -> tuple[str, str, str]:
    """Describe la regla dominante de un término para el paso que se muestra."""
    if not expr.has(x):
        return ("constante", "La derivada de una constante es cero.",
                "Una constante no cambia cuando cambia la variable.")
    if expr.is_Add:
        return ("suma", "Derivamos cada término de la suma por separado.",
                "La derivada de una suma es la suma de las derivadas.")
    if expr.is_Mul:
        constante, resto = expr.as_independent(x, as_Add=False)
        if constante != 1:
            return ("factor_constante", f"Conservamos el factor constante {_texto(constante)} y derivamos lo demás.",
                    "Un factor que no depende de la variable puede salir de la derivada.")
        if len(expr.args) == 2 and any(a.is_Pow and a.exp.is_negative for a in expr.args):
            return ("cociente", "Aplicamos la regla del cociente a la expresión.",
                    "Una división de funciones requiere derivar numerador y denominador con la regla del cociente.")
        return ("producto", "Aplicamos la regla del producto.",
                "La derivada de u·v es u'·v + u·v'.")
    if expr.is_Pow:
        base, exponente = expr.as_base_exp()
        if exponente.is_number and base == x:
            return ("potencia", "Aplicamos la regla de la potencia: multiplicamos por el exponente y le restamos uno.",
                    "Para xⁿ, la derivada es n·xⁿ⁻¹.")
        return ("cadena", "Aplicamos la regla de la cadena a la potencia compuesta.",
                "Derivamos la función exterior y multiplicamos por la derivada de su interior.")
    if expr.func in (sp.sin, sp.cos, sp.tan, sp.exp, sp.log):
        nombres = {sp.sin: "seno", sp.cos: "coseno", sp.tan: "tangente", sp.exp: "exponencial", sp.log: "logaritmo"}
        return ("funcion_compuesta", f"Derivamos la función {nombres[expr.func]} y aplicamos la regla de la cadena.",
                "La derivada de una función compuesta incluye la derivada de su argumento.")
    return ("derivar", "Aplicamos las reglas de derivación correspondientes.",
            "Las reglas básicas permiten obtener la razón de cambio de esta expresión.")


def resolver_derivada(texto: str) -> Solucion:
    import sympy as sp
    fuente, expr, x = _extraer(texto, "derivar")
    resultado = sp.simplify(sp.diff(expr, x))
    terminos = list(sp.Add.make_args(expr)) if expr.is_Add else [expr]
    pasos = []
    acumulado = sp.S.Zero
    for i, termino in enumerate(terminos, 1):
        regla, explicacion, motivo = _regla_derivada(termino, x, sp)
        derivada = sp.diff(termino, x)
        acumulado = sp.simplify(acumulado + derivada)
        pasos.append(_paso(i, regla, explicacion, motivo, f"d({_texto(termino)})/d{ x }",
                           derivada, acumulado, sp))
    if not pasos:
        pasos.append(_paso(1, "constante", "La derivada de una constante es cero.",
                           "Una constante no cambia cuando cambia la variable.", f"d({_texto(expr)})/d{x}",
                           resultado, resultado, sp))
    if sp.simplify(sp.diff(expr, x) - resultado) != 0:
        raise ErrorMatematico("No se pudo verificar la derivada obtenida.")
    return Solucion(tipo="derivada", entrada=texto, expresion_inicial=f"d({_texto(expr)})/d{x}",
                    latex_inicial=rf"\frac{{d}}{{d {sp.latex(x)}}}\left({sp.latex(expr)}\right)",
                    pasos=pasos, resultado=_texto(resultado), resultado_latex=sp.latex(resultado),
                    nota=f"Comprobación simbólica: diff({_texto(expr)}, {x}) coincide con {_texto(resultado)}.")


def _reglas_integral(regla, pasos: list, sp, maximo: int = 12) -> None:
    """Traduce el árbol de reglas de `integral_steps` a explicaciones breves."""
    if regla is None or len(pasos) >= maximo:
        return
    tipo = type(regla).__name__
    datos = vars(regla)
    mensajes = {
        "AddRule": ("suma", "Integramos término a término.", "La integral de una suma es la suma de sus integrales."),
        "ConstantTimesRule": ("factor_constante", "Sacamos el factor constante fuera de la integral.", "La integral conserva los factores que no dependen de la variable."),
        "PowerRule": ("potencia", "Aumentamos el exponente en uno y dividimos por el nuevo exponente.", "Esta es la regla de la potencia para integrar."),
        "ConstantRule": ("constante", "Integramos la constante multiplicándola por la variable.", "La derivada de c·x es c."),
        "SinRule": ("seno", "Usamos la integral básica del seno.", "La derivada de −cos(x) es sin(x)."),
        "CosRule": ("coseno", "Usamos la integral básica del coseno.", "La derivada de sin(x) es cos(x)."),
        "TanRule": ("tangente", "Integramos la tangente con su regla logarítmica.", "La derivada de −ln|cos(x)| es tan(x)."),
        "ExpRule": ("exponencial", "La exponencial se integra conservando su forma y ajustando su base si hace falta.", "La exponencial es su propia derivada, salvo un factor de escala."),
        "ReciprocalRule": ("logaritmo", "Integramos 1/x como logaritmo natural del valor absoluto.", "La derivada de ln|x| es 1/x."),
        "URule": ("sustitucion", "Usamos sustitución para integrar una función compuesta.", "La sustitución reconoce una función interior y su diferencial."),
        "PartsRule": ("por_partes", "Aplicamos integración por partes: ∫u·dv = u·v − ∫v·du.", "Esta regla ayuda cuando el integrando es un producto de funciones."),
        "RewriteRule": ("reescritura", "Reescribimos el integrando en una forma cuya integral es conocida.", "Una identidad equivalente puede revelar una regla básica."),
        "AlternativeRule": ("alternativa", "SymPy reconoce varias rutas y escoge una que produce una primitiva elemental.", "Algunas funciones admiten más de una estrategia de integración."),
    }
    mensaje = mensajes.get(tipo)
    if mensaje:
        variable = datos.get("variable")
        operacion = datos.get("integrand")
        if tipo == "URule":
            u_func = datos.get("u_func")
            mensaje = (mensaje[0], f"Sustituimos u = {_texto(u_func)} y usamos la regla de la cadena inversa.",
                       "La sustitución simplifica una función compuesta y transforma también su diferencial.")
        pasos.append((mensaje[0], mensaje[1], mensaje[2], operacion, variable))
    # La lista es el árbol de suma; los demás campos substep son una regla única.
    hijos = datos.get("substeps") or datos.get("alternatives")
    if hijos:
        elegido = hijos[0] if isinstance(hijos, list) and hijos and tipo == "AlternativeRule" else hijos
        for hijo in (elegido if isinstance(elegido, list) else [elegido]):
            _reglas_integral(hijo, pasos, sp, maximo)
    for campo in ("substep", "v_step", "second_step"):
        hijo = datos.get(campo)
        if hijo is not None:
            _reglas_integral(hijo, pasos, sp, maximo)


def resolver_integral(texto: str) -> Solucion:
    import sympy as sp
    from sympy.integrals.manualintegrate import integral_steps, manualintegrate

    fuente, expr, x = _extraer(texto, "integrar")
    try:
        regla = integral_steps(expr, x)
        primitiva = manualintegrate(expr, x)
    except (ValueError, NotImplementedError, RecursionError, TypeError) as exc:
        raise ErrorMatematico("No pude aplicar una regla manual a esta integral. Prueba una expresión más sencilla.") from exc
    if primitiva.has(sp.Integral):
        raise ErrorMatematico("Todavía no tengo una regla paso a paso para esta integral. Prueba una expresión más sencilla.")
    if sp.simplify(sp.diff(primitiva, x) - expr) != 0:
        raise ErrorMatematico("No se pudo comprobar la primitiva obtenida.")
    texto_primitiva = _texto(primitiva) + " + C"
    latex_primitiva = sp.latex(primitiva) + r" + C"
    reglas = []
    _reglas_integral(regla, reglas, sp)
    if not reglas:
        reglas.append(("manual", "Aplicamos una regla de integración reconocida por SymPy.",
                       "La primitiva se confirma derivando el resultado.", expr, x))
    pasos = []
    for i, (tipo, explicacion, motivo, integrando, variable_regla) in enumerate(reglas, 1):
        integrando = integrando if integrando is not None else expr
        variable_regla = variable_regla if variable_regla is not None else x
        parcial = manualintegrate(integrando, variable_regla)
        pasos.append(_paso(i, tipo, explicacion, motivo, f"∫ {_texto(integrando)} d{variable_regla}",
                           parcial, parcial, sp))
    pasos.append(_paso(len(pasos) + 1, "comprobar", "Derivamos la primitiva para comprobar que devuelve el integrando.",
                       "La derivación es la operación inversa de integrar.", f"d({_texto(primitiva)})/d{x}",
                       sp.diff(primitiva, x), primitiva, sp))
    return Solucion(tipo="integral", entrada=texto, expresion_inicial=f"∫ {_texto(expr)} d{x}",
                    latex_inicial=rf"\int {sp.latex(expr)}\,d{sp.latex(x)}", pasos=pasos,
                    resultado=texto_primitiva, resultado_latex=latex_primitiva,
                    nota=f"Comprobación: la derivada de la primitiva es {_texto(expr)}.")

