# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.23.7 ===
# Aplicativo completo em arquivo único (Streamlit + Google Sheets + HTML Offline AMOLED)

import base64
import io
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

try:
    from PIL import Image
except Exception:
    Image = None


# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.23.7"
# ... existing code ...
COLUNAS_MENSAL = [
    "Ordem",
    "Codigo",
    "Setor",
    "Produto",
    "Marca1",
    "Marca2",
    "Unidade",
    "QtdPadrao",
    "Planejado",
    "QtdPlanejada",
    "PrecoUnit",
    "SubtotalPlanejado",
    "Comprado",
    "QtdComprada",
    "PrecoRealUnit",
    "SubtotalReal",
    "Obs",
]

COLUNAS_RESUMO = [
# ... existing code ...
# ==============================================================================
# 4. CONEXÃO E OPERAÇÕES COM GOOGLE SHEETS
# ==============================================================================
MAPA_ALIASES_RESUMO = {
    "MesAno": ["mesano", "mes_ano", "mes", "competencia", "periodo"],
    "DataCompra": ["datacompra", "data_compra", "data"],
    "TotalMercadoPrev": ["totalmercadoprev", "mercadoprev", "previstomercado", "totalprevmercado", "totalmercadoprevisto"],
    "TotalFarmaciaPrev": ["totalfarmaciaprev", "farmaciaprev", "previstofarmacia", "totalfarmaciaprevisto"],
    "TotalMercadoRealBruto": ["totalmercadorealbruto", "mercadobruto", "mercadorealbruto", "totalbrutomercado", "brutomercado"],
    "DescontoClube": ["descontoclube", "clubedesconto", "clube", "desconto"],
    "TotalMercadoRealLiq": ["totalmercadorealliq", "mercadorealliq", "mercadoliquido", "mercadoliq", "totalmercadoreal", "totalmercadoliquido"],
    "TotalFarmaciaReal": ["totalfarmaciareal", "farmaciareal", "totalfarmacia"],
    "PagFarmacia": ["pagfarmacia", "pagamentofarmacia", "farmaciapag", "formapagfarmacia", "formapagamentofarmacia"],
    "DinheiroMercado": ["dinheiromercado", "dinheiro", "pagdinheiro", "mercadoemdinheiro"],
    "BradescoDebito": ["bradescodebito", "braddeb", "bradescodeb"],
    "BradescoCredito": ["bradescocredito", "bradcred", "bradescocred"],
    "MercadoPagoDebito": ["mercadopagodebito", "mpdeb", "mpdebito"],
    "MercadoPagoCredito": ["mercadopagocredito", "mpcred", "mpcredito"],
    "NubankDebito": ["nubankdebito", "nudeb", "nubankdeb"],
    "NubankCredito": ["nubankcredito", "nucred", "nubankcred"],
    "TranspIdaValor": ["transpidavalor", "transporteida", "transpida", "idavalor", "valorida", "uberida", "transporteidavalor", "valortransporteida"],
    "TranspIdaPag": ["transpidapag", "transporteidapag", "pagtransporteida", "pagtranspida", "idapag", "pagida", "formapagtransporteida"],
    "TranspVoltaValor": ["transpvoltavalor", "transportevolta", "transpvolta", "voltavalor", "valorvolta", "ubervolta", "transportevoltavalor", "valortransportevolta"],
    "TranspVoltaPag": ["transpvoltapag", "transportevoltapag", "pagtransportevolta", "pagtranspvolta", "voltapag", "pagvolta", "formapagtransportevolta"],
    "TotalTransporte": ["totaltransporte", "transportetotal", "transporte"],
    "TotalGeral": ["totalgeral", "totaldia", "totalcompra"],
    "PlanDinheiro": ["plandinheiro", "dinheiroprevisto", "planejadinheiro"],
    "PlanCartao": ["plancartao", "cartaoreserva", "planejacartao", "cartaoprevisto"],
}


def normalizar_chave_col(texto: str) -> str:
    """Normaliza nome de coluna removendo acentos, espaços, símbolos e caixa."""
    s = unicodedata.normalize("NFKD", str(texto or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", s.lower())


def resolver_coluna_existente(headers: list, campo_canonico: str):
    """Encontra o nome real da coluna na planilha existente compatível com o campo canônico."""
    norm_map = {normalizar_chave_col(h): h for h in headers if str(h).strip()}
    cands = [normalizar_chave_col(campo_canonico)] + [
        normalizar_chave_col(a) for a in MAPA_ALIASES_RESUMO.get(campo_canonico, [])
    ]
    for c in cands:
        if c in norm_map:
            return norm_map[c]
    return None


def executar_com_retry(func, *args, **kwargs):
    """
    Executa chamadas ao Google Sheets com retry automático (backoff exponencial)
    para evitar falhas por limite temporário da API (HTTP 429/500/503) ou expiração de token.
    """
    atrasos = [1.2, 2.5, 4.5]
    ultimo_erro = None
    for tentativa in range(len(atrasos) + 1):
        try:
            return func(*args, **kwargs)
        except gspread.exceptions.APIError as exc:
            ultimo_erro = exc
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in (401, 403):
                conectar_gspread.clear()
            if status in (429, 500, 502, 503, 504, 401) and tentativa < len(atrasos):
                time.sleep(atrasos[tentativa])
                continue
            raise
        except Exception as exc:
            ultimo_erro = exc
            if tentativa < len(atrasos) and "Connection" in type(exc).__name__:
                time.sleep(atrasos[tentativa])
                continue
            raise
    raise ultimo_erro


def atualizar_celulas_ws(ws, range_name: str, matriz: list, value_input_option: str = "USER_ENTERED"):
    """Wrapper seguro compatível com gspread v5 e v6 + retry automático."""
    def _do():
        try:
            return ws.update(values=matriz, range_name=range_name, value_input_option=value_input_option)
        except TypeError:
            return ws.update(range_name, matriz, value_input_option=value_input_option)
    return executar_com_retry(_do)


@st.cache_resource(show_spinner=False)
def conectar_gspread():
    """Autentica na API do Google Sheets / Drive usando a Service Account em st.secrets."""
    escopos = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    if "gcp_service_account" in st.secrets:
        info = dict(st.secrets["gcp_service_account"])
    elif "google_service_account" in st.secrets:
        info = dict(st.secrets["google_service_account"])
    else:
        raise RuntimeError(
            "Credenciais do Google não encontradas em st.secrets (esperado 'gcp_service_account')."
        )
    creds = Credentials.from_service_account_info(info, scopes=escopos)
    return gspread.authorize(creds)


def abrir_ou_criar_planilha_anual(gc, ano: int):
    """Abre 'Compras {ano}' no Google Drive ou cria uma nova se ainda não existir."""
    nome_arq = f"Compras {ano}"
    try:
        return executar_com_retry(gc.open, nome_arq)
    except gspread.SpreadsheetNotFound:
        try:
            return executar_com_retry(gc.create, nome_arq)
        except Exception as exc:
            raise RuntimeError(f"Não foi possível abrir nem criar a planilha '{nome_arq}': {exc}")


def garantir_aba(sh, titulo: str, colunas: list, linhas: int = 250):
    """
    Retorna a worksheet existente sem leituras redundantes (economizando cota da API),
    ou cria uma nova com o cabeçalho informado caso ainda não exista.
    """
    try:
        return executar_com_retry(sh.worksheet, titulo)
    except gspread.WorksheetNotFound:
        ws = executar_com_retry(
            sh.add_worksheet,
            title=titulo,
            rows=linhas,
            cols=max(len(colunas) + 4, 18),
        )
        atualizar_celulas_ws(ws, "A1", [colunas], value_input_option="RAW")
        return ws


def ler_ws_como_df(ws, colunas_esperadas: list) -> pd.DataFrame:
    """Lê uma aba do Google Sheets como DataFrame preservando compatibilidade com nomes antigos."""
    vals = executar_com_retry(ws.get_all_values)
    if not vals or len(vals) < 2:
        return pd.DataFrame(columns=colunas_esperadas)
    header = [str(c).strip() for c in vals[0]]
    rows = []
    for r in vals[1:]:
        if not any(str(x).strip() for x in r):
            continue
        if len(r) < len(header):
            r = r + [""] * (len(header) - len(r))
        rows.append([limpar_celula_lida(x) for x in r[: len(header)]])
    df = pd.DataFrame(rows, columns=header)

    aliases = {
        "Marca1": ["Marca 1", "Marca", "Descricao"],
        "Marca2": ["Marca 2", "ObsMarca"],
        "UltimoPreco": ["PrecoUnit", "PrecoRef", "UltimoPrecoUnit"],
        "QtdPadrao": ["Qtd", "QtdRef"],
        "PrecoUnit": ["PrecoPrevUnit", "UltimoPreco"],
        "PrecoRealUnit": ["PrecoReal"],
        "SubtotalPlanejado": ["SubtotalPrev", "Subtotal_Planejado"],
        "Obs": ["Observacao", "Observacoes"],
    }
    for col in colunas_esperadas:
        if col not in df.columns:
            achou = False
            for alt in aliases.get(col, []):
                if alt in df.columns:
                    df[col] = df[alt]
                    achou = True
                    break
            if not achou:
                # Tenta resolução flexível (ex.: colunas de Resumo_Mensal)
                col_real = resolver_coluna_existente(header, col)
                if col_real and col_real in df.columns:
                    df[col] = df[col_real]
                else:
                    df[col] = ""
    return df[colunas_esperadas].copy()


def salvar_df_na_ws(ws, df: pd.DataFrame, colunas: list):
    """
    Grava o DataFrame na aba de forma ATÔMICA e SEGURA (nunca chama ws.clear() antes de gravar,
    eliminando qualquer risco de perda de dados caso ocorra falha de rede no meio).
    """
    out = df.copy()
    for c in colunas:
        if c not in out.columns:
            out[c] = ""
    out = out[colunas]

    matriz = [colunas]
    for _, row in out.iterrows():
        linha = []
        for c in colunas:
            v = row[c]
            if isinstance(v, float) and pd.isna(v):
                linha.append("")
            else:
                linha.append(sanitizar_celula_sheets(v))
        matriz.append(linha)

    # Garante linhas/colunas suficientes na aba antes de escrever
    qtd_linhas_novas = len(matriz)
    qtd_cols_novas = len(colunas)
    try:
        if ws.row_count < qtd_linhas_novas + 5 or ws.col_count < qtd_cols_novas:
            executar_com_retry(
                ws.resize,
                rows=max(ws.row_count, qtd_linhas_novas + 20),
                cols=max(ws.col_count, qtd_cols_novas),
            )
    except Exception:
        pass

    # Sobrescreve primeiro a partir de A1 (se falhar aqui, os dados antigos seguem intactos)
    atualizar_celulas_ws(ws, "A1", matriz, value_input_option="USER_ENTERED")

    # Limpa apenas eventuais linhas excedentes antigas abaixo da última linha gravada
    try:
        if ws.row_count > qtd_linhas_novas:
            fim_limpar = min(ws.row_count, qtd_linhas_novas + 40)
            col_fim = gspread.utils.rowcol_to_a1(1, qtd_cols_novas).rstrip("0123456789")
            executar_com_retry(ws.batch_clear, [f"A{qtd_linhas_novas + 1}:{col_fim}{fim_limpar}"])
    except Exception:
        pass


def ler_configuracoes(sh) -> dict:
    """Lê o dicionário Chave->Valor da aba Configuracoes."""
    ws = garantir_aba(sh, "Configuracoes", ["Chave", "Valor"], linhas=50)
    vals = executar_com_retry(ws.get_all_values)
    cfg = {}
    for r in vals[1:]:
        if len(r) >= 2 and str(r[0]).strip():
            cfg[str(r[0]).strip()] = str(r[1]).strip()
    return cfg


def salvar_configuracao(sh, chave: str, valor: str):
    """Salva ou atualiza uma chave específica na aba Configuracoes."""
    ws = garantir_aba(sh, "Configuracoes", ["Chave", "Valor"], linhas=50)
    cfg = ler_configuracoes(sh)
    cfg[str(chave)] = str(valor)
    matriz = [["Chave", "Valor"]] + [[k, sanitizar_celula_sheets(v)] for k, v in cfg.items()]
    atualizar_celulas_ws(ws, "A1", matriz, value_input_option="USER_ENTERED")
# ... existing code ...
    df["Comprado_bool"] = df["Comprado"].apply(para_bool)
    df["QtdComprada_num"] = df["QtdComprada"].apply(lambda x: para_float(x, 0.0))
    df["PrecoRealUnit_num"] = df["PrecoRealUnit"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df["Observacao"] = df["Obs"].astype(str).str.strip() if "Obs" in df.columns else ""

    # Garante consistência dos valores padrão de quantidade e preço real
# ... existing code ...
                    "Planejado": "NAO",
                    "QtdPlanejada": qtd_p,
                    "PrecoUnit": arredondar_moeda(pr, 2),
                    "SubtotalPlanejado": 0.0,
                    "Comprado": "NAO",
                    "QtdComprada": qtd_p,
                    "PrecoRealUnit": arredondar_moeda(pr, 2),
                    "SubtotalReal": 0.0,
                    "Obs": "",
                }
            )
        df_novo = pd.DataFrame(linhas, columns=COLUNAS_MENSAL)
# ... existing code ...
                    "Planejado": "NAO",
                    "QtdPlanejada": qtd_p,
                    "PrecoUnit": arredondar_moeda(pr, 2),
                    "SubtotalPlanejado": 0.0,
                    "Comprado": "NAO",
                    "QtdComprada": qtd_p,
                    "PrecoRealUnit": arredondar_moeda(pr, 2),
                    "SubtotalReal": 0.0,
                    "Obs": "",
                }
            )
            alterou = True
# ... existing code ...
def salvar_mes(sh, df_mes: pd.DataFrame, mes: int, ano: int):
    """Persiste a aba mensal 'MM AAAA Compras' no Google Sheets preservando formato SIM/NAO."""
    aba_mes = f"{mes:02d} {ano} Compras"
    ws_mes = garantir_aba(sh, aba_mes, COLUNAS_MENSAL, linhas=250)
    out = pd.DataFrame()
    out["Ordem"] = df_mes["Ordem_num"].astype(int)
    out["Codigo"] = df_mes["Codigo"].astype(str).str.strip()
    out["Setor"] = df_mes["Setor"].apply(normalizar_setor)
    out["Produto"] = df_mes["Produto"].astype(str).str.strip()
    out["Marca1"] = df_mes["Marca1"].astype(str).str.strip()
    out["Marca2"] = df_mes["Marca2"].astype(str).str.strip()
    out["Unidade"] = df_mes["Unidade"].astype(str).str.strip()
    out["QtdPadrao"] = df_mes["QtdPadrao_num"].apply(lambda x: arredondar_moeda(x, 3))
    out["Planejado"] = df_mes["Planejado_bool"].apply(lambda b: "SIM" if b else "NAO")
    out["QtdPlanejada"] = df_mes["QtdPlanejada_num"].apply(lambda x: arredondar_moeda(x, 3))
    out["PrecoUnit"] = df_mes["PrecoUnit_num"].apply(lambda x: arredondar_moeda(x, 2))
    out["SubtotalPlanejado"] = df_mes.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    out["Comprado"] = df_mes["Comprado_bool"].apply(lambda b: "SIM" if b else "NAO")
    out["QtdComprada"] = df_mes["QtdComprada_num"].apply(lambda x: arredondar_moeda(x, 3))
    out["PrecoRealUnit"] = df_mes["PrecoRealUnit_num"].apply(lambda x: arredondar_moeda(x, 2))
    out["SubtotalReal"] = df_mes.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    out["Obs"] = df_mes["Observacao"].astype(str).str.strip()
    salvar_df_na_ws(ws_mes, out, COLUNAS_MENSAL)
# ... existing code ...
def carregar_resumo_anual(sh) -> pd.DataFrame:
    """Carrega a aba Resumo_Mensal inteira aceitando nomes de colunas antigos e novos."""
    ws = garantir_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=50)
    return ler_ws_como_df(ws, COLUNAS_RESUMO)


def _normalizar_mes_ano_str(val: str) -> str:
    """Padroniza '12/2026', '12-2026' ou '12 2026' para '12 2026' na comparação."""
    s = re.sub(r"[/\-_]+", " ", str(val or "").strip())
    partes = s.split()
    if len(partes) == 2 and partes[0].isdigit() and partes[1].isdigit():
        return f"{int(partes[0]):02d} {int(partes[1])}"
    return str(val or "").strip()


def carregar_fechamento_mes(sh, mes_ano_str: str) -> dict:
    """Busca os dados financeiros salvos para o mês ativo em Resumo_Mensal (compatível com qualquer header)."""
    fech = fechamento_padrao(mes_ano_str)
    df_res = carregar_resumo_anual(sh)
    if df_res.empty:
        return fech
    alvo = _normalizar_mes_ano_str(mes_ano_str)
    sub = df_res[df_res["MesAno"].apply(_normalizar_mes_ano_str) == alvo]
    if sub.empty:
        return fech
    r = sub.iloc[-1]
    fech["data_compra"] = str(r["DataCompra"]).strip() or fech["data_compra"]
    fech["desconto_clube"] = arredondar_moeda(para_float(r["DescontoClube"], 0.0), 2)
    pag_f = str(r["PagFarmacia"]).strip()
    fech["pag_farmacia"] = pag_f if pag_f in FORMAS_PAGAMENTO else "Dinheiro"
    fech["dinheiro"] = arredondar_moeda(para_float(r["DinheiroMercado"], 0.0), 2)
    fech["brad_deb"] = arredondar_moeda(para_float(r["BradescoDebito"], 0.0), 2)
    fech["brad_cred"] = arredondar_moeda(para_float(r["BradescoCredito"], 0.0), 2)
    fech["mp_deb"] = arredondar_moeda(para_float(r["MercadoPagoDebito"], 0.0), 2)
    fech["mp_cred"] = arredondar_moeda(para_float(r["MercadoPagoCredito"], 0.0), 2)
    fech["nu_deb"] = arredondar_moeda(para_float(r["NubankDebito"], 0.0), 2)
    fech["nu_cred"] = arredondar_moeda(para_float(r["NubankCredito"], 0.0), 2)
    fech["transp_ida_val"] = arredondar_moeda(para_float(r["TranspIdaValor"], 0.0), 2)
    p_ida = str(r["TranspIdaPag"]).strip()
    fech["transp_ida_pag"] = p_ida if p_ida in FORMAS_PAGAMENTO else "Bradesco - Débito"
    fech["transp_volta_val"] = arredondar_moeda(para_float(r["TranspVoltaValor"], 0.0), 2)
    p_volta = str(r["TranspVoltaPag"]).strip()
    fech["transp_volta_pag"] = p_volta if p_volta in FORMAS_PAGAMENTO else "Bradesco - Débito"
    fech["plan_dinheiro"] = arredondar_moeda(para_float(r["PlanDinheiro"], 0.0), 2)
    fech["plan_cartao"] = arredondar_moeda(para_float(r["PlanCartao"], 0.0), 2)
    return fech


def salvar_resumo_mes(sh, mes_ano_str: str, df_mes: pd.DataFrame, fech: dict):
    """
    Atualiza ou insere a linha do mês ativo na aba Resumo_Mensal PRESERVANDO
    todos os cabeçalhos originais e todas as linhas dos demais meses no Google Drive.
    """
    ws = garantir_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=50)
    vals = executar_com_retry(ws.get_all_values)
    tot = calcular_totais_mes(df_mes, fech)

    valores_canonicos = {
        "MesAno": mes_ano_str,
        "DataCompra": fech.get("data_compra", agora_brt().strftime("%d/%m/%Y")),
        "TotalMercadoPrev": tot["mercado_prev"],
        "TotalFarmaciaPrev": tot["farmacia_prev"],
        "TotalMercadoRealBruto": tot["mercado_real_bruto"],
        "DescontoClube": tot["desconto_clube"],
        "TotalMercadoRealLiq": tot["mercado_real_liq"],
        "TotalFarmaciaReal": tot["farmacia_real"],
        "PagFarmacia": fech.get("pag_farmacia", "Dinheiro"),
        "DinheiroMercado": arredondar_moeda(fech.get("dinheiro", 0.0), 2),
        "BradescoDebito": arredondar_moeda(fech.get("brad_deb", 0.0), 2),
        "BradescoCredito": arredondar_moeda(fech.get("brad_cred", 0.0), 2),
        "MercadoPagoDebito": arredondar_moeda(fech.get("mp_deb", 0.0), 2),
        "MercadoPagoCredito": arredondar_moeda(fech.get("mp_cred", 0.0), 2),
        "NubankDebito": arredondar_moeda(fech.get("nu_deb", 0.0), 2),
        "NubankCredito": arredondar_moeda(fech.get("nu_cred", 0.0), 2),
        "TranspIdaValor": arredondar_moeda(fech.get("transp_ida_val", 0.0), 2),
        "TranspIdaPag": fech.get("transp_ida_pag", "Bradesco - Débito"),
        "TranspVoltaValor": arredondar_moeda(fech.get("transp_volta_val", 0.0), 2),
        "TranspVoltaPag": fech.get("transp_volta_pag", "Bradesco - Débito"),
        "TotalTransporte": tot["transp_total"],
        "TotalGeral": tot["total_geral"],
        "PlanDinheiro": arredondar_moeda(fech.get("plan_dinheiro", 0.0), 2),
        "PlanCartao": arredondar_moeda(fech.get("plan_cartao", 0.0), 2),
    }

    if not vals or not any(str(x).strip() for x in vals[0]):
        headers = list(COLUNAS_RESUMO)
        linhas_existentes = []
    else:
        headers = [str(c).strip() for c in vals[0]]
        linhas_existentes = [r for r in vals[1:] if any(str(x).strip() for x in r)]

    # Mapeia cada campo canônico para a coluna já existente na planilha (ou adiciona ao final se faltar)
    mapa_canon_para_header = {}
    for col_can in COLUNAS_RESUMO:
        existente = resolver_coluna_existente(headers, col_can)
        if existente:
            mapa_canon_para_header[col_can] = existente
        else:
            headers.append(col_can)
            mapa_canon_para_header[col_can] = col_can

    col_mes_real = mapa_canon_para_header["MesAno"]
    idx_mes = headers.index(col_mes_real)
    alvo = _normalizar_mes_ano_str(mes_ano_str)

    # Reconstrói todas as linhas mantendo outros meses intactos
    matriz = [headers]
    atualizou_existente = False
    for r in linhas_existentes:
        row_pad = list(r) + [""] * max(0, len(headers) - len(r))
        row_pad = row_pad[: len(headers)]
        if _normalizar_mes_ano_str(row_pad[idx_mes]) == alvo:
            for col_can, val_c in valores_canonicos.items():
                h_real = mapa_canon_para_header[col_can]
                row_pad[headers.index(h_real)] = sanitizar_celula_sheets(val_c)
            atualizou_existente = True
        matriz.append(row_pad)

    if not atualizou_existente:
        nova_row = [""] * len(headers)
        for col_can, val_c in valores_canonicos.items():
            h_real = mapa_canon_para_header[col_can]
            nova_row[headers.index(h_real)] = sanitizar_celula_sheets(val_c)
        matriz.append(nova_row)

    try:
        if ws.col_count < len(headers) or ws.row_count < len(matriz) + 5:
            executar_com_retry(ws.resize, rows=max(ws.row_count, len(matriz) + 20), cols=max(ws.col_count, len(headers)))
    except Exception:
        pass
    atualizar_celulas_ws(ws, "A1", matriz, value_input_option="USER_ENTERED")
# ... existing code ...
    logo_html = (
        f'<div class="logo-wrap"><img src="data:image/png;base64,{logo_b64}" width="76" alt="By Tiko" /></div>'
        if logo_b64
        else ""
    )
    storage_key = f"compras_offline_v1237_{mes_ano_str.replace(' ', '_')}"
    json_dados = json.dumps(dados_iniciais, ensure_ascii=False).replace("</", "<\\/")
# ... existing code ...
      <div class="field">
        <label>Qtd</label>
        <input id="extQtd" type="number" inputmode="decimal" step="any" value="1" onfocus="limparZero(this)" />
      </div>
      <div class="field" style="grid-column: span 2;">
        <label>Preço Unitário (R$)</label>
        <input id="extPreco" type="number" inputmode="decimal" step="any" value="0.00" onfocus="limparZero(this)" />
      </div>
    </div>
# ... existing code ...
      <div class="field">
        <label>🏷️ Desconto Clube (R$)</label>
        <input id="fClube" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" />
      </div>
      <div class="field" style="grid-column: span 2;">
        <label>💵 1º Pagamento — Dinheiro no Mercado (R$)</label>
        <input id="fDinheiro" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" />
      </div>
    </div>

    <div class="resumo-dinheiro" id="resumoDinheiro"></div>

    <div class="grid-2">
      <div class="field"><label>Bradesco - Débito</label><input id="fBradDeb" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Bradesco - Crédito</label><input id="fBradCred" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Mercado Pago - Débito</label><input id="fMpDeb" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Mercado Pago - Crédito</label><input id="fMpCred" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Nubank - Débito</label><input id="fNuDeb" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Nubank - Crédito</label><input id="fNuCred" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>🚕 Transp. Ida (Pag.)</label><select id="fIdaPag" onchange="atualizarFech()"></select></div>
      <div class="field"><label>🚕 Transp. Ida (R$)</label><input id="fIdaVal" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>🚕 Transp. Volta (Pag.)</label><select id="fVoltaPag" onchange="atualizarFech()"></select></div>
      <div class="field"><label>🚕 Transp. Volta (R$)</label><input id="fVoltaVal" type="number" inputmode="decimal" step="any" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
    </div>
# ... existing code ...
let estado = null;
let apenasPlanejados = true;
let setoresAbertos = {};
let setoresVisitados = {};
let renderizandoSetores = false;
let confirmarReset = false;
# ... existing code ...
    let itensHtml = "";
    visiveis.forEach(({ it, idx }) => {
      const marcaTxt = [it.codigo, it.marca1, it.marca2].filter(x => x && x !== "--").join(" • ");
      const stepQtd = it.frac ? "any" : "1";
      const lblQtd = it.frac ? `Qtd (${it.unidade})` : `Qtd (${it.unidade})`;
      const btnCancel = it.planejado && !it.comprado
        ? `<button class="btn-mini" onclick="cancelarPlan(${idx})">🚫 Cancelar</button>`
        : `<div></div>`;
      itensHtml += `
      <div class="item-row ${it.comprado ? "comprado" : ""}">
        <div class="item-top">
          <div class="chk-wrap">
            <input type="checkbox" ${it.comprado ? "checked" : ""} onchange="toggleComprado(${idx}, this.checked)" />
          </div>
          <div class="item-info">
            <div class="item-nome">${it.produto}</div>
            <div class="item-meta">${marcaTxt} (${it.unidade})</div>
          </div>
        </div>
        <div class="item-inputs">
          <div class="field">
            <label>${lblQtd}</label>
            <input type="number" inputmode="decimal" step="${stepQtd}" value="${it.qtdComp}" onfocus="limparZero(this)" onchange="alterarQtd(${idx}, this.value)" />
          </div>
          <div class="field">
            <label>Preço Unit. (R$)</label>
            <input type="number" inputmode="decimal" step="any" value="${moeda(it.precoReal).toFixed(2)}" onfocus="limparZero(this)" onchange="alterarPreco(${idx}, this.value)" />
          </div>
          ${btnCancel}
        </div>
      </div>`;
    });

    let btnRodapeSetor = "";
    if (!concluido && planSetor.length > 0) {
      if (!passado) {
        btnRodapeSetor = `<button class="btn-setor-prox" onclick="passarSetor(${sIdx})">⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte</button>`;
      } else {
        btnRodapeSetor = `<button class="btn-setor-prox" onclick="reativarSetor(${sIdx})">↩️ Voltar ⚡ PRÓXIMO para este setor</button>`;
      }
    }

    html += `
    <details class="${classes.join(" ")}" data-setor="${sIdx}"${openAttr} ontoggle="onToggleSetor(${sIdx}, this.open)">
      <summary>
        <span>${setor} (${atendSetor}/${planSetor.length} • ${fmt(valSetor)})</span>
        ${badge}
      </summary>
      <div class="setor-body">${extraFarm}${itensHtml}${btnRodapeSetor}</div>
    </details>`;
  });

  renderizandoSetores = true;
  cont.innerHTML = html || `<div class="box-card" style="text-align:center;color:#94a3b8;">Nenhum item neste filtro.</div>`;
  requestAnimationFrame(() => { renderizandoSetores = false; });
  atualizarKPIs();
}
function marcarSetoresAnterioresPassados(sIdxAtual) {
  let mudou = false;
  if (!estado.setoresPassados) estado.setoresPassados = {};
  for (let i = 0; i < sIdxAtual; i++) {
    const sAnt = estado.setores[i];
    const planAnt = estado.itens.filter(x => x.setor === sAnt && x.planejado);
    const temPendAnt = planAnt.some(x => !itemAtendido(x.codigo));
    if (temPendAnt && !estado.setoresPassados[sAnt]) {
      estado.setoresPassados[sAnt] = true;
      setoresAbertos[sAnt] = false;
      mudou = true;
    }
  }
  return mudou;
}
function onToggleSetor(sIdx, aberto) {
  if (renderizandoSetores) return;
  const setor = estado.setores[sIdx];
  setoresAbertos[setor] = aberto;
  if (aberto) {
    setoresVisitados[setor] = true;
    // Ao abrir um setor posterior (ex: Setor B), avança automaticamente o ⚡ PRÓXIMO de setores anteriores deixados com pendentes (ex: Setor A sem batata)
    if (marcarSetoresAnterioresPassados(sIdx)) {
      salvarEstado();
      renderizarSetores();
    }
    return;
  }
  const planSetor = estado.itens.filter(x => x.setor === setor && x.planejado);
  const temPend = planSetor.some(x => !itemAtendido(x.codigo));
  if (setoresVisitados[setor] && temPend && !(estado.setoresPassados || {})[setor]) {
    if (!estado.setoresPassados) estado.setoresPassados = {};
    estado.setoresPassados[setor] = true;
    salvarEstado();
    const prox = calcularProximoSetor();
    mostrarToast(prox ? `⏭️ Setor fechado! Próximo: ${prox.split(":")[0]}` : "⏭️ Setor fechado!");
    renderizarSetores();
  }
}
function passarSetor(sIdx) {
  const setor = estado.setores[sIdx];
  if (!estado.setoresPassados) estado.setoresPassados = {};
  estado.setoresPassados[setor] = true;
  setoresAbertos[setor] = false;
  salvarEstado();
  const prox = calcularProximoSetor();
  mostrarToast(prox ? `⏭️ Setor fechado! Próximo: ${prox.split(":")[0]}` : "⏭️ Setor fechado!");
  renderizarSetores();
}
function reativarSetor(sIdx) {
  const setor = estado.setores[sIdx];
  if (estado.setoresPassados) delete estado.setoresPassados[setor];
  salvarEstado();
  mostrarToast(`↩️ ${setor.split(":")[0]} voltou para ⚡ PRÓXIMO.`);
  renderizarSetores();
}
function toggleComprado(idx, checked) {
  const it = estado.itens[idx];
  const setor = it.setor;
  const sIdx = estado.setores.indexOf(setor);
  const planAntes = estado.itens.filter(x => x.setor === setor && x.planejado);
  const tinhaPend = planAntes.some(x => !itemAtendido(x.codigo));

  it.comprado = checked;
  if (checked && sIdx > 0) {
    marcarSetoresAnterioresPassados(sIdx);
  }
  salvarEstado();

  const agoraConc = planAntes.length > 0 && planAntes.every(x => itemAtendido(x.codigo));
  if (checked && tinhaPend && agoraConc) {
    setoresAbertos[setor] = false;
    const prox = calcularProximoSetor();
    mostrarToast(prox ? `✅ Setor concluído! Próximo: ${prox.split(":")[0]}` : "✅ Todos os setores concluídos!");
  }
  renderizarSetores();
}
# ... existing code ...
                    "Planejado": "SIM" if plan else "NAO",
                    "QtdPlanejada": qtd_comp if qtd_comp > 0 else 1.0,
                    "PrecoUnit": pr_real,
                    "SubtotalPlanejado": arredondar_moeda(qtd_comp * pr_real, 2) if plan else 0.0,
                    "Comprado": "SIM" if comp else "NAO",
                    "QtdComprada": qtd_comp,
                    "PrecoRealUnit": pr_real,
                    "SubtotalReal": arredondar_moeda(qtd_comp * pr_real, 2) if comp else 0.0,
                    "Obs": "Extra Offline",
                }
            )
# ... existing code ...
    def persistir_conferencia() -> bool:
        try:
            df_c = st.session_state["conf_draft_df"]
            f_c = st.session_state["conf_draft_fech"]
            precos_upd = {}
            for _, r in df_c.iterrows():
                if r["PrecoRealUnit_num"] > 0:
                    precos_upd[r["Codigo"]] = arredondar_moeda(r["PrecoRealUnit_num"], 2)
            # Reabre handle fresco caso o token do cache tenha expirado
            gc_atual = conectar_gspread()
            sh_atual = abrir_ou_criar_planilha_anual(gc_atual, ano_int)
            salvar_mes(sh_atual, df_c, mes_int, ano_int)
            salvar_resumo_mes(sh_atual, mes_ano_str, df_c, f_c)
            novo_cat = propagar_precos_para_catalogo_e_proximo_mes(
                gc_atual, sh_atual, df_cat, precos_upd, mes_int, ano_int
            )
            st.session_state["dados_mes_cache"] = (sh_atual, novo_cat, df_c.copy(), dict(f_c))
            st.session_state["conf_dirty"] = False
            st.session_state["msg_global"] = f"✅ Conferência e fechamento de {mes_ano_str} salvos no Google Drive!"
            return True
        except Exception as exc:
            st.error(
                f"⚠️ O Google Sheets recusou temporariamente a gravação ({type(exc).__name__}). "
                "Suas alterações continuam salvas aqui na tela — aguarde 5 segundos e clique em Salvar novamente."
            )
            return False

    def on_change_item_conf(idx_r: int, setor: str, key_chk: str, key_q: str, key_p: str):
        df_c = st.session_state["conf_draft_df"]
        passados_set = st.session_state.get("conf_setores_passados", set())
        status_antes, _ = obter_status_setores_conferencia(df_c, passados_set)
        tinha_pend = status_antes.get(setor, {}).get("pendentes", 0) > 0

        novo_comp = bool(st.session_state.get(key_chk, False))
        nova_q = float(st.session_state.get(key_q, df_c.at[idx_r, "QtdComprada_num"]))
        novo_p = arredondar_moeda(float(st.session_state.get(key_p, df_c.at[idx_r, "PrecoRealUnit_num"])), 2)

        df_c.at[idx_r, "Comprado_bool"] = novo_comp
        df_c.at[idx_r, "QtdComprada_num"] = nova_q
        df_c.at[idx_r, "PrecoRealUnit_num"] = novo_p
        df_c.at[idx_r, "SubtotalReal_num"] = arredondar_moeda(nova_q * novo_p, 2) if novo_comp else 0.0
        st.session_state["conf_dirty"] = True

        # Mantém o setor em edição aberto enquanto ainda não terminou
        st.session_state["conf_open_map"][setor] = True

        # Se mexeu em um setor posterior (ex: Setor B), avança automaticamente o ⚡ PRÓXIMO de setores anteriores (ex: Setor A sem batata)
        if setor in SETORES_ORDEM:
            idx_atual = SETORES_ORDEM.index(setor)
            for s_ant in SETORES_ORDEM[:idx_atual]:
                if status_antes.get(s_ant, {}).get("pendentes", 0) > 0 and s_ant not in passados_set:
                    passados_set.add(s_ant)
                    st.session_state["conf_open_map"][s_ant] = False

        status_depois, prox_depois = obter_status_setores_conferencia(df_c, passados_set)
        agora_concluido = status_depois.get(setor, {}).get("concluido", False)
        if novo_comp and tinha_pend and agora_concluido:
            st.session_state["conf_open_map"][setor] = False
            msg_prox = f" Próximo: {prox_depois.split(':')[0]}" if prox_depois else " Todos os setores concluídos!"
            st.toast(f"✅ {setor.split(':')[0]} concluído!{msg_prox}", icon="⚡")
# ... existing code ...
    if st.session_state.get("conf_dirty"):
        c_av, c_sv = st.columns([2.2, 1.2])
        c_av.warning("Você tem alterações ainda não salvas na planilha.")
        if c_sv.button("💾 Salvar Agora", type="primary", use_container_width=True, key="btn_salvar_topo_conf"):
            if persistir_conferencia():
                st.rerun()
# ... existing code ...
                            "Planejado": "SIM",
                            "QtdPlanejada": e_qtd,
                            "PrecoUnit": arredondar_moeda(e_pr, 2),
                            "SubtotalPlanejado": arredondar_moeda(e_qtd * e_pr, 2),
                            "Comprado": "SIM",
                            "QtdComprada": e_qtd,
                            "PrecoRealUnit": arredondar_moeda(e_pr, 2),
                            "SubtotalReal": arredondar_moeda(e_qtd * e_pr, 2),
                            "Obs": "Extra Online",
                        }
                    ],
                    columns=COLUNAS_MENSAL,
                )
            )
# ... existing code ...
        aberto_agora = bool(st.session_state["conf_open_map"].get(setor, False))
        with st.expander(titulo_exp, expanded=aberto_agora):
            if st_s["total_plan"] > 0 and not st_s["concluido"]:
                if not st_s["passado"]:
                    if st.button(
                        "⏭️ Encerrar setor (faltou item) e passar ⚡ PRÓXIMO ao seguinte",
                        key=f"btn_pular_topo_{mes_ano_str}_{setor}",
                        use_container_width=True,
                    ):
                        st.session_state["conf_setores_passados"].add(setor)
                        st.session_state["conf_open_map"][setor] = False
                        _, novo_prox = obter_status_setores_conferencia(
                            df_conf, st.session_state["conf_setores_passados"]
                        )
                        msg_p = f" Próximo: {novo_prox.split(':')[0]}" if novo_prox else ""
                        st.toast(
                            f"⏭️ {setor.split(':')[0]} fechado (pendentes ficam em 'O que Faltou').{msg_p}",
                            icon="⚡",
                        )
                        st.rerun()
                else:
                    if st.button(
                        "↩️ Voltar ⚡ PRÓXIMO para este setor",
                        key=f"btn_reativar_topo_{mes_ano_str}_{setor}",
                        use_container_width=True,
                    ):
                        st.session_state["conf_setores_passados"].discard(setor)
                        st.rerun()

            if setor == SETOR_FARMACIA:
# ... existing code ...
    if st.button("💾 Salvar Conferência e Fechamento no Google Drive", type="primary", use_container_width=True):
        if persistir_conferencia():
            st.rerun()
# ... existing code ...
# === FIM DO CÓDIGO - VERSÃO v.1.23.7 ===
