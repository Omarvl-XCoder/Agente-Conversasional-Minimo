"""
Servidor MCP sencillo adaptado al proyecto AgenteFlotilla.
Expone las capacidades del sistema (SBR, RAG y monitoreo de unidades)
bajo el estandar Model Context Protocol (JSON-RPC sobre stdio).
"""
from mcp.server.mcpserver import MCPServer

from motor_sbr import motor_reglas
from herramientas_agente import tool_consultar_rag

# Inicializar el servidor MCP
mcp = MCPServer("AgenteFlotilla-MCP")

# Datos de ejemplo de flotilla para pruebas rapidas
ESTADO_UNIDADES = {
    "5": {"conductor": "Juan Perez", "horas_conduccion": 6.2, "alerta_fatiga": "ALTA"},
    "12": {"conductor": "Luis Gomez", "horas_conduccion": 2.5, "alerta_fatiga": "NORMAL"},
}


@mcp.tool()
def evaluar_reglas_fatiga(mensaje: str) -> dict:
    """Evalua un reporte de conductor usando el Sistema Basado en Reglas (SBR)."""
    return motor_reglas.inferir(mensaje)


@mcp.tool()
def consultar_estado_unidad(numero_unidad: str) -> dict:
    """Devuelve el estado actual de fatiga y horas de conduccion de una unidad."""
    datos = ESTADO_UNIDADES.get(str(numero_unidad))
    if not datos:
        return {"error": f"Unidad {numero_unidad} no encontrada en monitoreo."}
    return {"unidad": numero_unidad, **datos}


@mcp.tool()
def consultar_manuales_rag(consulta: str) -> str:
    """Busca informacion en la base vectorial de manuales y documentacion en Supabase."""
    res = tool_consultar_rag.invoke({"consulta": consulta})
    if not res.get("ok"):
        return f"Error al consultar RAG: {res.get('error')}"
    docs = res.get("resultado") or []
    return "\n---\n".join(getattr(d, "page_content", str(d))[:300] for d in docs[:2])


if __name__ == "__main__":
    # Ejecuta el servidor MCP usando transporte estandar (stdio)
    mcp.run(transport="stdio")