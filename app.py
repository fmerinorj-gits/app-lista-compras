# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.24.5 ===
# Arquivo único completo e autônomo (Streamlit + Google Sheets + HTML Offline AMOLED)
# ... existing code ...
# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.24.5"
TZ_BRT = timezone(timedelta(hours=-3))
# ... existing code ...
    executar_com_retry(ws.update, matriz, range_name="A1", value_input_option="RAW")

    # Limpa linhas excedentes abaixo E colunas residuais à direita (evita cabeçalhos duplicados de versões antigas)
    try:
        ranges_limpar: List[str] = []
        linhas_existentes = ws.row_count
        cols_existentes = ws.col_count
        if linhas_existentes > num_linhas:
            limite_limpeza = min(linhas_existentes, num_linhas + 150)
            col_fim = gspread.utils.rowcol_to_a1(1, max(num_cols, cols_existentes)).rstrip("1")
            ranges_limpar.append(f"A{num_linhas + 1}:{col_fim}{limite_limpeza}")
        if cols_existentes > num_cols:
            col_extra_ini = gspread.utils.rowcol_to_a1(1, num_cols + 1).rstrip("1")
            col_extra_fim = gspread.utils.rowcol_to_a1(1, cols_existentes).rstrip("1")
            limite_linhas_col = min(linhas_existentes, max(num_linhas + 50, 200))
            ranges_limpar.append(f"{col_extra_ini}1:{col_extra_fim}{limite_linhas_col}")
        if ranges_limpar:
            executar_com_retry(ws.batch_clear, ranges_limpar)
    except Exception:
        pass


def construir_df_da_aba(valores: List[List[Any]]) -> pd.DataFrame:
    """
    Constrói DataFrame a partir de ws.get_all_values() eliminando colunas vazias
    ou cabeçalhos duplicados (mantendo sempre a primeira ocorrência da esquerda).
    """
    if not valores or len(valores) < 2:
        return pd.DataFrame()
    cab_bruto = [str(c).strip() for c in valores[0]]
    indices_validos: List[int] = []
    nomes_unicos: List[str] = []
    vistos: set = set()
    for i, nome in enumerate(cab_bruto):
        if not nome or nome in vistos:
            continue
        vistos.add(nome)
        indices_validos.append(i)
        nomes_unicos.append(nome)
    if not indices_validos:
        return pd.DataFrame()
    linhas_filtradas = []
    for r in valores[1:]:
        if not any(str(x).strip() for x in r):
            continue
        linhas_filtradas.append([r[i] if i < len(r) else "" for i in indices_validos])
    return pd.DataFrame(linhas_filtradas, columns=nomes_unicos)


# ==============================================================================
# 4. NORMALIZAÇÃO DE DATAFRAMES, CATÁLOGO, MENSAL E RESUMO
# ==============================================================================
def normalizar_df_catalogo(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Garante estrutura limpa, tipos corretos e remoção de códigos obsoletos no Catálogo."""
    if df_raw is None or df_raw.empty:
        df = pd.DataFrame(CATALOGO_INICIAL_PADRAO)
    else:
        df = df_raw.loc[:, ~df_raw.columns.duplicated(keep="first")].copy()
# ... existing code ...
def recalcular_subtotais_mes(df: pd.DataFrame) -> pd.DataFrame:
    """Recalcula SubtotalPrev e SubtotalReal garantindo precisão de 2 casas decimais."""
    out = df.loc[:, ~df.columns.duplicated(keep="first")].copy()
    for col in COLUNAS_MENSAL:
# ... existing code ...
    if "Catalogo" in titulos:
        ws = executar_com_retry(sh.worksheet, "Catalogo")
        valores = ler_aba_valores(ws)
        if len(valores) >= 2:
            df_raw = construir_df_da_aba(valores)
            qtd_antes = len(df_raw)
            df_cat = normalizar_df_catalogo(df_raw)
            cab_bruto = [str(c).strip() for c in valores[0] if str(c).strip()]
            tem_col_duplicada = len(cab_bruto) != len(set(cab_bruto)) or len(cab_bruto) > len(COLUNAS_CATALOGO)
            if tem_col_duplicada or len(df_cat) != qtd_antes or set(df_raw.get("Codigo", [])) != set(df_cat["Codigo"]):
                precisa_salvar = True
            return df_cat, precisa_salvar

    # Ano novo sem Catálogo: tenta clonar do ano anterior
    df_cat = None
    if ano > 2026:
        try:
            sh_ant = abrir_planilha_ano(ano - 1, criar_se_nao_existir=False)
            if sh_ant is not None:
                t_ant = listar_titulos_abas(sh_ant)
                if "Catalogo" in t_ant:
                    ws_ant = executar_com_retry(sh_ant.worksheet, "Catalogo")
                    v_ant = ler_aba_valores(ws_ant)
                    if len(v_ant) >= 2:
                        df_cat = normalizar_df_catalogo(construir_df_da_aba(v_ant))
                        # Preenche apenas preços zerados usando 12 {ano-1} Compras
# ... existing code ...
    ws = executar_com_retry(sh.worksheet, nome_aba)
    valores = ler_aba_valores(ws)
    if len(valores) < 2:
        df_mes = criar_df_mes_de_catalogo(df_cat, precos_ant)
        salvar_mes(sh, df_mes, mes, ano)
        return df_cat, df_mes

    cab_bruto = [str(c).strip() for c in valores[0] if str(c).strip()]
    df_raw = construir_df_da_aba(valores)

    for col in COLUNAS_MENSAL:
        if col not in df_raw.columns:
            df_raw[col] = ""

    df_raw["Codigo"] = df_raw["Codigo"].astype(str).str.strip()
    df_raw = df_raw[df_raw["Codigo"] != ""].copy()

    alterou_mes = len(cab_bruto) != len(set(cab_bruto)) or len(cab_bruto) > len(COLUNAS_MENSAL)
    # Remove códigos obsoletos (se não foram comprados)
# ... existing code ...
                vals = ler_aba_valores(ws_seg)
                if len(vals) >= 2:
                    df_seg = recalcular_subtotais_mes(construir_df_da_aba(vals))
                    mudou_seg = False
# ... existing code ...
def calcular_totais_fechamento(df_mes: pd.DataFrame, fech: Dict[str, Any]) -> Dict[str, Any]:
    """Recalcula todos os totais consolidados a partir do DataFrame mensal e dos campos de caixa."""
    f = dict(fech)
    df_limpo = df_mes.loc[:, ~df_mes.columns.duplicated(keep="first")]
    mask_farm = df_limpo["Setor"].apply(eh_farmacia)
    mask_merc = ~mask_farm

    merc_prev = round(parse_float(df_limpo.loc[mask_merc, "SubtotalPrev"].sum(), 0.0), 2)
    farm_prev = round(parse_float(df_limpo.loc[mask_farm, "SubtotalPrev"].sum(), 0.0), 2)
    merc_bruto = round(parse_float(df_limpo.loc[mask_merc, "SubtotalReal"].sum(), 0.0), 2)
    farm_real = round(parse_float(df_limpo.loc[mask_farm, "SubtotalReal"].sum(), 0.0), 2)
# ... existing code ...
# === FIM DO CÓDIGO - VERSÃO v.1.24.5 ===
