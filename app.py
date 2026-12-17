# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.24.3 ===
# Arquivo único completo e autônomo (Streamlit + Google Sheets + HTML Offline AMOLED)
# ... existing code ...
# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.24.3"
TZ_BRT = timezone(timedelta(hours=-3))
# ... existing code ...
def injetar_auto_recolher_sidebar():
    """Recolhe automaticamente a barra lateral no celular usando nonce único para sempre re-executar."""
    nonce = time.time_ns()
    st.components.v1.html(
        f"""<!-- recolher:{nonce} -->
<script>
(function() {{
  try {{
    const win = window.parent;
    const doc = win.document;
    if (win.innerWidth > 900) return;

    let ultimoClique = 0;

    function tentarFechar() {{
      const sidebar = doc.querySelector('[data-testid="stSidebar"]');
      if (!sidebar) return true;
      const aria = sidebar.getAttribute('aria-expanded');
      const rect = sidebar.getBoundingClientRect();
      if (aria === 'false' || rect.right <= 20) return true;
      if (Date.now() - ultimoClique < 380) return false;

      const seletores = [
        '[data-testid="stSidebarCollapseButton"] button',
        '[data-testid="stSidebarHeader"] button',
        '[data-testid="stSidebar"] button[data-testid="stBaseButton-headerNoPadding"]',
        '[data-testid="stSidebar"] button[data-testid="baseButton-headerNoPadding"]',
        '[data-testid="stSidebar"] button[kind="headerNoPadding"]',
        '[data-testid="stSidebar"] button[kind="header"]'
      ];
      for (const sel of seletores) {{
        const btn = doc.querySelector(sel);
        if (btn) {{
          ultimoClique = Date.now();
          btn.click();
          return true;
        }}
      }}

      const botoes = sidebar.querySelectorAll('button');
      for (const b of botoes) {{
        const txt = (b.innerText || b.textContent || '').toLowerCase();
        const label = (b.getAttribute('aria-label') || '').toLowerCase();
        if (
          txt.includes('keyboard_double_arrow_left') ||
          txt.includes('chevron_left') ||
          label.includes('close') ||
          label.includes('collapse') ||
          label.includes('fechar')
        ) {{
          ultimoClique = Date.now();
          b.click();
          return true;
        }}
      }}
      return false;
    }}

    [40, 180, 450, 900, 1500].forEach((ms) => {{
      setTimeout(() => {{
        try {{ tentarFechar(); }} catch (e) {{}}
      }}, ms);
    }});
  }} catch (e) {{}}
}})();
</script>
""",
        height=0,
    )


@st.cache_resource(show_spinner=False)
def _memoria_periodo_global() -> dict:
    """Mantém o último Mês/Ano escolhido em memória do servidor (entre abas e dispositivos)."""
    return {}


def registrar_periodo_ativo(mes: int, ano: int):
    """Persiste o Mês/Ano ativo na sessão, na URL (?mes=&ano=), na memória do servidor e no localStorage."""
    m = int(mes)
    a = int(ano)
    st.session_state["mes_sel"] = m
    st.session_state["ano_sel"] = a
    mem = _memoria_periodo_global()
    mem["mes"] = m
    mem["ano"] = a
    st.session_state["salvar_periodo_storage"] = True
    try:
        st.query_params["mes"] = str(m)
        st.query_params["ano"] = str(a)
    except Exception:
        pass


def sincronizar_periodo_navegador(mes: int, ano: int, salvar: bool, restaurar: bool):
    """Salva ou restaura o Mês/Ano no localStorage do navegador como backup entre reinícios."""
    nonce = time.time_ns()
    st.components.v1.html(
        f"""<!-- periodo:{nonce} -->
<script>
(function() {{
  try {{
    const win = window.parent;
    const KEY = "compras_by_tiko_periodo_ativo";
    const FLAG = "compras_by_tiko_periodo_restaurado";
    if ({str(bool(salvar)).lower()}) {{
      win.localStorage.setItem(KEY, JSON.stringify({{ mes: {int(mes)}, ano: {int(ano)} }}));
      win.sessionStorage.setItem(FLAG, "1");
      return;
    }}
    if ({str(bool(restaurar)).lower()}) {{
      if (win.sessionStorage.getItem(FLAG)) return;
      const params = new URLSearchParams(win.location.search);
      if (params.has("mes") && params.has("ano")) return;
      const raw = win.localStorage.getItem(KEY);
      if (!raw) return;
      const salvo = JSON.parse(raw);
      const m = parseInt(salvo.mes, 10);
      const a = parseInt(salvo.ano, 10);
      if (m >= 1 && m <= 12 && a >= 2026 && a <= 2031 && (m !== {int(mes)} || a !== {int(ano)})) {{
        win.sessionStorage.setItem(FLAG, "1");
        params.set("mes", String(m));
        params.set("ano", String(a));
        const novaUrl = win.location.pathname + "?" + params.toString() + win.location.hash;
        win.location.replace(novaUrl);
      }}
    }}
  }} catch (e) {{}}
}})();
</script>
""",
        height=0,
    )


@st.cache_data(show_spinner=False)
def _carregar_logo_b64_otimizado(caminho: str, mtime: float) -> str:
# ... existing code ...
with st.sidebar:
    st.markdown("## 🛒 Compras")
    st.caption(f"Versão {VERSAO_APP} • Horário BRT (UTC-3)")
    st.divider()

    st.markdown("### 📅 Mês/Ano Ativo")
    hoje = agora_brt()
    mem_global = _memoria_periodo_global()

    if "mes_sel" not in st.session_state or "ano_sel" not in st.session_state:
        qp_m, qp_a = None, None
        try:
            raw_m = st.query_params.get("mes")
            raw_a = st.query_params.get("ano")
            if raw_m is not None and raw_a is not None:
                m_v = int(str(raw_m).strip())
                a_v = int(str(raw_a).strip())
                if 1 <= m_v <= 12 and 2026 <= a_v <= 2031:
                    qp_m, qp_a = m_v, a_v
        except Exception:
            pass

        if qp_m is not None and qp_a is not None:
            st.session_state["mes_sel"] = qp_m
            st.session_state["ano_sel"] = qp_a
            mem_global["mes"] = qp_m
            mem_global["ano"] = qp_a
            st.session_state["salvar_periodo_storage"] = True
        elif "mes" in mem_global and "ano" in mem_global:
            st.session_state["mes_sel"] = int(mem_global["mes"])
            st.session_state["ano_sel"] = int(mem_global["ano"])
            try:
                st.query_params["mes"] = str(st.session_state["mes_sel"])
                st.query_params["ano"] = str(st.session_state["ano_sel"])
            except Exception:
                pass
        else:
            st.session_state["mes_sel"] = hoje.month
            st.session_state["ano_sel"] = hoje.year
            st.session_state["tentar_restaurar_storage"] = True

    data_ativa = date(int(st.session_state["ano_sel"]), int(st.session_state["mes_sel"]), 1)
    st.caption(f"Período aberto: **{st.session_state['mes_sel']:02d}/{st.session_state['ano_sel']}**")

    with st.form("form_seletor_periodo", border=False):
        data_escolhida = st.date_input(
            "Selecione no calendário:",
            value=data_ativa,
            min_value=date(2026, 1, 1),
            max_value=date(2031, 12, 31),
            format="DD/MM/YYYY",
        )
        if st.form_submit_button("✅ Aplicar Mês/Ano", type="primary", use_container_width=True):
            novo_m = int(data_escolhida.month)
            novo_a = int(data_escolhida.year)
            mudou = (novo_m != st.session_state["mes_sel"]) or (novo_a != st.session_state["ano_sel"])
            registrar_periodo_ativo(novo_m, novo_a)
            st.session_state["recolher_sidebar_agora"] = True
            if mudou:
                st.session_state.pop("dados_mes_cache", None)
                st.session_state.pop("dados_mes_chave", None)
                st.session_state.pop("conf_draft_chave", None)
            st.rerun()

    mes_int = int(st.session_state["mes_sel"])
    ano_int = int(st.session_state["ano_sel"])
    mes_ano_str = f"{mes_int:02d} {ano_int}"

    st.divider()
    pagina = st.radio(
        "Navegação:",
        [
            "1. 📝 Planejamento (Casa)",
            "2. ✅ Compras (Mercado)",
            "3. ⚠️ O que Faltou Comprar",
            "4. 💲 Tabela de Preços do Mês",
            "5. 📊 Relatório / Histórico",
            "6. 🗂️ Cadastro de Produtos",
        ],
    )
    st.divider()
    if st.button("🔄 Recarregar Planilha", use_container_width=True):
        st.session_state["recolher_sidebar_agora"] = True
        st.session_state.pop("dados_mes_cache", None)
        st.session_state.pop("dados_mes_chave", None)
        st.session_state.pop("conf_draft_chave", None)
        st.rerun()

    # Recolhe automaticamente a barra lateral no celular ao trocar de guia, aplicar período ou recarregar
    deve_recolher = False
    if "ultima_pagina_ativa" not in st.session_state:
        st.session_state["ultima_pagina_ativa"] = pagina
    elif st.session_state["ultima_pagina_ativa"] != pagina:
        st.session_state["ultima_pagina_ativa"] = pagina
        deve_recolher = True
    if st.session_state.pop("recolher_sidebar_agora", False):
        deve_recolher = True
    if deve_recolher:
        injetar_auto_recolher_sidebar()

    # Salva ou restaura período ativo no navegador (sobrevive a refresh e reinício)
    salvar_ls = st.session_state.pop("salvar_periodo_storage", False)
    restaurar_ls = st.session_state.pop("tentar_restaurar_storage", False)
    if salvar_ls or restaurar_ls:
        sincronizar_periodo_navegador(mes_int, ano_int, salvar_ls, restaurar_ls)

chave_cache = (mes_int, ano_int)
# ... existing code ...
                st.session_state["dados_mes_cache"] = (sh_s, n_cat, df_upd, fech_upd)
                st.session_state.pop("conf_draft_chave", None)
                registrar_periodo_ativo(mes_int, ano_int)
                st.session_state["msg_global"] = f"✅ Planejamento de {mes_ano_str} salvo no Google Drive!"
                st.rerun()
# ... existing code ...
            st.session_state["dados_mes_cache"] = (sh_atual, novo_cat, df_c.copy(), dict(f_c))
            st.session_state["conf_dirty"] = False
            registrar_periodo_ativo(mes_int, ano_int)
            st.session_state["msg_global"] = f"✅ Compras e fechamento de {mes_ano_str} salvos no Google Drive!"
            return True
# ... existing code ...
# === FIM DO CÓDIGO - VERSÃO v.1.24.3 ===
