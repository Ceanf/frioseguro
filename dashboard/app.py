"""Dashboard de FríoSeguro (Streamlit).

Pestañas: Monitoreo en vivo · Incidentes y alertas · Asistente IA · Reportes · Guía de uso.
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")
AI_URL = os.getenv("AI_URL", "http://localhost:8001")
RPA_URL = os.getenv("RPA_URL", "http://localhost:8002")
TZ = "America/Lima"
LIMA = ZoneInfo(TZ)
TMIN, TMAX, ESCALA = 2.0, 8.0, 16.0

REFRIGERADORAS = {
    "REF-01": "Vacunatorio · Refrigeradora 1",
    "REF-02": "Vacunatorio · Refrigeradora 2",
    "REF-03": "Farmacia · Refrigeradora 3",
    "REF-04": "Emergencia · Refrigeradora 4",
}
ESTADO = {
    "verde": ("Normal", "#1E9E62", "#E7F6EE"),
    "amarillo": ("Cerca del límite", "#C98A00", "#FFF6DD"),
    "rojo": ("Fuera de rango", "#D63B3B", "#FDECEC"),
}
RIESGO = {"bajo": ("#C98A00", "#FFF6DD"), "medio": ("#D9661F", "#FDEFE5"), "alto": ("#D63B3B", "#FDECEC")}

st.set_page_config(page_title="FríoSeguro · Monitoreo de cadena de frío", page_icon="❄️", layout="wide")

# --------------------------------------------------------------------------- estilos
st.markdown("""
<style>
.block-container {padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1400px;}
#MainMenu, footer, [data-testid="stDeployButton"] {visibility: hidden;}
[data-testid="stSidebar"] {border-right: 1px solid #E3E9F1;}
.stTabs [data-baseweb="tab-list"] {gap: 4px; border-bottom: 1px solid #E3E9F1;}
.stTabs [data-baseweb="tab"] {padding: 10px 18px; font-weight: 600; color: #5B6B7C;}
.stTabs [aria-selected="true"] {color: #0B6FB8;}

.fs-hero {background: linear-gradient(120deg, #0B4F8A 0%, #0B6FB8 55%, #2A9BD8 100%);
  border-radius: 18px; padding: 26px 32px; color: #fff; display: flex; justify-content: space-between;
  align-items: center; box-shadow: 0 10px 30px rgba(11,79,138,.18); margin-bottom: 18px;}
.fs-hero h1 {color: #fff; font-size: 2.1rem; margin: 0; padding: 0; font-weight: 800; letter-spacing: -.5px;}
.fs-hero p {margin: 4px 0 0 0; opacity: .9; font-size: 1rem;}
.fs-live {background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.3); border-radius: 999px;
  padding: 8px 16px; font-size: .9rem; white-space: nowrap;}
.fs-dot {display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: #5CF09A;
  margin-right: 8px; animation: fs-pulse 1.6s infinite;}
@keyframes fs-pulse {0% {box-shadow: 0 0 0 0 rgba(92,240,154,.7);} 70% {box-shadow: 0 0 0 9px rgba(92,240,154,0);} 100% {box-shadow: 0 0 0 0 rgba(92,240,154,0);}}

.fs-kpi {background: #fff; border: 1px solid #E3E9F1; border-radius: 14px; padding: 16px 20px; height: 100%;}
.fs-kpi .lbl {color: #6A7A8C; font-size: .78rem; font-weight: 700; text-transform: uppercase; letter-spacing: .4px;}
.fs-kpi .val {font-size: 1.9rem; font-weight: 800; color: #1B2B3A; line-height: 1.2; margin-top: 4px;}
.fs-kpi .sub {color: #8796A6; font-size: .82rem;}

.fs-card {background: #fff; border: 1px solid #E3E9F1; border-radius: 16px; padding: 18px 20px 16px;
  box-shadow: 0 2px 10px rgba(16,42,67,.05); height: 100%;}
.fs-card .id {font-weight: 800; color: #1B2B3A; font-size: 1rem;}
.fs-card .loc {color: #6A7A8C; font-size: .85rem; margin-bottom: 10px;}
.fs-card .temp {font-size: 2.6rem; font-weight: 800; color: #1B2B3A; line-height: 1.1;}
.fs-card .temp span {font-size: 1.2rem; color: #6A7A8C; font-weight: 600;}
.fs-badge {display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .78rem; font-weight: 700;
  white-space: nowrap;}
.fs-gauge {position: relative; height: 8px; background: #EEF2F7; border-radius: 999px; margin: 14px 0 6px;}
.fs-gauge .safe {position: absolute; top: 0; height: 8px; background: #CDEFDC; border-radius: 999px;}
.fs-gauge .mk {position: absolute; top: -5px; width: 18px; height: 18px; margin-left: -9px; border-radius: 50%;
  border: 3px solid #fff; box-shadow: 0 1px 4px rgba(0,0,0,.25);}
.fs-scale {display: flex; justify-content: space-between; color: #9AA7B5; font-size: .72rem;}
.fs-meta {color: #6A7A8C; font-size: .82rem; margin-top: 10px;}
.fs-inc {margin-top: 10px; padding: 8px 10px; border-radius: 10px; background: #FDECEC; color: #A62C2C; font-size: .82rem;}

.fs-panel {background: #fff; border: 1px solid #E3E9F1; border-radius: 16px; padding: 18px 22px; margin-bottom: 14px;}
.fs-panel h4 {margin: 0 0 4px 0; padding: 0; color: #1B2B3A;}
.fs-muted {color: #6A7A8C; font-size: .88rem;}
.fs-chip {display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: .74rem; font-weight: 700;
  margin-right: 6px;}
.fs-step {display: flex; gap: 16px; background: #fff; border: 1px solid #E3E9F1; border-radius: 14px;
  padding: 16px 18px; margin-bottom: 10px;}
.fs-step .n {flex: 0 0 38px; height: 38px; border-radius: 50%; background: #0B6FB8; color: #fff;
  font-weight: 800; display: flex; align-items: center; justify-content: center; font-size: 1.05rem;}
.fs-step b {color: #1B2B3A;}
.fs-step .exp {margin-top: 6px; padding: 6px 10px; background: #F1F7FD; border-left: 3px solid #0B6FB8;
  border-radius: 6px; font-size: .86rem; color: #2E4A63;}
.fs-svc {display: flex; align-items: center; gap: 8px; padding: 5px 0; font-size: .9rem;}
.fs-svc i {width: 9px; height: 9px; border-radius: 50%; display: inline-block; flex: 0 0 9px;}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- utilidades
def get(url, **params):
    try:
        r = requests.get(url, params=params, timeout=8)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def post(url, timeout=15, **kwargs):
    try:
        r = requests.post(url, timeout=timeout, **kwargs)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


def hora_lima(iso):
    return datetime.fromisoformat(iso).astimezone(LIMA)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def chip(texto, color, fondo, clase="fs-chip"):
    return f"<span class='{clase}' style='color:{color};background:{fondo}'>{texto}</span>"


# --------------------------------------------------------------------------- barra lateral
with st.sidebar:
    html("<h3 style='margin:0;padding:0'>❄️ FríoSeguro</h3><div class='fs-muted'>Panel de control</div>")
    st.write("")
    st.markdown("**Simulación de fallas**")
    st.caption("Provoca una subida de temperatura en una refrigeradora para probar el sistema.")
    ref = st.selectbox("Refrigeradora", list(REFRIGERADORAS), index=1,
                       format_func=lambda r: f"{r} · {REFRIGERADORAS[r].split(' · ')[0]}")
    c1, c2 = st.columns(2)
    if c1.button("🔥 Simular falla", type="primary", use_container_width=True):
        ok = post(f"{API_URL}/simular/falla", json={"refrigeradora": ref, "activar": True})
        st.toast(f"Falla activada en {ref}. La temperatura empezará a subir." if ok else "No se pudo enviar la orden",
                 icon="🔥" if ok else "⚠️")
    if c2.button("✅ Normalizar", use_container_width=True):
        ok = post(f"{API_URL}/simular/falla", json={"refrigeradora": ref, "activar": False})
        st.toast(f"{ref} volverá poco a poco a su temperatura normal." if ok else "No se pudo enviar la orden",
                 icon="✅" if ok else "⚠️")

    st.divider()
    st.markdown("**Estado de los servicios**")
    s_api, s_ia, s_rpa = get(f"{API_URL}/health"), get(f"{AI_URL}/health"), get(f"{RPA_URL}/health")
    servicios = [
        ("API de ingesta", bool(s_api), "MQTT conectado" if s_api and s_api.get("mqtt") else "sin MQTT"),
        ("Inteligencia artificial", bool(s_ia), "OpenAI" if s_ia and s_ia.get("modo") == "openai" else "modo demo"),
        ("Bot RPA", bool(s_rpa), "Telegram activo" if s_rpa and s_rpa.get("telegram") else "modo demo"),
    ]
    for nombre, ok, det in servicios:
        color = "#1E9E62" if ok else "#D63B3B"
        html(f"<div class='fs-svc'><i style='background:{color}'></i><b>{nombre}</b>"
             f"<span class='fs-muted'>· {det if ok else 'sin conexión'}</span></div>")
    st.divider()
    st.caption(f"Rango seguro: **{TMIN:g} – {TMAX:g} °C** · NTS N° 242-MINSA/DGIESP-2026")

# --------------------------------------------------------------------------- cabecera
html("""<div class="fs-hero">
<div><h1>❄️ FríoSeguro</h1>
<p>Monitoreo inteligente de la cadena de frío de vacunas · IoT · IA generativa · RPA · CI/CD</p></div>
<div class="fs-live"><span class="fs-dot"></span>En vivo · actualiza cada 5 s</div>
</div>""")

tab_mon, tab_inc, tab_ia, tab_rep, tab_guia = st.tabs(
    ["📊 Monitoreo", "🚨 Incidentes y alertas", "💬 Asistente IA", "📄 Reportes", "📘 Guía de uso"])


# --------------------------------------------------------------------------- 1. monitoreo
def tarjeta(r):
    texto, color, fondo = ESTADO[r["estado"]]
    ubic, equipo = (REFRIGERADORAS.get(r["refrigeradora"], r["nombre"]).split(" · ") + [""])[:2]
    pos = max(0.0, min(r["temperatura"] / ESCALA, 1.0)) * 100
    inc = ""
    if r["incidente"]:
        d = r["incidente"].get("diagnostico") or {}
        inc = (f"<div class='fs-inc'>⚠️ Incidente activo · {r['incidente']['minutos']:.0f} min · "
               f"riesgo <b>{d.get('nivel_riesgo', 'analizando…')}</b></div>")
    hum = f"💧 {r['humedad']:.0f} % · " if r.get("humedad") is not None else ""
    return (f"<div class='fs-card' style='border-top:5px solid {color}'>"
            f"<div style='display:flex;justify-content:space-between;align-items:flex-start;gap:8px'>"
            f"<div><div class='id'>{r['refrigeradora']}</div><div class='loc'>{ubic} · {equipo}</div></div>"
            f"{chip(texto, color, fondo, 'fs-badge')}</div>"
            f"<div class='temp'>{r['temperatura']:.1f}<span> °C</span></div>"
            f"<div class='fs-gauge'><div class='safe' style='left:{TMIN / ESCALA * 100}%;"
            f"width:{(TMAX - TMIN) / ESCALA * 100}%'></div><div class='mk' style='left:{pos}%;background:{color}'></div></div>"
            f"<div class='fs-scale'><span>0 °C</span><span>{TMIN:g}</span><span>{TMAX:g}</span>"
            f"<span>{ESCALA:g} °C</span></div>"
            f"<div class='fs-meta'>{hum}🕒 {hora_lima(r['ts']):%H:%M:%S}</div>{inc}</div>")


def kpi(col, etiqueta, valor, sub, color="#1B2B3A"):
    col.markdown(f"<div class='fs-kpi'><div class='lbl'>{etiqueta}</div>"
                 f"<div class='val' style='color:{color}'>{valor}</div><div class='sub'>{sub}</div></div>",
                 unsafe_allow_html=True)


with tab_mon:
    @st.fragment(run_every="5s")
    def monitoreo():
        refs = get(f"{API_URL}/refrigeradoras")
        if not refs:
            st.info("⏳ Esperando las primeras lecturas de los sensores. Si tarda más de 30 segundos, "
                    "revisa en la barra lateral que todos los servicios estén en verde.")
            return
        inc24 = get(f"{API_URL}/incidentes", horas=24, limite=200) or []
        activos = sum(1 for r in refs if r["incidente"])
        en_rango = sum(1 for r in refs if r["estado"] != "rojo")
        k = st.columns(4)
        kpi(k[0], "Refrigeradoras", len(refs), "monitoreadas en tiempo real")
        kpi(k[1], "En rango seguro", f"{en_rango}/{len(refs)}", f"entre {TMIN:g} y {TMAX:g} °C",
            "#1E9E62" if en_rango == len(refs) else "#D63B3B")
        kpi(k[2], "Incidentes activos", activos, "requieren atención" if activos else "todo bajo control",
            "#D63B3B" if activos else "#1E9E62")
        kpi(k[3], "Incidentes 24 h", len(inc24), f"actualizado {datetime.now(LIMA):%H:%M:%S}")
        st.write("")

        cols = st.columns(len(refs))
        for col, r in zip(cols, refs):
            col.markdown(tarjeta(r), unsafe_allow_html=True)
        st.write("")

        datos = get(f"{API_URL}/lecturas", minutos=30)
        if datos:
            df = pd.DataFrame(datos)
            df["hora"] = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(TZ)
            banda = alt.Chart(pd.DataFrame({"a": [TMIN], "b": [TMAX]})).mark_rect(
                color="#1E9E62", opacity=0.08).encode(y="a:Q", y2="b:Q")
            limites = alt.Chart(pd.DataFrame({"y": [TMIN, TMAX]})).mark_rule(
                color="#D63B3B", strokeDash=[6, 4], strokeWidth=1.2).encode(y="y:Q")
            lineas = alt.Chart(df).mark_line(strokeWidth=2.4, interpolate="monotone").encode(
                x=alt.X("hora:T", title=None, axis=alt.Axis(format="%H:%M", grid=False)),
                y=alt.Y("temperatura:Q", title="Temperatura (°C)", scale=alt.Scale(domain=[0, ESCALA])),
                color=alt.Color("refrigeradora:N", title=None, legend=alt.Legend(orient="top"),
                                scale=alt.Scale(scheme="category10")),
                tooltip=[alt.Tooltip("refrigeradora:N", title="Equipo"),
                         alt.Tooltip("hora:T", title="Hora", format="%H:%M:%S"),
                         alt.Tooltip("temperatura:Q", title="°C")])
            with st.container(border=True):
                html("<h4 style='margin:0;padding:0'>Temperatura de los últimos 30 minutos</h4>"
                     "<div class='fs-muted'>La franja verde es el rango seguro (2–8 °C). "
                     "Pasa el cursor sobre las líneas para ver cada lectura.</div>")
                st.altair_chart((banda + limites + lineas).properties(height=330).configure_view(strokeWidth=0),
                                use_container_width=True)

    monitoreo()


# --------------------------------------------------------------------------- 2. incidentes
with tab_inc:
    @st.fragment(run_every="5s")
    def incidentes():
        izq, der = st.columns([3, 2], gap="large")
        with izq:
            html("<h4 style='margin-bottom:0'>Incidentes registrados</h4><div class='fs-muted'>Cada incidente "
                 "incluye el diagnóstico generado por la IA: causa probable, nivel de riesgo y acciones.</div>")
            st.write("")
            lista = get(f"{API_URL}/incidentes", limite=20) or []
            if not lista:
                st.success("Sin incidentes registrados. Usa **🔥 Simular falla** en la barra lateral para probar.")
            for i in lista:
                d = i.get("diagnostico") or {}
                riesgo = d.get("nivel_riesgo", "")
                rc, rb = RIESGO.get(riesgo, ("#6A7A8C", "#EEF2F7"))
                abierto = i["estado"] == "abierto"
                ec, eb = ("#D63B3B", "#FDECEC") if abierto else ("#1E9E62", "#E7F6EE")
                acciones = "".join(f"<li>{a}</li>" for a in d.get("acciones", []))
                if d:
                    cuerpo = (f"<div style='margin-top:10px'><b>Causa probable:</b> {d.get('causa_probable')}</div>"
                              f"<div style='margin-top:6px'><b>Acciones recomendadas:</b>"
                              f"<ol style='margin:4px 0 0 0'>{acciones}</ol></div>"
                              f"<div class='fs-muted' style='margin-top:6px'>Diagnóstico: {d.get('fuente', 'IA')}</div>")
                else:
                    cuerpo = "<div class='fs-muted' style='margin-top:10px'>🤖 La IA está analizando el incidente…</div>"
                html(f"<div class='fs-panel' style='border-left:5px solid {ec}'>"
                     f"<div style='display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px'>"
                     f"<b>{i['refrigeradora']} · {REFRIGERADORAS.get(i['refrigeradora'], i['nombre'])}</b><div>"
                     f"{chip('ACTIVO' if abierto else 'CERRADO', ec, eb)}{chip(f'Riesgo {riesgo or chr(8230)}', rc, rb)}</div></div>"
                     f"<div class='fs-muted'>Inicio {hora_lima(i['inicio']):%d/%m %H:%M} · duración "
                     f"{i['minutos']:.0f} min · máx {i['temp_max']} °C</div>{cuerpo}</div>")
        with der:
            html("<h4 style='margin-bottom:0'>Alertas enviadas por el bot RPA</h4><div class='fs-muted'>Mensajes "
                 "que el bot envía automáticamente al responsable (Telegram o registro en modo demo).</div>")
            st.write("")
            alertas = get(f"{RPA_URL}/alertas") or []
            if not alertas:
                st.info("Aún no se han enviado alertas.")
            for a in alertas[:8]:
                canal = "📱 Telegram" if a["enviado_telegram"] else "🗂️ Modo demo"
                with st.container(border=True):
                    st.caption(f"{a['ts'][:19].replace('T', ' ')} · {canal}")
                    st.text(a["texto"])

    incidentes()


# --------------------------------------------------------------------------- 3. asistente IA
with tab_ia:
    html("<h4 style='margin-bottom:0'>Asistente de IA</h4><div class='fs-muted'>Haz preguntas en lenguaje "
         "natural. La IA responde con los datos reales del sistema (últimas 24 horas e incidentes recientes).</div>")
    st.write("")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    sugerencias = ["¿Qué refrigeradora tuvo más incidentes hoy?", "¿Cuál registró la temperatura más alta?",
                   "Resume el estado de la cadena de frío", "¿Qué hago si una vacuna estuvo a 12 °C?"]
    pregunta = None
    cols = st.columns(len(sugerencias))
    for c, s in zip(cols, sugerencias):
        if c.button(s, use_container_width=True):
            pregunta = s
    chat_box = st.container(height=420, border=True)
    with chat_box:
        if not st.session_state.chat and not pregunta:
            html("<div class='fs-muted' style='text-align:center;padding:40px'>Escribe una pregunta "
                 "abajo o elige una sugerencia.</div>")
        for rol, texto in st.session_state.chat:
            st.chat_message(rol, avatar="🧑‍⚕️" if rol == "user" else "❄️").write(texto)
    escrita = st.chat_input("Escribe tu pregunta…")
    pregunta = escrita or pregunta
    if pregunta:
        st.session_state.chat.append(("user", pregunta))
        with chat_box:
            st.chat_message("user", avatar="🧑‍⚕️").write(pregunta)
            with st.chat_message("assistant", avatar="❄️"):
                with st.spinner("Analizando los datos…"):
                    resp = post(f"{AI_URL}/chat", json={"pregunta": pregunta}, timeout=60)
                texto = resp["respuesta"] if resp else "No se pudo consultar el servicio de IA."
                st.write(texto)
        st.session_state.chat.append(("assistant", texto))


# --------------------------------------------------------------------------- 4. reportes
with tab_rep:
    izq, der = st.columns([2, 3], gap="large")
    with izq:
        html("<div class='fs-panel'><h4>📄 Reporte diario automático</h4><div class='fs-muted'>El bot RPA "
             "genera todos los días a las <b>07:00</b> un PDF con las temperaturas mínimas, máximas y promedio "
             "de cada refrigeradora, y los incidentes con su diagnóstico. Luego lo envía por Telegram.</div></div>")
        if st.button("Generar reporte ahora", type="primary", use_container_width=True):
            with st.spinner("Generando PDF…"):
                r = post(f"{RPA_URL}/reporte/generar", timeout=60)
            if r:
                st.session_state.reporte = r["archivo"]
                st.success("Reporte generado correctamente.")
            else:
                st.error("No se pudo generar el reporte. Revisa que el bot RPA esté activo.")
        if "reporte" in st.session_state:
            try:
                pdf = requests.get(f"{RPA_URL}/reportes/{st.session_state.reporte}", timeout=20)
                st.download_button(f"⬇️ Descargar {st.session_state.reporte}", pdf.content,
                                   file_name=st.session_state.reporte, mime="application/pdf",
                                   use_container_width=True)
            except Exception:
                st.warning("No se pudo descargar el PDF.")
    with der:
        resumen = get(f"{API_URL}/resumen", horas=24)
        html("<h4 style='margin-bottom:6px'>Resumen de las últimas 24 horas</h4>")
        if resumen and resumen["refrigeradoras"]:
            df = pd.DataFrame(resumen["refrigeradoras"])[
                ["refrigeradora", "lecturas", "temp_min", "temp_max", "temp_promedio", "incidentes"]]
            df.columns = ["Equipo", "Lecturas", "Mín °C", "Máx °C", "Prom °C", "Incidentes"]
            st.dataframe(df, hide_index=True, use_container_width=True)
        else:
            st.info("Aún no hay datos suficientes.")


# --------------------------------------------------------------------------- 5. guía de uso
with tab_guia:
    html("<h3 style='margin-bottom:0'>📘 Guía de uso y prueba del sistema</h3>"
         "<div class='fs-muted'>Sigue estos pasos para comprobar que todos los componentes funcionan. "
         "La prueba completa toma unos 3 minutos.</div>")
    st.write("")
    pasos = [
        ("Verifica los servicios",
         "En la barra lateral, los tres servicios deben tener el punto <b>verde</b>.",
         "API de ingesta, Inteligencia artificial y Bot RPA conectados."),
        ("Observa el monitoreo normal",
         "En <b>📊 Monitoreo</b>, las 4 refrigeradoras se actualizan cada 5 segundos.",
         "Todas en <b>Normal</b>, alrededor de 5 °C, con el marcador dentro de la franja verde."),
        ("Simula una falla",
         "En la barra lateral elige <b>REF-02</b> y presiona <b>🔥 Simular falla</b>.",
         "La temperatura de REF-02 sube unos 0,5 °C cada 5 segundos."),
        ("Detección automática (IoT)",
         "Espera de 30 a 60 segundos hasta que pase de 8 °C.",
         "La tarjeta cambia a <b>Fuera de rango</b> y el contador de incidentes activos sube a 1."),
        ("Diagnóstico con IA y alerta (RPA)",
         "Abre <b>🚨 Incidentes y alertas</b>.",
         "El incidente muestra causa probable, riesgo y acciones; a la derecha aparece la alerta enviada. "
         "Si la temperatura sigue subiendo, el riesgo se actualiza y llega una alerta de actualización."),
        ("Consulta al asistente",
         "En <b>💬 Asistente IA</b> pregunta: ¿Qué refrigeradora tuvo más incidentes hoy?",
         "La IA responde usando los datos reales del sistema."),
        ("Genera el reporte",
         "En <b>📄 Reportes</b> presiona <b>Generar reporte ahora</b> y descarga el PDF.",
         "PDF con la tabla de temperaturas y el incidente con su diagnóstico."),
        ("Normaliza",
         "En la barra lateral, con <b>REF-02</b> seleccionada, presiona <b>✅ Normalizar</b>.",
         "En unos 40 segundos baja de 8 °C, vuelve a <b>Normal</b> y el incidente pasa a <b>CERRADO</b>."),
    ]
    izq, der = st.columns([3, 2], gap="large")
    with izq:
        for n, (titulo, accion, esperado) in enumerate(pasos, 1):
            html(f"<div class='fs-step'><div class='n'>{n}</div><div><b>{titulo}</b>"
                 f"<div class='fs-muted' style='margin-top:2px'>{accion}</div>"
                 f"<div class='exp'>✔ Resultado esperado: {esperado}</div></div></div>")
    with der:
        html("<div class='fs-panel'><h4>¿Qué significa cada color?</h4>"
             "<p><span class='fs-chip' style='color:#1E9E62;background:#E7F6EE'>Normal</span> entre 2,5 y 7,5 °C</p>"
             "<p><span class='fs-chip' style='color:#C98A00;background:#FFF6DD'>Cerca del límite</span> "
             "a menos de 0,5 °C del límite</p>"
             "<p style='margin-bottom:0'><span class='fs-chip' style='color:#D63B3B;background:#FDECEC'>Fuera de rango</span> "
             "menos de 2 °C o más de 8 °C</p></div>")
        html("<div class='fs-panel'><h4>Nivel de riesgo del incidente</h4>"
             "<p><span class='fs-chip' style='color:#C98A00;background:#FFF6DD'>Bajo</span> desviación breve, menor a 1 °C</p>"
             "<p><span class='fs-chip' style='color:#D9661F;background:#FDEFE5'>Medio</span> excede el rango entre 1 y 2 °C</p>"
             "<p style='margin-bottom:0'><span class='fs-chip' style='color:#D63B3B;background:#FDECEC'>Alto</span> "
             "más de 2 °C o más de 30 minutos</p></div>")
        html("<div class='fs-panel'><h4>Componentes del sistema</h4><div class='fs-muted'>"
             "<b>Sensores IoT</b> · simulan 4 refrigeradoras y publican por MQTT cada 5 s<br>"
             "<b>API (FastAPI)</b> · guarda lecturas en PostgreSQL y detecta incidentes<br>"
             "<b>IA (OpenAI)</b> · diagnostica incidentes y responde preguntas<br>"
             "<b>Bot RPA</b> · envía alertas y genera el reporte diario<br>"
             "<b>Docker + GitHub Actions</b> · despliegue y pruebas automáticas</div></div>")
        with st.expander("¿Algo no funciona?"):
            st.markdown(
                "- **No aparecen datos:** espera 20 s después de iniciar y revisa `docker compose ps`.\n"
                "- **Un servicio en rojo:** `docker compose restart <servicio>` (api, ai-service o rpa-bot).\n"
                "- **Empezar de cero:** `docker compose down -v` y luego `docker compose up -d --build`.\n"
                "- **Ver errores:** `docker compose logs -f api`.")
