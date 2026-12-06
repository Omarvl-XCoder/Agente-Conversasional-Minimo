
"""
SCRUM-43: Implementacion y comparacion de BFS y DFS sobre el espacio de estados
de planificacion.
"""
from collections import deque
import time
from typing import Dict, List, Optional, Tuple

# Grafo dirigido de transiciones: estado -> lista de (accion, estado_siguiente)
ESPACIO_ESTADOS: Dict[str, List[Tuple[str, str]]] = {
    "ENTRADA_RECIBIDA": [
        ("clasificar_bayes", "INTENCION_CLASIFICADA"),
    ],
    "INTENCION_CLASIFICADA": [
        ("analizar_pln", "ENTIDADES_ANALIZADAS"),
        ("consultar_rag", "CONTEXTO_RECUPERADO"),
        ("pedir_aclaracion", "ACLARACION_SOLICITADA"),
        ("rechazar_consulta", "RECHAZO_DOMINIO"),
    ],
    "ENTIDADES_ANALIZADAS": [
        ("evaluar_sbr", "REGLAS_EVALUADAS"),
    ],
    "REGLAS_EVALUADAS": [
        ("consultar_rag", "CONTEXTO_RECUPERADO"),
        ("sintetizar_llm", "RESPUESTA_GENERADA"),
    ],
    "CONTEXTO_RECUPERADO": [
        ("sintetizar_llm", "RESPUESTA_GENERADA"),
    ],
    "RESPUESTA_GENERADA": [
        ("validar_salida", "RESPUESTA_VALIDADA"),
    ],
    "RESPUESTA_VALIDADA": [],
    "ACLARACION_SOLICITADA": [],
    "RECHAZO_DOMINIO": [],
}


def buscar_bfs(
    grafo: Dict[str, List[Tuple[str, str]]], inicio: str, meta: str
) -> dict:
    """Búsqueda en Anchura (BFS): garantiza el camino con menor número de pasos."""
    t0 = time.perf_counter()
    cola = deque([(inicio, [inicio], [])])
    visitados = {inicio}
    nodos_explorados = 0

    while cola:
        estado_actual, ruta_estados, ruta_acciones = cola.popleft()
        nodos_explorados += 1

        if estado_actual == meta:
            return {
                "algoritmo": "BFS",
                "encontrado": True,
                "estados": ruta_estados,
                "acciones": ruta_acciones,
                "pasos": len(ruta_acciones),
                "nodos_explorados": nodos_explorados,
                "tiempo_ms": round((time.perf_counter() - t0) * 1000, 4),
            }

        for accion, siguiente in grafo.get(estado_actual, []):
            if siguiente not in visitados:
                visitados.add(siguiente)
                cola.append(
                    (siguiente, ruta_estados + [siguiente], ruta_acciones + [accion])
                )

    return {
        "algoritmo": "BFS",
        "encontrado": False,
        "estados": [],
        "acciones": [],
        "pasos": 0,
        "nodos_explorados": nodos_explorados,
        "tiempo_ms": round((time.perf_counter() - t0) * 1000, 4),
    }


def buscar_dfs(
    grafo: Dict[str, List[Tuple[str, str]]], inicio: str, meta: str
) -> dict:
    """Búsqueda en Profundidad (DFS): explora ramas completas antes de retroceder."""
    t0 = time.perf_counter()
    pila = [(inicio, [inicio], [])]
    visitados = set()
    nodos_explorados = 0

    while pila:
        estado_actual, ruta_estados, ruta_acciones = pila.pop()
        if estado_actual in visitados:
            continue
        visitados.add(estado_actual)
        nodos_explorados += 1

        if estado_actual == meta:
            return {
                "algoritmo": "DFS",
                "encontrado": True,
                "estados": ruta_estados,
                "acciones": ruta_acciones,
                "pasos": len(ruta_acciones),
                "nodos_explorados": nodos_explorados,
                "tiempo_ms": round((time.perf_counter() - t0) * 1000, 4),
            }

        # Se invierte el orden para explorar el primer sucesor definido primero
        for accion, siguiente in reversed(grafo.get(estado_actual, [])):
            if siguiente not in visitados:
                pila.append(
                    (siguiente, ruta_estados + [siguiente], ruta_acciones + [accion])
                )

    return {
        "algoritmo": "DFS",
        "encontrado": False,
        "estados": [],
        "acciones": [],
        "pasos": 0,
        "nodos_explorados": nodos_explorados,
        "tiempo_ms": round((time.perf_counter() - t0) * 1000, 4),
    }


def comparar_estrategias(inicio: str, meta: str) -> None:
    res_bfs = buscar_bfs(ESPACIO_ESTADOS, inicio, meta)
    res_dfs = buscar_dfs(ESPACIO_ESTADOS, inicio, meta)

    print(f"\n=== Comparativa: {inicio} -> {meta} ===")
    for res in (res_bfs, res_dfs):
        print(
            f"[{res['algoritmo']}] Pasos: {res['pasos']} | "
            f"Nodos explorados: {res['nodos_explorados']} | "
            f"Tiempo: {res['tiempo_ms']} ms"
        )
        print(f"    Plan de acciones: {' -> '.join(res['acciones'])}")
        print(f"    Ruta de estados:  {' -> '.join(res['estados'])}")


if __name__ == "__main__":
    comparar_estrategias("ENTRADA_RECIBIDA", "RESPUESTA_VALIDADA")
    comparar_estrategias("ENTRADA_RECIBIDA", "ACLARACION_SOLICITADA")
    comparar_estrategias("ENTRADA_RECIBIDA", "RECHAZO_DOMINIO")