import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ==============================================================================
# 1. ADAPTADOR DE DATOS POSTGRESQL (NEON) -> MOTOR DE ONDAS EXERGÉTICAS
# ==============================================================================

def preparar_datos_desde_neon(df_hist: pd.DataFrame, lambda_entorno: float = 1.0) -> pd.DataFrame:
    if df_hist is None or df_hist.empty:
        return pd.DataFrame([
            {
                "sector": "Operaciones Centrales",
                "proceso": "Producción y Fábrica",
                "periodo": "Sem-01",
                "friccion_total": 4200.0,
                "eficiencia_prom": 78.5,
                "tasa_inestabilidad": 12.0,
                "criticidad_normativa": round(float(np.clip(50.0 * lambda_entorno, 0, 100)), 1),
                "indice_sexta_onda": 68.4,
                "regimen_onda": "6ª Onda (Nodo Transductivo)"
            },
            {
                "sector": "Soporte y Administración",
                "proceso": "Gestión Documental",
                "periodo": "Sem-01",
                "friccion_total": 8900.0,
                "eficiencia_prom": 46.0,
                "tasa_inestabilidad": 38.0,
                "criticidad_normativa": round(float(np.clip(50.0 * lambda_entorno, 0, 100)), 1),
                "indice_sexta_onda": 34.2,
                "regimen_onda": "5ª Onda (Cola Entrópica)"
            },
            {
                "sector": "Logística y Cumplimiento",
                "proceso": "Aseguramiento ISO",
                "periodo": "Sem-01",
                "friccion_total": 6100.0,
                "eficiencia_prom": 62.0,
                "tasa_inestabilidad": 24.0,
                "criticidad_normativa": round(float(np.clip(50.0 * lambda_entorno, 0, 100)), 1),
                "indice_sexta_onda": 52.8,
                "regimen_onda": "Transición (Fricción de Arranque)"
            }
        ])

    df = df_hist.copy()
    for col in ["e_in", "e_out", "efficiency"]:
        if col not in df.columns:
            df[col] = 0.0
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    if "foco" not in df.columns:
        df["foco"] = "Producción y Fábrica"
    df["foco"] = df["foco"].fillna("Producción y Fábrica").astype(str)

    if "timestamp" not in df.columns:
        df["periodo"] = "Histórico"
    else:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        df["periodo"] = df["timestamp"].dt.strftime("%Y-%m-%d").fillna("Histórico")

    mapa_sector = {
        "Producción y Fábrica": "Manufactura y Operaciones",
        "Administración y Finanzas": "Gobernanza y Cumplimiento",
        "Atención a Clientes": "Servicios e Interfaz",
        "Logística y Cadena": "Cadena de Suministro"
    }
    df["sector"] = df["foco"].map(mapa_sector).fillna(df["foco"])

    media_global = df["efficiency"].mean()
    std_global = df["efficiency"].std() if len(df) > 1 else 5.0
    if pd.isna(std_global):
        std_global = 5.0
    std_global = max(float(std_global), 1.0)
    df["fuera_control"] = (df["efficiency"] < (media_global - std_global)).astype(int)

    master = df.groupby(["sector", "foco", "periodo"], as_index=False).agg(
        friccion_total=("e_out", "sum"),
        energia_in=("e_in", "sum"),
        eficiencia_prom=("efficiency", "mean"),
        desvios_spc=("fuera_control", "sum"),
        muestras=("efficiency", "count")
    ).rename(columns={"foco": "proceso"})

    master["tasa_inestabilidad"] = ((master["desvios_spc"] / master["muestras"].replace(0, 1)) * 100).round(1)
    master["criticidad_normativa"] = round(float(np.clip(50.0 * lambda_entorno, 0, 100)), 1)

    estabilidad = (100 - master["tasa_inestabilidad"]).clip(0, 100)
    master["indice_sexta_onda"] = (0.60 * master["eficiencia_prom"] + 0.40 * estabilidad).round(1)

    master["regimen_onda"] = np.where(
        master["indice_sexta_onda"] >= 65,
        "6ª Onda (Nodo Transductivo)",
        np.where(
            master["indice_sexta_onda"] >= 45,
            "Transición (Fricción de Arranque)",
            "5ª Onda (Cola Entrópica)"
        )
    )

    return master


# ==============================================================================
# 2. MÓDULO 4: MAPA TÉRMICO OPERATIVO (CARBONO & GRAFITO)
# ==============================================================================

def render_mapa_termico(df_master: pd.DataFrame):
    st.markdown("## 🔥 Mapa Térmico Operativo: Disipación de Exergía y Entropía")
    st.caption("Localiza en qué nodos y fechas se concentra la fuga financiera (e_out) y la inestabilidad estadística.")

    if df_master is None or df_master.empty:
        st.info("Sin registros históricos suficientes para renderizar el mapa térmico.")
        return

    c1, c2 = st.columns([2, 1])
    with c1:
        metrica_label = st.selectbox(
            "Dimensión térmica a auditar:",
            [
                "Fuga / Entropía Destruida (MXN)",
                "Inestabilidad Estadística (% Desvíos SPC)",
                "Déficit de Transducción (Brecha hacia 6ª Onda)"
            ]
        )
    with c2:
        opciones_reg = df_master["regimen_onda"].dropna().unique().tolist()
        regimenes = st.multiselect(
            "Filtrar por Régimen de Onda:",
            options=opciones_reg,
            default=opciones_reg
        )

    df_filt = df_master[df_master["regimen_onda"].isin(regimenes)].copy()
    if df_filt.empty:
        st.warning("No existen registros para el filtro seleccionado.")
        return

    if "Fuga" in metrica_label:
        val_col = "friccion_total"
        color_scale = "Inferno"
    elif "Inestabilidad" in metrica_label:
        val_col = "tasa_inestabilidad"
        color_scale = "Magma"
    else:
        df_filt["deficit_onda"] = (100 - df_filt["indice_sexta_onda"]).clip(0, 100)
        val_col = "deficit_onda"
        color_scale = "Plasma"

    matriz = df_filt.pivot_table(
        index="proceso",
        columns="periodo",
        values=val_col,
        aggfunc="sum" if val_col == "friccion_total" else "mean",
        fill_value=0
    )

    if matriz.empty:
        st.warning("No hay datos suficientes para construir la matriz térmica.")
        return

    fig = px.imshow(
        matriz,
        labels=dict(x="Fecha / Periodo", y="Foco Metabólico / Proceso", color=metrica_label),
        x=matriz.columns,
        y=matriz.index,
        color_continuous_scale=color_scale,
        aspect="auto",
        text_auto=".1f"
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#12131a",
        plot_bgcolor="#181920",
        font=dict(color="#ffffff"),
        margin=dict(l=20, r=20, t=30, b=20),
        height=400
    )
    st.plotly_chart(fig, use_container_width=True)

    foco_critico = df_filt.sort_values(by=val_col, ascending=False).iloc[0]
    st.markdown(f"""
    <div style="background-color: #1c1d26; padding: 18px; border-radius: 8px; border-left: 6px solid #f87171;">
        <p style="margin:0; font-size:15px;"><strong>Foco Térmico Primario:</strong> El nodo <strong>{foco_critico['proceso']}</strong> ({foco_critico['sector']}) concentra el mayor nivel de <em>{metrica_label}</em> ({float(foco_critico[val_col]):,.1f}) bajo régimen <strong>{foco_critico['regimen_onda']}</strong>.</p>
    </div>
    """, unsafe_allow_html=True)


# ==============================================================================
# 3. MÓDULO 5: MAPA DE SECTORES ESTRATÉGICOS Y FASE KONDRÁTIEV
# ==============================================================================

def render_mapa_sectores(df_master: pd.DataFrame):
    st.markdown("## 🧭 Mapa de Sectores Estratégicos y Posición de Fase")
    st.caption("Cruza la exposición al riesgo externo (λ) contra la estabilidad operativa e Índice de 6ª Onda.")

    if df_master is None or df_master.empty:
        st.info("Sin registros históricos suficientes para renderizar el mapa de sectores.")
        return

    df_sec = df_master.groupby("sector", as_index=False).agg(
        criticidad=("criticidad_normativa", "mean"),
        estabilidad_spc=("tasa_inestabilidad", lambda x: (100 - x.mean()).clip(0, 100)),
        friccion_acumulada=("friccion_total", "sum"),
        eficiencia_media=("eficiencia_prom", "mean"),
        indice_fase=("indice_sexta_onda", "mean")
    )

    df_sec["clasificacion"] = np.where(
        df_sec["indice_fase"] >= 65,
        "Frontera 6ª Onda (Alta Resiliencia)",
        np.where(
            df_sec["criticidad"] >= 60,
            "Cuello de Botella Crítico (Intervención Prioritaria)",
            "Cola Entrópica 5ª Onda (Automatizable)"
        )
    )

    # Tamaño seguro de burbuja (evita error si todas las métricas valen 0)
    if df_sec["friccion_acumulada"].sum() > 0:
        size_col = "friccion_acumulada"
    elif df_sec["eficiencia_media"].sum() > 0:
        size_col = "eficiencia_media"
    else:
        df_sec["tamano_base"] = 10.0
        size_col = "tamano_base"

    fig = px.scatter(
        df_sec,
        x="estabilidad_spc",
        y="criticidad",
        size=size_col,
        color="clasificacion",
        hover_name="sector",
        text="sector",
        size_max=45,
        color_discrete_map={
            "Frontera 6ª Onda (Alta Resiliencia)": "#34d399",
            "Cuello de Botella Crítico (Intervención Prioritaria)": "#f87171",
            "Cola Entrópica 5ª Onda (Automatizable)": "#fbbf24"
        },
        labels={
            "estabilidad_spc": "Estabilidad Operativa SPC (%)",
            "criticidad": "Exposición a Riesgo Externo λ (0 - 100)",
            "clasificacion": "Diagnóstico de Fase"
        }
    )
    fig.add_hline(y=60, line_dash="dash", line_color="#475569")
    fig.add_vline(x=70, line_dash="dash", line_color="#475569")
    fig.update_traces(textposition="top center")
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#12131a",
        plot_bgcolor="#181920",
        font=dict(color="#ffffff"),
        xaxis=dict(range=[0, 105]),
        yaxis=dict(range=[0, 105]),
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Matriz Ejecutiva de Sectores")
    st.dataframe(
        df_sec[["sector", "clasificacion", "indice_fase", "eficiencia_media", "estabilidad_spc", "friccion_acumulada"]]
        .sort_values(by="indice_fase", ascending=True),
        use_container_width=True,
        hide_index=True
    )


# ==============================================================================
# 4. SERIALIZADOR PARA C.H.A.R.M. (GOOGLE AI STUDIO / SYSTEM 4 BRIDGE)
# ==============================================================================

def generar_payload_charm(df_master: pd.DataFrame) -> dict:
    if df_master is None or df_master.empty:
        return {
            "status": "sin_datos",
            "indice_global_sexta_onda": 0.0,
            "nodos_en_cola_entropica": 0,
            "focos_criticos": [],
            "alerta": "Base de datos vacía o en modo local."
        }

    indice_global = df_master["indice_sexta_onda"].mean()
    top_friccion = df_master.sort_values(by="friccion_total", ascending=False).head(3)

    focos = []
    for _, row in top_friccion.iterrows():
        focos.append({
            "sector": str(row.get("sector", "")),
            "proceso": str(row.get("proceso", "")),
            "regimen_onda": str(row.get("regimen_onda", "")),
            "friccion_total": round(float(row.get("friccion_total", 0.0)), 2),
            "tasa_inestabilidad": round(float(row.get("tasa_inestabilidad", 0.0)), 2),
        })

    return {
        "status": "ok",
        "indice_global_sexta_onda": 0.0 if pd.isna(indice_global) else round(float(indice_global), 2),
        "nodos_en_cola_entropica": int((df_master["indice_sexta_onda"] < 45).sum()),
        "focos_criticos": focos
    }
