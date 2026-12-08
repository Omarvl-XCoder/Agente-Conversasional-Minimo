"""
SCRUM-46, SCRUM-47 & SCRUM-53: Orquestacion multiagente con LangGraph,
estado compartido, aristas condicionales y trazabilidad en logs.
"""
from functools import lru_cache
import logging
import os
from typing import List, Literal, Optional, TypedDict

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

from herramientas_agente import (
    tool_analizar_pln,
    tool_clasificar_intencion,
    tool_consultar_rag,
    tool_evaluar_sbr,
)

load_dotenv()

# Configurar logger con salida a consola y archivo fisico (SCRUM-53)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("ejecucion_agente.log", encoding="utf-8"),
    ],
    force=True,
)
logger = logging.getLogger("AgenteFlotilla.LangGraph")


# 1. ESTADO COMPARTIDO DEL GRAFO (SCRUM-46)
class EstadoMultiagente(TypedDict, total=False):
    mensaje_usuario: str
    historial: List[dict]
    intencion: str
    confianza: float
    analisis_pln: Optional[str]
    resultado_sbr: Optional[dict]
    contexto_rag: Optional[str]
    borrador_respuesta: str
    respuesta_final: str
    ruta_ejecutada: List[str]


# 2. NODOS DE AGENTES ESPECIALIZADOS (SCRUM-47)
def agente_planificador(state: EstadoMultiagente) -> dict:
    """Clasifica la intencion con Bayes para decidir la ruta del grafo."""
    logger.info("[NODO:PLANIFICADOR] Evaluando mensaje: '%s'", state["mensaje_usuario"])
    res = tool_clasificar_intencion.invoke({"mensaje": state["mensaje_usuario"]})

    if res["ok"] and res["resultado"]:
        intencion = res["resultado"].get("intencion", "incierto")
        confianza = res["resultado"].get("confianza", 0.0)
    else:
        intencion = "incierto"
        confianza = 0.0

    logger.info("[NODO:PLANIFICADOR] Intencion='%s' (confianza=%.3f)", intencion, confianza)
    return {
        "intencion": intencion,
        "confianza": confianza,
        "ruta_ejecutada": state.get("ruta_ejecutada", []) + ["agente_planificador"],
    }


def agente_herramientas(state: EstadoMultiagente) -> dict:
    """Ejecuta PLN y Motor de Reglas (SBR) para alertas operativas de flotilla."""
    logger.info("[NODO:HERRAMIENTAS] Invocando PLN y SBR...")
    res_pln = tool_analizar_pln.invoke({"texto_usuario": state["mensaje_usuario"]})
    res_sbr = tool_evaluar_sbr.invoke({"datos_alerta": state["mensaje_usuario"]})

    pln_out = res_pln["resultado"] if res_pln["ok"] else res_pln["error"]
    sbr_out = res_sbr["resultado"] if res_sbr["ok"] else {"error": res_sbr["error"]}

    logger.info("[NODO:HERRAMIENTAS] Reglas activadas: %s", sbr_out.get("reglas_activadas", []))
    return {
        "analisis_pln": str(pln_out),
        "resultado_sbr": sbr_out,
        "ruta_ejecutada": state["ruta_ejecutada"] + ["agente_herramientas"],
    }


def agente_rag(state: EstadoMultiagente) -> dict:
    """Recupera fragmentos relevantes desde la base vectorial en Supabase."""
    logger.info("[NODO:RAG] Consultando base vectorial en Supabase...")
    res_rag = tool_consultar_rag.invoke({"consulta": state["mensaje_usuario"]})

    if res_rag["ok"] and res_rag["resultado"]:
        fragmentos = [
            f"- {doc.page_content[:250]}..." if hasattr(doc, "page_content") else str(doc)
            for doc in res_rag["resultado"][:2]
        ]
        contexto = "\n".join(fragmentos)
    else:
        contexto = "Sin contexto adicional recuperado."

    logger.info("[NODO:RAG] Contexto recuperado (%d caracteres)", len(contexto))
    return {
        "contexto_rag": contexto,
        "ruta_ejecutada": state["ruta_ejecutada"] + ["agente_rag"],
    }


def agente_sintetizador(state: EstadoMultiagente) -> dict:
    """Genera el borrador de respuesta integrando SBR, PLN, RAG e historial mediante Groq."""
    logger.info("[NODO:SINTETIZADOR] Generando borrador con LLM...")
    directivas = (state.get("resultado_sbr") or {}).get("directivas_negocio", [])
    historial_items = state.get("historial") or []
    historial_txt = "\n".join(
        f"{m.get('rol', 'usuario')}: {m.get('contenido', '')}"
        for m in historial_items[-6:]
    ) or "Sin historial previo."

    prompt = (
        "Eres el asistente oficial de monitoreo de fatiga y flotillas (AgenteP).\n"
        f"Historial reciente:\n{historial_txt}\n\n"
        f"Mensaje del usuario: {state['mensaje_usuario']}\n"
        f"Intencion: {state['intencion']}\n"
        f"Analisis PLN: {state.get('analisis_pln') or 'N/A'}\n"
        f"Directivas SBR obligatorias: {directivas}\n"
        f"Contexto RAG:\n{state.get('contexto_rag') or 'N/A'}\n\n"
        "Responde de forma clara, breve y operativa en español (piensa que el conductor puede escucharte en voz alta)."
    )

    try:
        llm = ChatGroq(
            groq_api_key=os.getenv("API_KEY_GROQ") or os.getenv("GROQ_API_KEY"),
            model_name=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
            temperature=0.2,
            max_tokens=400,
        )
        borrador = llm.invoke(prompt).content
    except Exception as exc:
        logger.warning("[NODO:SINTETIZADOR] Fallback local por error LLM: %s", exc)
        borrador = (
            f"Atencion operativa ({state['intencion']}). "
            f"Directivas: {'; '.join(directivas) if directivas else 'Consultar protocolo general.'}"
        )

    return {
        "borrador_respuesta": borrador,
        "ruta_ejecutada": state["ruta_ejecutada"] + ["agente_sintetizador"],
    }


def agente_validador(state: EstadoMultiagente) -> dict:
    """Verifica que las directivas criticas de seguridad esten presentes antes de responder."""
    logger.info("[NODO:VALIDADOR] Validando coherencia y seguridad de la respuesta...")
    respuesta = state["borrador_respuesta"]
    reglas = (state.get("resultado_sbr") or {}).get("reglas_activadas", [])

    if "R1_EMERGENCIA_FATIGA" in reglas and "detener" not in respuesta.lower():
        respuesta += "\n\n[VALIDACION SEGURIDAD]: Prioridad alta — detenga el vehiculo en una zona segura."

    logger.info(
        "[NODO:VALIDADOR] Respuesta aprobada. Ruta total: %s",
        " -> ".join(state["ruta_ejecutada"] + ["agente_validador"]),
    )
    return {
        "respuesta_final": respuesta,
        "ruta_ejecutada": state["ruta_ejecutada"] + ["agente_validador"],
    }


def agente_salida_rapida(state: EstadoMultiagente) -> dict:
    """Atiende rutas de salida temprana (incierto o fuera_de_dominio) sin gastar LLM."""
    logger.info("[NODO:SALIDA_RAPIDA] Atendiendo intencion '%s'", state["intencion"])
    if state["intencion"] == "fuera_de_dominio":
        msg = "Esta consulta esta fuera de mi dominio. Solo atiendo monitoreo de flotillas, fatiga al conducir y protocolos operativos."
    else:
        msg = "No logre identificar con claridad tu solicitud. ¿Podrias indicar si reportas una alerta de unidad o consultas informacion sobre fatiga?"

    return {
        "respuesta_final": msg,
        "ruta_ejecutada": state["ruta_ejecutada"] + ["agente_salida_rapida"],
    }


# 3. ARISTA CONDICIONAL DE ENRUTAMIENTO
def enrutar_por_intencion(
    state: EstadoMultiagente,
) -> Literal["agente_herramientas", "agente_rag", "agente_salida_rapida"]:
    intencion = state["intencion"]
    if intencion == "alerta_flotilla":
        return "agente_herramientas"
    if intencion == "info_fatiga":
        return "agente_rag"
    return "agente_salida_rapida"


@lru_cache(maxsize=128)
def consultar_grafo_con_cache(mensaje: str) -> dict:
    return grafo_agente.invoke({"mensaje_usuario": mensaje, "historial": [], "ruta_ejecutada": []})


# 4. CONSTRUCCION Y COMPILACION DEL GRAFO
def construir_grafo():
    builder = StateGraph(EstadoMultiagente)

    builder.add_node("agente_planificador", agente_planificador)
    builder.add_node("agente_herramientas", agente_herramientas)
    builder.add_node("agente_rag", agente_rag)
    builder.add_node("agente_sintetizador", agente_sintetizador)
    builder.add_node("agente_validador", agente_validador)
    builder.add_node("agente_salida_rapida", agente_salida_rapida)

    builder.add_edge(START, "agente_planificador")
    builder.add_conditional_edges(
        "agente_planificador",
        enrutar_por_intencion,
        {
            "agente_herramientas": "agente_herramientas",
            "agente_rag": "agente_rag",
            "agente_salida_rapida": "agente_salida_rapida",
        },
    )
    builder.add_edge("agente_herramientas", "agente_rag")
    builder.add_edge("agente_rag", "agente_sintetizador")
    builder.add_edge("agente_sintetizador", "agente_validador")
    builder.add_edge("agente_validador", END)
    builder.add_edge("agente_salida_rapida", END)

    return builder.compile()


grafo_agente = construir_grafo()


if __name__ == "__main__":
    pruebas = [
        "La unidad 5 tiene alerta de parpadeo y el conductor tiene sueño tras 6 horas manejando",
        "¿Qué es la somnolencia al conducir?",
        "Dame una receta de pizza",
    ]
    for i, msg in enumerate(pruebas, 1):
        print(f"\n================ PRUEBA {i} ================")
        estado_final = grafo_agente.invoke({"mensaje_usuario": msg, "historial": [], "ruta_ejecutada": []})
        print("Ruta ejecutada:", " -> ".join(estado_final["ruta_ejecutada"]))
        print("Respuesta final:\n", estado_final["respuesta_final"])