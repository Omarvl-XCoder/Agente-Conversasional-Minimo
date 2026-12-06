import os
import sys
import logging
import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from logic import herramienta_analisis_pln

load_dotenv()

# ==========================================
# 1. CREACIÓN DEL MICROSERVICIO (FastAPI)
# ==========================================
app = FastAPI(title="Agente Conversacional")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 2. CREACIÓN DEL AGENTE (LangChain)
# ==========================================
llm = ChatGroq(
    groq_api_key=os.environ.get("API_KEY_GROQ"),
    model_name="openai/gpt-oss-20b", 
    max_tokens=500
)

prompt = ChatPromptTemplate.from_messages([
    ("system", """Eres un asistente conversacional mínimo desarrollado con LangChain y FastAPI, ejecutándose sobre el modelo openai/gpt-oss-20b a través de la infraestructura de Groq.

INFORMACIÓN SOBRE TU IDENTIDAD (RESPETA ESTO ESTRICTAMENTE):
- NO eres ChatGPT, ni GPT-4, ni un producto de OpenAI.
- NO eres Claude, Gemini, ni ningún asistente de otras empresas.
- Cuando te pregunten quién eres, responde: "Soy un agente conversacional mínimo construido con LangChain y FastAPI, corriendo sobre el modelo openai/gpt-oss-20b alojado en Groq."
- Si te preguntan tu versión, di que es un prototipo educativo, no un producto comercial.

SOBRE TU MEMORIA:
- Recuerdas el contexto de la conversación actual (el historial se te pasa en cada mensaje).
- Cuentas con memoria semántica (RAG), un Sistema Basado en Reglas (SBR) y un enrutador probabilístico (Bayes).

REGLAS DE COMPORTAMIENTO:
- Responde de forma clara, útil y concisa.
- Si se te proporciona CONTEXTO RAG o DIRECTIVAS DE REGLAS DE NEGOCIO, úsalos obligatoriamente para fundamentar tu respuesta.
- Si no sabes algo, dilo honestamente. NO inventes información."""),
    ("system", "ENRUTAMIENTO BAYESIANO: {nota_ruta}"),
    ("system", "DIRECTIVAS DEL SISTEMA BASADO EN REGLAS (SBR):\n{reglas_sbr}"),
    ("system", "CONTEXTO RECUPERADO DE LA BASE VECTORIAL (RAG):\n{contexto_rag}"),
    MessagesPlaceholder(variable_name="historial"),
    ("human", "{entrada}")
])

# Cadena principal del agente
cadena = prompt | llm

# Nota que el módulo bayesiano le pasa al LLM según la intención detectada
NOTAS_RUTA = {
    "info_fatiga": "La consulta es conceptual sobre fatiga al conducir. Responde de forma educativa y clara.",
    "alerta_flotilla": "La consulta trata de un caso concreto de un conductor o unidad. Responde con pasos de acción concretos.",
    "fuera_de_dominio": "La consulta está fuera del dominio de fatiga en flotillas. Indica brevemente que tu especialidad es la fatiga al volante y ofrece ayuda en ese tema.",
    "incierto": "La intención del usuario no es clara. Si hace falta, pide una aclaración breve antes de responder.",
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

@app.get("/")
def ruta_raiz():
    return {"estado": "Servidor activo", "mensaje": "Bienvenido al Agente de IA"}

# ==========================================
# 4. ENDPOINT /chat (Requerido por el PDF)
# ==========================================
@app.post("/chat", response_model=RespuestaChat)
async def endpoint_chat(peticion: PeticionChat):
    memoria_langchain = []
    for msg in peticion.historial:
        if msg.rol == "usuario":
            memoria_langchain.append(HumanMessage(content=msg.contenido))
        elif msg.rol == "asistente":
            memoria_langchain.append(AIMessage(content=msg.contenido))

    resultado = await cadena.ainvoke({
        "historial": memoria_langchain,
        "entrada": peticion.mensaje
    })

    if resultado.tool_calls:
        for tool_call in resultado.tool_calls:
            if tool_call["name"] == "herramienta_analisis_pln":
                texto_a_analizar = tool_call["args"]["texto_usuario"]
                
                resultado_pln = herramienta_analisis_pln.invoke(texto_a_analizar)
                
                mensaje_herramienta = HumanMessage(
                    content=f"El análisis PLN del mensaje es: {resultado_pln}. Responde al usuario de forma natural basándote en esto."
                )
                
                respuesta_final = await llm.ainvoke(
                    memoria_langchain + [HumanMessage(content=peticion.mensaje), mensaje_herramienta]
                )
                return RespuestaChat(respuesta=respuesta_final.content)

    return RespuestaChat(respuesta=resultado.content)