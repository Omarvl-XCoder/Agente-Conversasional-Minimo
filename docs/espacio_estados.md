# Modelado del Espacio de Estados — AgenteP (SCRUM-42)

## 1. Definición Formal
El flujo de decisiones del agente se modela como $\mathcal{S} = (S, s_0, A, T, G)$:

* **Estado inicial ($s_0$):** `ENTRADA_RECIBIDA`
* **Estados intermedios:**
  * `INTENCION_CLASIFICADA` (Naive Bayes)
  * `ENTIDADES_ANALIZADAS` (PLN)
  * `REGLAS_EVALUADAS` (Motor SBR)
  * `CONTEXTO_RECUPERADO` (RAG en Supabase)
  * `RESPUESTA_GENERADA` (LLM)
* **Estados meta ($G$):** `RESPUESTA_VALIDADA`, `ACLARACION_SOLICITADA`, `RECHAZO_DOMINIO`
* **Naturaleza del entorno:** Determinístico en el grafo de planificación de rutas, pero **no determinístico y parcialmente observable** en ejecución real debido a probabilidades de Bayes, similitud vectorial del RAG y generación estocástica del LLM.

## 2. Diagrama de Transiciones

```mermaid
stateDiagram-v2
    [*] --> ENTRADA_RECIBIDA
    ENTRADA_RECIBIDA --> INTENCION_CLASIFICADA: clasificar_bayes
    INTENCION_CLASIFICADA --> CONTEXTO_RECUPERADO: consultar_rag (info_fatiga)
    INTENCION_CLASIFICADA --> ENTIDADES_ANALIZADAS: analizar_pln (alerta_flotilla)
    INTENCION_CLASIFICADA --> ACLARACION_SOLICITADA: pedir_aclaracion (incierto)
    INTENCION_CLASIFICADA --> RECHAZO_DOMINIO: rechazar_consulta (fuera_de_dominio)

    ENTIDADES_ANALIZADAS --> REGLAS_EVALUADAS: evaluar_sbr
    REGLAS_EVALUADAS --> CONTEXTO_RECUPERADO: consultar_rag
    REGLAS_EVALUADAS --> RESPUESTA_GENERADA: sintetizar_llm (alerta directa)

    CONTEXTO_RECUPERADO --> RESPUESTA_GENERADA: sintetizar_llm
    RESPUESTA_GENERADA --> RESPUESTA_VALIDADA: validar_salida

    RESPUESTA_VALIDADA --> [*]
    ACLARACION_SOLICITADA --> [*]
    RECHAZO_DOMINIO --> [*]


## 3. Comparativa Técnica: BFS vs. DFS (SCRUM-44)

### Resultados Empíricos (`Backend/busqueda_planificador.py`)

| Meta evaluada | Algoritmo | Pasos del plan | Nodos explorados | Tiempo (ms) | Ruta de acciones encontrada |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `RESPUESTA_VALIDADA` | **BFS** | **4** | 9 | 0.0388 | `clasificar_bayes -> consultar_rag -> sintetizar_llm -> validar_salida` |
| `RESPUESTA_VALIDADA` | **DFS** | **6** | 7 | 0.0443 | `clasificar_bayes -> analizar_pln -> evaluar_sbr -> consultar_rag -> sintetizar_llm -> validar_salida` |
| `ACLARACION_SOLICITADA` | **BFS** | 2 | **5** | 0.0325 | `clasificar_bayes -> pedir_aclaracion` |
| `ACLARACION_SOLICITADA` | **DFS** | 2 | **8** | 0.0280 | `clasificar_bayes -> pedir_aclaracion` |
| `RECHAZO_DOMINIO` | **BFS** | 2 | **6** | 0.0258 | `clasificar_bayes -> rechazar_consulta` |
| `RECHAZO_DOMINIO` | **DFS** | 2 | **9** | 0.0282 | `clasificar_bayes -> rechazar_consulta` |

### Análisis y Conclusión Operativa
* **Optimalidad y costo de ejecución (Latencia / Tokens):** **BFS** garantiza el plan con el menor número de invocaciones de herramientas (`4 pasos` frente a `6` de DFS para llegar a `RESPUESTA_VALIDADA`). En producción, cada paso adicional implica llamadas extra a APIs (Supabase/Groq) y mayor latencia.
* **Salidas tempranas:** Para metas superficiales (`ACLARACION_SOLICITADA` y `RECHAZO_DOMINIO`), **BFS** explora menos nodos (`5` y `6`) que **DFS** (`8` y `9`), porque DFS primero baja por toda la rama profunda de PLN y SBR antes de retroceder.
* **Cuándo conviene cada uno en AgenteP:**
  * **BFS** es la estrategia recomendada para el enrutador/planificador general del agente, ya que minimiza pasos, latencia y consumo de tokens.
  * **DFS** resulta útil únicamente en flujos donde se requiere agotar una cadena profunda de validación (como una alerta crítica de flotilla que obliga a pasar por PLN + SBR + RAG antes de responder).