# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.23.3 ===
import base64
import io
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

VERSAO_APP = "v.1.23.3"
# ... existing code ...
                        st.session_state["msg_global"] = (
                            f"✅ Compra offline de **{mes_sinc}** sincronizada com sucesso no Google Drive!"
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Não foi possível ler os dados de retorno: {e}")


# ==============================================================================
# BARRA LATERAL, LOGO NO TOPO E CARREGAMENTO DO MÊS ATIVO
# ==============================================================================
with st.sidebar:
    st.markdown("## 🛒 Compras")
    st.caption(f"Versão {VERSAO_APP} • Horário BRT (UTC-3)")
    st.divider()
    st.markdown("### 📅 Mês/Ano Ativo")

    anos_disp = listar_anos_disponiveis()
    if "mes_ano_ativo_ui" not in st.session_state:
        try:
            st.session_state["mes_ano_ativo_ui"] = obter_mes_ano_ativo(str(agora_br().year))
        except Exception:
            st.session_state["mes_ano_ativo_ui"] = agora_br().strftime("%m %Y")

    mes_atual_s, ano_atual_s = st.session_state["mes_ano_ativo_ui"].split(" ")
    meses_opcoes = [f"{m:02d}" for m in range(1, 13)]
    idx_m = meses_opcoes.index(mes_atual_s) if mes_atual_s in meses_opcoes else (agora_br().month - 1)
    ano_atual_int = int(ano_atual_s) if ano_atual_s.isdigit() else agora_br().year
    if ano_atual_int not in anos_disp:
        anos_disp = sorted(set(anos_disp + [ano_atual_int]))
    idx_a = anos_disp.index(ano_atual_int)

    col_m, col_a = st.columns(2)
    mes_sel = col_m.selectbox("Mês", meses_opcoes, index=idx_m, key="sel_mes_sidebar")
    ano_sel = col_a.selectbox("Ano", anos_disp, index=idx_a, key="sel_ano_sidebar")
    novo_mes_ano = f"{mes_sel} {ano_sel}"

    if novo_mes_ano != st.session_state["mes_ano_ativo_ui"]:
        st.session_state["mes_ano_ativo_ui"] = novo_mes_ano
        try:
            salvar_mes_ano_ativo(novo_mes_ano)
        except Exception:
            pass
        for k_d in ("conf_draft_mes", "conf_draft_df", "conf_draft_fech", "conf_dirty", "conf_setor_aberto"):
            st.session_state.pop(k_d, None)
        st.rerun()

    mes_ano_str = st.session_state["mes_ano_ativo_ui"]
    ano_str = mes_ano_str.split(" ")[-1]

    st.divider()
    pagina = st.radio(
        "Navegação:",
        [
            "1. 📝 Planejamento (Casa)",
            "2. ✅ Conferência (Mercado)",
            "3. ⚠️ O que Faltou Comprar",
            "4. 💲 Tabela de Preços do Mês",
            "5. 📊 Relatório / Histórico",
            "6. 🗂️ Cadastro de Produtos",
        ],
        key="nav_pagina",
    )

    st.divider()
    if st.button("🔄 Recarregar Planilha", use_container_width=True):
        limpar_cache_dados()
        st.rerun()

renderizar_logo_topo()

if "msg_global" in st.session_state:
    st.success(st.session_state.pop("msg_global"))

try:
    df_mes = carregar_df_mes(mes_ano_str)
    fech_mes = obter_fechamento_mes(mes_ano_str)
except Exception as e:
    st.error(f"Erro ao conectar ou carregar a planilha do Google Drive: {e}")
    st.stop()


# ==============================================================================
# GUIA 1: PLANEJAMENTO EM CASA
# ==============================================================================
if pagina == "1. 📝 Planejamento (Casa)":
    st.markdown(f"### 📝 Planejamento em Casa — `{mes_ano_str}`")
    totais_plan = calcular_totais_mes(df_mes, fech_mes)

    m1, m2, m3 = st.columns(3)
    m1.metric("🛒 Mercado Previsto", formatar_reais(totais_plan["mercado_plan"]))
    m2.metric("💊 Farmácia Prevista", formatar_reais(totais_plan["farmacia_plan"]))
    m3.metric("🔵 Itens Marcados", f"{totais_plan['qtd_plan']} itens")

    renderizar_gaveta_offline(mes_ano_str, df_mes, fech_mes, "plan")

    with st.expander("💵 Planejamento de Caixa (Opcional)", expanded=False):
        with st.form("form_caixa_plan"):
            c_d1, c_d2 = st.columns(2)
            pl_data = c_d1.text_input("Data prevista da compra:", value=fech_mes["data_compra"])
            pl_din = c_d2.number_input(
                "💵 Dinheiro em espécie disponível (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_mes["dinheiro"]), 2),
                format="%.2f",
            )
            saldo_est = max(0.0, totais_plan["mercado_plan"] - pl_din)
            st.markdown(
                f"<div class='card-dinheiro'><strong>💵 1º Pagamento: Dinheiro em Espécie</strong><br>"
                f"Mercado Previsto: <strong>{formatar_reais(totais_plan['mercado_plan'])}</strong> • "
                f"Saldo estimado p/ cartões: <strong>{formatar_reais(saldo_est)}</strong></div>",
                unsafe_allow_html=True,
            )
            idx_pf_p = FORMAS_PAGAMENTO.index(fech_mes["pag_farmacia"]) if fech_mes["pag_farmacia"] in FORMAS_PAGAMENTO else 0
            pl_pfarm = st.selectbox("💊 Pagamento previsto da Farmácia:", FORMAS_PAGAMENTO, index=idx_pf_p)
            c_ti1, c_ti2 = st.columns(2)
            idx_ti_p = FORMAS_PAGAMENTO.index(fech_mes["transp_ida_pag"]) if fech_mes["transp_ida_pag"] in FORMAS_PAGAMENTO else 1
            pl_ti_pag = c_ti1.selectbox("🚕 Transporte Ida (Pag.):", FORMAS_PAGAMENTO, index=idx_ti_p)
            pl_ti_val = c_ti2.number_input(
                "🚕 Transporte Ida (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_mes["transp_ida_val"]), 2),
                format="%.2f",
            )
            c_tv1, c_tv2 = st.columns(2)
            idx_tv_p = FORMAS_PAGAMENTO.index(fech_mes["transp_volta_pag"]) if fech_mes["transp_volta_pag"] in FORMAS_PAGAMENTO else 1
            pl_tv_pag = c_tv1.selectbox("🚕 Transporte Volta (Pag.):", FORMAS_PAGAMENTO, index=idx_tv_p)
            pl_tv_val = c_tv2.number_input(
                "🚕 Transporte Volta (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_mes["transp_volta_val"]), 2),
                format="%.2f",
            )
            if st.form_submit_button("💾 Salvar Planejamento de Caixa", use_container_width=True):
                fech_novo = dict(fech_mes)
                fech_novo.update({
                    "data_compra": pl_data.strip() or agora_br().strftime("%d/%m/%Y"),
                    "dinheiro": arredondar_moeda(pl_din, 2),
                    "pag_farmacia": pl_pfarm,
                    "transp_ida_pag": pl_ti_pag,
                    "transp_ida_val": arredondar_moeda(pl_ti_val, 2),
                    "transp_volta_pag": pl_tv_pag,
                    "transp_volta_val": arredondar_moeda(pl_tv_val, 2),
                })
                with st.spinner("Salvando planejamento de caixa..."):
                    salvar_resumo_mes(mes_ano_str, df_mes, fech_novo)
                    limpar_cache_dados()
                st.session_state["msg_global"] = "✅ Planejamento de caixa salvo!"
                st.rerun()

    st.caption("Marque em azul (🔵 Comprar) o que precisa repor na despensa e ajuste as quantidades.")

    if "plan_expand_all" not in st.session_state:
        st.session_state["plan_expand_all"] = False

    cp_b1, cp_b2 = st.columns(2)
    if cp_b1.button("📂 Abrir Todos os Setores", use_container_width=True, key="btn_abrir_todos_plan"):
        st.session_state["plan_expand_all"] = True
        st.rerun()
    if cp_b2.button("📁 Fechar Todos os Setores", use_container_width=True, key="btn_fechar_todos_plan"):
        st.session_state["plan_expand_all"] = False
        st.rerun()

    expand_plan = bool(st.session_state["plan_expand_all"])
    edicoes_plan = {}

    with st.form("form_planejamento_mes"):
        for setor in SETORES_ORDEM:
            sub_df = df_mes[df_mes["Setor"] == setor]
            if sub_df.empty:
                continue
            qtd_marc_s = int(sub_df["Planejado_bool"].sum())
            val_plan_s = arredondar_moeda(sub_df["SubtotalPlanejado_num"].sum(), 2)
            with st.expander(
                f"{setor} — ({qtd_marc_s} marcados • {formatar_reais(val_plan_s)})",
                expanded=expand_plan,
            ):
                for idx_r, r in sub_df.iterrows():
                    cod = str(r["Codigo"]).strip()
                    frac = eh_fracionado(r["Unidade"])
                    sub_txt = formatar_subtitulo_marcas(r["Marca1"], r["Marca2"])
                    c_chk, c_txt, c_qtd, c_pr = st.columns([0.55, 2.75, 1.35, 1.35])
                    chk_p = c_chk.checkbox(
                        "🔵",
                        value=bool(r["Planejado_bool"]),
                        key=f"pl_chk_{mes_ano_str}_{idx_r}_{cod}",
                    )
                    c_txt.markdown(
                        f"<div class='item-titulo'>{r['Produto']}</div>"
                        f"<div class='item-sub'>{cod} • {sub_txt} ({r['Unidade']})</div>",
                        unsafe_allow_html=True,
                    )
                    if frac:
                        q_p_in = c_qtd.number_input(
                            "Qtd",
                            min_value=0.05,
                            step=0.05,
                            value=max(0.05, float(r["QtdPlanejada_num"])),
                            format="%.2f",
                            key=f"pl_q_{mes_ano_str}_{idx_r}_{cod}",
                            label_visibility="collapsed",
                        )
                    else:
                        q_p_in = c_qtd.number_input(
                            "Qtd",
                            min_value=1,
                            step=1,
                            value=max(1, int(round(r["QtdPlanejada_num"]))),
                            key=f"pl_q_{mes_ano_str}_{idx_r}_{cod}",
                            label_visibility="collapsed",
                        )
                    pr_p_in = c_pr.number_input(
                        "Preço",
                        min_value=0.0,
                        step=0.01,
                        value=arredondar_moeda(float(r["PrecoUnit_num"]), 2),
                        format="%.2f",
                        key=f"pl_p_{mes_ano_str}_{idx_r}_{cod}",
                        label_visibility="collapsed",
                    )
                    edicoes_plan[idx_r] = (chk_p, float(q_p_in), arredondar_moeda(float(pr_p_in), 2))

        if st.form_submit_button("💾 Salvar Planejamento do Mês", type="primary", use_container_width=True):
            df_upd = df_mes.copy()
            for idx_r, (chk_p, q_p_in, pr_p_in) in edicoes_plan.items():
                df_upd.at[idx_r, "Planejado_bool"] = bool(chk_p)
                df_upd.at[idx_r, "QtdPlanejada_num"] = float(q_p_in)
                df_upd.at[idx_r, "PrecoUnit_num"] = float(pr_p_in)
                if not bool(df_upd.at[idx_r, "Comprado_bool"]):
                    df_upd.at[idx_r, "QtdComprada_num"] = float(q_p_in)
                    if pr_p_in > 0:
                        df_upd.at[idx_r, "PrecoRealUnit_num"] = float(pr_p_in)
            df_upd["SubtotalPlanejado_num"] = df_upd.apply(
                lambda row: arredondar_moeda(row["QtdPlanejada_num"] * row["PrecoUnit_num"], 2) if row["Planejado_bool"] else 0.0,
                axis=1,
            )
            df_upd["SubtotalReal_num"] = df_upd.apply(
                lambda row: arredondar_moeda(row["QtdComprada_num"] * row["PrecoRealUnit_num"], 2) if row["Comprado_bool"] else 0.0,
                axis=1,
            )
            with st.spinner("Salvando planejamento e atualizando estimativas no Google Drive..."):
                salvar_df_mes(mes_ano_str, df_upd)
                atualizar_precos_catalogo_de_mes(mes_ano_str, df_upd)
                salvar_resumo_mes(mes_ano_str, df_upd, fech_mes)
                limpar_cache_dados()
            st.session_state["msg_global"] = f"✅ Planejamento de **{mes_ano_str}** salvo com sucesso!"
            st.rerun()


# ==============================================================================
# GUIA 2: CONFERÊNCIA (MERCADO) — INTERATIVA COM AUTO-FECHAR E FOCO NEON AZUL
# ==============================================================================
elif pagina == "2. ✅ Conferência (Mercado)":
# ... existing code ...
# === FIM DO CÓDIGO - VERSÃO v.1.23.3 ===
