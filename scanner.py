import streamlit as st
import yfinance as yf
import pandas as pd

st.set_page_config(page_title="Scanner Opções B3", page_icon="📊", layout="centered")

st.title("📊 Scanner Opções B3")
st.caption("Setup: Pullback MM20 + Martelo | Gráfico Diário")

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

if st.button("🔍 Rodar Varredura Agora", type="primary", use_container_width=True):
    with st.spinner("Analisando fechamento das 50 ações mais líquidas..."):
        resultados_top20 = []
        resultados_outros = []
        data_referencia = ""

        dados_lote = yf.download(todos_ativos, period="45d", interval="1d", group_by="ticker", progress=False)

        for ticker in todos_ativos:
            try:
                df = dados_lote[ticker].dropna()
                if len(df) < 22:
                    continue

                df['MM20'] = df['Close'].rolling(window=20).mean()
                hoje = df.iloc[-1]
                ontem = df.iloc[-2]
                data_referencia = df.index[-1].strftime('%d/%m/%Y')

                abertura = float(hoje['Open'])
                maxima = float(hoje['High'])
                minima = float(hoje['Low'])
                fechamento = float(hoje['Close'])
                mm20_hoje = float(hoje['MM20'])
                mm20_ontem = float(ontem['MM20'])

                corpo = abs(fechamento - abertura)
                if (maxima - minima) == 0 or corpo == 0:
                    continue

                sombra_inf = min(abertura, fechamento) - minima
                sombra_sup = maxima - max(abertura, fechamento)

                tendencia_alta = (mm20_hoje > mm20_ontem) and (fechamento > mm20_hoje)
                tendencia_baixa = (mm20_hoje < mm20_ontem) and (fechamento < mm20_hoje)

                pullback_alta = (minima <= mm20_hoje * 1.005) and (fechamento >= mm20_hoje)
                pullback_baixa = (maxima >= mm20_hoje * 0.995) and (fechamento <= mm20_hoje)

                gatilho_call = tendencia_alta and pullback_alta and (sombra_inf >= corpo * 2.0) and (sombra_sup <= corpo * 0.5)
                gatilho_put = tendencia_baixa and pullback_baixa and (sombra_sup >= corpo * 2.0) and (sombra_inf <= corpo * 0.5)

                ativo_limpo = ticker.replace(".SA", "")
                premio_alvo = round(fechamento * 0.05, 2)
                item = None

                if gatilho_call:
                    item = {
                        "Ativo": ativo_limpo,
                        "Sinal": "🟢 CALL",
                        "Fech.": f"R$ {fechamento:.2f}",
                        "Gatilho": f"R$ {maxima + 0.01:.2f}",
                        "Stop": f"R$ {minima - 0.01:.2f}",
                        "Prêmio (~5%)": f"R$ {premio_alvo:.2f}"
                    }
                elif gatilho_put:
                    item = {
                        "Ativo": ativo_limpo,
                        "Sinal": "🔴 PUT",
                        "Fech.": f"R$ {fechamento:.2f}",
                        "Gatilho": f"R$ {minima - 0.01:.2f}",
                        "Stop": f"R$ {maxima + 0.01:.2f}",
                        "Prêmio (~5%)": f"R$ {premio_alvo:.2f}"
                    }

                if item:
                    if ticker in top_20_opcoes:
                        resultados_top20.append(item)
                    else:
                        resultados_outros.append(item)
            except Exception:
                pass

        st.success(f"Pregão analisado: **{data_referencia}**")

        if len(resultados_top20) > 0:
            st.subheader("🔥 Top 20 Liquidez (Opções)")
            st.dataframe(pd.DataFrame(resultados_top20), hide_index=True, use_container_width=True)

        if len(resultados_outros) > 0:
            st.subheader("⚠️ Fora do Top 20 (Checar Spread)")
            st.dataframe(pd.DataFrame(resultados_outros), hide_index=True, use_container_width=True)

        if len(resultados_top20) == 0 and len(resultados_outros) == 0:
            st.info("Nenhuma das 50 ações fechou dentro do setup hoje.")
