"""Dashboard de ventas farmaceuticas sinteticas. Ejecutar: streamlit run app.py."""
from pathlib import Path
import zipfile
from html import escape

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

BASE = Path(__file__).resolve().parent
ZIP = BASE / "Farmaceutica_Datos_Sinteticos_2010_2026_VERIFICADO.zip"
VENTAS = "ventas_medicamentos_2010_2026.csv"
PRONOSTICO = "pronosticos_sep2026_feb2027.csv"
VALIDACION = "validacion_pronosticos.csv"
INFLACION = "inflacion_simulada.csv"
PAGINAS = ["Resumen general", "Análisis temporal", "Análisis geográfico",
           "Análisis de medicamentos", "Detalle", "Predicciones"]
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
COLOR = ["#087E8B", "#284B7B", "#C58422", "#9A4D88", "#527E35", "#C65D45", "#5973C4", "#8C6D46", "#368B83"]
FUENTE = "Aptos, Segoe UI, Helvetica Neue, Arial, sans-serif"
ETIQUETAS = {"ingresos_mxn": "Ingresos netos (MXN)", "costo_total_mxn": "Costo total (MXN)",
    "utilidad_bruta_mxn": "Utilidad bruta (MXN)", "unidades": "Unidades vendidas",
    "ventas": "Líneas de venta", "periodo": "Mes", "categoria": "Categoría", "producto": "Medicamento",
    "zona": "Zona", "sucursal": "Sucursal", "estado": "Estado", "ciudad": "Ciudad",
    "canal": "Canal de venta", "margen_pct": "Margen bruto (%)", "precio_promedio": "Precio neto por unidad (MXN)",
    "costo_promedio": "Costo por unidad (MXN)", "ingresos_reales_2010_mxn": "Ingresos a precios de 2010 (MXN)",
    "unidades_pronosticadas": "Unidades pronosticadas", "ingresos_estimados_mxn": "Ingresos estimados (MXN)",
    "subcategoria": "Subcategoría", "mes_nombre": "Mes", "promedio": "Promedio mensual"}
CATEGORICAS = ["nombre_mes", "mes_nombre_es", "dia_semana", "temporada", "id_producto", "producto",
    "categoria", "subcategoria", "presentacion", "id_sucursal", "sucursal", "zona", "ciudad", "estado", "pais",
    "canal", "metodo_pago"]
ENTERAS = ["hora_venta", "mes", "trimestre", "dia_mes", "semana_anio_iso", "fin_semana", "es_mes_frio",
    "es_cronico", "es_respiratorio", "es_promocion"]
TIPOS = {**dict.fromkeys(CATEGORICAS, "category"), **dict.fromkeys(ENTERAS, "int8"),
         "anio": "int16", "unidades": "int32", "id_venta": "int32"}
REQUERIDAS = {"id_venta", "fecha", "periodo", "producto", "categoria", "subcategoria", "zona", "estado", "ciudad",
    "sucursal", "id_sucursal", "canal", "metodo_pago", "unidades", "ingresos_mxn", "costo_total_mxn", "utilidad_bruta_mxn",
    "ingresos_reales_2010_mxn", "latitud", "longitud", "precio_final_mxn", "costo_unitario_mxn", "descuento", "es_promocion", "es_mes_frio"}


def origen(nombre):
    """Lee archivos sueltos o directamente el ZIP verificado, sin descomprimir."""
    p = BASE / nombre
    if p.is_file():
        return str(p), "", p.stat().st_mtime_ns
    if ZIP.is_file():
        with zipfile.ZipFile(ZIP) as z:
            if nombre in z.namelist():
                return str(ZIP), nombre, ZIP.stat().st_mtime_ns
    return None


def leer_csv(fuente, **kwargs):
    ruta, miembro, _ = fuente
    if miembro:
        with zipfile.ZipFile(ruta) as z, z.open(miembro) as f:
            return pd.read_csv(f, **kwargs)
    return pd.read_csv(ruta, **kwargs)


@st.cache_resource(show_spinner="Cargando el histórico de ventas (solo la primera vez)...")
def cargar_ventas(fuente):
    columnas = set(leer_csv(fuente, nrows=0, encoding="utf-8-sig").columns)
    faltan = REQUERIDAS - columnas
    if faltan:
        raise ValueError("Columnas faltantes: " + ", ".join(sorted(faltan)))
    df = leer_csv(fuente, encoding="utf-8-sig", parse_dates=["fecha", "periodo"],
                  dtype={k: v for k, v in TIPOS.items() if k in columnas})
    if df.empty or df["fecha"].isna().any():
        raise ValueError("El archivo está vacío o contiene fechas inválidas.")
    if df["id_venta"].duplicated().any():
        raise ValueError("El histórico contiene identificadores de venta duplicados.")
    return df  # Recurso compartido de solo lectura: no modificar en las páginas.


@st.cache_data(show_spinner=False)
def cargar_auxiliar(fuente):
    return leer_csv(fuente, encoding="utf-8-sig", parse_dates=["periodo"])


def auxiliar(nombre, requeridas):
    fuente = origen(nombre)
    if fuente is None:
        return None
    try:
        df = cargar_auxiliar(fuente)
        faltan = set(requeridas) - set(df.columns)
        if faltan:
            raise ValueError("Faltan columnas: " + ", ".join(sorted(faltan)))
        return df
    except Exception as e:
        st.warning(f"No se pudo leer {nombre}: {e}")
        return None


def dinero(x):
    return f"${x:,.2f}"


def numero(x):
    return f"{x:,.0f}"


def porcentaje(x):
    return "N/D" if not np.isfinite(x) else f"{x:,.2f}%"


def division(n, d):
    return n / d if d else np.nan


def opciones(serie):
    return sorted(serie.dropna().unique().tolist())


def multi(label, valores, key):
    anterior = st.session_state.get(key, [])
    if any(v not in valores for v in anterior):
        st.session_state[key] = [v for v in anterior if v in valores]
    return st.multiselect(label, valores, key=key, placeholder="Todos")


def filtrar(df, filtros):
    mask = np.ones(len(df), dtype=bool)
    for c, valores in filtros.items():
        if valores:
            mask &= df[c].isin(valores).to_numpy()
    return mask


def filtros_sidebar(df, pagina):
    futuro = pagina == "Predicciones"
    filtros = {}
    with st.sidebar:
        st.markdown('<div class="sidebar-label">FILTROS</div>', unsafe_allow_html=True)
        if not futuro:
            fechas = st.date_input("Periodo histórico", (df.fecha.min().date(), df.fecha.max().date()),
                min_value=df.fecha.min().date(), max_value=df.fecha.max().date(), format="DD/MM/YYYY", key="fechas")
            if not isinstance(fechas, (list, tuple)) or len(fechas) != 2:
                st.info("Selecciona una fecha inicial y una final."); st.stop()
        else:
            fechas = None
        filtros["zona"] = multi("Zona", opciones(df.zona), "zona")
        filtros["categoria"] = multi("Categoría", opciones(df.categoria), "categoria")
        cats = df.loc[df.categoria.isin(filtros["categoria"]), "producto"] if filtros["categoria"] else df.producto
        filtros["producto"] = multi("Medicamento", opciones(cats), "producto")
        if futuro:
            with st.popover("Opciones del módulo", use_container_width=True):
                st.caption("Pronóstico por medicamento y zona; no por sucursal ni canal.")
            return filtros, None
        keys = ["estado", "ciudad", "sucursal", "canal", "metodo_pago"]
        with st.popover("Más filtros", use_container_width=True):
            geo = df.loc[df.zona.isin(filtros["zona"]), ["estado", "ciudad", "sucursal"]] if filtros["zona"] else df[["estado", "ciudad", "sucursal"]]
            filtros["estado"] = multi("Estado", opciones(geo.estado), "estado")
            if filtros["estado"]: geo = geo[geo.estado.isin(filtros["estado"])]
            filtros["ciudad"] = multi("Ciudad", opciones(geo.ciudad), "ciudad")
            if filtros["ciudad"]: geo = geo[geo.ciudad.isin(filtros["ciudad"])]
            filtros["sucursal"] = multi("Sucursal", opciones(geo.sucursal), "sucursal")
            filtros["canal"] = multi("Canal de venta", opciones(df.canal), "canal")
            filtros["metodo_pago"] = multi("Método de pago", opciones(df.metodo_pago), "metodo_pago")
    return filtros, fechas


def agregar(df, por):
    """Sumas aditivas y margen ponderado, no promedio de márgenes por fila."""
    r = df.groupby(por, observed=True, as_index=False).agg(
        ventas=("id_venta", "size"), unidades=("unidades", "sum"), ingresos_mxn=("ingresos_mxn", "sum"),
        costo_total_mxn=("costo_total_mxn", "sum"), utilidad_bruta_mxn=("utilidad_bruta_mxn", "sum"),
        ingresos_reales_2010_mxn=("ingresos_reales_2010_mxn", "sum"))
    r["margen_pct"] = 100 * r.utilidad_bruta_mxn.div(r.ingresos_mxn.replace(0, np.nan))
    r["precio_promedio"] = r.ingresos_mxn.div(r.unidades.replace(0, np.nan))
    r["costo_promedio"] = r.costo_total_mxn.div(r.unidades.replace(0, np.nan))
    return r


def mensual(df, fechas=None):
    r = agregar(df, ["periodo"]).sort_values("periodo")
    if fechas is not None:
        idx = pd.date_range(pd.Timestamp(fechas[0]).to_period("M").start_time,
                           pd.Timestamp(fechas[1]).to_period("M").start_time, freq="MS")
        r = r.set_index("periodo").reindex(idx).rename_axis("periodo").reset_index()
        cols = ["ventas", "unidades", "ingresos_mxn", "costo_total_mxn", "utilidad_bruta_mxn", "ingresos_reales_2010_mxn"]
        r[cols] = r[cols].fillna(0)
    return r


# ---------- Diseño ejecutivo, optimizado para escritorio 1920 x 1080 ----------
CSS = """
<style>
:root { --ink:#172C45; --muted:#65768A; --accent:#087E8B; --teal:#087E8B; --surface:#FFFFFF; --edge:#E1E7EF; }
[data-testid="stAppViewContainer"], [data-testid="stAppViewContainer"] .main { background:#F3F6FA; }
html, body, .stApp, [data-testid="stSidebar"], [data-testid="stMainBlockContainer"], .block-container,
[data-testid="stMarkdownContainer"] p, [data-testid="stWidgetLabel"] p, [data-testid="stCaptionContainer"] p,
[data-testid="stMetricLabel"] p, [data-testid="stMetricValue"], [data-testid="stMetricValue"] > div,
[data-baseweb="tab"] p, button, input, textarea, [role="combobox"], [data-baseweb="select"] {
    font-family:"Aptos","Segoe UI","Helvetica Neue",Arial,sans-serif !important;
    -webkit-font-smoothing:antialiased;
}
[data-testid="stHeader"] { background:rgba(243,246,250,.96); height:2.2rem; }
[data-testid="stMainBlockContainer"], .block-container { max-width:1920px; padding:2.42rem 1.15rem .55rem !important; }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"], .block-container [data-testid="stVerticalBlock"] { gap:.42rem; }
[data-testid="stHorizontalBlock"] { gap:.55rem; }
[data-testid="stSidebar"] { background:#EAF0F7; border-right:1px solid #D8E2EC; min-width:285px; }
[data-testid="stSidebarContent"] { background:#EAF0F7; }
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top:.78rem; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap:.40rem; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p { font-size:.82rem; font-weight:700; color:#30485F; line-height:1.25; }
[data-testid="stSidebar"] [data-testid="stSelectbox"],
[data-testid="stSidebar"] [data-testid="stMultiSelect"],
[data-testid="stSidebar"] [data-testid="stDateInput"],
[data-testid="stSidebar"] [data-testid="stNumberInput"],
[data-testid="stSidebar"] [data-testid="stSlider"],
[data-testid="stSidebar"] [data-testid="stRadio"] { margin-bottom:.30rem; }
[data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-baseweb="input"] > div,
[data-testid="stSidebar"] input { min-height:2.7rem; border-radius:10px; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { font-size:.70rem; }
[data-testid="stSidebar"] [data-baseweb="select"] span, [data-testid="stSidebar"] [role="combobox"] { line-height:1.35 !important; font-size:.88rem !important; }
.brand { border-bottom:1px solid #D0DCE8; padding:.12rem .12rem .65rem; margin-bottom:.15rem; }
.brand-kicker { color:#5A6C80; font-size:.66rem; font-weight:800; letter-spacing:.16em; }
.brand-name { color:#087E8B; font-size:1.74rem; font-weight:900; line-height:1.14; margin:.26rem 0 .20rem; letter-spacing:-.03em; }
.brand-meta { color:#65768A; font-size:.73rem; }
.sidebar-label { display:block; color:#4F6882; font-weight:800; font-size:.72rem; letter-spacing:.12em; line-height:1.5; padding:.35rem 0 .15rem; margin:0; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] { display:flex; align-items:center; min-height:1.15rem; margin-bottom:.25rem; }
[data-testid="stSidebar"] .st-key-pagina [data-testid="stWidgetLabel"] p { letter-spacing:.12em; font-size:.75rem; font-weight:800; }
[data-testid="stSidebar"] .st-key-pagina { margin-top:.4rem; margin-bottom:.6rem; }
.exec-head { display:flex; align-items:flex-end; justify-content:space-between; gap:.8rem; padding:.08rem .05rem .42rem; border-bottom:1px solid #DDE5EF; }
.exec-kicker { font-size:.63rem; letter-spacing:.16em; color:#087E8B; font-weight:800; }
.exec-title { font-size:1.64rem; font-weight:800; color:#172C45; line-height:1.08; margin:.16rem 0; letter-spacing:-.03em; }
.exec-sub { font-size:.81rem; color:#455B72; line-height:1.22; }
.exec-meta { color:#455F79; font-size:.70rem; text-align:right; white-space:nowrap; padding-bottom:.12rem; }
[data-testid="stMetric"] { background:#FFFFFF; border:1px solid #E0E7F0; border-top:3px solid #087E8B; border-radius:8px; padding:.28rem .52rem .28rem; min-height:62px; box-shadow:0 1px 3px #172C4508; }
[data-testid="stMetricLabel"] p { font-size:.73rem !important; font-weight:700; color:#40566F; line-height:1.08; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] > div { font-size:1.18rem !important; line-height:1.12 !important; font-weight:800; color:#172C45; letter-spacing:-.028em; }
[data-testid="stMetricDelta"] { font-size:.66rem; }
[data-testid="stPlotlyChart"] { background:#FFFFFF; border:1px solid #E0E7F0; border-radius:8px; overflow:hidden; box-shadow:0 1px 3px #172C4508; }
[data-testid="stDataFrame"] { border:1px solid #E0E7F0; border-radius:8px; overflow:hidden; }
[data-baseweb="tab-list"] { gap:1.35rem; }
[data-baseweb="tab"] { height:2.45rem; padding:.15rem .3rem; }
[data-baseweb="tab"] p { font-size:.95rem; font-weight:700; }
[data-baseweb="tab-panel"] { padding-top:.34rem !important; }
[data-testid="stCaptionContainer"] p { font-size:.77rem; color:#455B72; }
[data-testid="stMainBlockContainer"] [data-testid="stWidgetLabel"] p { font-size:.76rem; font-weight:700; color:#40566F; }
[data-testid="stButton"] button, [data-testid="stDownloadButton"] button { font-size:.78rem; min-height:2rem; padding:.25rem .65rem; }
[data-testid="stMarkdownContainer"] h3 { font-size:.98rem; color:#172C45; padding:.12rem 0; }
.exec-note { font-size:.74rem; color:#455B72; padding:.08rem .1rem; line-height:1.3; }
.exec-insight { font-size:.80rem; color:#294B61; padding:.44rem .75rem; line-height:1.32; background:#E8F3F4; border-left:3px solid #087E8B; border-radius:4px; }
@media(max-width:1200px) { [data-testid="stMainBlockContainer"], .block-container { padding-left:.8rem!important; padding-right:.8rem!important; } .exec-title {font-size:1.46rem;} [data-testid="stMetricValue"] {font-size:1.05rem!important;} }
@media(max-width:760px) { .exec-head {display:block;} .exec-meta {text-align:left;margin-top:.4rem;} }

.summary-card { box-sizing:border-box; height:var(--card-height,230px); border:1px solid #E0E7F0; border-radius:10px; background:#fff; box-shadow:0 1px 3px #172C4508; color:#172C45; overflow:hidden; display:flex; flex-direction:column; }
.summary-card * { box-sizing:border-box; font-family:"Aptos","Segoe UI",Arial,sans-serif; }
.summary-card-heading { font-size:14px; font-weight:650; padding:10px 12px 9px; border-bottom:1px solid #E4E9F0; line-height:1.25; }
.channel-body { display:grid; grid-template-columns:minmax(100px, .9fr) minmax(0,1.35fr); gap:10px; align-items:center; flex:1; min-height:0; padding:9px 10px; }
.channel-ring { position:relative; width:100%; max-width:148px; aspect-ratio:1; margin:auto; border-radius:50%; display:grid; place-items:center; }
.channel-center { width:68%; height:68%; background:#fff; border-radius:50%; display:flex; flex-direction:column; justify-content:center; align-items:center; text-align:center; }
.channel-total { color:#172C45; font-size:clamp(15px,1.27vw,20px); font-weight:800; line-height:1.1; white-space:nowrap; letter-spacing:-.04em; }
.channel-caption { color:#687B90; font-size:10px; margin-top:4px; line-height:1.2; }
.channel-list { display:flex; flex-direction:column; gap:5px; min-width:0; }
.channel-item { display:grid; grid-template-columns:9px minmax(0,1fr) auto; align-items:center; column-gap:6px; padding:6px 7px; border-radius:8px; min-height:39px; }
.channel-dot { width:8px; height:8px; border-radius:50%; background:var(--dot); align-self:start; margin-top:3px; }
.channel-name { font-size:11px; color:#24374E; font-weight:650; line-height:1.18; overflow-wrap:anywhere; }
.channel-amount { font-size:10px; color:#455B72; line-height:1.25; margin-top:2px; }
.channel-pct { font-size:12px; color:var(--dot); font-weight:800; white-space:nowrap; align-self:start; }
.category-card { height:auto; min-height:var(--card-height,280px); }
.category-card .channel-body { grid-template-columns:minmax(100px,.8fr) minmax(0,1.3fr); gap:14px; padding:12px; }
.category-card .channel-ring { max-width:190px; }
.category-card .channel-total { font-size:clamp(15px,1.45vw,24px); }
.category-card .channel-name { font-size:12px; }
.category-card .channel-amount { font-size:11px; }
.category-card .channel-pct { font-size:13px; }
.category-card .channel-item { padding:6px 9px; min-height:40px; }
@media(max-width:900px) { .category-card .channel-body { grid-template-columns:1fr; } .category-card .channel-ring { max-width:155px; } }
.zone-list { flex:1; min-height:0; display:flex; flex-direction:column; justify-content:space-evenly; padding:4px 12px 7px; }
.zone-row { display:grid; grid-template-columns:21px minmax(0,1fr) auto 51px; align-items:center; gap:7px; min-height:25px; border-bottom:1px solid #EDF1F5; font-size:12px; line-height:1.2; }
.zone-row:last-child { border-bottom:0; }
.zone-rank { color:#65768A; font-size:10px; font-weight:700; }
.zone-name { font-weight:650; overflow-wrap:anywhere; }
.zone-value { font-weight:750; color:#172C45; white-space:nowrap; font-variant-numeric:tabular-nums; }
.zone-pct { text-align:right; color:#087E8B; font-size:11px; font-weight:700; white-space:nowrap; }
.zone-colhead { display:grid; grid-template-columns:21px minmax(0,1fr) auto 51px; gap:7px; color:#65768A; font-size:10px; padding:6px 12px 0; }
@media(max-width:1050px) { .channel-body { grid-template-columns:minmax(74px,.7fr) minmax(0,1.3fr); gap:6px; padding:6px; } .channel-item { padding:5px; gap:4px; } .channel-name { font-size:10px; } .channel-pct { font-size:11px; } }
</style>
"""

# Alturas fijas en escritorio: dos filas de gráficos, sin ocultar contenido.
H = 222
H_TALL = 258

def encabezado(titulo, subtitulo, fechas=None, meta=None):
    if fechas is not None:
        meta = f"{pd.Timestamp(fechas[0]):%d/%m/%Y} — {pd.Timestamp(fechas[1]):%d/%m/%Y}  ·  MXN"
    st.markdown(f'<div class="exec-head"><div><div class="exec-kicker">FARMA ANALYTICS / INTELIGENCIA COMERCIAL</div>'
                f'<div class="exec-title">{escape(titulo)}</div><div class="exec-sub">{escape(subtitulo)}</div></div>'
                f'<div class="exec-meta">{escape(meta or "México · Datos sintéticos")}</div></div>', unsafe_allow_html=True)


def nota(texto):
    st.markdown(f'<div class="exec-note">{escape(texto)}</div>', unsafe_allow_html=True)


def compacto(x, moneda=False):
    if not np.isfinite(x): return "N/D"
    signo = "$" if moneda else ""
    for factor, unidad in [(1e9," mil M"), (1e6," M"), (1e3," mil")]:
        if abs(x) >= factor: return f"{signo}{x/factor:,.2f}{unidad}"
    return f"{signo}{x:,.2f}" if moneda else f"{x:,.0f}"


def metricas(items, n=4):
    for i in range(0, len(items), n):
        cols = st.columns(min(n, len(items)-i), gap="small")
        for col, item in zip(cols, items[i:i+n]):
            col.metric(item[0], item[1], help=item[2] if len(item)>2 else None)


def grafico(fig, key, height=H, legend=True, legend_pos="bottom"):
    # Tipografia consistente y legible. Reserva espacio para leyendas largas.
    if legend_pos == "right":
        leyenda=dict(orientation="v", x=1.015, xanchor="left", y=1, yanchor="top",
                     font=dict(size=11), title_text="", itemsizing="constant")
        margen=dict(l=18, r=18, t=48, b=34)
    else:
        leyenda=dict(orientation="h", yanchor="top", y=-.15, xanchor="left", x=0,
                     font=dict(size=11), title_text="", itemsizing="constant")
        margen=dict(l=18, r=18, t=48, b=48 if legend else 32)
    fig.update_layout(template="plotly_white", colorway=COLOR, height=height,
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
        font=dict(family=FUENTE, size=12, color="#344A62"),
        title=dict(x=.035, xanchor="left", y=.96, yanchor="top", font=dict(size=15, color="#172C45", family=FUENTE)),
        margin=margen, showlegend=legend, legend=leyenda,
        hoverlabel=dict(namelength=-1, bgcolor="#172C45", font_color="white", font_size=12))
    fig.update_xaxes(showgrid=False, zeroline=False, title_font=dict(size=12), tickfont=dict(size=11), automargin=True, nticks=7)
    fig.update_yaxes(gridcolor="#E7EDF3", zeroline=False, title_font=dict(size=12), tickfont=dict(size=11), automargin=True)
    st.plotly_chart(fig, use_container_width=True, key=key, theme=None, config={"displaylogo":False, "displayModeBar": "hover", "scrollZoom":False, "responsive":True})


def linea(df, x, y, titulo, key, color=None, height=H, markers=False):
    fig = px.line(df, x=x, y=y, color=color, title=titulo, labels=ETIQUETAS, color_discrete_sequence=COLOR, markers=markers)
    fig.update_traces(line=dict(width=2.3), marker=dict(size=4))
    fig.update_xaxes(title_text=None); fig.update_yaxes(title_text=None)
    grafico(fig, key, height, legend=bool(color))


def barras(df, dimension, metrica, titulo, key, top=8, color=None, height=H):
    r = df.sort_values(metrica, ascending=False).head(top).copy()
    fig = px.bar(r, x=metrica, y=dimension, orientation="h", color=color, title=titulo,
        labels=ETIQUETAS, color_discrete_sequence=COLOR)
    fig.update_yaxes(categoryorder="array", categoryarray=r[dimension].astype(str).tolist()[::-1], title_text=None, showgrid=False)
    fig.update_xaxes(title_text=None, showgrid=True, gridcolor="#E9EEF4", tickformat=".2s" if metrica!="margen_pct" else ".1f")
    fig.update_layout(bargap=.3)
    grafico(fig, key, height, legend=False)


def dona(df, dimension, metrica, titulo, key, height=H):
    fig = px.pie(df, names=dimension, values=metrica, hole=.67, title=titulo, color_discrete_sequence=COLOR)
    fig.update_traces(textinfo="percent", textposition="inside", textfont=dict(size=10), hovertemplate="%{label}<br>%{value:,.0f}<br>%{percent}<extra></extra>")
    grafico(fig, key, height, legend=True)


def tabla(df, key, height=510):
    cfg = {c: st.column_config.NumberColumn(ETIQUETAS.get(c, c), format="%.2f") for c in df.columns if c.endswith("_pct")}
    cfg.update({c: st.column_config.NumberColumn(ETIQUETAS.get(c, c), format="$%.2f") for c in df.columns if c.endswith("_mxn") or c in ("precio_promedio", "costo_promedio")})
    cfg.update({c: st.column_config.DateColumn(ETIQUETAS.get(c, c), format="DD/MM/YYYY") for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])})
    st.dataframe(df, hide_index=True, use_container_width=True, height=height, column_config=cfg, key=key)


def descarga(df, nombre, key, label="Descargar CSV"):
    st.download_button(label, df.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8-sig"), file_name=nombre, mime="text/csv", key=key)


def anillo_tarjetas(datos, dimension, metrica, titulo, etiqueta_total, paleta, height=220, moneda=False, clase=""):
    """Anillo con total central y fichas laterales, calculado sobre la vista filtrada."""
    r = datos.sort_values(metrica, ascending=False)
    total = float(r[metrica].sum())
    paradas, filas, descripciones = [], [], []
    cursor = 0.0
    formato = dinero if moneda else numero
    for i, (nombre, valor) in enumerate(r[[dimension, metrica]].itertuples(index=False, name=None)):
        nombre, valor = str(nombre), float(valor)
        color = paleta.get(nombre, COLOR[i % len(COLOR)])
        pct = 100 * valor / total if total > 0 else 0.0
        siguiente = min(100.0, cursor + pct)
        if pct > 0:
            borde = min(.30, pct / 8) if len(r) > 1 else 0
            paradas.extend([f"{color} {cursor:.8f}% {siguiente-borde:.8f}%", f"#FFFFFF {siguiente-borde:.8f}% {siguiente:.8f}%"])
        cursor = siguiente
        exacto = formato(valor)
        texto = compacto(valor, True) if moneda else f"{exacto} u"
        descripciones.append(f"{nombre}: {exacto} ({pct:.1f}%)")
        filas.append(f'<div class="channel-item" style="--dot:{color};background:{color}19" title="{escape(exacto,quote=True)}">'
                     f'<span class="channel-dot"></span><div><div class="channel-name">{escape(nombre)}</div>'
                     f'<div class="channel-amount">{escape(texto)}</div></div><span class="channel-pct">{pct:.1f}%</span></div>')
    fondo = "conic-gradient(" + ",".join(paradas) + ")" if paradas else "#E4E9F0"
    html = (f'<div class="summary-card {clase}" style="--card-height:{height}px"><div class="summary-card-heading">{escape(titulo)}</div>'
            f'<div class="channel-body"><div class="channel-ring" style="background:{fondo}" role="img" aria-label="{escape("; ".join(descripciones),quote=True)}">'
            f'<div class="channel-center" title="{escape(formato(total),quote=True)}"><div class="channel-total">{escape(compacto(total,moneda))}</div>'
            f'<div class="channel-caption">{escape(etiqueta_total)}</div></div></div><div class="channel-list">' + "".join(filas) + '</div></div></div>')
    st.markdown(html, unsafe_allow_html=True)


def resumen_anillo_canales(canales, height=220):
    paleta = {"Farmacia": "#087E8B", "Hospital": "#284B7B", "Comercio electrónico": "#B97716"}
    anillo_tarjetas(canales,"canal","ingresos_mxn","Ingresos por canal","Ingresos MXN",paleta,height,moneda=True)


def participacion_categorias(cats):
    """Ranking de demanda: ancho completo, unidades y participacion del total filtrado."""
    paleta = {"Antigripales":"#087E8B", "Medicamentos crónicos":"#284B7B",
              "Analgésicos":"#996016", "Tos y garganta":"#8C4A7D", "Descongestionantes":"#527E35",
              "Gastrointestinales":"#BA5140", "Vitaminas y suplementos":"#536AB5",
              "Dermatológicos":"#85613E", "Antibióticos":"#367D70"}
    r = cats.sort_values("unidades", ascending=False).copy()
    total = float(r.unidades.sum())
    r["participacion"] = r.unidades / total if total > 0 else 0.0
    etiquetas = [f"{u:,.0f} u  ·  {p:.1%}" for u,p in zip(r.unidades,r.participacion)]
    fig = go.Figure(go.Bar(
        x=r.unidades, y=r.categoria.astype(str), orientation="h",
        marker=dict(color=[paleta.get(str(c), COLOR[0]) for c in r.categoria]),
        text=etiquetas, textposition="outside", cliponaxis=False,
        textfont=dict(size=13, color="#172C45"),
        customdata=r[["participacion"]].to_numpy(),
        hovertemplate="<b>%{y}</b><br>%{x:,.0f} unidades<br>%{customdata[0]:.1%} del total filtrado<extra></extra>"))
    fig.update_layout(title="5. Participación por categoría · unidades vendidas", bargap=.34)
    fig.update_yaxes(title_text=None, categoryorder="array", categoryarray=r.categoria.astype(str).tolist()[::-1], showgrid=False)
    fig.update_xaxes(title_text="Unidades vendidas", tickformat=",.0f", range=[0,max(1,float(r.unidades.max())*1.32)])
    grafico(fig,"med_participacion_barras",max(240, 104+31*len(r)),False)


def resumen_demanda(cat, height=220):
    """Treemap compacto: las tres categorías líderes y el resto agrupado."""
    r = cat.sort_values("unidades", ascending=False)
    total = float(r.unidades.sum())
    elementos = [(str(row.categoria), int(row.unidades), str(row.categoria)) for row in r.head(3).itertuples(index=False)]
    otros = r.iloc[3:]
    if not otros.empty:
        elementos.append((f"Otras {len(otros)} categorías", int(otros.unidades.sum()), ", ".join(otros.categoria.astype(str))))
    etiquetas = [n.replace("Medicamentos crónicos","Medicamentos<br>crónicos").replace("Vitaminas y suplementos","Vitaminas y<br>suplementos").replace(f"Otras {len(otros)} categorías",f"Otras {len(otros)}<br>categorías") for n,_,_ in elementos]
    colores = ["#087E8B", "#284B7B", "#B97716", "#64748B"]
    fig = go.Figure(go.Treemap(labels=etiquetas, parents=[""]*len(elementos), values=[v for _,v,_ in elementos],
        customdata=[[d, v/total if total else 0] for _,v,d in elementos],
        marker=dict(colors=colores[:len(elementos)],line=dict(color="white",width=2)),
        texttemplate="<b>%{label}</b><br>%{customdata[1]:.1%}", textfont=dict(color="white",size=11),
        hovertemplate="%{customdata[0]}<br>%{value:,.0f} unidades<br>%{customdata[1]:.1%} del total<extra></extra>",
        pathbar=dict(visible=False), tiling=dict(pad=2)))
    fig.update_layout(title="Demanda por categoría · % de unidades", uniformtext=dict(minsize=10,mode="hide"))
    grafico(fig,"res_cat",height,False)


def resumen_zonas(zonas, height=234):
    r=zonas.sort_values("ingresos_mxn",ascending=False)
    total=float(r.ingresos_mxn.sum())
    filas=[]
    for i,row in enumerate(r.itertuples(index=False),1):
        valor=float(row.ingresos_mxn)
        pct=100*valor/total if total>0 else 0
        filas.append(f'<div class="zone-row" title="{escape(dinero(valor),quote=True)}"><span class="zone-rank">{i:02d}</span>'
                     f'<span class="zone-name">{escape(str(row.zona))}</span><span class="zone-value">{escape(compacto(valor,True))}</span><span class="zone-pct">{pct:.1f}%</span></div>')
    st.markdown(f'<div class="summary-card" style="--card-height:{height}px"><div class="summary-card-heading">Ingresos por zona</div>'
                '<div class="zone-colhead"><span></span><span>Zona</span><span>Ingresos</span><span style="text-align:right">% total</span></div>'
                '<div class="zone-list">'+"".join(filas)+'</div></div>',unsafe_allow_html=True)


def resumen_margen(cat, margen_global, height=234):
    r=cat.dropna(subset=["margen_pct"]).sort_values("margen_pct")
    if r.empty:
        st.info("Sin margen calculable."); return
    colores=["#087E8B" if v>=margen_global else "#7791A7" for v in r.margen_pct]
    fig=go.Figure(go.Scatter(x=r.margen_pct,y=r.categoria.astype(str),mode="markers+text",
        marker=dict(size=9,color=colores,line=dict(width=.8,color="white")),
        text=[f"{v:.1f}%" for v in r.margen_pct],textposition="middle right",textfont=dict(size=10,color="#344A62"),
        hovertemplate="%{y}<br>Margen: %{x:.2f}%<extra></extra>",cliponaxis=False))
    minimo=float(min(r.margen_pct.min(),margen_global)); maximo=float(max(r.margen_pct.max(),margen_global))
    amplitud=max(maximo-minimo,3)
    fig.add_vline(x=margen_global,line_width=1.6,line_dash="dot",line_color="#B97716")
    fig.update_layout(title=f"Margen por categoría · global {margen_global:.1f}%")
    fig.update_xaxes(title_text=None,ticksuffix="%",tickformat=".0f",range=[minimo-amplitud*.18,maximo+amplitud*.45])
    fig.update_yaxes(title_text=None,showgrid=True,categoryorder="array",categoryarray=r.categoria.astype(str).tolist())
    grafico(fig,"res_margen",height,False)


def resumen(df, fechas):
    encabezado("Resumen general", "Resultados, demanda y rentabilidad del negocio", fechas)
    ingresos = df.ingresos_mxn.sum(); costo = df.costo_total_mxn.sum(); utilidad = df.utilidad_bruta_mxn.sum(); unidades = df.unidades.sum()
    margen_global=100*division(utilidad,ingresos)
    metricas([("Ingresos", compacto(ingresos, True), dinero(ingresos)), ("Utilidad", compacto(utilidad, True), dinero(utilidad)),
        ("Margen", porcentaje(margen_global)), ("Costo", compacto(costo, True), dinero(costo)),
        ("Unidades", compacto(unidades), numero(unidades)), ("Ventas", compacto(len(df)), numero(len(df))),
        ("Sucursales", numero(df.id_sucursal.nunique())), ("Medicamentos", numero(df.producto.nunique()))], n=8)
    panel, detalle_tab = st.tabs(["Panel ejecutivo", "Ranking y exportación"])
    with panel:
        m = mensual(df, fechas); cat = agregar(df, ["categoria"]); z = agregar(df, ["zona"]); p = agregar(df, ["producto","categoria"])
        a,b,c = st.columns([1.43,1.18,1.08],gap="small")
        with a:
            x = m.melt(id_vars="periodo", value_vars=["ingresos_mxn","costo_total_mxn","utilidad_bruta_mxn"], var_name="concepto",value_name="MXN")
            x["concepto"] = x.concepto.map({"ingresos_mxn":"Ingresos","costo_total_mxn":"Costo","utilidad_bruta_mxn":"Utilidad"})
            linea(x,"periodo","MXN","Evolución mensual de resultados","res_serie","concepto",height=220)
        with b: resumen_anillo_canales(agregar(df,["canal"]),220)
        with c: resumen_demanda(cat,220)
        a,b,c = st.columns([1.43,1.18,1.08],gap="small")
        with a: barras(p,"producto","ingresos_mxn","Top 8 medicamentos por ingreso","res_med",top=8,height=234)
        with b: resumen_zonas(z,234)
        with c: resumen_margen(cat,margen_global,234)
    with detalle_tab:
        ranking = agregar(df,["producto","categoria"]).sort_values("ingresos_mxn",ascending=False)
        tabla(ranking,"res_tabla",height=450)
        descarga(ranking,"resumen_medicamentos.csv","res_descarga")
    nota("MXN nominales · venta = línea transaccional · margen = utilidad / ingreso · línea punteada = margen global. El mapa de rectángulos agrupa las categorías menores.")

def nombre_mes(fecha):
    f = pd.Timestamp(fecha)
    return f"{MESES[f.month-1]} {f.year}"


def eje_temporal(fig, metrica):
    fig.update_xaxes(title_text=None)
    fig.update_yaxes(title_text=None, tickformat=".2s", tickprefix="$" if metrica.endswith("_mxn") else "", rangemode="tozero")
    return fig


def linea_pico(r, x, y, titulo, key, height=264, orden=None, labels=None, marcas=False):
    """Serie con un marcador visible en el máximo del indicador seleccionado."""
    r = r.sort_values(x) if orden is None else r
    if r.empty:
        st.info("Sin datos para este periodo."); return
    es_mxn = y.endswith("_mxn")
    fmt = "$%{y:,.0f}" if es_mxn else "%{y:,.0f}"
    hover = "%{x}<br>"+fmt+"<extra></extra>"
    if pd.api.types.is_datetime64_any_dtype(r[x]): hover = "%{x|%m/%Y}<br>"+fmt+"<extra></extra>"
    fig=go.Figure(go.Scatter(x=r[x],y=r[y],mode="lines+markers" if marcas or len(r)==1 else "lines",line=dict(color=COLOR[0],width=2.7),marker=dict(size=5),hovertemplate=hover,showlegend=False))
    mejor = r.loc[r[y].idxmax()]
    pico = compacto(mejor[y],es_mxn)
    fig.add_trace(go.Scatter(x=[mejor[x]],y=[mejor[y]],mode="markers+text",marker=dict(size=11,color="#C58422",line=dict(color="white",width=1.5)),text=[pico],textposition="top center",textfont=dict(size=12,color="#81530B"),hovertemplate=hover,showlegend=False))
    fig.update_layout(title=titulo)
    eje_temporal(fig,y)
    if orden is not None:
        fig.update_xaxes(type="category",categoryorder="array",categoryarray=orden,tickmode="array",tickvals=orden,ticktext=labels or orden)
    elif pd.api.types.is_datetime64_any_dtype(r[x]):
        fig.update_xaxes(tickformat="%Y" if (r[x].max()-r[x].min()).days>1100 else "%m/%y")
    else:
        fig.update_xaxes(tickformat="d", dtick=1 if len(r)<=8 else 2)
    if r[y].min()>=0 and r[y].max()>0: fig.update_yaxes(range=[0,float(r[y].max())*1.20])
    grafico(fig,key,height,False)


def temporal(df, fechas):
    encabezado("Análisis temporal", "Cuándo se vende más y cómo evoluciona la demanda en el tiempo", fechas)
    m=mensual(df,fechas)
    with st.sidebar:
        with st.popover("Opciones de la página", use_container_width=True):
            metrica=st.selectbox("Indicador de ventas",["unidades","ingresos_mxn","ventas","utilidad_bruta_mxn"],format_func=lambda x: ETIQUETAS[x],key="temp_metrica")
    es_mxn=metrica.endswith("_mxn")
    indicador={"unidades":"Unidades vendidas","ingresos_mxn":"Ingresos netos","ventas":"Líneas de venta","utilidad_bruta_mxn":"Utilidad bruta"}[metrica]
    an=m.assign(anio=m.periodo.dt.year).groupby("anio",as_index=False)[metrica].sum()
    q=m.assign(trimestre=m.periodo.dt.to_period("Q").dt.start_time).groupby("trimestre",as_index=False)[metrica].sum()
    cal=m.assign(mes=m.periodo.dt.month).groupby("mes",as_index=False)[metrica].mean()
    cal["mes_nombre"]=cal.mes.map(dict(enumerate(MESES,1)))
    mejor_anio=an.loc[an[metrica].idxmax()]; mejor_mes=m.loc[m[metrica].idxmax()]
    metricas([("Año líder",f"{int(mejor_anio.anio)} · {compacto(mejor_anio[metrica],es_mxn)}",f"Máximo por {indicador}."),
              ("Mes líder",f"{nombre_mes(mejor_mes.periodo)} · {compacto(mejor_mes[metrica],es_mxn)}",f"Mes exacto con mayor {indicador.lower()}."),
              (indicador+" total",compacto(m[metrica].sum(),es_mxn)),
              ("Promedio mensual",compacto(m[metrica].mean(),es_mxn))])

    cats=opciones(df.categoria)
    idx=pd.MultiIndex.from_product([m.periodo,cats],names=["periodo","categoria"])
    if metrica=="ventas": detalle_cat=df.groupby(["periodo","categoria"],observed=True).size()
    else: detalle_cat=df.groupby(["periodo","categoria"],observed=True)[metrica].sum()
    serie=detalle_cat.reindex(idx,fill_value=0).rename(metrica).reset_index()

    m2=m.copy()
    m2["promedio_12m"]=m2[metrica].rolling(12,min_periods=1).mean()
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=m2.periodo,y=m2[metrica],name="Ventas mensuales",mode="lines",line=dict(color=COLOR[0],width=2.8),hovertemplate=("%{x|%m/%Y}<br>"+("$%{y:,.0f}" if es_mxn else "%{y:,.0f}")+"<extra></extra>")))
    fig.add_trace(go.Scatter(x=m2.periodo,y=m2["promedio_12m"],name="Tendencia 12 meses",mode="lines",line=dict(color=COLOR[2],width=2.6,dash="dash"),hovertemplate=("Tendencia 12M<br>%{x|%m/%Y}<br>"+("$%{y:,.0f}" if es_mxn else "%{y:,.0f}")+"<extra></extra>")))
    pico_idx=m2[metrica].idxmax()
    fig.add_trace(go.Scatter(x=[m2.loc[pico_idx,"periodo"]],y=[m2.loc[pico_idx,metrica]],name="Mes máximo",mode="markers+text",marker=dict(color="#E0A100",size=11),text=[nombre_mes(m2.loc[pico_idx,"periodo"])],textposition="top center",hovertemplate=(nombre_mes(m2.loc[pico_idx,"periodo"]) + "<br>" + (f"${m2.loc[pico_idx,metrica]:,.0f}" if es_mxn else f"{m2.loc[pico_idx,metrica]:,.0f}") + "<extra></extra>")))
    fig.update_layout(title="1. Evolución de ventas por mes a lo largo de los años",hovermode="x unified")
    eje_temporal(fig,metrica)
    fig.update_xaxes(tickformat="%Y")

    detalle_serie=serie.copy()
    fig2=px.line(detalle_serie,x="periodo",y=metrica,color="categoria",title="2. Evolución mensual por categoría",labels=ETIQUETAS,color_discrete_sequence=COLOR,category_orders={"categoria":cats})
    fig2.update_traces(line=dict(width=2.15),mode="lines")
    eje_temporal(fig2,metrica)
    fig2.update_xaxes(tickformat="%Y" if len(m)>36 else "%m/%y")

    grafico(fig,"temp_total_grande",360,True)
    grafico(fig2,"temp_categoria_linea",350,True,legend_pos="right")

    a,b,c=st.columns([1,1.15,1],gap="small")
    with a: linea_pico(an,"anio",metrica,"3. Evolución anual","temp_anual",280,marcas=True)
    with b: linea_pico(q,"trimestre",metrica,"4. Evolución por quarter","temp_trimestre",280,marcas=len(q)<=16)
    with c: linea_pico(cal,"mes_nombre",metrica,"5. Mes del calendario con mayor venta","temp_mes_calendario",280,orden=[v for v in MESES if v in cal.mes_nombre.tolist()],marcas=True)
    with st.sidebar:
        with st.popover("Exportar", use_container_width=True):
            descarga(serie,"evolucion_mensual_por_categoria.csv","temp_descarga","Descargar tendencia por categoría")
    nota(f"Indicador: {indicador} · la gráfica principal muestra el valor mensual y su tendencia móvil de 12 meses. El punto dorado marca el mes de mayor venta. 2026 termina en agosto y el promedio por mes del calendario usa los meses disponibles.")


def geografico(df, fechas):
    encabezado("Análisis geográfico", "Cobertura territorial y desempeño de la red comercial", fechas)
    with st.sidebar:
        with st.popover("Opciones de la página", use_container_width=True):
            metrica=st.selectbox("Indicador",["ingresos_mxn","unidades","utilidad_bruta_mxn","ventas"],format_func=lambda x:ETIQUETAS[x],key="geo_metrica")
    suc=agregar(df,["id_sucursal","sucursal","zona","estado","ciudad","latitud","longitud"])
    z=agregar(df,["zona"]); est=agregar(df,["estado"])
    metricas([("Zonas",numero(df.zona.nunique())),("Estados",numero(df.estado.nunique())),("Sucursales",numero(df.id_sucursal.nunique())),("Zona líder",str(z.loc[z[metrica].idxmax(),"zona"]))])
    panel,tendencia,detail=st.tabs(["Mapa y desempeño","Tendencia regional","Detalle por sucursal"])
    with panel:
        a,b,c=st.columns([1,1,1.15],gap="small")
        with a: barras(z,"zona",metrica,"Desempeño por zona","geo_zona",height=230)
        with b: barras(est,"estado",metrica,"Top 8 estados","geo_estados",top=8,height=230)
        with c: barras(suc,"sucursal",metrica,"Top 8 sucursales","geo_suc",top=8,color="zona",height=230)
        suc["tam_mapa"]=suc[metrica].abs().clip(lower=1e-9)
        ancho=float(suc.longitud.max()-suc.longitud.min()); alto=float(suc.latitud.max()-suc.latitud.min())
        zoom=9 if len(suc)==1 else float(np.clip(np.log2(340/max(ancho,2*alto,1)),3.4,8.3))
        centro={"lat":float((suc.latitud.min()+suc.latitud.max())/2),"lon":float((suc.longitud.min()+suc.longitud.max())/2)}
        fig=px.scatter_map(suc,lat="latitud",lon="longitud",size="tam_mapa",color="zona",hover_name="sucursal",hover_data={"estado":True,"ciudad":True,"unidades":":,","ingresos_mxn":":,.2f","utilidad_bruta_mxn":":,.2f","ventas":":,","latitud":False,"longitud":False,"tam_mapa":False},size_max=42,zoom=zoom,center=centro,map_style="carto-positron",title="Mapa ejecutivo de sucursales · "+ETIQUETAS[metrica],labels=ETIQUETAS,color_discrete_sequence=COLOR)
        fig.update_traces(marker_opacity=.9)
        fig.update_layout(margin=dict(l=8,r=8,t=48,b=10))
        grafico(fig,"geo_mapa",480,True,legend_pos="right")
        nota("Tamaño del punto = magnitud del indicador · color = zona. El mapa se centra automáticamente en las sucursales visibles y utiliza una base cartográfica clara para escritorio.")
    with tendencia:
        linea(agregar(df,["periodo","zona"]).sort_values("periodo"),"periodo",metrica,"Evolución mensual por zona","geo_serie","zona",520)
    with detail:
        out=suc.drop(columns=["tam_mapa"],errors="ignore").sort_values(metrica,ascending=False)
        tabla(out,"geo_tabla",height=510); descarga(out,"analisis_geografico_sucursales.csv","geo_descarga")

def medicamentos(df, fechas):
    encabezado("Análisis de medicamentos", "Portafolio, demanda, precio y rentabilidad", fechas)
    p=agregar(df,["producto","categoria","subcategoria"])
    cats=agregar(df,["categoria"])
    with st.sidebar:
        with st.popover("Opciones de la página", use_container_width=True):
            metrica=st.selectbox("Ordenar ranking por",["unidades","ingresos_mxn","utilidad_bruta_mxn","margen_pct"],format_func=lambda x:ETIQUETAS[x],key="med_metrica")
            posibles=opciones(p.producto)
            if "med_evol" in st.session_state: st.session_state.med_evol=[v for v in st.session_state.med_evol if v in posibles]
            defaults=p.nlargest(min(4,len(p)),"unidades").producto.tolist()
            selec=st.multiselect("Medicamentos a comparar",posibles,default=defaults if "med_evol" not in st.session_state else None,max_selections=5,key="med_evol")
    metricas([("Medicamentos",numero(len(p))), ("Categorías",numero(df.categoria.nunique())),
        ("Precio medio",dinero(division(df.ingresos_mxn.sum(),df.unidades.sum()))), ("Margen bruto",porcentaje(100*division(df.utilidad_bruta_mxn.sum(),df.ingresos_mxn.sum())))])
    panel,detail=st.tabs(["Panel ejecutivo","Indicadores por producto"])
    with panel:
        a,b=st.columns([1.05,1.55],gap="small")
        with a:
            barras(p,"producto",metrica,"1. Top 10 medicamentos","med_top",top=10,color=None,height=330)
        with b:
            if selec:
                series=df[df.producto.isin(selec)].groupby(["periodo","producto"],observed=True,as_index=False).unidades.sum()
                linea(series.sort_values("periodo"),"periodo","unidades","2. Evolución mensual de medicamentos clave","med_serie","producto",330)
            else:
                st.info("Selecciona medicamentos para comparar en Opciones de la página.")

        a,b=st.columns([1.2,1],gap="small")
        with a:
            top=p.nlargest(8,"ingresos_mxn").copy()
            top["precio_texto"]=top["precio_promedio"].round(2)
            fig=go.Figure()
            fig.add_trace(go.Bar(y=top["producto"],x=top["precio_promedio"],name="Precio neto",orientation="h",marker_color=COLOR[0],text=[f"${v:,.0f}" for v in top["precio_promedio"]],textposition="outside"))
            fig.add_trace(go.Bar(y=top["producto"],x=top["costo_promedio"],name="Costo unitario",orientation="h",marker_color=COLOR[2],text=[f"${v:,.0f}" for v in top["costo_promedio"]],textposition="outside"))
            fig.update_layout(barmode="group",title="3. Precio y costo unitario · top 8")
            fig.update_yaxes(categoryorder="array",categoryarray=top["producto"].tolist()[::-1],title_text=None)
            fig.update_xaxes(title_text="MXN")
            grafico(fig,"med_precio",280,True)
        with b:
            fig=px.scatter(p,x="precio_promedio",y="margen_pct",size="ingresos_mxn",color="categoria",hover_name="producto",hover_data={"unidades":":,","utilidad_bruta_mxn":":,.2f"},size_max=32,title="4. Precio vs. rentabilidad",labels=ETIQUETAS,color_discrete_sequence=COLOR)
            fig.update_traces(marker=dict(line=dict(width=.8,color="#FFFFFF"),opacity=.82))
            fig.update_xaxes(title_text="Precio promedio (MXN)")
            fig.update_yaxes(title_text="Margen bruto (%)")
            grafico(fig,"med_scatter",280,True,legend_pos="right")

        # Fila inferior: un solo panel de ancho completo para todas las categorias.
        participacion_categorias(cats)
        nota("Se priorizan comparaciones más claras: ranking, tendencia de productos clave, estructura de precios y rentabilidad del portafolio.")
    with detail:
        p=p.sort_values(metrica,ascending=False)
        tabla(p,"med_tabla",height=510)
        descarga(p,"analisis_medicamentos.csv","med_descarga")


def detalle(df, fechas):
    encabezado("Detalle de ventas", "Exploración transaccional · 51 variables disponibles", fechas)
    # Mantiene todos los controles en una barra, sin ocupar filas innecesarias.
    a,b,c,d=st.columns([2.2,1.15,.8,.85],gap="small")
    texto=a.text_input("Buscar medicamento, sucursal o ID",placeholder="Ej. Antigripal, Monterrey o 12345",key="det_buscar")
    orden=b.selectbox("Ordenar por",["fecha","ingresos_mxn","unidades","utilidad_bruta_mxn","id_venta"],format_func=lambda x:ETIQUETAS.get(x,x),key="detalle_orden")
    tamanio=c.selectbox("Filas / página",[100,250,500,1000],key="detalle_tamanio")
    with d:
        st.caption("Configuración")
        with st.popover("Columnas y orden",use_container_width=True):
            favoritas=["id_venta","fecha","hora_venta","producto","categoria","zona","estado","sucursal","canal","unidades","precio_final_mxn","costo_unitario_mxn","descuento","ingresos_mxn","costo_total_mxn","utilidad_bruta_mxn"]
            columnas=st.multiselect("Columnas visibles",df.columns.tolist(),default=[c for c in favoritas if c in df],key="detalle_columnas")
            desc=st.checkbox("Orden descendente",value=True,key="detalle_desc")
    if texto.strip():
        t=texto.strip(); mask=df.producto.astype(str).str.contains(t,case=False,regex=False) | df.sucursal.astype(str).str.contains(t,case=False,regex=False)
        if t.isdecimal(): mask |= df.id_venta.eq(int(t))
        df=df.loc[mask]
    if df.empty: st.info("No hay ventas que coincidan con la búsqueda."); return
    if not columnas: st.info("Selecciona al menos una columna en Columnas y orden."); return
    metricas([("Registros encontrados",compacto(len(df)),numero(len(df))), ("Unidades",compacto(df.unidades.sum()),numero(df.unidades.sum())), ("Ingresos netos",compacto(df.ingresos_mxn.sum(),True),dinero(df.ingresos_mxn.sum())), ("Utilidad bruta",compacto(df.utilidad_bruta_mxn.sum(),True),dinero(df.utilidad_bruta_mxn.sum()))])
    total=(len(df)+tamanio-1)//tamanio
    if st.session_state.get("detalle_pagina",1)>total: st.session_state.detalle_pagina=1
    a,b,c=st.columns([1,1.5,1.5],gap="small")
    pagina=int(a.number_input(f"Página de {total:,}",min_value=1,max_value=total,value=1,step=1,key="detalle_pagina"))
    ids=df[orden].sort_values(ascending=not desc,kind="stable").index[(pagina-1)*tamanio:pagina*tamanio]; vista=df.loc[ids,columnas]
    with b:
        st.caption("Exportación de registros visibles")
        descarga(vista,f"detalle_pagina_{pagina}.csv","det_pagina","Descargar página")
    with c:
        st.caption("Exportación masiva")
        with st.popover("Todos los resultados",use_container_width=True):
            if len(df)<=100_000:
                if st.checkbox("Preparar CSV",key="det_preparar"): descarga(df[columnas],"ventas_filtradas.csv","det_completo","Descargar filtrados")
            else: st.caption("Filtra hasta 100,000 registros para habilitar la descarga completa. El CSV original conserva el millón de registros.")
    tabla(vista,"det_tabla",height=490)
    nota(f"Mostrando {(pagina-1)*tamanio+1:,}–{min(pagina*tamanio,len(df)):,} de {len(df):,} líneas. Desplázate dentro de la tabla para consultar filas y columnas.")


def niveles_demanda(df, validacion, corte):
    """Clasificacion auxiliar, a partir de un umbral anterior a la validacion.
    No es un segundo modelo entrenado: convierte unidades en demanda normal/alta.
    """
    llaves=["producto","zona"]
    pares=validacion[llaves].drop_duplicates()
    inicio=df.periodo.min()
    meses=pd.date_range(inicio,pd.Timestamp(corte)-pd.offsets.MonthBegin(1),freq="MS")
    if len(meses)==0: return None
    h=df.loc[df.periodo.lt(corte),["periodo","producto","zona","unidades"]]
    h=h.groupby(["producto","zona","periodo"],observed=True,as_index=False).unidades.sum()
    h=h.merge(pares,on=llaves,how="inner")
    calendario=pares.merge(pd.DataFrame({"periodo":meses}),how="cross")
    h=calendario.merge(h,on=llaves+["periodo"],how="left")
    h["unidades"]=h.unidades.fillna(0)
    umbral=h.groupby(llaves,observed=True,as_index=False).unidades.quantile(.75).rename(columns={"unidades":"umbral_alta"})
    v=validacion.merge(umbral,on=llaves,how="left")
    real=v.unidades_observadas.gt(v.umbral_alta).astype(int).to_numpy()
    pred=v.pred_gradient_boosting.gt(v.umbral_alta).astype(int).to_numpy()
    matriz=np.zeros((2,2),dtype=int)
    np.add.at(matriz,(real,pred),1)
    return matriz


def simular_mejora(rmse, meses):
    """Escenario de aprendizaje ilustrativo; no reentrena ni altera la validacion."""
    fracciones=np.array([.25,.50,.75,1.])
    factores=np.array([1.85,1.50,1.22,1.00])
    return pd.DataFrame({"fraccion":fracciones,"meses":np.maximum(1,np.rint(meses*fracciones)).astype(int),"rmse":rmse*factores})


def panel_validacion(df,v,resultados,corte_validacion):
    est,gb=resultados
    mae=gb["MAE (unidades)"]; rmse=gb["RMSE (unidades)"]
    matriz=niveles_demanda(df,v,corte_validacion)
    acierto=100*division(np.trace(matriz),matriz.sum()) if matriz is not None else np.nan
    mejora=100*(1-division(gb["WAPE (%)"],est["WAPE (%)"]))
    metricas([("Error medio (MAE)",f"{mae:,.1f} u","Desviación absoluta media por medicamento, zona y mes."),
              ("Error RMS (RMSE)",f"{rmse:,.1f} u","Raíz del error cuadrático medio; penaliza más los errores grandes. Menor es mejor."),
              ("Acierto en nivel de demanda",porcentaje(acierto),"Porcentaje de demanda normal o alta correctamente identificado. No mide exactitud de unidades."),
              ("Reducción del error relativo",porcentaje(mejora),"Comparación del WAPE de Gradient Boosting frente al modelo estacional. Un valor negativo significa que empeoró.")])
    if matriz is not None:
        deteccion=100*division(matriz[1,1],matriz[1,:].sum())
        mensaje=f"Lectura ejecutiva: la desviación media es de {mae:,.1f} unidades por medicamento, zona y mes. Se detecta el {porcentaje(deteccion)} de los casos de demanda alta."
        st.markdown(f'<div class="exec-insight">{escape(mensaje)}</div>',unsafe_allow_html=True)
    a,b=st.columns([1.65,1],gap="small")
    with a:
        vm=v.groupby("periodo",as_index=False)[["unidades_observadas","pred_gradient_boosting"]].sum().sort_values("periodo")
        fig=go.Figure()
        fig.add_trace(go.Scatter(x=vm.periodo,y=vm.unidades_observadas,name="Ventas observadas",mode="lines+markers",line=dict(color=COLOR[0],width=3),marker=dict(size=6),hovertemplate="Observado: %{y:,.0f} u<extra></extra>"))
        fig.add_trace(go.Scatter(x=vm.periodo,y=vm.pred_gradient_boosting,name="Ventas estimadas",mode="lines+markers",line=dict(color=COLOR[2],width=2.7,dash="dash"),marker=dict(size=6),hovertemplate="Estimado: %{y:,.0f} u<extra></extra>"))
        fig.update_layout(title="Ventas observadas vs. pronosticadas",hovermode="x unified")
        fig.update_xaxes(tickformat="%m/%y"); fig.update_yaxes(tickformat=".2s",rangemode="tozero")
        grafico(fig,"pred_validacion",246,True)
    with b:
        if matriz is None:
            st.info("No hay histórico anterior a la validación para definir el umbral de demanda.")
        else:
            etiquetas=["Normal","Alta"]
            # Diagonal correcta; fuera de diagonal, alertas falsas u omitidas.
            desc=np.array([["Normal correcto","Falsa alerta"],["Alta no detectada","Alta correcta"]])
            # Verde: clasificacion correcta. Ambar: alerta falsa u omitida.
            aciertos=np.array([[1,0],[0,1]])
            custom=np.empty((2,2,2),dtype=object); custom[:,:,0]=matriz; custom[:,:,1]=desc
            fig=go.Figure(go.Heatmap(z=aciertos,x=etiquetas,y=etiquetas,customdata=custom,colorscale=[[0,"#FBE7D9"],[.499,"#FBE7D9"],[.5,"#D9EFE8"],[1,"#D9EFE8"]],showscale=False,zmin=0,zmax=1,xgap=3,ygap=3,hovertemplate="Demanda observada: %{y}<br>Demanda prevista: %{x}<br>%{customdata[1]}: %{customdata[0]:,} casos<extra></extra>"))
            for i,ey in enumerate(etiquetas):
                for j,ex in enumerate(etiquetas):
                    fig.add_annotation(x=ex,y=ey,text=f"<b>{matriz[i,j]:,}</b><br>{desc[i,j]}",showarrow=False,font=dict(size=12,color="#14664E" if i==j else "#8B4B20"))
            fig.update_layout(title="Matriz de confusión · nivel de demanda")
            fig.update_xaxes(title_text="Demanda prevista",side="bottom",tickmode="array",tickvals=etiquetas)
            fig.update_yaxes(title_text="Demanda observada",autorange="reversed",tickmode="array",tickvals=etiquetas,showgrid=False)
            grafico(fig,"pred_confusion",246,False)
    a,b=st.columns([1.2,1.45],gap="small")
    with a:
        comparacion=pd.DataFrame(resultados).melt(id_vars="Modelo",value_vars=["MAE (unidades)","RMSE (unidades)"],var_name="Indicador",value_name="Error")
        comparacion["Modelo"]=comparacion.Modelo.replace({"Ingenuo estacional":"Estacional"})
        comparacion["Indicador"]=comparacion.Indicador.str.replace(" (unidades)","",regex=False)
        fig=px.bar(comparacion,x="Indicador",y="Error",color="Modelo",barmode="group",title="Comparación de errores · menor es mejor",color_discrete_map={"Estacional":"#9AA8BC","Gradient Boosting":"#67478C"},text_auto=".1f")
        fig.update_traces(textposition="outside",cliponaxis=False)
        fig.update_xaxes(title_text=None); fig.update_yaxes(title_text="Unidades",range=[0,comparacion.Error.max()*1.25 if comparacion.Error.max()>0 else 1])
        grafico(fig,"pred_errores_comparados",246,True)
    with b:
        meses=max(1,(pd.Timestamp(corte_validacion).to_period("M")-df.periodo.min().to_period("M")).n)
        curva=simular_mejora(rmse,meses)
        x=[f"{int(p*100)}%" for p in curva.fraccion]
        fig=go.Figure()
        fig.add_trace(go.Scatter(x=x[:-1],y=curva.rmse.iloc[:-1],mode="lines+markers+text",name="Escenario simulado",line=dict(color=COLOR[2],width=2.7,dash="dash"),marker=dict(size=9),text=[f"{r:.1f}" for r in curva.rmse.iloc[:-1]],textposition="top center",customdata=curva.meses.iloc[:-1],hovertemplate="Histórico disponible: %{x}<br>%{customdata} meses<br>RMSE supuesto: %{y:.1f} u<extra></extra>"))
        fig.add_trace(go.Scatter(x=x[-2:],y=curva.rmse.iloc[-2:],mode="lines",line=dict(color=COLOR[2],width=2.7,dash="dash"),showlegend=False,hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=x[-1:],y=curva.rmse.iloc[-1:],mode="markers+text",name="Error observado",marker=dict(color=COLOR[0],size=12),text=[f"{rmse:.1f}"],textposition="top center",customdata=curva.meses.iloc[-1:],hovertemplate="100% del histórico previo a validación<br>%{customdata} meses<br>RMSE observado: %{y:.1f} u<extra></extra>"))
        fig.update_layout(title="Más datos, menor error · simulación ilustrativa")
        fig.update_xaxes(title_text="Histórico disponible",type="category",categoryorder="array",categoryarray=x)
        fig.update_yaxes(title_text="RMSE (unidades)",range=[0,max(1,curva.rmse.max()*1.23)])
        grafico(fig,"pred_aprendizaje_simulado",246,True)
    nota(f"Validación observada: {v.periodo.min():%m/%Y}–{v.periodo.max():%m/%Y} · {len(v):,} casos medicamento × zona × mes. Demanda alta = por encima del percentil 75 de su histórico anterior al corte. Verde = acierto, ámbar = error; la matriz clasifica el pronóstico, no es otro modelo. Curva de aprendizaje SIMULADA: multiplica el RMSE observado por 1.85, 1.50, 1.22 y 1.00; no representa reentrenamientos reales.")


def ranking_pronostico(datos, dimension, titulo, key, color_base, color_lider, top=8, height=232):
    r = datos.nlargest(top,"unidades_pronosticadas").copy()
    colores = [color_lider] + [color_base] * max(0,len(r)-1)
    fig = go.Figure(go.Bar(x=r.unidades_pronosticadas,y=r[dimension].astype(str),orientation="h",
        marker=dict(color=colores),text=[numero(v) for v in r.unidades_pronosticadas],textposition="outside",
        textfont=dict(size=10,color="#344A62"),cliponaxis=False,
        hovertemplate="%{y}<br>Unidades esperadas: %{x:,.0f}<extra></extra>"))
    fig.update_layout(title=titulo,bargap=.3)
    fig.update_yaxes(title_text=None,categoryorder="array",categoryarray=r[dimension].astype(str).tolist()[::-1],showgrid=False)
    fig.update_xaxes(title_text=None,tickformat=".2s",range=[0,max(1,float(r.unidades_pronosticadas.max())*1.20)],showgrid=True,gridcolor="#E9EEF4")
    grafico(fig,key,height,False)


def predicciones(df, filtros):
    encabezado("Predicciones", "Qué esperamos vender en los próximos meses y dónde estará la mayor oportunidad comercial", meta="Histórico hasta 31/08/2026 · MXN")
    f=auxiliar(PRONOSTICO,["periodo","producto","categoria","zona","unidades_pronosticadas","ingresos_estimados_mxn"])
    if f is None: st.warning(f"Coloca {PRONOSTICO} junto a app.py o el ZIP verificado completo."); return
    f=f.loc[filtrar(f,filtros)].copy()
    if f.empty: st.warning("No existen pronósticos para los filtros seleccionados."); return
    meses=sorted(f.periodo.unique()); etiquetas={pd.Timestamp(m).strftime("%Y-%m"):pd.Timestamp(m) for m in meses}
    with st.sidebar:
        with st.popover("Opciones de la página", use_container_width=True):
            if "pred_meses" in st.session_state: st.session_state.pred_meses=[x for x in st.session_state.pred_meses if x in etiquetas]
            seleccion=st.multiselect("Meses de pronóstico",list(etiquetas),default=list(etiquetas) if "pred_meses" not in st.session_state else None,key="pred_meses")
            n_hist=st.slider("Meses históricos visibles",12,60,24,step=6,key="pred_historico")
            metrica=st.radio("Indicador de serie",["unidades","ingresos_mxn"],format_func=lambda x:ETIQUETAS[x],key="pred_metrica")
    if not seleccion: st.info("Selecciona uno o más meses de pronóstico."); return
    f=f[f.periodo.isin([etiquetas[m] for m in seleccion])]
    z=f.groupby("zona",as_index=False,observed=True).agg(unidades_pronosticadas=("unidades_pronosticadas","sum"),ingresos_estimados_mxn=("ingresos_estimados_mxn","sum"))
    p=f.groupby(["producto","categoria"],as_index=False,observed=True).agg(unidades_pronosticadas=("unidades_pronosticadas","sum"),ingresos_estimados_mxn=("ingresos_estimados_mxn","sum"))
    fm_real=f.groupby("periodo",as_index=False).agg(unidades_pronosticadas=("unidades_pronosticadas","sum"),ingresos_estimados_mxn=("ingresos_estimados_mxn","sum")).sort_values("periodo")
    v=auxiliar(VALIDACION,["periodo","producto","categoria","zona","unidades_observadas","pred_ingenuo_estacional","pred_gradient_boosting"])
    resultados=[]
    corte_validacion=v.periodo.min() if v is not None and not v.empty else None
    if v is not None:
        v=v.loc[filtrar(v,filtros)]
        if not v.empty:
            obs=v.unidades_observadas
            for nombre,col in [("Ingenuo estacional","pred_ingenuo_estacional"),("Gradient Boosting","pred_gradient_boosting")]:
                err=v[col]-obs; resultados.append({"Modelo":nombre,"MAE (unidades)":err.abs().mean(),"RMSE (unidades)":np.sqrt((err**2).mean()),"WAPE (%)":100*division(err.abs().sum(),obs.abs().sum())})
    enero = fm_real.loc[fm_real.periodo.eq(pd.Timestamp("2027-01-01"))]
    enero_u = enero.unidades_pronosticadas.iloc[0] if not enero.empty else np.nan
    enero_ing = enero.ingresos_estimados_mxn.iloc[0] if not enero.empty else np.nan
    pico = fm_real.loc[fm_real.unidades_pronosticadas.idxmax()]
    zona_lider = str(z.loc[z.unidades_pronosticadas.idxmax(),"zona"])
    metricas([("Ventas esperadas",compacto(f.unidades_pronosticadas.sum()),numero(f.unidades_pronosticadas.sum())),
              ("Ingresos esperados",compacto(f.ingresos_estimados_mxn.sum(),True),dinero(f.ingresos_estimados_mxn.sum())),
              ("Enero 2027",f"{compacto(enero_u)} · {compacto(enero_ing, True)}" if np.isfinite(enero_u) else "N/D", "Unidades e ingresos estimados para enero de 2027."),
              ("Mes pico proyectado",f"{nombre_mes(pico.periodo)} · {compacto(pico.unidades_pronosticadas)}", f"Zona líder: {zona_lider}")])
    insight = f"Si la tendencia se mantiene, enero de 2027 cerraría con {numero(enero_u)} unidades y {dinero(enero_ing)} en ingresos estimados." if np.isfinite(enero_u) else f"El mes con mayor oportunidad proyectada es {nombre_mes(pico.periodo)}, con {numero(pico.unidades_pronosticadas)} unidades estimadas."
    st.markdown(f'<div class="exec-insight">{escape(insight)} La mayor oportunidad agregada del horizonte analizado se concentra en la zona <b>{escape(zona_lider)}</b>.</div>', unsafe_allow_html=True)
    panel,validacion_tab,detalle_tab=st.tabs(["Pronóstico ejecutivo","Métricas y confiabilidad","Detalle del pronóstico"])
    with panel:
        h=df.loc[filtrar(df,filtros),["periodo","unidades","ingresos_mxn"]]
        m=h.groupby("periodo",observed=True,as_index=False).agg(unidades=("unidades","sum"),ingresos_mxn=("ingresos_mxn","sum")); ultimo=df.periodo.max()
        m=m[m.periodo>=ultimo-pd.DateOffset(months=n_hist-1)].sort_values("periodo")
        fm=f.groupby("periodo",as_index=False).agg(unidades=("unidades_pronosticadas","sum"),ingresos_mxn=("ingresos_estimados_mxn","sum")).sort_values("periodo")
        fm=fm.set_index("periodo").reindex(pd.date_range(pd.Timestamp(min(meses)),pd.Timestamp(max(meses)),freq="MS")).rename_axis("periodo").reset_index()
        a,b=st.columns([1.75,1.05],gap="small")
        with a:
            fig=go.Figure(); fig.add_trace(go.Scatter(x=m.periodo,y=m[metrica],name="Histórico",mode="lines+markers",line=dict(color=COLOR[0],width=2.6),marker=dict(size=4)))
            fig.add_trace(go.Scatter(x=fm.periodo,y=fm[metrica],name="Pronóstico",mode="lines+markers",line=dict(color=COLOR[2],dash="dash",width=2.5),marker=dict(size=5),connectgaps=False))
            corte=(ultimo+pd.offsets.MonthBegin(1)).strftime("%Y-%m-%d")
            fig.add_vrect(x0=corte,x1=pd.Timestamp(max(meses))+pd.offsets.MonthEnd(0),fillcolor="#E9B75F",opacity=.14,line_width=0,layer="below")
            fig.add_shape(type="line",x0=corte,x1=corte,y0=0,y1=1,yref="paper",line=dict(color="#B97716",dash="dot"))
            fig.update_layout(title="1. Histórico vs. ventas esperadas",hovermode="x unified")
            grafico(fig,"pred_serie",258,True)
        with b:
            mes_bar=fm_real.copy(); mes_bar["mes"]=mes_bar.periodo.apply(nombre_mes)
            valor="ingresos_estimados_mxn" if metrica=="ingresos_mxn" else "unidades_pronosticadas"
            # Ámbar: futuro, con el mes de mayor demanda o ingreso en tono intenso.
            maximo = mes_bar[valor].max()
            es_moneda = valor.endswith("mxn")
            fig=go.Figure(go.Bar(x=mes_bar.mes,y=mes_bar[valor],
                marker=dict(color=["#A96312" if v==maximo else "#DFAD59" for v in mes_bar[valor]]),
                text=[compacto(v,es_moneda) for v in mes_bar[valor]],textposition="outside",
                textfont=dict(size=10,color="#68451C"),cliponaxis=False,
                hovertemplate="%{x}<br>"+("Ingresos esperados: $%{y:,.2f}" if es_moneda else "Unidades esperadas: %{y:,.0f}")+"<extra></extra>"))
            fig.update_layout(title="2. Pronóstico por mes · pico destacado")
            fig.update_xaxes(title_text=None,type="category",categoryorder="array",categoryarray=mes_bar.mes.tolist())
            fig.update_yaxes(title_text=None,tickformat=".2s",tickprefix="$" if es_moneda else "",range=[0,max(1,float(maximo)*1.22)])
            grafico(fig,"pred_mes_bar",258,False)
        a,b=st.columns([1,1],gap="small")
        with a: ranking_pronostico(z,"zona","3. Oportunidad por zona","pred_zona","#6894BF","#284B7B",height=232)
        with b: ranking_pronostico(p,"producto","4. Medicamentos con mayor venta esperada","pred_producto","#A28BC6","#67478C",top=8,height=232)
        nota("Los valores pronosticados representan una expectativa comercial, no ventas observadas. Úsalos para definir inventario, foco comercial y seguimiento regional.")
    with validacion_tab:
        if resultados:
            panel_validacion(df,v,resultados,corte_validacion)
        else: st.info(f"No hay validación para los filtros actuales. Verifica {VALIDACION}.")
    with detalle_tab:
        f=f.sort_values(["periodo","unidades_pronosticadas"],ascending=[True,False]); tabla(f,"pred_tabla",height=510); descarga(f,"pronosticos_filtrados.csv","pred_descarga")

def main():
    st.set_page_config(page_title="Farma Analytics | Ejecutivo V8",page_icon="💊",layout="wide",initial_sidebar_state="expanded")
    st.markdown(CSS,unsafe_allow_html=True)
    with st.sidebar:
        st.markdown('<div class="brand"><div class="brand-kicker">BUSINESS INTELLIGENCE</div><div class="brand-name">Farma Analytics</div><div class="brand-meta">Dirección comercial · México</div></div>',unsafe_allow_html=True)
        pagina=st.selectbox("PÁGINAS",PAGINAS,key="pagina")
    fuente=origen(VENTAS)
    if fuente is None: st.error(f"No se encontró {VENTAS} ni el ZIP verificado. Coloca uno de ellos en {BASE}."); st.stop()
    try: df=cargar_ventas(fuente)
    except Exception as e: st.error(f"No se pudo cargar el histórico: {e}"); st.stop()
    if len(df)!=1_000_000 or df.fecha.min()!=pd.Timestamp("2010-01-01") or df.fecha.max()!=pd.Timestamp("2026-08-31"):
        st.warning(f"Histórico cargado: {len(df):,} filas ({df.fecha.min():%Y-%m-%d} a {df.fecha.max():%Y-%m-%d}). Los pronósticos originales corresponden al millón de ventas completo.")
    filtros,fechas=filtros_sidebar(df,pagina)
    if pagina=="Predicciones": predicciones(df,filtros)
    else:
        mask=filtrar(df,filtros); mask &= df.fecha.between(pd.Timestamp(fechas[0]),pd.Timestamp(fechas[1])).to_numpy(); vista=df if mask.all() else df.loc[mask]
        if vista.empty: st.warning("Sin ventas con esta combinación de filtros."); st.stop()
        funciones={"Resumen general":resumen,"Análisis temporal":temporal,"Análisis geográfico":geografico,"Análisis de medicamentos":medicamentos,"Detalle":detalle}; funciones[pagina](vista,fechas)


if __name__=="__main__": main()
