"""División de polinomios y ecuaciones racionales o radicales."""

import re

from .arbol import BinOp, Cociente, Neg, Paren, Raiz, hijos
from .calculo import _a_sympy_calculo, _leer_expresion, _texto
from .errores import ErrorDeEntrada, ErrorMatematico
from .parser import parsear
from .pasos import Paso, Solucion


def _paso(numero, regla, explicacion, motivo, expresion, latex):
    return Paso(numero, regla, explicacion, motivo, "", "", expresion, latex)


def _variable_unica(expresiones, sp):
    letras = set().union(*(e.free_symbols for e in expresiones))
    if len(letras) != 1:
        raise ErrorDeEntrada("Usa una sola variable en este ejercicio.")
    return next(iter(letras))


def resolver_division(texto):
    import sympy as sp

    m = re.fullmatch(r"\s*(dividir|ruffini)\s+(.+?)\s+entre\s+(.+)\s*", texto, re.I)
    if not m:
        raise ErrorDeEntrada("Escribe «dividir (x^3 - 1) entre (x - 1)» o «ruffini … entre …».")
    metodo, dividendo, divisor = m.groups()
    a, b = (_leer_expresion(s, {}) for s in (dividendo, divisor))
    x = _variable_unica((a, b), sp)
    try:
        p, d = sp.Poly(a, x, domain=sp.QQ), sp.Poly(b, x, domain=sp.QQ)
    except (sp.PolynomialError, sp.CoercionFailed) as exc:
        raise ErrorDeEntrada("El dividendo y el divisor deben ser polinomios con coeficientes racionales.") from exc
    if d.is_zero:
        raise ErrorMatematico("No se puede dividir entre el polinomio cero.")
    if p.degree() > 12 or d.degree() > 12:
        raise ErrorDeEntrada("Usa polinomios de grado 12 o menor.")
    if d.degree() < 1:
        raise ErrorDeEntrada("Usa un divisor de grado al menos uno.")
    pasos = []
    if metodo.lower() == "ruffini":
        if d.degree() != 1 or d.LC() != 1:
            raise ErrorDeEntrada("Ruffini requiere un divisor mónico de la forma x − a.")
        raiz = -d.TC()
        coef = p.all_coeffs()
        acumulados = []
        for c in coef:
            acumulados.append(c if not acumulados else c + raiz * acumulados[-1])
        pasos.append(_paso(1, "ruffini", "Igualamos el divisor a cero y obtenemos el número de Ruffini.",
                           "En la división sintética usamos la raíz del divisor.",
                           f"{_texto(b)} = 0", rf"{sp.latex(b)}=0,\quad {sp.latex(x)}={sp.latex(raiz)}"))
        for i, c in enumerate(acumulados):
            formula = (sp.latex(c) if i == 0 else
                       rf"{sp.latex(coef[i])}+\left({sp.latex(raiz)}\right)\left({sp.latex(acumulados[i-1])}\right)={sp.latex(c)}")
            pasos.append(_paso(len(pasos)+1, "coeficiente_ruffini",
                               "Bajamos el primer coeficiente." if i == 0 else "Multiplicamos por la raíz y sumamos el siguiente coeficiente.",
                               "El último número es el resto y los anteriores son los coeficientes del cociente.",
                               str(c), formula))
        q = sp.Poly.from_list(acumulados[:-1] or [0], x, domain=sp.QQ)
        r = sp.Poly(acumulados[-1], x, domain=sp.QQ)
    else:
        restante = p
        q = sp.Poly(0, x, domain=sp.QQ)
        while not restante.is_zero and restante.degree() >= d.degree():
            termino = sp.Poly(restante.LC() / d.LC() * x**(restante.degree()-d.degree()), x, domain=sp.QQ)
            producto = termino * d
            nuevo = restante - producto
            q += termino
            latex = (rf"{sp.latex(termino.as_expr())}\cdot\left({sp.latex(b)}\right)={sp.latex(producto.as_expr())}"
                     rf"\qquad \left({sp.latex(restante.as_expr())}\right)-\left({sp.latex(producto.as_expr())}\right)={sp.latex(nuevo.as_expr())}")
            pasos.append(_paso(len(pasos)+1, "division_larga",
                               "Dividimos los términos principales, multiplicamos por el divisor y restamos.",
                               "La resta reduce el grado del resto en cada vuelta.",
                               _texto(nuevo.as_expr()), latex))
            restante = nuevo
        r = restante
    if p != q*d+r:
        raise ErrorMatematico("No se pudo verificar la división.")
    pasos.append(_paso(len(pasos)+1, "comprobar", "Comprobamos dividendo = divisor × cociente + resto.",
                       "El resto debe tener menor grado que el divisor.",
                       _texto(p.as_expr()), rf"{sp.latex(a)}=\left({sp.latex(b)}\right)\left({sp.latex(q.as_expr())}\right)+\left({sp.latex(r.as_expr())}\right)"))
    return Solucion("division_polinomios", texto, f"({_texto(a)}) ÷ ({_texto(b)})",
                    rf"\frac{{{sp.latex(a)}}}{{{sp.latex(b)}}}", pasos,
                    f"Cociente: {_texto(q.as_expr())}; resto: {_texto(r.as_expr())}",
                    rf"Q={sp.latex(q.as_expr())},\quad R={sp.latex(r.as_expr())}")


def _condiciones(nodo, sp):
    """Conserva denominadores aunque SymPy cancele factores al simplificar."""
    condiciones = []
    if isinstance(nodo, Cociente):
        condiciones.append(("denominador", _a_sympy_calculo(nodo.den, {}, sp)))
    elif isinstance(nodo, BinOp) and nodo.op == "/":
        condiciones.append(("denominador", _a_sympy_calculo(nodo.der, {}, sp)))
    elif isinstance(nodo, Raiz) and nodo.indice % 2 == 0:
        condiciones.append(("raiz", _a_sympy_calculo(nodo.hijo, {}, sp)))
    elif isinstance(nodo, Raiz):
        condiciones.append(("raiz_impar", _a_sympy_calculo(nodo.hijo, {}, sp)))
    elif isinstance(nodo, BinOp) and nodo.op == "^":
        exponente = _a_sympy_calculo(nodo.der, {}, sp)
        if exponente.is_Rational and exponente < 0:
            condiciones.append(("denominador", _a_sympy_calculo(nodo.izq, {}, sp)))
        if exponente.is_Rational and exponente.q > 1 and exponente.q % 2 == 0:
            condiciones.append(("raiz", _a_sympy_calculo(nodo.izq, {}, sp)))
        elif exponente.is_Rational and exponente.q > 1:
            condiciones.append(("raiz_impar", _a_sympy_calculo(nodo.izq, {}, sp)))
    for hijo in hijos(nodo):
        condiciones.extend(_condiciones(hijo, sp))
    return condiciones


def _expresion_ecuacion(nodo, sp, sustitucion=None):
    """Conserva raíces impares reales al comprobar candidatos negativos."""
    convertir = lambda n: _expresion_ecuacion(n, sp, sustitucion)
    if isinstance(nodo, Paren):
        return convertir(nodo.hijo)
    if isinstance(nodo, Neg):
        return -convertir(nodo.hijo)
    if isinstance(nodo, Raiz):
        base = convertir(nodo.hijo)
        if sustitucion is not None and nodo.indice % 2:
            return sp.real_root(base, nodo.indice)
        return sp.Pow(base, sp.Rational(1, nodo.indice))
    if isinstance(nodo, Cociente):
        return convertir(nodo.num) / convertir(nodo.den)
    if isinstance(nodo, BinOp):
        a, b = convertir(nodo.izq), convertir(nodo.der)
        if nodo.op == "^" and sustitucion is not None and b.is_Rational and b.q % 2:
            return sp.real_root(a**b.p, b.q)
        return {"+": lambda: a+b, "-": lambda: a-b, "*": lambda: a*b,
                "/": lambda: a/b, "^": lambda: a**b}[nodo.op]()
    expr = _a_sympy_calculo(nodo, {}, sp)
    return expr.subs(sustitucion) if sustitucion is not None else expr


def tipo_ecuacion_avanzada(texto):
    if not texto or texto.count("=") != 1:
        return None
    import sympy as sp
    try:
        arboles = [parsear(s.strip(), variables=True)[0] for s in texto.split("=")]
        condiciones = [c for a in arboles for c in _condiciones(a, sp)]
        simbolos = set().union(*(_expresion_ecuacion(a, sp).free_symbols for a in arboles),
                              *(e.free_symbols for _, e in condiciones))
        if len(simbolos) != 1:
            return None
        if any(t in ("raiz", "raiz_impar") and e.free_symbols for t, e in condiciones):
            return "radical"
        if any(t == "denominador" and e.free_symbols for t, e in condiciones):
            return "racional"
    except (ErrorDeEntrada, ErrorMatematico, ValueError):
        return None
    return None


def resolver_ecuacion_avanzada(texto, tipo):
    import sympy as sp

    lados = texto.split("=")
    if len(lados) != 2:
        raise ErrorDeEntrada("Escribe una sola igualdad.")
    arboles = [parsear(s.strip(), variables=True)[0] for s in lados]
    a, b = (_expresion_ecuacion(n, sp) for n in arboles)
    condiciones = [c for n in arboles for c in _condiciones(n, sp)]
    x = _variable_unica((a, b, *(e for _, e in condiciones)), sp)
    pasos = [_paso(1, "original", "Identificamos la ecuación original.",
                   "La comprobación final se hace en esta igualdad.", texto, rf"{sp.latex(a)}={sp.latex(b)}")]
    for clase, expr in condiciones:
        if clase == "raiz_impar" or not expr.has(x):
            continue
        signo = r"\ne 0" if clase == "denominador" else r"\ge 0"
        pasos.append(_paso(len(pasos)+1, "dominio", "Anotamos una condición de dominio.",
                           "Un denominador no puede ser cero y una raíz par requiere un radicando no negativo.",
                           _texto(expr), rf"{sp.latex(expr)}{signo}"))
    diferencia = a-b
    if tipo == "racional":
        numerador, denominador = sp.fraction(sp.together(diferencia))
        transformada = numerador
        pasos.append(_paso(len(pasos)+1, "eliminar_denominadores",
                           "Multiplicamos por el denominador común en el dominio permitido.",
                           "El numerador debe ser cero cuando el denominador no es cero.",
                           _texto(numerador), rf"{sp.latex(denominador)}\ne 0,\quad {sp.latex(numerador)}=0"))
    else:
        raices = [p for p in diferencia.atoms(sp.Pow) if p.exp.is_Rational and p.exp.p == 1 and p.exp.q > 1 and p.has(x)]
        if len(raices) != 1:
            raise ErrorMatematico("Por ahora aísla una sola raíz para resolver esta ecuación.")
        raiz = raices[0]
        coef = diferencia.coeff(raiz)
        resto = sp.expand(diferencia-coef*raiz)
        if coef == 0 or resto.has(raiz) or coef.has(raiz):
            raise ErrorMatematico("No se pudo aislar la raíz en esta ecuación.")
        opuesto = sp.simplify(-resto/coef)
        pasos.append(_paso(len(pasos)+1, "aislar_raiz", "Aislamos el término que contiene la raíz.",
                           "Elevar ambos lados elimina el índice de la raíz.",
                           _texto(opuesto), rf"{sp.latex(raiz)}={sp.latex(opuesto)}"))
        if raiz.exp.q % 2 == 0:
            pasos.append(_paso(len(pasos)+1, "dominio", "El lado opuesto debe ser no negativo.",
                               "Una raíz principal de índice par nunca es negativa en los reales.",
                               _texto(opuesto), rf"{sp.latex(opuesto)}\ge 0"))
        transformada = sp.expand(raiz.base-opuesto**raiz.exp.q)
        pasos.append(_paso(len(pasos)+1, "elevar_potencia", f"Elevamos ambos lados a la potencia {raiz.exp.q}.",
                           "La potencia elimina la raíz; después hay que comprobar los candidatos.",
                           _texto(transformada), rf"{sp.latex(raiz.base)}=\left({sp.latex(opuesto)}\right)^{{{raiz.exp.q}}}"))
    candidatos = sp.solveset(transformada, x, domain=sp.S.Reals)
    if candidatos == sp.S.Reals:
        raise ErrorMatematico("La igualdad es una identidad en su dominio. Revisa las restricciones indicadas.")
    if not isinstance(candidatos, sp.FiniteSet) and candidatos != sp.S.EmptySet:
        raise ErrorMatematico("No se pudo obtener una lista finita de soluciones reales.")
    validos = []
    for valor in candidatos:
        valores = [(t, sp.simplify(e.subs(x, valor))) for t, e in condiciones if t != "raiz_impar"]
        dominio = all(v.is_zero is False if t == "denominador" else v.is_nonnegative is True for t, v in valores)
        izquierda, derecha = (sp.simplify(_expresion_ecuacion(n, sp, {x: valor})) for n in arboles)
        if dominio and sp.simplify(izquierda-derecha) == 0:
            validos.append(valor)
        else:
            pasos.append(_paso(len(pasos)+1, "descartar", "Descartamos un candidato que no cumple la igualdad o el dominio.",
                               "Elevar potencias o eliminar denominadores puede introducir candidatos inválidos.",
                               _texto(valor), rf"{sp.latex(x)}={sp.latex(valor)}"))
    conjunto = sp.FiniteSet(*validos)
    pasos.append(_paso(len(pasos)+1, "candidatos", "Conservamos las soluciones que cumplen la ecuación original.",
                       "Sustituimos cada candidato en ambos lados y revisamos el dominio.",
                       str(conjunto), rf"{sp.latex(x)}\in {sp.latex(conjunto)}"))
    return Solucion("ecuacion_"+tipo, texto, texto, rf"{sp.latex(a)}={sp.latex(b)}", pasos,
                    str(conjunto), sp.latex(conjunto))
