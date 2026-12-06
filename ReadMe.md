# 🤖 Agente Conversacional Mínimo — Entrega 1

Microservicio con **FastAPI** y agente conversacional básico implementado con **LangChain** y **Groq API**.

---

## 📋 Requisitos Previos

Antes de comenzar, asegúrate de tener instalado:
* **Python 3.10 o superior** (marcar "Add Python to PATH" durante la instalación).
* **Git** instalado en tu sistema.
* Una cuenta gratuita en [Groq Cloud Console](https://console.groq.com/keys) para obtener tu API Key.

---

## 🚀 Guía de Instalación y Ejecución Paso a Paso

Sigue estos pasos en orden estricto en tu terminal:

### 1. Clonar el repositorio y entrar a la carpeta
```bash
git clone [https://github.com/Omarvl-XCoder/Agente-Conversasional-Minimo.git](https://github.com/Omarvl-XCoder/Agente-Conversasional-Minimo.git)
cd Agente-Conversasional-Minimo
```

---

### 2. Configurar el Entorno Virtual

Crea un entorno aislado para no mezclar librerías con tu sistema operativo:

```bash
# Crear el entorno virtual
python -m venv venv
```

Activa el entorno virtual:
* **En Windows (CMD / PowerShell):**
  ```bash
  venv\Scripts\activate
  ```
* **En macOS / Linux:**
  ```bash
  source venv/bin/activate
  ```

*(Sabrás que está activado porque verás `(venv)` al inicio de tu línea de comandos).*

---

### 3. Crear el archivo `.env` (Variables de entorno)

Copia la plantilla `.env.example` para generar tu archivo `.env` local:

* **En Windows:**
  ```bash
  copy .env.example .env
  ```
* **En macOS / Linux:**
  ```bash
  cp .env.example .env
  ```

> ⚠️ **IMPORTANTE:** Abre el archivo `.env` recién creado en tu editor (VS Code, Bloc de notas, etc.) y pega tu clave real de Groq:
> ```env
> API_KEY_GROQ=gsk_tu_clave_real_aqui
> ```

---

### 4. Instalar las Dependencias

Con el entorno virtual `(venv)` activado, instala todas las librerías necesarias del proyecto:

```bash
pip install fastapi uvicorn[standard] python-dotenv pydantic langchain-groq langchain-core
```

---

### 5. Ejecutar el Servidor Backend

Inicia el microservicio de FastAPI con recarga en caliente:

```bash
uvicorn app:app --reload
```

* El servidor quedará activo en: `http://127.0.0.1:8000`
* Documentación interactiva de la API (Swagger UI): `http://127.0.0.1:8000/docs`

---

### 6. Probar la Interfaz de Usuario

1. Deja la terminal de `uvicorn` corriendo.
2. Abre el archivo `index.html` en tu navegador favorito (doble clic o usando la extensión *Live Server* en VS Code).
3. ¡Listo! Ya puedes chatear con el agente.

---

## 🌿 Flujo de Trabajo con Git (Para contribuir)

Para trabajar de forma ordenada y no sobreescribir código:

```bash
# 1. Traer los cambios más recientes antes de empezar
git pull origin main

# 2. Crear una rama para tu tarea (ejemplo: feature/historial)
git checkout -b feature/nombre-de-tu-tarea

# 3. Guardar tus avances locales
git add .
git commit -m "feat: descripcion breve de lo que hiciste"

# 4. Subir tu rama a GitHub para revisión
git push -u origin feature/nombre-de-tu-tarea
```

---
# 🤖 Agente Conversacional Inteligente - Entrega 2

Sistema conversacional desacoplado basado en microservicios: inferencia y orquestación de IA con **FastAPI** y gestión administrativa con **Django / DRF**, ahora empaquetado y orquestado localmente mediante **Docker**.

---

## 🛠️ Requisitos Previos

Antes de comenzar, asegúrate de tener instalado en tu sistema:
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (debe estar abierto y corriendo el servicio en segundo plano).
* [Git](https://git-scm.com/) para el control de versiones.
* Tu API Key activa de [Groq](https://console.groq.com/).


##  Flujo de Trabajo con Docker (Para contribuir)

## 🚀 Guía de Puesta en Marcha

### Paso 1: Actualizar el repositorio local
Para trabajar siempre con los últimos cambios integrados del equipo, sincroniza la rama principal:

```bash
git checkout main
#Paso 3: Levantar el proyecto con Docker
#Con Docker Desktop abierto, ejecuta en tu terminal para compilar la imagen y levantar los contenedores:

docker compose up --build

#Nota: La bandera --build compila las imágenes e instala todas las dependencias dentro del contenedor. Para ejecuciones posteriores donde no se instalen librerías nuevas, puedes iniciar simplemente con:

docker compose up

#Para apagar los servicios y liberar los puertos de red:
docker compose down
```
## Despliegue en Producción (Google Cloud Run)


---
