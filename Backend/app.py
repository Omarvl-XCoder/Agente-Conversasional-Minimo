import asyncio
import logging
import os
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage

from grafo_multiagente import grafo_agente
from orquestador_langchain import ejecutar_agente_langchain
from herramientas_agente import (
    tool_analizar_pln,
    tool_clasificar_intencion,
    tool_consultar_rag,
    tool_evaluar_sbr,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("AgenteFlotilla.API")

# ==========================================
# 1. CREACIÓN DEL MICROSERVICIO (FastAPI)
# ==========================================
app = FastAPI(title="Agente Conversacional (LangChain + LangGraph + MCP)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 2. CONFIGURACIÓN DEL AGENTE CLÁSICO (LangChain + Groq)
# ==========================================
llm = ChatGroq(
    groq_api_key=os.getenv("API_KEY_GROQ") or os.getenv("GROQ_API_KEY"),
    model_name=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
    temperature=0.2,
    max_tokens=450,
)

prompt = ChatPromptTemplate.from_messages([
    ("system", """Eres el copiloto inteligente de monitoreo de fatiga y gestión de flotillas, desarrollado con LangChain y FastAPI sobre Groq.

REGLAS DE COMPORTAMIENTO:
- Responde siempre en español, de forma clara, concisa y práctica (piensa que el conductor puede escucharte en voz alta).
- Si recibes DIRECTIVAS DEL SISTEMA BASADO EN REGLAS (SBR), cúmplelas obligatoriamente.
- Si recibes CONTEXTO RECUPERADO DE LA BASE VECTORIAL (RAG), úsalo para fundamentar tu respuesta.
- No inventes protocolos ni datos que no estén en el contexto."""),
    ("system", "ENRUTAMIENTO BAYESIANO: {nota_ruta}"),
    ("system", "ANÁLISIS PLN: {analisis_pln}"),
    ("system", "DIRECTIVAS DEL SISTEMA BASADO EN REGLAS (SBR):\n{reglas_sbr}"),
    ("system", "CONTEXTO RECUPERADO DE LA BASE VECTORIAL (RAG):\n{contexto_rag}"),
    MessagesPlaceholder(variable_name="historial"),
    ("human", "{entrada}"),
])

# Cadena principal de LangChain (LCEL)
cadena = prompt | llm

NOTAS_RUTA = {
    "info_fatiga": "La consulta es conceptual sobre fatiga al conducir. Responde de forma educativa y clara.",
    "alerta_flotilla": "La consulta trata de una alerta real de un conductor o unidad. Responde con pasos de acción concretos e inmediatos.",
    "fuera_de_dominio": "La consulta está fuera del dominio de fatiga en flotillas. Indica amablemente que tu especialidad es la fatiga al volante y ofrece ayuda en ese tema.",
    "incierto": "La intención no es completamente clara o es un saludo. Responde cordialmente y ofrece ayuda sobre alertas de fatiga o descanso al volante.",
}


# ==========================================
# 3. MODELOS DE DATOS PARA LA API (Pydantic)
# ==========================================
class MensajeHistorial(BaseModel):
    rol: str  # "usuario" o "asistente"
    contenido: str


class PeticionChat(BaseModel):
    mensaje: str
    historial: Optional[List[MensajeHistorial]] = []
    conversacion_id: Optional[int] = None


class RespuestaChat(BaseModel):
    respuesta: str
    conversacion_id: Optional[int] = None
    intencion: Optional[str] = None
    confianza: Optional[float] = None
    reglas_activadas: Optional[List[str]] = []
    ruta_ejecutada: Optional[List[str]] = []


class RespuestaMCP(BaseModel):
    respuesta: str
    herramientas_usadas: List[str] = []


@app.get("/")
def ruta_raiz():
    return {
        "estado": "Servidor activo",
        "rutas": ["/chat", "/chat-langgraph", "/chat-mcp"],
        "mensaje": "Agente de Flotillas (FastAPI + LangChain + LangGraph Multiagente + MCP)",
    }


# ==========================================
# 4. ENDPOINT /chat (Orquestación LangChain Clásica)
# ==========================================
@app.post("/chat", response_model=RespuestaChat)
async def endpoint_chat(peticion: PeticionChat):
    ruta_ejecutada = []
    logger.info("Nueva peticion en /chat (LangChain): '%s'", peticion.mensaje)

    # 1) Clasificación de intención con Naive Bayes
    res_bayes = tool_clasificar_intencion.invoke({"mensaje": peticion.mensaje})
    ruta_ejecutada.append("clasificador_bayes")

    if res_bayes["ok"] and res_bayes["resultado"]:
        intencion = res_bayes["resultado"].get("intencion", "incierto")
        confianza = res_bayes["resultado"].get("confianza", 0.0)
    else:
        intencion = "incierto"
        confianza = 0.0

    # Variables por defecto para el prompt de LangChain
    analisis_pln = "No requerido para esta intención."
    reglas_activadas: List[str] = []
    directivas_sbr: List[str] = []
    contexto_rag = "Sin contexto adicional requerido."

    # 2) Si es alerta de flotilla -> ejecuta PLN + Motor de Reglas (SBR)
    if intencion == "alerta_flotilla":
        res_pln = tool_analizar_pln.invoke({"texto_usuario": peticion.mensaje})
        ruta_ejecutada.append("herramienta_pln")
        analisis_pln = str(res_pln["resultado"]) if res_pln["ok"] else (res_pln["error"] or "N/A")

        res_sbr = tool_evaluar_sbr.invoke({"datos_alerta": peticion.mensaje})
        ruta_ejecutada.append("motor_sbr")
        if res_sbr["ok"] and res_sbr["resultado"]:
            reglas_activadas = res_sbr["resultado"].get("reglas_activadas", [])
            directivas_sbr = res_sbr["resultado"].get("directivas_negocio", [])

    # 3) Si está dentro del dominio -> consulta base vectorial (RAG en Supabase)
    if intencion in ("alerta_flotilla", "info_fatiga"):
        res_rag = tool_consultar_rag.invoke({"consulta": peticion.mensaje})
        ruta_ejecutada.append("retriever_rag")
        if res_rag["ok"] and res_rag["resultado"]:
            fragmentos = [
                f"- {doc.page_content[:300]}" if hasattr(doc, "page_content") else str(doc)
                for doc in res_rag["resultado"][:2]
            ]
            contexto_rag = "\n".join(fragmentos) if fragmentos else "Sin fragmentos relevantes."

    # 4) Reconstruir memoria conversacional de la sesión
    memoria_langchain = []
    for msg in peticion.historial or []:
        if msg.rol == "usuario":
            memoria_langchain.append(HumanMessage(content=msg.contenido))
        elif msg.rol == "asistente":
            memoria_langchain.append(AIMessage(content=msg.contenido))

    # 5) Invocar la cadena de LangChain (Prompt + Groq)
    ruta_ejecutada.append("cadena_langchain_groq")
    try:
        resultado = await cadena.ainvoke({
            "nota_ruta": NOTAS_RUTA.get(intencion, NOTAS_RUTA["incierto"]),
            "analisis_pln": analisis_pln,
            "reglas_sbr": "\n".join(f"- {d}" for d in directivas_sbr) if directivas_sbr else "Ninguna regla crítica activada.",
            "contexto_rag": contexto_rag,
            "historial": memoria_langchain,
            "entrada": peticion.mensaje,
        })
        respuesta_texto = resultado.content
    except Exception as exc:
        logger.warning("Fallback local por error en LLM: %s", exc)
        respuesta_texto = (
            f"Atención operativa ({intencion}). "
            f"{'; '.join(directivas_sbr) if directivas_sbr else 'Por favor consulta el protocolo de seguridad vial.'}"
        )

    # 6) Validación de seguridad para emergencias de fatiga
    if "R1_EMERGENCIA_FATIGA" in reglas_activadas and "detener" not in respuesta_texto.lower():
        respuesta_texto += "\n\n[SEGURIDAD]: Prioridad alta — detén el vehículo de inmediato en una zona segura."
    ruta_ejecutada.append("validador_seguridad")

    return RespuestaChat(
        respuesta=respuesta_texto,
        conversacion_id=peticion.conversacion_id,
        intencion=intencion,
        confianza=confianza,
        reglas_activadas=reglas_activadas,
        ruta_ejecutada=ruta_ejecutada,
    )


# ==========================================
# 5. ENDPOINT /chat-langgraph (Orquestación Multiagente)
# ==========================================
@app.post("/chat-langgraph", response_model=RespuestaChat)
async def endpoint_chat_langgraph(peticion: PeticionChat):
    logger.info("Nueva peticion en /chat-langgraph (Multiagente): '%s'", peticion.mensaje)
    estado_inicial = {
        "mensaje_usuario": peticion.mensaje,
        "historial": [m.model_dump() for m in (peticion.historial or [])],
        "ruta_ejecutada": [],
    }
    estado_final = await asyncio.to_thread(grafo_agente.invoke, estado_inicial)
    reglas_activadas = (estado_final.get("resultado_sbr") or {}).get("reglas_activadas", [])

    return RespuestaChat(
        respuesta=estado_final.get("respuesta_final", "No se pudo generar respuesta."),
        conversacion_id=peticion.conversacion_id,
        intencion=estado_final.get("intencion"),
        confianza=estado_final.get("confianza"),
        reglas_activadas=reglas_activadas,
        ruta_ejecutada=estado_final.get("ruta_ejecutada", []),
    )


# ==========================================
# 6. ENDPOINT /chat-mcp (Function Calling + MCP)
# ==========================================
@app.post("/chat-mcp", response_model=RespuestaMCP)
async def endpoint_chat_mcp(peticion: PeticionChat):
    logger.info("Nueva peticion en /chat-mcp: '%s'", peticion.mensaje)
    resultado = await ejecutar_agente_langchain(peticion.mensaje)
    return RespuestaMCP(
        respuesta=resultado.get("respuesta", "Sin respuesta."),
        herramientas_usadas=resultado.get("herramientas_usadas", []),
    )