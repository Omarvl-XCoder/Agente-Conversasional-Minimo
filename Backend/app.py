import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from orquestador_langchain import ejecutar_agente_langchain
from logic import herramienta_analisis_pln

load_dotenv()

app = FastAPI(title="Agente Conversacional")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

llm = ChatGroq(
    groq_api_key=os.environ.get("API_KEY_GROQ"),
    model_name="openai/gpt-oss-20b", 
    max_tokens=500 
)

prompt = ChatPromptTemplate.from_messages([
    ("system", "Eres un asistente conversacional útil y empático. Tienes una herramienta para analizar el texto (PLN). Úsala siempre que el usuario proporcione un correo, exprese una queja o pregunte por precios."),
    MessagesPlaceholder(variable_name="historial"),
    ("human", "{entrada}")
])

llm_con_herramientas = llm.bind_tools([herramienta_analisis_pln])
cadena = prompt | llm_con_herramientas

class MensajeHistorial(BaseModel):
    rol: str
    contenido: str

class PeticionChat(BaseModel):
    mensaje: str
    historial: Optional[List[MensajeHistorial]] = []

class RespuestaChat(BaseModel):
    respuesta: str

@app.get("/")
def ruta_raiz():
    return {"estado": "Servidor activo", "mensaje": "Bienvenido al Agente de IA"}

@app.post("/chat", response_model=RespuestaChat)
async def endpoint_chat(peticion: PeticionChat):
    resultado = await ejecutar_agente_langchain(peticion.mensaje)
    print("🛠️ Herramientas invocadas vía MCP:", resultado["herramientas_usadas"], flush=True)
    return RespuestaChat(respuesta=resultado["respuesta"])