import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="Scanner Opções B3", page_icon="📊", layout="centered")

st.title("📊 Scanner Opções B3")
st.caption("Gráfico Diário | Top 50 Liquidez B3")

# Controles e Filtros na Tela Inicial
with st.expander("⚙️ Configurações e Filtros", expanded=True):
    filtrar_volume = st.checkbox("📊 Exigir Volume acima da Média (20 dias)", value=False)
    tolerancia_pct = st.slider("Distância máxima da MM20 (%)", min_value=0.1, max_value=2.0, value=0.5, step=0.1)

TOLERANCIA_MEDIA = tolerancia_pct / 100.0

top_20_opcoes = [
    "PETR4.SA", "VALE3.SA", "BOVA11.SA", "BBAS3.SA", "ITUB4.SA",
    "BBDC4.SA", "B3SA3.SA", "ABEV3.SA", "MGLU3.SA", "WEGE3.SA",
    "PRIO3.SA", "RENT3.SA", "SUZB3.SA", "GGBR4.SA", "CSNA3.SA",
    "JBSS3.SA", "EMBR3.SA", "LREN3.SA", "ELET3.SA", "ITSA4.SA"
]

restante_top_50 = [
    "PETR3.SA", "VBBR3.SA", "UGPA3.SA", "BRAV3.SA", "CSAN3.SA",
    "USIM5.SA", "CMIN3.SA", "KLBN11.SA", "BPAC11.SA", "BBSE3.SA",
    "SANB11.SA", "CXSE3.SA", "AXIA3.SA", "EQTL3.SA", "CMIG4.SA",
    "CPLE6.SA", "SBSP3.SA", "ENGI11.SA", "ENEV3.SA", "BRFS3.SA",
    "BEEF3.SA", "ASAI3.SA", "RADL3.SA", "NTCO3.SA", "RAIL3.SA",
    "HAPV3.SA", "RDOR3.SA", "CYRE3.SA", "MULT3.SA", "TOTS3.SA"
]

todos_ativos = top_20_opcoes + restante_top_50

# Guarda os dados na memoria da sessao para o grafico funcionar sem recarregar tudo
if "dados_scan" not in st.session_state:
    st.session_state.dados_scan = None

if st.button("🔍 Rodar Varredura Agora", type="primary", use_container_width=True):
    with st.spinner("Analisando fechamento das 50 ações mais líquidas..."):
        martelo_top20, martelo_outros = [], []
        inside_top20, inside_outros = [], []
        historicos_graficos = {}
        data_referencia = ""

        dados_lote = yf.download(todos_ativos, period="60d", interval="1d", group_by="ticker", progress=False)

        for ticker in todos_ativos:
            try:
                df = dados_lote[ticker].dropna().copy()
                if len(df) < 25:
                    continue

                df['MM20'] = df['Close'].rolling(window=20).mean()
                df['Vol_MM20'] = df['Volume'].rolling(window=20).mean()

                hoje = df.iloc[-1]
                ontem = df.iloc[-2]
                data_referencia = df.index[-1].strftime('%d/%m/%Y')

                # Dados do candle atual (hoje)
                abertura = float(hoje['Open'])
                maxima = float(hoje['High'])
                minima = float(hoje['Low'])
                fechamento = float(hoje['Close'])
                volume_hoje = float(hoje['Volume'])
                vol_medio = float(hoje['Vol_MM20'])
                mm20_hoje = float(hoje['MM20'])
                mm20_ontem = float(ontem['MM20'])

                # Dados do candle anterior (ontem)
                maxima_ontem = float(ontem['High'])
                minima_ontem = float(ontem['Low'])

                # Filtro de Volume opcional
                if filtrar_volume and (volume_hoje <= vol_medio):
                    continue

                corpo = abs(fechamento - abertura)
                if (maxima - minima) == 0 or corpo == 0:
                    continue

                sombra_inf = min(abertura, fechamento) - minima
                sombra_sup = maxima - max(abertura, fechamento)

                # Tendencia principal pela MM20
                tendencia_alta = (mm20_hoje > mm20_ontem) and (fechamento > mm20_hoje)
                tendencia_baixa = (mm20_hoje < mm20_ontem) and (fechamento < mm20_hoje)

                ativo_limpo = ticker.replace(".SA", "")
                premio_alvo = round(fechamento * 0.05, 2)
                sinalizou = False

                # ==========================================================
                # SETUP 1: PULLBACK MM20 + MARTELO
                # ==========================================================
                pullback_alta = (minima <= mm20_hoje * (1 + TOLERANCIA_MEDIA)) and (fechamento >= mm20_hoje)
                pullback_baixa = (maxima >= mm20_hoje * (1 - TOLERANCIA_MEDIA)) and (fechamento <= mm20_hoje)

                martelo_call = tendencia_alta and pullback_alta and (sombra_inf >= corpo * 2.0) and (sombra_sup <= corpo * 0.5)
                martelo_put = tendencia_baixa and pullback_baixa and (sombra_sup >= corpo * 2.0) and (sombra_inf <= corpo * 0.5)

                if martelo_call or martelo_put:
                    sinalizou = True
                    item_m = {
                        "Ativo": ativo_limpo,
                        "Sinal": "🟢 CALL" if martelo_call else "🔴 PUT",
                        "Fech.": f"R$ {fechamento:.2f}",
                        "Gatilho": f"R$ {(maxima + 0.01 if martelo_call else minima - 0.01):.2f}",
                        "Stop": f"R$ {(minima - 0.01 if martelo_call else maxima + 0.01):.2f}",
                        "Prêmio (~5%)": f"R$ {premio_alvo:.2f}"
                    }
                    if ticker in top_20_opcoes:
                        martelo_top20.append(item_m)
                    else:
                        martelo_outros.append(item_m)

                # ==========================================================
                # SETUP 2: PULLBACK MM20 + INSIDE BAR A FAVOR DA TENDENCIA
                # ==========================================================
                eh_inside_bar = (maxima < maxima_ontem) and (minima > minima_ontem)
                # Verifica se o inside bar ou o candle mae encostou/chegou perto da MM20
                perto_mm20_alta = (min(minima, minima_ontem) <= mm20_hoje * (1 + TOLERANCIA_MEDIA)) and (fechamento >= mm20_hoje)
                perto_mm20_baixa = (max(maxima, maxima_ontem) >= mm20_hoje * (1 - TOLERANCIA_MEDIA)) and (fechamento <= mm20_hoje)

                # Exige candle do inside bar fechando a favor da direcao principal
                inside_call = tendencia_alta and eh_inside_bar and perto_mm20_alta and (fechamento > abertura)
                inside_put = tendencia_baixa and eh_inside_bar and perto_mm20_baixa and (fechamento < abertura)

                if inside_call or inside_put:
                    sinalizou = True
                    item_i = {
                        "Ativo": ativo_limpo,
                        "Sinal": "🟢 CALL" if inside_call else "🔴 PUT",
                        "Fech.": f"R$ {fechamento:.2f}",
                        "Gatilho": f"R$ {(maxima + 0.01 if inside_call else minima - 0.01):.2f}",
                        "Stop": f"R$ {(minima - 0.01 if inside_call else maxima + 0.01):.2f}",
                        "Prêmio (~5%)": f"R$ {premio_alvo:.2f}"
                    }
                    if ticker in top_20_opcoes:
                        inside_top20.append(item_i)
                    else:
                        inside_outros.append(item_i)

                # Salva os ultimos 35 pregoes dos ativos sinalizados para o grafico
                if sinalizou:
                    historicos_graficos[ativo_limpo] = df.tail(35)

            except Exception:
                pass

        st.session_state.dados_scan = {
            "data": data_referencia,
            "martelo_top20": martelo_top20,
            "martelo_outros": martelo_outros,
            "inside_top20": inside_top20,
            "inside_outros": inside_outros,
            "graficos": historicos_graficos
        }

# Exibicao dos Resultados
if st.session_state.dados_scan is not None:
    res = st.session_state.dados_scan
    st.success(f"Pregão analisado: **{res['data']}**")

    qtd_martelo = len(res["martelo_top20"]) + len(res["martelo_outros"])
    qtd_inside = len(res["inside_top20"]) + len(res["inside_outros"])

    aba1, aba2 = st.tabs([f"🔨 Martelo ({qtd_martelo})", f"📦 Inside Bar ({qtd_inside})"])

    # ABA 1: MARTELO
    with aba1:
        if len(res["martelo_top20"]) > 0:
            st.subheader("🔥 Top 20 Liquidez")
            st.dataframe(pd.DataFrame(res["martelo_top20"]), hide_index=True, use_container_width=True)
        if len(res["martelo_outros"]) > 0:
            st.subheader("⚠️ Fora do Top 20 (Checar Spread)")
            st.dataframe(pd.DataFrame(res["martelo_outros"]), hide_index=True, use_container_width=True)
        if qtd_martelo == 0:
            st.info("Nenhuma ação armou o setup Martelo na MM20 hoje.")

    # ABA 2: INSIDE BAR
    with aba2:
        if len(res["inside_top20"]) > 0:
            st.subheader("🔥 Top 20 Liquidez")
            st.dataframe(pd.DataFrame(res["inside_top20"]), hide_index=True, use_container_width=True)
        if len(res["inside_outros"]) > 0:
            st.subheader("⚠️ Fora do Top 20 (Checar Spread)")
            st.dataframe(pd.DataFrame(res["inside_outros"]), hide_index=True, use_container_width=True)
        if qtd_inside == 0:
            st.info("Nenhuma ação armou o setup Inside Bar na MM20 hoje.")

    # SECAO DO GRAFICO INTERATIVO
    ativos_encontrados = list(res["graficos"].keys())
    if len(ativos_encontrados) > 0:
        st.divider()
        st.subheader("📈 Conferência Visual do Gráfico")
        ativo_escolhido = st.selectbox("Selecione a ação para ver os candles e a MM20:", ativos_encontrados)
        
        df_plot = res["graficos"][ativo_escolhido]
        datas_str = df_plot.index.strftime('%d/%m')

        fig = go.Figure()
        fig.add_trace(go.Candlestick(
            x=datas_str,
            open=df_plot['Open'],
            high=df_plot['High'],
            low=df_plot['Low'],
            close=df_plot['Close'],
            name=ativo_escolhido,
            increasing_line_color='#00C853',
            decreasing_line_color='#FF1744'
        ))
        fig.add_trace(go.Scatter(
            x=datas_str,
            y=df_plot['MM20'],
            mode='lines',
            name='MM20',
            line=dict(color='#2979FF', width=2)
        ))

        fig.update_layout(
            height=400,
