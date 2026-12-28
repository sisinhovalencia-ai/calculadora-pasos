"""Integrales definidas propias, límites reales y derivadas de orden superior."""

from dataclasses import replace
import re

from .calculo import (_detalles_derivada, _detalle, _extraer, _leer_expresion,
                      _paso, _regla_derivada, _texto, resolver_integral)
from .errores import ErrorDeEntrada, ErrorMatematico
from .pasos import Solucion


def _punto(texto, sp, permitir_infinito=False):
    texto = texto.strip()
    if permitir_infinito and texto.lower() in ("infinito", "+infinito", "∞", "+∞"):
        return sp.oo
    if permitir_infinito and texto.lower() in ("-infinito", "−infinito", "-∞", "−∞"):
        return -sp.oo
    valor = _leer_expresion(texto, {})
    if valor.free_symbols or valor.is_real is not True or valor.is_finite is not True:
        raise ErrorDeEntrada("Escribe un valor real numérico para el extremo o punto.")
    return valor


def resolver_derivada_orden(texto):
    import sympy as sp
    m = re.fullmatch(r"\s*(?:derivar|derivada|diferenciar)\s+(\d+)\s+veces\s+(.+)", texto, re.I)
    if not m:
        raise ErrorDeEntrada("Escribe «derivar 3 veces x^4 respecto a x».")
    orden = int(m.group(1))
    if not 1 <= orden <= 6:
        raise ErrorDeEntrada("El orden de derivación debe estar entre 1 y 6.")
    _, expr, x = _extraer(m.group(2), "derivar")
    actual = expr
    pasos = []
    for n in range(1, orden+1):
        for detalle in _detalles_derivada(actual, x, sp):
            pasos.append(_detalle(len(pasos)+1, *detalle))
        regla, explicacion, motivo = _regla_derivada(actual, x, sp)
        siguiente = sp.simplify(sp.diff(actual, x))
        pasos.append(_paso(len(pasos)+1, regla, f"Derivada de orden {n}. {explicacion}", motivo,
                           f"orden {n}", siguiente, siguiente, sp))
        actual = siguiente
    if sp.simplify(actual-sp.diff(expr, x, orden)) != 0:
        raise ErrorMatematico("No se pudo comprobar la derivada de orden superior.")
    return Solucion("derivada", texto, f"d^{orden}({_texto(expr)})/d{x}^{orden}",
                    rf"\frac{{d^{{{orden}}}}}{{d{sp.latex(x)}^{{{orden}}}}}\left({sp.latex(expr)}\right)",
                    pasos, _texto(actual), sp.latex(actual), nota="Derivada comprobada simbólicamente.")


def resolver_integral_definida(texto):
    import sympy as sp
    from sympy.calculus.util import continuous_domain
    from sympy.integrals.manualintegrate import manualintegrate

    m = re.fullmatch(r"\s*(?:integrar|integral)\s+de\s+(.+?)\s+a\s+(.+?)\s*:\s*(.+)", texto, re.I)
    if not m:
        raise ErrorDeEntrada("Escribe «integrar de 0 a 1: x^2 dx».")
    a, b = (_punto(s, sp) for s in m.groups()[:2])
    cuerpo = m.group(3)
    _, expr, x = _extraer(cuerpo, "integrar")
    intervalo = sp.Interval(min(a, b), max(a, b))
    try:
        dominio = continuous_domain(expr, x, sp.S.Reals)
        if not intervalo.is_subset(dominio):
            raise ErrorMatematico("La integral cruza una discontinuidad. Por ahora se admiten integrales propias continuas.")
    except NotImplementedError as exc:
        raise ErrorMatematico("No se pudo comprobar la continuidad en el intervalo.") from exc
    sol = resolver_integral(cuerpo, str(x))
    primitiva = manualintegrate(expr, x)
    superior, inferior = (sp.simplify(primitiva.subs(x, t)) for t in (b, a))
    resultado = sp.simplify(superior-inferior)
    pasos = list(sol.pasos)
    latex = (rf"\left[{sp.latex(primitiva)}\right]_{{{sp.latex(a)}}}^{{{sp.latex(b)}}}"
             rf"=\left({sp.latex(superior)}\right)-\left({sp.latex(inferior)}\right)={sp.latex(resultado)}")
    pasos.append(_detalle(len(pasos)+1, "teorema_fundamental",
                          "Evaluamos la primitiva en el extremo superior y restamos su valor en el inferior.",
                          "El teorema fundamental del cálculo da el valor de la integral definida.",
                          _texto(resultado), latex))
    return Solucion("integral_definida", texto, texto,
                    rf"\int_{{{sp.latex(a)}}}^{{{sp.latex(b)}}}{sp.latex(expr)}\,d{sp.latex(x)}",
                    pasos, _texto(resultado), sp.latex(resultado))


def resolver_limite(texto):
    import sympy as sp
    from sympy.calculus.accumulationbounds import AccumulationBounds

    m = re.fullmatch(r"\s*l[ií]mite\s+(.+?)\s+cuando\s+([A-Za-z])\s+tiende\s+a\s+(.+?)(?:\s+por\s+(izquierda|derecha))?\s*", texto, re.I)
    if not m:
        raise ErrorDeEntrada("Escribe «limite (x^2-1)/(x-1) cuando x tiende a 1».")
    fuente, letra, destino, lado = m.groups()
    expr = _leer_expresion(fuente, {})
    x = sp.Symbol(letra)
    if expr.free_symbols - {x}:
        raise ErrorDeEntrada("Usa solo la variable indicada en el límite.")
    punto = _punto(destino, sp, permitir_infinito=True)
    if punto in (sp.oo, -sp.oo) and lado:
        raise ErrorDeEntrada("No indiques izquierda o derecha para un límite en infinito.")
    pasos = []
    simplificada = sp.cancel(expr) if expr.is_rational_function(x) else expr
    if simplificada != expr:
        pasos.append(_detalle(1, "simplificar_limite", "Simplificamos la expresión cerca del punto.",
                              "La igualdad se mantiene donde la expresión original está definida.",
                              _texto(simplificada), rf"{sp.latex(expr)}={sp.latex(simplificada)}"))
    if punto in (sp.oo, -sp.oo):
        direcciones = ["+" if punto == sp.oo else "-"]
    else:
        direcciones = ["-"] if lado == "izquierda" else ["+"] if lado == "derecha" else ["-", "+"]
    valores = []
    try:
        for direccion in direcciones:
            valor = sp.limit(simplificada, x, punto, dir=direccion)
            valores.append(valor)
            marca = "" if punto in (sp.oo, -sp.oo) else ("^-" if direccion == "-" else "^+")
            pasos.append(_detalle(len(pasos)+1, "limite_lateral" if marca else "limite_infinito",
                                  "Calculamos el límite lateral." if marca else "Calculamos el límite en infinito.",
                                  "Los límites laterales deben coincidir para que exista el límite bilateral.",
                                  str(valor), rf"\lim_{{{sp.latex(x)}\to {sp.latex(punto)}{marca}}}{sp.latex(simplificada)}={sp.latex(valor)}"))
    except (NotImplementedError, ValueError, RecursionError) as exc:
        raise ErrorMatematico("No se pudo calcular este límite simbólicamente.") from exc
    existe = all(v == valores[0] and not isinstance(v, AccumulationBounds) and v != sp.nan for v in valores)
    resultado = str(valores[0]) if existe else "No existe"
    latex = sp.latex(valores[0]) if existe else r"\text{No existe}"
    pasos.append(_detalle(len(pasos)+1, "concluir_limite", "Comparamos los límites obtenidos.",
                          "Si los límites laterales difieren, el límite bilateral no existe.",
                          resultado, latex))
    return Solucion("limite", texto, texto, rf"\lim_{{{sp.latex(x)}\to {sp.latex(punto)}}}{sp.latex(expr)}",
                    pasos, resultado, latex)
