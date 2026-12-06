"""
SCRUM-57: Pruebas unitarias y de integracion para nodos, herramientas y busqueda.
"""
import pytest
from busqueda_planificador import ESPACIO_ESTADOS, buscar_bfs, buscar_dfs
from herramientas_agente import tool_clasificar_intencion, tool_evaluar_sbr
from grafo_multiagente import grafo_agente


def test_bfs_encuentra_camino_mas_corto():
    res_bfs = buscar_bfs(ESPACIO_ESTADOS, "ENTRADA_RECIBIDA", "RESPUESTA_VALIDADA")
    res_dfs = buscar_dfs(ESPACIO_ESTADOS, "ENTRADA_RECIBIDA", "RESPUESTA_VALIDADA")
    assert res_bfs["encontrado"] is True
    assert res_bfs["pasos"] <= res_dfs["pasos"]


def test_tool_bayes_retorna_estructura_valida():
    res = tool_clasificar_intencion.invoke({"mensaje": "La unidad 5 tiene alerta de parpadeo"})
    assert res["ok"] is True
    assert "intencion" in res["resultado"]


def test_tool_sbr_activa_reglas_criticas():
    res = tool_evaluar_sbr.invoke({"datos_alerta": "El conductor tiene sueño tras 6 horas manejando"})
    assert res["ok"] is True
    assert "R1_EMERGENCIA_FATIGA" in res["resultado"]["reglas_activadas"]


def test_grafo_salida_rapida_sin_llm():
    estado = grafo_agente.invoke({"mensaje_usuario": "Dame una receta de pizza", "ruta_ejecutada": []})
    assert "agente_salida_rapida" in estado["ruta_ejecutada"]
    assert len(estado["respuesta_final"]) > 0