"""
SCRUM-51 & SCRUM-52: Consolidacion de herramientas (@tool) para el grafo
multiagente con manejo de errores, timeouts y reintentos.
"""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
import logging
import time
from typing import Any, Callable

from langchain_core.tools import tool

from herramienta_bayes import clasificar_intencion as _bayes_tool
from logic import herramienta_analisis_pln as _pln_tool

# Ajusta los nombres de funcion si en tu motor_sbr.py o rag/retriever.py se llaman distinto
import motor_sbr
from rag import retriever as rag_retriever

logger = logging.getLogger("AgenteFlotilla.Tools")


def ejecutar_con_resiliencia(
    nombre_tool: str,
    funcion: Callable[..., Any],
    *args,
    reintentos: int = 3,
    timeout_seg: float = 10.0,
    backoff_base: float = 1.0,
    **kwargs,
) -> dict:
    """Ejecuta una funcion con timeout, reintentos y respuesta estructurada ante fallos."""
    ultimo_error = None

    for intento in range(1, reintentos + 1):
        try:
            logger.info(
                f"[TOOL:{nombre_tool}] Intento {intento}/{reintentos} (timeout={timeout_seg}s)"
            )
            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(funcion, *args, **kwargs)
                resultado = futuro.result(timeout=timeout_seg)

            logger.info(f"[TOOL:{nombre_tool}] Exito en intento {intento}")
            return {"ok": True, "tool": nombre_tool, "resultado": resultado, "error": None}

        except FuturesTimeoutError:
            ultimo_error = f"Timeout excedido ({timeout_seg}s)"
            logger.warning(f"[TOOL:{nombre_tool}] {ultimo_error} en intento {intento}")
        except Exception as exc:
            ultimo_error = f"{type(exc).__name__}: {exc}"
            logger.warning(f"[TOOL:{nombre_tool}] Error en intento {intento}: {ultimo_error}")

        if intento < reintentos:
            espera = backoff_base * (2 ** (intento - 1))
            time.sleep(espera)

    logger.error(f"[TOOL:{nombre_tool}] Fallo definitivo tras {reintentos} intentos: {ultimo_error}")
    return {
        "ok": False,
        "tool": nombre_tool,
        "resultado": None,
        "error": f"No se pudo completar {nombre_tool}: {ultimo_error}",
    }


@tool
def tool_clasificar_intencion(mensaje: str) -> dict:
    """Clasifica la intencion del usuario con Naive Bayes (info_fatiga, alerta_flotilla, fuera_de_dominio, incierto)."""
    return ejecutar_con_resiliencia(
        "clasificar_intencion",
        _bayes_tool.invoke,
        {"mensaje": mensaje},
        reintentos=2,
        timeout_seg=5.0,
    )


@tool
def tool_analizar_pln(texto_usuario: str) -> dict:
    """Extrae correos, sentimiento y palabras clave de negocio/quejas del mensaje del usuario."""
    return ejecutar_con_resiliencia(
        "herramienta_analisis_pln",
        _pln_tool.invoke,
        {"texto_usuario": texto_usuario},
        reintentos=2,
        timeout_seg=5.0,
    )


@tool
def tool_consultar_rag(consulta: str) -> dict:
    """Busca contexto tecnico y politicas de fatiga en la base vectorial de Supabase (RAG)."""
    def _buscar(q: str):
        # Detecta automaticamente la funcion disponible en rag/retriever.py
        if hasattr(rag_retriever, "buscar_contexto"):
            return rag_retriever.buscar_contexto(q)
        if hasattr(rag_retriever, "recuperar_documentos"):
            return rag_retriever.recuperar_documentos(q)
        if hasattr(rag_retriever, "SupabaseRetriever"):
            return rag_retriever.SupabaseRetriever().invoke(q)
        raise AttributeError("No se encontro funcion de busqueda compatible en rag/retriever.py")

    return ejecutar_con_resiliencia(
        "consultar_rag",
        _buscar,
        consulta,
        reintentos=3,
        timeout_seg=12.0,
        backoff_base=1.5,
    )


@tool
def tool_evaluar_sbr(datos_alerta: str) -> dict:
    """Evalua reglas deterministas de negocio del Sistema Basado en Reglas (SBR) para alertas de fatiga."""
    return ejecutar_con_resiliencia(
        "evaluar_sbr",
        motor_sbr.motor_reglas.inferir,
        datos_alerta,
        reintentos=2,
        timeout_seg=5.0,
    

    )


# Lista unificada lista para inyectar en LangGraph (Bloque 3)
HERRAMIENTAS_MULTIAGENTE = [
    tool_clasificar_intencion,
    tool_analizar_pln,
    tool_consultar_rag,
    tool_evaluar_sbr,
]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    print("\n--- Prueba de herramientas consolidadas (SCRUM-51 & SCRUM-52) ---")
    print("1. Bayes:", tool_clasificar_intencion.invoke({"mensaje": "La unidad 5 tiene alerta de parpadeo"}))
    print("2. PLN:  ", tool_analizar_pln.invoke({"texto_usuario": "Tengo un problema urgente, escriban a ops@flotilla.mx"}))
    print("3. SBR:  ", tool_evaluar_sbr.invoke({"datos_alerta": "El conductor tiene mucho sueño y fatiga tras 6 horas manejando"}))
    print("4. RAG:  ", tool_consultar_rag.invoke({"consulta": "¿Qué es la fatiga al conducir?"}))