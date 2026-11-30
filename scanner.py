import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="Scanner Opções B3", page_icon="📊", layout="centered")
st.title("📊 Scanner Opções B3")
st.caption("Gráfico Diário | Top 50 Liquidez B3")

with st.expander("⚙️ Configurações e Filtros", expanded=True):
    c1, c2 = st.columns(2)
    filtrar_volume = c1.checkbox("📊 Volume > Média 20", value=False)
    filtrar_mm200 = c2.checkbox("📈 IFR9 a favor da MM200", value=False)
    tolerancia = st.slider("Distância máxima da MM20 (%)", 0.1, 2.0, 0.5, 0.1) / 100.0

top_20 = [
    "PETR4.SA", "VALE3.SA", "BOVA11.SA", "BBAS3.SA", "ITUB4.SA",
    "BBDC4.SA", "B3SA3.SA", "ABEV3.SA", "MGLU3.SA", "WEGE3.SA",
    "PRIO3.SA", "RENT3.SA", "SUZB3.SA", "GGBR4.SA", "CSNA3.SA",
    "JBSS3.SA", "EMBR3.SA", "LREN3.SA", "ELET3.SA", "ITSA4.SA"
]

restante_50 = [
    "PETR3.SA", "VBBR3.SA", "UGPA3.SA", "BRAV3.SA", "CSAN3.SA",
    "USIM5.SA", "CMIN3.SA", "KLBN11.SA", "BPAC11.SA", "BBSE3.SA",
    "SANB11.SA", "CXSE3.SA", "AXIA3.SA", "EQTL3.SA", "CMIG4.SA",
    "CPLE6.SA", "SBSP3.SA", "ENGI11.SA", "ENEV3.SA", "BRFS3.SA",
    "BEEF3.SA", "ASAI3.SA", "RADL3.SA", "NTCO3.SA", "RAIL3.SA",
    "HAPV3.SA", "RDOR3.SA", "CYRE3.SA", "MULT3.SA", "TOTS3.SA"
]

todos_ativos = top_20 + restante_50

def calc_ifr(s, p=9):
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=1/p, min_periods=p, adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1/p, min_periods=p, adjust=False).mean()
    return 100 - (100 / (1 + g / l))

if "scan" not in st.session_state:
    st.session_state.scan = None

if st.button("🔍 Rodar Varredura Agora", type="primary", use_container_width=True):
    with st.spinner("Analisando as 50 ações mais líquidas..."):
        m_20, m_out, i_20, i_out, ifr_20, ifr_out = [], [], [], [], [], []
        graficos, data_ref = {}, ""
        lote = yf.download(todos_ativos, period="1y", interval="1d", group_by="ticker", progress=False)

        for tk in todos_ativos:
            try:
                df = lote[tk].dropna().copy()
                if len(df) < 30: continue
                df['MM20'] = df['Close'].rolling(20).mean()
                df['MM200'] = df['Close'].rolling(200).mean()
                df['Vol20'] = df['Volume'].rolling(20).mean()
                df['IFR9'] = calc_ifr(df['Close'], 9)

                h, o = df.iloc[-1], df.iloc[-2]
                data_ref = df.index[-1].strftime('%d/%m/%Y')
                ab, mx, mn, fc = float(h['Open']), float(h['High']), float(h['Low']), float(h['Close'])
                mm20_h, mm20_o = float(h['MM20']), float(o['MM20'])
                mm200_h = float(h['MM200']) if pd.notna(h['MM200']) else None
                ifr_h, ifr_o = float(h['IFR9']), float(o['IFR9'])

                if filtrar_volume and float(h['Volume']) <= float(h['Vol20']): continue
                corpo = abs(fc - ab)
                if (mx - mn) == 0 or corpo == 0: continue

                s_inf = min(ab, fc) - mn
                s_sup = mx - max(ab, fc)
                alta = (mm20_h > mm20_o) and (fc > mm20_h)
                baixa = (mm20_h < mm20_o) and (fc < mm20_h)
                ativo = tk.replace(".SA", "")
                premio = f"R$ {fc * 0.05:.2f}"
                ok = False

                # 1. Martelo
                pb_a = (mn <= mm20_h * (1 + tolerancia)) and (fc >= mm20_h)
                pb_b = (mx >= mm20_h * (1 - tolerancia)) and (fc <= mm20_h)
                mc = alta and pb_a and (s_inf >= corpo * 2.0) and (s_sup <= corpo * 0.5)
                mp = baixa and pb_b and (s_sup >= corpo * 2.0) and (s_inf <= corpo * 0.5)
                if mc or mp:
                    ok = True
                    row = {"Ativo": ativo, "Sinal": "🟢 CALL" if mc else "🔴 PUT", "Fech.": f"R$ {fc:.2f}",
                           "Gatilho": f"R$ {(mx+0.01 if mc else mn-0.01):.2f}", "Stop": f"R$ {(mn-0.01 if mc else mx+0.01):.2f}", "Prêmio": premio}
                    (m_20 if tk in top_20 else m_out).append(row)

                # 2. Inside Bar
                ib = (mx < float(o['High'])) and (mn > float(o['Low']))
                p_a = (min(mn, float(o['Low'])) <= mm20_h * (1 + tolerancia)) and (fc >= mm20_h)
                p_b = (max(mx, float(o['High'])) >= mm20_h * (1 - tolerancia)) and (fc <= mm20_h)
                ic = alta and ib and p_a and (fc > ab)
                ip = baixa and ib and p_b and (fc < ab)
                if ic or ip:
                    ok = True
                    row = {"Ativo": ativo, "Sinal": "🟢 CALL" if ic else "🔴 PUT", "Fech.": f"R$ {fc:.2f}",
                           "Gatilho": f"R$ {(mx+0.01 if ic else mn-0.01):.2f}", "Stop": f"R$ {(mn-0.01 if ic else mx+0.01):.2f}", "Prêmio": premio}
                    (i_20 if tk in top_20 else i_out).append(row)

                # 3. IFR9
                fc_ifr = (ifr_o < 20.0) and (ifr_h >= 20.0)
                fp_ifr = (ifr_o > 80.0) and (ifr_h <= 80.0)
                if filtrar_mm200 and mm200_h:
                    fc_ifr = fc_ifr and (fc > mm200_h)
                    fp_ifr = fp_ifr and (fc < mm200_h)
                if fc_ifr or fp_ifr:
                    ok = True
                    row = {"Ativo": ativo, "Sinal": "🟢 CALL" if fc_ifr else "🔴 PUT", "IFR9": f"{ifr_o:.1f}→{ifr_h:.1f}",
                           "Fech.": f"R$ {fc:.2f}", "Gatilho": f"R$ {(mx+0.01 if fc_ifr else mn-0.01):.2f}", "Stop": f"R$ {(mn-0.01 if fc_ifr else mx+0.01):.2f}", "Prêmio": premio}
                    (ifr_20 if tk in top_20 else ifr_out).append(row)

                if ok: graficos[ativo] = df.tail(40)
            except Exception:
                pass

        st.session_state.scan = {"data": data_ref, "m20": m_20, "mout": m_out, "i20": i_20, "iout": i_out, "ifr20": ifr_20, "ifrout": ifr_out, "graf": graficos}

if st.session_state.scan:
    r = st.session_state.scan
    st.success(f"Pregão analisado: **{r['data']}**")
    qm, qi, qf = len(r["m20"])+len(r["mout"]), len(r["i20"])+len(r["iout"]), len(r["ifr20"])+len(r["ifrout"])
    a1, a2, a3 = st.tabs([f"🔨 Martelo ({qm})", f"📦 Inside ({qi})", f"⚡ IFR9 ({qf})"])

    for aba, l20, lout, q, msg in [(a1, r["m20"], r["mout"], qm, "Martelo"), (a2, r["i20"], r["iout"], qi, "Inside Bar"), (a3, r["ifr20"], r["ifrout"], qf, "IFR9")]:
        with aba:
            if l20:
                st.subheader("🔥 Top 20 Liquidez")
                st.dataframe(pd.DataFrame(l20), hide_index=True, use_container_width=True)
            if lout:
                st.subheader("⚠️ Fora do Top 20")
                st.dataframe(pd.DataFrame(lout), hide_index=True, use_container_width=True)
            if q == 0: st.info(f"Nenhum sinal de {msg} hoje.")

    ativos_ok = list(r["graf"].keys())
    if ativos_ok:
        st.divider()
        st.subheader("📈 Gráfico (Candles + MM20 + IFR9)")
        esc = st.selectbox("Escolha o ativo:", ativos_ok)
        dfp = r["graf"][esc]
        dts = dfp.index.strftime('%d/%m')
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.7, 0.3])
        fig.add_trace(go.Candlestick(x=dts, open=dfp['Open'], high=dfp['High'], low=dfp['Low'], close=dfp['Close'], increasing_line_color='#00C853', decreasing_line_color='#FF1744'), row=1, col=1)
        fig.add_trace(go.Scatter(x=dts, y=dfp['MM20'], mode='lines', line=dict(color='#2979FF', width=2)), row=1, col=1)
        fig.add_trace(go.Scatter(x=dts, y=dfp['IFR9'], mode='lines', line=dict(color='#FFAB00', width=2)), row=2, col=1)
        fig.add_hline(y=80, line_dash="dash", line_color="#FF1744", row=2, col=1)
        fig.add_hline(y=20, line_dash="dash", line_color="#00C853", row=2, col=1)
        fig.update_layout(height=500, margin=dict(l=10, r=10, t=20, b=10), xaxis_rangeslider_visible=False, template="plotly_dark", showlegend=False)
        fig.update_yaxes(range=[0, 100], row=2, col=1)
        st.plotly_chart(fig, use_container_width=True)
