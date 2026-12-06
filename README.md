# ❄️ FríoSeguro

Monitoreo inteligente de la cadena de frío de vacunas con **IoT, IA generativa (OpenAI), RPA y CI/CD con Docker**.
Proyecto Final – Herramientas de Desarrollo Profesional TIC (UTP).

## Arquitectura

```
[sensor-sim] --MQTT--> [mqtt] --> [api FastAPI] --> [db PostgreSQL]
                                       |  incidente
                                       v
                               [ai-service OpenAI] --diagnóstico--> [rpa-bot] --> Telegram / PDF
[dashboard Streamlit] <---- consulta api, ai-service (chat) y rpa-bot (alertas, reportes)
GitHub Actions: pytest + docker compose build + prueba de humo en cada push
```

| Servicio | Puerto | Qué hace |
|---|---|---|
| `sensor-sim` | – | Simula 4 refrigeradoras; publica temperatura y humedad cada 5 s |
| `mqtt` | 1883 | Broker Mosquitto |
| `api` | 8000 | Guarda lecturas, detecta temperaturas fuera de 2–8 °C, abre/cierra incidentes ([docs](http://localhost:8000/docs)) |
| `ai-service` | 8001 | Diagnóstico de incidentes y chat con los datos (OpenAI o modo demo) |
| `rpa-bot` | 8002 | Alertas por Telegram y reporte PDF diario a las 07:00 |
| `dashboard` | 8501 | Interfaz web en tiempo real |
| `db` | – | PostgreSQL 16 |

## Cómo ejecutarlo

Requisitos: **Docker Desktop** abierto.

```bash
# 1. Copiar la configuración (en Windows PowerShell: copy .env.example .env)
cp .env.example .env

# 2. Levantar todo
docker compose up --build
```

3. Abrir **http://localhost:8501**

Sin claves, el sistema funciona en **modo demo**: la IA usa reglas y las alertas/reportes se guardan en `reportes/`.

## Demo para la sustentación (≈ 2 min)

1. En el dashboard, todo en 🟢.
2. Barra lateral → elige `REF-02` → **Simular falla**. La temperatura sube ~0,5 °C cada 5 s.
3. Al pasar de 8 °C: semáforo 🔴, se abre un incidente, la IA lo diagnostica y el bot envía la alerta (pestaña *Alertas enviadas* o tu Telegram).
4. Pregunta en el chat: *"¿Qué refrigeradora tuvo más incidentes?"*
5. **Generar reporte ahora** → descarga el PDF.
6. **Normalizar** → el incidente se cierra solo cuando vuelve al rango.
7. Muestra en GitHub la pestaña **Actions** con el pipeline en verde.

## Activar OpenAI y Telegram (opcional)

**OpenAI:** crea una clave en https://platform.openai.com/api-keys y ponla en `.env` → `OPENAI_API_KEY=sk-...`

**OpenAI:** usar OpenRouter en lugar de OpenAI
OPENAI_BASE_URL=https://openrouter.ai/api/v1

**Telegram:**
1. En Telegram, habla con **@BotFather** → `/newbot` → copia el token a `TELEGRAM_BOT_TOKEN`.
2. Escríbele cualquier mensaje a tu bot.
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` y copia el número de `"chat":{"id": ...}` a `TELEGRAM_CHAT_ID`.

Después: `docker compose up -d --build` para recargar.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest -v
```

## Estructura

```
api/            FastAPI + MQTT + SQLAlchemy (lógica en app/logic.py)
ai-service/     OpenAI: prompts en app/prompts.py, modo demo en app/fallback.py
rpa-bot/        Alertas Telegram + reporte PDF (ReportLab + APScheduler)
dashboard/      Streamlit
sensor-sim/     Simulador IoT (paho-mqtt)
mosquitto/      Configuración del broker
tests/          Pruebas unitarias (pytest)
.github/workflows/ci.yml   Pipeline CI/CD
```

## Subir a GitHub

```bash
git init
git add .
git commit -m "FríoSeguro: primera versión"
git branch -M main
git remote add origin https://github.com/<tu-usuario>/frioseguro.git
git push -u origin main
```
El archivo `.env` (con tus claves) **no** se sube: está en `.gitignore`.
