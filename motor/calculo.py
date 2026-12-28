"""Derivadas e integrales elementales con explicación paso a paso.

La integración usa `integral_steps` para identificar las reglas del método
manual de SymPy y `manualintegrate` para calcular la primitiva. La derivación
usa `diff` y presenta las reglas aplicadas en lenguaje pedagógico.
"""

from __future__ import annotations

import re

from .errores import ErrorDeEntrada, ErrorMatematico
from .arbol import BinOp, Cociente, Frac, Mixto, Neg, Num, Paren, Porc, Raiz, Var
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
    expresion = _a_sympy_calculo(arbol, variables, sp)
    reemplazos = {variables[n]: valor for n, valor in simbolos.items() if n in variables}
    return sp.sympify(expresion).subs(reemplazos, simultaneous=True)


def _a_sympy_calculo(nodo, simbolos: dict, sp):
    """Convierte el árbol aritmético permitiendo potencias generales de cálculo."""
    if isinstance(nodo, Num):
        return sp.Rational(nodo.valor.numerator, nodo.valor.denominator)
    if isinstance(nodo, Frac):
        if nodo.den == 0:
            raise ErrorMatematico("No se puede dividir entre cero.")
        return sp.Rational(nodo.num, nodo.den)
    if isinstance(nodo, Porc):
        return sp.Rational(nodo.valor.numerator, nodo.valor.denominator) / 100
    if isinstance(nodo, Mixto):
        if nodo.den == 0:
            raise ErrorMatematico("No se puede dividir entre cero.")
        return sp.Integer(nodo.ent) + sp.Rational(nodo.num, nodo.den)
    if isinstance(nodo, Var):
        return sp.pi if nodo.nombre == "π" else simbolos.setdefault(nodo.nombre, sp.Symbol(nodo.nombre))
    if isinstance(nodo, (Paren, Neg, Raiz)):
        contenido = _a_sympy_calculo(nodo.hijo, simbolos, sp)
        if isinstance(nodo, Paren):
            return contenido
        if isinstance(nodo, Neg):
            return -contenido
        return sp.real_root(contenido, nodo.indice) if nodo.indice % 2 else sp.Pow(contenido, sp.Rational(1, nodo.indice))
    if isinstance(nodo, Cociente):
        numerador = _a_sympy_calculo(nodo.num, simbolos, sp)
        denominador = _a_sympy_calculo(nodo.den, simbolos, sp)
        if denominador == 0:
            raise ErrorMatematico("No se puede dividir entre cero.")
        return numerador / denominador
    izquierda = _a_sympy_calculo(nodo.izq, simbolos, sp)
    derecha = _a_sympy_calculo(nodo.der, simbolos, sp)
    if nodo.op == "+":
        return izquierda + derecha
    if nodo.op == "-":
        return izquierda - derecha
    if nodo.op == "*":
        return izquierda * derecha
    if nodo.op == "/":
        if derecha == 0:
            raise ErrorMatematico("No se puede dividir entre cero.")
        return izquierda / derecha
    if nodo.op == "^":
        if izquierda == 0 and derecha == 0:
            raise ErrorMatematico("0 elevado a 0 no está definido.")
        return sp.Pow(izquierda, derecha)
    raise ErrorMatematico("No reconozco ese operador en la expresión de cálculo.")


def _extraer(texto: str, operacion: str, variable_solicitada: str | None = None):
    if not isinstance(texto, str) or not texto.strip():
        raise ErrorDeEntrada(f"Escribe una expresión después de «{operacion}».")
    fuente = texto.strip()
    prefijo = re.match(r"^(?:derivar|derivada|diferenciar|integrar|integral)\b\s*", fuente, re.IGNORECASE)
    if prefijo:
        fuente = fuente[prefijo.end():]
    variable = variable_solicitada
    if variable is not None and (len(variable) != 1 or not variable.isalpha()):
        raise ErrorDeEntrada("Indica una sola letra como variable, por ejemplo «x».")
    m = re.search(r"\s+(?:con\s+)?respecto\s+(?:a|de)\s+([A-Za-z])\s*$", fuente, re.IGNORECASE)
    if m:
        variable_en_texto = m.group(1)
        if variable is not None and variable != variable_en_texto:
            raise ErrorDeEntrada(f"La variable indicada ({variable}) no coincide con la del ejercicio ({variable_en_texto}).")
        variable = variable_en_texto
        fuente = fuente[:m.start()].strip()
    elif operacion == "integrar":
        m = re.search(r"\s+d([A-Za-z])\s*$", fuente)
        if m:
            variable_en_texto = m.group(1)
            if variable is not None and variable != variable_en_texto:
                raise ErrorDeEntrada(f"La variable indicada ({variable}) no coincide con la del ejercicio ({variable_en_texto}).")
            variable = variable_en_texto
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


def _detalle(numero, regla, explicacion, motivo, texto, latex) -> Paso:
    """Paso con una igualdad intermedia que no se simplifica al dibujarla."""
    return Paso(numero, regla, explicacion, motivo, "", texto, texto, latex)


def _detalles_derivada(expr, x, sp):
    """Expone los factores y las funciones interiores antes de derivarlos."""
    for nodo in sp.preorder_traversal(expr):
        if not isinstance(nodo, sp.Expr) or not nodo.has(x):
            continue
        if nodo.is_Mul:
            factores = [a for a in nodo.args if a.has(x)]
            if len(factores) >= 2 and not (len(factores) == 2 and any(
                    a.is_Pow and a.exp.is_negative for a in factores)):
                u, v = factores[0], sp.Mul(*factores[1:])
                constante = sp.Mul(*(a for a in nodo.args if not a.has(x)))
                latex = (rf"u={sp.latex(u)},\quad v={sp.latex(v)},\quad "
                         rf"u'={sp.latex(sp.diff(u, x))},\quad v'={sp.latex(sp.diff(v, x))}"
                         + r"\qquad (uv)'=u'v+uv'")
                motivo = "Derivamos cada factor por turno y sumamos ambos productos."
                if constante != 1:
                    motivo += f" El factor constante {_texto(constante)} se conserva."
                yield ("producto_detalle", "Identificamos los factores u y v y calculamos sus derivadas.",
                       motivo, f"u={_texto(u)}, v={_texto(v)}", latex)
        interior = None
        exterior = None
        t = sp.Dummy("u")
        if nodo.is_Pow and not nodo.exp.has(x) and nodo.base != x and nodo.base.has(x):
            interior, exterior = nodo.base, t ** nodo.exp
        elif nodo.is_Function and len(nodo.args) == 1 and nodo.args[0] != x:
            interior = nodo.args[0]
            exterior = nodo.func(t)
        if interior is not None:
            derivada_exterior = sp.diff(exterior, t)
            latex = (rf"u={sp.latex(interior)},\quad \frac{{du}}{{d{sp.latex(x)}}}="
                     rf"{sp.latex(sp.diff(interior, x))},\quad "
                     rf"\frac{{d}}{{du}}\left({sp.latex(exterior)}\right)={sp.latex(derivada_exterior)}"
                     + rf"\qquad \frac{{d}}{{d{sp.latex(x)}}}\left({sp.latex(nodo)}\right)="
                     rf"\left({sp.latex(derivada_exterior.subs(t, interior))}\right)"
                     rf"\left({sp.latex(sp.diff(interior, x))}\right)")
            yield ("cadena_detalle", "Identificamos la función interior y derivamos también la exterior.",
                   "Multiplicamos la derivada exterior por la derivada de la función interior.",
                   f"u={_texto(interior)}", latex)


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


def resolver_derivada(texto: str, variable: str | None = None) -> Solucion:
    import sympy as sp
    fuente, expr, x = _extraer(texto, "derivar", variable)
    resultado = sp.simplify(sp.diff(expr, x))
    terminos = list(sp.Add.make_args(expr)) if expr.is_Add else [expr]
    pasos = []
    acumulado = sp.S.Zero
    for termino in terminos:
        regla, explicacion, motivo = _regla_derivada(termino, x, sp)
        for detalle in _detalles_derivada(termino, x, sp):
            pasos.append(_detalle(len(pasos) + 1, *detalle))
        derivada = sp.diff(termino, x)
        acumulado = sp.simplify(acumulado + derivada)
        pasos.append(_paso(len(pasos) + 1, regla, explicacion, motivo, f"d({_texto(termino)})/d{ x }",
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
        pasos.append((mensaje[0], mensaje[1], mensaje[2], operacion, variable, regla))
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
    if tipo == "URule" and len(pasos) < maximo:
        pasos.append(("volver_sustitucion", "Volvemos a la variable original.",
                      "Reemplazamos u por la expresión que habíamos elegido.",
                      regla.integrand, regla.variable, regla))


def resolver_integral(texto: str, variable: str | None = None) -> Solucion:
    import sympy as sp
    from sympy.integrals.manualintegrate import integral_steps, manualintegrate

    fuente, expr, x = _extraer(texto, "integrar", variable)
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
                       "La primitiva se confirma derivando el resultado.", expr, x, None))
    pasos = []
    for tipo, explicacion, motivo, integrando, variable_regla, regla_actual in reglas:
        integrando = integrando if integrando is not None else expr
        variable_regla = variable_regla if variable_regla is not None else x
        if tipo == "sustitucion":
            u, u_var = regla_actual.u_func, regla_actual.u_var
            diferencial = sp.diff(u, variable_regla)
            transformado = regla_actual.substep.integrand
            latex = (rf"u={sp.latex(u)},\quad \frac{{du}}{{d{sp.latex(variable_regla)}}}={sp.latex(diferencial)}"
                     rf"\qquad \int {sp.latex(integrando)}\,d{sp.latex(variable_regla)}="
                     rf"\int {sp.latex(transformado)}\,d{sp.latex(u_var)}")
            pasos.append(_detalle(len(pasos) + 1, "sustitucion_detalle",
                                  "Calculamos el diferencial y reescribimos la integral en u.",
                                  "El cambio de variable incluye los factores constantes del diferencial.",
                                  f"u={_texto(u)}, du/d{variable_regla}={_texto(diferencial)}", latex))
            continue
        elif tipo == "volver_sustitucion":
            u, u_var = regla_actual.u_func, regla_actual.u_var
            primitiva_u = manualintegrate(regla_actual.substep.integrand, u_var)
            vuelta = primitiva_u.subs(u_var, u)
            latex = (rf"\left[{sp.latex(primitiva_u)}\right]_{{{sp.latex(u_var)}={sp.latex(u)}}}"
                     rf"={sp.latex(vuelta)}")
            pasos.append(_detalle(len(pasos) + 1, tipo, explicacion, motivo, _texto(vuelta), latex))
            continue
        elif tipo == "por_partes":
            u, dv = regla_actual.u, regla_actual.dv
            v = manualintegrate(dv, variable_regla)
            du = sp.diff(u, variable_regla)
            latex = (rf"u={sp.latex(u)},\quad dv={sp.latex(dv)}\,d{sp.latex(variable_regla)},\quad "
                     rf"du={sp.latex(du)}\,d{sp.latex(variable_regla)},\quad v={sp.latex(v)}"
                     + r"\qquad \int u\,dv=uv-\int v\,du")
            pasos.append(_detalle(len(pasos) + 1, "partes_detalle", "Elegimos u y dv y calculamos du y v.",
                                  "Sustituimos estos elementos en la fórmula de integración por partes.",
                                  f"u={_texto(u)}, v={_texto(v)}", latex))
        parcial = manualintegrate(integrando, variable_regla)
        pasos.append(_paso(len(pasos) + 1, tipo, explicacion, motivo, f"∫ {_texto(integrando)} d{variable_regla}",
                           parcial, parcial, sp))
    pasos.append(_paso(len(pasos) + 1, "comprobar", "Derivamos la primitiva para comprobar que devuelve el integrando.",
                       "La derivación es la operación inversa de integrar.", f"d({_texto(primitiva)})/d{x}",
                       sp.diff(primitiva, x), primitiva, sp))
    return Solucion(tipo="integral", entrada=texto, expresion_inicial=f"∫ {_texto(expr)} d{x}",
                    latex_inicial=rf"\int {sp.latex(expr)}\,d{sp.latex(x)}", pasos=pasos,
                    resultado=texto_primitiva, resultado_latex=latex_primitiva,
                    nota=f"Comprobación: la derivada de la primitiva es {_texto(expr)}.")

