import os
import sys
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_groq import ChatGroq
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

llm = ChatGroq(
    groq_api_key=os.getenv("API_KEY_GROQ") or os.getenv("GROQ_API_KEY"),
    model_name=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
    temperature=0.2,
    max_tokens=800,
)

# Configuración para lanzar tu servidor MCP automáticamente
SERVER_PARAMS = StdioServerParameters(
    command=sys.executable,
    args=[os.path.join(os.path.dirname(__file__), "mcp_server.py")],
    env=os.environ.copy(),
)


async def ejecutar_agente_langchain(mensaje_usuario: str) -> dict:
    mensajes = [
        SystemMessage(
            content=(
                "Eres el asistente de monitoreo de fatiga y flotillas (AgenteP). "
                "Tienes herramientas conectadas vía MCP. Úsalas según el caso: "
                "1) Fatiga, sueño, horas de manejo o falla mecánica -> evaluar_reglas_fatiga. "
                "2) Estado de una unidad específica -> consultar_estado_unidad. "
                "3) Documentación o arquitectura del proyecto -> consultar_manuales_rag. "
                "4) Fuera de dominio (ej. recetas) -> rechaza brevemente sin usar herramientas. "
                "Responde siempre de forma concisa y completa en español."
            )
        ),
        HumanMessage(content=mensaje_usuario),
    ]

    herramientas_usadas = []

    # Conexión cliente-servidor MCP
    async with stdio_client(SERVER_PARAMS) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 1. Descubrimiento automático de tools expuestas por mcp_server.py
            respuesta_tools = await session.list_tools()
            tools_openai = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description or "",
                        "parameters": getattr(t, "input_schema", None) or getattr(t, "inputSchema", {}),
                    },
                }
                for t in respuesta_tools.tools
            ]

            llm_con_tools = llm.bind_tools(tools_openai)

            # 2. Ciclo de Function Calling ejecutando vía MCP
            for _ in range(4):
                respuesta_llm = await llm_con_tools.ainvoke(mensajes)
                mensajes.append(respuesta_llm)

                if not respuesta_llm.tool_calls:
                    return {
                        "respuesta": respuesta_llm.content,
                        "herramientas_usadas": herramientas_usadas,
                    }

                for llamada in respuesta_llm.tool_calls:
                    nombre = llamada["name"]
                    args = llamada["args"]
                    herramientas_usadas.append(nombre)

                    print(f"🔌 [MCP CALL] '{nombre}' con args: {args}", flush=True)
                    resultado_mcp = await session.call_tool(nombre, arguments=args)

                    texto_resultado = "\n".join(
                        getattr(c, "text", str(c)) for c in resultado_mcp.content
                    )
                    print(f"✅ [MCP RESULT {nombre}]: {texto_resultado}", flush=True)

                    mensajes.append(
                        ToolMessage(
                            content=texto_resultado,
                            tool_call_id=llamada["id"],
                        )
                    )

    return {
        "respuesta": mensajes[-1].content,
        "herramientas_usadas": herramientas_usadas,
    }