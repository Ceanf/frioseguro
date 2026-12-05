"""Genera el reporte diario en PDF con ReportLab."""
from datetime import datetime
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

LIMA = ZoneInfo("America/Lima")


def _tabla(filas, anchos):
    t = Table(filas, colWidths=anchos, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EEF3F8")]),
    ]))
    return t


def generar_pdf(ruta: str, resumen: dict, incidentes: list[dict]) -> str:
    est = getSampleStyleSheet()
    celda = est["BodyText"]
    celda.fontSize = 8.5
    celda.leading = 10.5
    ahora = datetime.now(LIMA)
    tmin, tmax = resumen.get("rango", [2, 8])
    elems = [
        Paragraph("FríoSeguro – Reporte diario de cadena de frío", est["Title"]),
        Paragraph(f"Generado automáticamente el {ahora:%d/%m/%Y %H:%M} (hora de Lima) · "
                  f"Periodo: últimas {resumen.get('horas', 24)} horas · Rango seguro: {tmin:g}–{tmax:g} °C",
                  est["Normal"]),
        Spacer(1, 0.5 * cm),
        Paragraph("1. Temperaturas por refrigeradora", est["Heading2"]),
    ]
    filas = [["Refrigeradora", "Lecturas", "Mín (°C)", "Máx (°C)", "Prom (°C)", "Incidentes", "Estado"]]
    for r in resumen.get("refrigeradoras", []):
        ok = r["incidentes"] == 0 and tmin <= r["temp_min"] and r["temp_max"] <= tmax
        filas.append([Paragraph(r["nombre"], celda), r["lecturas"], r["temp_min"], r["temp_max"], r["temp_promedio"],
                      r["incidentes"], "Conforme" if ok else "Revisar"])
    if len(filas) == 1:
        filas.append(["Sin lecturas en el periodo", "", "", "", "", "", ""])
    elems.append(_tabla(filas, [5.2 * cm, 1.8 * cm, 1.7 * cm, 1.7 * cm, 1.8 * cm, 1.8 * cm, 2 * cm]))

    elems += [Spacer(1, 0.5 * cm), Paragraph("2. Incidentes y diagnóstico de la IA", est["Heading2"])]
    if incidentes:
        filas = [["Refrigeradora", "Inicio", "Min.", "Máx °C", "Riesgo", "Causa probable y acciones"]]
        for i in incidentes:
            d = i.get("diagnostico") or {}
            inicio = datetime.fromisoformat(i["inicio"]).astimezone(LIMA)
            acciones = "<br/>".join(f"• {a}" for a in d.get("acciones", []))
            filas.append([Paragraph(i["nombre"] or i["refrigeradora"], celda), f"{inicio:%d/%m %H:%M}",
                          i["minutos"], i["temp_max"], d.get("nivel_riesgo", "-"),
                          Paragraph(f"{d.get('causa_probable', 'Sin diagnóstico')}<br/>{acciones}", celda)])
        elems.append(_tabla(filas, [3 * cm, 2.1 * cm, 1.2 * cm, 1.5 * cm, 1.5 * cm, 8.1 * cm]))
    else:
        elems.append(Paragraph("No se registraron incidentes en el periodo.", est["Normal"]))

    elems += [Spacer(1, 0.8 * cm), Paragraph(
        "Reporte generado por el bot RPA de FríoSeguro. Las recomendaciones de la IA deben validarse "
        "con la norma técnica vigente (NTS N° 242-MINSA/DGIESP-2026).", est["Italic"])]
    SimpleDocTemplate(ruta, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                      topMargin=1.5 * cm, bottomMargin=1.5 * cm, title="Reporte FríoSeguro").build(elems)
    return ruta
