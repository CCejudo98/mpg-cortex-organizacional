import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ==============================================================================
# 1. CAPA DE NORMALIZACIÓN Y CÁLCULO DE FASE (KONDRÁTIEV EXERGÉTICO + VSM)
# ==============================================================================

def preparar_datos_cortex(df_flujo: pd.DataFrame, df_spc: pd.DataFrame, df_iso: pd.DataFrame) -> pd.DataFrame:
    """
    Cruza las 3 pestañas de MPG_Cortex_Organizacional_DB para calcular:
    - Índice de Fricción de Onda (5ta Onda = entropía burocrática vs 6ta Onda = tensión técnica)
    - Estabilidad SPC (±3σ)
    - Índice de Transducción de Fase (0 a 100)
    """
    flujo = df_flujo.copy()
    spc = df_spc.copy()
    iso = df_iso.copy()

    # Mapeo flexible por si tus encabezados en Google Sheets tienen mayúsculas o nombres alternos
    mapa_columnas = {
        'Sector': 'sector',
        'Area': 'sector',
        'Unidad': 'sector',
        'Proceso': 'proceso',
        'Nodo': 'proceso',
        'Periodo': 'periodo',
        'Semana': 'periodo',
        'Mes': 'periodo',
        'Fecha': 'periodo',
        'Fuga_Estimada': 'fuga_estimada',
        'Fuga_MXN': 'fuga_estimada',
        'Friccion': 'fuga_estimada',
        'Tiempo_Ciclo': 'tiempo_ciclo',
        'Automatizacion_Pct': 'automatizacion_pct',
        'Fuera_Control': 'fuera_control',
        'Desvio_SPC': 'fuera_control',
        'Estado': 'estado',
        'Estado_Hallazgo': 'estado',
        'Criticidad': 'criticidad'
    }
    flujo = flujo.rename(columns=mapa_columnas)
    spc = spc.rename(columns=mapa_columnas)
    iso = iso.rename(columns=mapa_columnas)

    # Estandarización mínima de llaves de cruce
    for df in [flujo, spc, iso]:
        if 'sector' not in df.columns:
            df['sector'] = 'General / Sin Clasificar'
        if 'proceso' not in df.columns:
            df['proceso'] = 'Nodo Base'
        if 'periodo' not in df.columns:
            df['periodo'] = 'Actual'

    # Agregación de Flujo Operativo (Fricción / Fuga / Tiempo de Ciclo)
    agg_flujo = flujo.groupby(['sector', 'proceso', 'periodo'], as_index=False).agg(
        friccion_total=('fuga_estimada', 'sum') if 'fuga_estimada' in flujo.columns else ('proceso', 'count'),
        tiempo_ciclo_prom=('tiempo_ciclo', 'mean') if 'tiempo_ciclo' in flujo.columns else ('proceso', 'count'),
        nivel_automatizacion=('automatizacion_pct', 'mean') if 'automatizacion_pct' in flujo.columns else ('proceso', lambda x: 35.0)
    )

    # Agregación de Variabilidad SPC (Señales fuera de control ±3σ)
    if 'fuera_control' in spc.columns:
        agg_spc = spc.groupby(['sector', 'proceso', 'periodo'], as_index=False).agg(
            desvios_spc=('fuera_control', 'sum'),
            muestras_spc=('fuera_control', 'count')
        )
        agg_spc['tasa_inestabilidad'] = (agg_spc['desvios_spc'] / agg_spc['muestras_spc'].replace(0, 1)) * 100
    else:
        agg_spc = agg_flujo[['sector', 'proceso', 'periodo']].copy()
        agg_spc['desvios_spc'] = 0
        agg_spc['tasa_inestabilidad'] = 0.0

    # Agregación de Auditoría ISO / VSM (Brechas abiertas y criticidad normativa)
    if 'estado' in iso.columns:
        iso['es_abierta'] = iso['estado'].astype(str).str.lower().isin(['abierta', 'pendiente', 'critica', 'no conformidad'])
        agg_iso = iso.groupby(['sector', 'proceso'], as_index=False).agg(
            brechas_abiertas=('es_abierta', 'sum'),
            criticidad_normativa=('criticidad', 'mean') if 'criticidad' in iso.columns else ('es_abierta', lambda x: 70.0)
        )
    else:
        agg_iso = agg_flujo[['sector', 'proceso']].drop_duplicates().copy()
        agg_iso['brechas_abiertas'] = 0
        agg_iso['criticidad_normativa'] = 50.0

    # Fusión maestra
    master = pd.merge(agg_flujo, agg_spc, on=['sector', 'proceso', 'periodo'], how='left').fillna(0)
    master = pd.merge(master, agg_iso, on=['sector', 'proceso'], how='left').fillna(0)

    # Cálculo del Índice de Transducción de Fase (Sexta Onda: 0 = Burocracia 5ta Onda, 100 = Nodo Exergético 6ta Onda)
    estabilidad = (100 - master['tasa_inestabilidad']).clip(0, 100)
    cumplimiento = (100 - (master['brechas_abiertas'] * 12)).clip(0, 100)
    master['indice_sexta_onda'] = (
        0.45 * master['nivel_automatizacion'] +
        0.35 * estabilidad +
        0.20 * cumplimiento
    ).round(1)

    # Clasificación de régimen Kondrátiev para lectura ejecutiva
    master['regimen_onda'] = np.where(
        master['indice_sexta_onda'] >= 65,
        '6ª Onda (Nodo Transductivo)',
        np.where(
            master['indice_sexta
