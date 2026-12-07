# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.24.2 ===
# Arquivo único completo e autônomo (Streamlit + Google Sheets + HTML Offline AMOLED)

import base64
import io
import json
import os
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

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
VERSAO_APP = "v.1.24.2"
TZ_BRT = timezone(timedelta(hours=-3))
TAMANHO_LOGO_PX = 120

st.set_page_config(
    page_title=f"Lista de Compras ({VERSAO_APP})",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

SETOR_FARMACIA = "💊 Antes do Mercado: Farmácia"
SETOR_BEBIDAS = "🥤 Setor L: Bebidas e Afins"

SETORES_ORDEM = [
    SETOR_FARMACIA,
    "🥩 Setor A: Açougue/Salgados/Congelados",
    "🧀 Setor B: Laticínios/Frios",
    "🍞 Setor C: Padaria",
    "☕ Setor D: Farelos, Café",
    "🧄 Setor E: Hortifruti",
    "🍪 Setor F: Doces, Complementos e Biscoitos",
    "🪥 Setor G: Higiene Pessoal e Perfumaria",
    "🧻 Setor H: Sacos, Papéis e Descartáveis",
    "🧼 Setor I: Limpeza",
    "🥫 Setor J: Mercearia (Latas e Condimentos)",
    "🌾 Setor K: Mercearia (Grãos)",
    SETOR_BEBIDAS,
]

SETORES_ALIASES = {
    "➕ Setor L: Extras": SETOR_BEBIDAS,
    "Setor L: Extras": SETOR_BEBIDAS,
    "Setor L: Bebidas e Afins": SETOR_BEBIDAS,
    "Antes do Mercado: Farmácia": SETOR_FARMACIA,
}

FORMAS_PAGAMENTO = [
    "Dinheiro",
    "Bradesco - Débito",
    "Bradesco - Crédito",
    "Mercado Pago - Débito",
    "Mercado Pago - Crédito",
    "Nubank - Débito",
    "Nubank - Crédito",
]

COLUNAS_CATALOGO = [
    "Ordem",
    "Codigo",
    "Setor",
    "Produto",
    "Marca1",
    "Marca2",
    "Unidade",
    "QtdPadrao",
    "UltimoPreco",
]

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
    "MesAno",
    "DataCompra",
    "TotalMercadoPrev",
    "TotalFarmaciaPrev",
    "TotalMercadoRealBruto",
    "DescontoClube",
    "TotalMercadoRealLiq",
    "TotalFarmaciaReal",
    "PagFarmacia",
    "DinheiroMercado",
    "BradescoDebito",
    "BradescoCredito",
    "MercadoPagoDebito",
    "MercadoPagoCredito",
    "NubankDebito",
    "NubankCredito",
    "TranspIdaValor",
    "TranspIdaPag",
    "TranspVoltaValor",
    "TranspVoltaPag",
    "TotalTransporte",
    "TotalGeral",
    "PlanDinheiro",
    "PlanCartao",
]

# Grupos de troca automática (Kit <-> Avulso, Pack <-> Unidade, Rolos 16/12/4)
GRUPOS_SUBSTITUICAO = [
    {"#29A", "#30A", "#29K"},
    {"#29B", "#30B", "#30K"},
    {"#31P", "#31U", "#31"},
    {"#26A", "#26B", "#26C", "#26"},
]

# Mapeamento de códigos temporários antigos (#AV...) -> códigos limpos
MAPA_MIGRACAO_AV = {
    "#AV27505": "F4",
    "#AV88033": "#79",
    "#AV78312": "#80",
}

# Itens aposentados que devem ser removidos do Catálogo (e de meses ainda não comprados)
CODIGOS_APOSENTADOS = {"#E1", "#E2", "#77"}

# Catálogo inicial completo (usado apenas se não existir planilha do ano anterior)
CATALOGO_INICIAL = [
    # Farmácia
    (1, "F1", SETOR_FARMACIA, "Neosoro", "Sem marca específica", "", "Unidade", 6, 5.00),
    (2, "F2", SETOR_FARMACIA, "Alprazolam 0,5mg", "Caixa 30 Comprimidos", "", "Caixa (30 Comprimidos)", 1, 8.00),
    (3, "F3", SETOR_FARMACIA, "Bupropiona 150mg - 12H", "Caixa 30 Comprimidos", "", "Caixa (30 Comprimidos)", 1, 35.00),
    (4, "F4", SETOR_FARMACIA, "Budesonida 64mcg", "MS", "", "Unidade", 1, 30.92),
    # Setor A
    (5, "#62", SETORES_ORDEM[1], "Peito de Frango sem osso", "Sadia", "", "Kg", 4.0, 15.98),
    (6, "#64", SETORES_ORDEM[1], "Patinho ou Chã MOÍDO", "Magro", "No máximo 2,5Kg", "Kg", 2.5, 49.98),
    (7, "#65", SETORES_ORDEM[1], "Costela Magra", "Ref. 1,5Kg", "", "Kg", 1.5, 29.98),
    (8, "#63", SETORES_ORDEM[1], "Bifes", "4 Bifes", "Peso da balança", "Kg", 1.0, 49.98),
    (9, "#61", SETORES_ORDEM[1], "Sal fino", "Lebre", "Ita", "Kg", 1.0, 3.49),
    (10, "#70", SETORES_ORDEM[1], "Batata Pré Frita", "Pacote fechado (1Kg ou 2Kg)", "", "Pacote", 1, 29.98),
    (11, "#79", SETORES_ORDEM[1], "Lasanha", "Sadia", "", "Unidade", 2, 17.98),
    # Setor B
    (12, "#01", SETORES_ORDEM[2], "Leite Integral Zero Lactose", "Piracanjuba", "Elegê", "Litro", 6, 4.47),
    (13, "#02", SETORES_ORDEM[2], "Leite Desnatado Zero Lactose", "Elegê", "Piracanjuba", "Litro", 6, 4.47),
    (14, "#03", SETORES_ORDEM[2], "Leite de Soja Original", "Ades", "", "Litro", 9, 8.99),
    (15, "#04", SETORES_ORDEM[2], "Requeijão Zero Lactose", "Pote 200g ou 400g", "", "Unidade", 4, 13.99),
    (16, "#05", SETORES_ORDEM[2], "Iogurte Natural", "Nestlé", "", "Unidade", 2, 5.49),
    (17, "#06", SETORES_ORDEM[2], "Creme de Leite", "Elegê", "Nestlé", "Unidade", 3, 2.99),
    # Setor C
    (18, "#07", SETORES_ORDEM[3], "Pão de Forma Tradicional", "Panco", "Pullman", "Pacote", 2, 8.99),
    (19, "#08", SETORES_ORDEM[3], "Pão de Forma Integral / Zero", "Wickbold", "Nutrella", "Pacote", 2, 13.99),
    # Setor D
    (20, "#09", SETORES_ORDEM[4], "Café em Pó", "Melitta", "Pilão", "Pacote", 2, 12.99),
    (21, "#10", SETORES_ORDEM[4], "Café Solúvel", "Nescafé", "Iguaçu", "Saquinho", 1, 11.98),
    (22, "#12", SETORES_ORDEM[4], "Leite em Pó", "Ninho", "Itambé", "Saquinho", 1, 11.98),
    (23, "#14", SETORES_ORDEM[4], "Aveia em Flocos", "Quaker", "", "Caixa", 1, 6.99),
    (24, "#15", SETORES_ORDEM[4], "Amido de Milho (Maizena)", "Maizena", "", "Caixa", 1, 6.99),
    (25, "#16", SETORES_ORDEM[4], "Erva Mate Leão", "Leão 250g", "", "Caixa", 1, 11.98),
    # Setor E
    (26, "#69", SETORES_ORDEM[5], "Alho", "Ref. 4 Cabeças", "Peso da balança", "Kg", 0.30, 30.00),
    # Setor F
    (27, "#18", SETORES_ORDEM[6], "Fermento em Pó", "Royal", "", "Unidade", 1, 5.99),
    (28, "#19", SETORES_ORDEM[6], "Geleia", "Queensberry", "Predilecta", "Vidro", 1, 13.48),
    (29, "#20", SETORES_ORDEM[6], "Leite Condensado", "Itambé", "Moça", "Unidade", 1, 4.99),
    (30, "#21", SETORES_ORDEM[6], "Goiabada", "Predilecta", "", "Unidade", 1, 5.99),
    (31, "#22", SETORES_ORDEM[6], "Coco Ralado", "Menina", "Sococo", "Saquinho", 1, 3.99),
    (32, "#80", SETORES_ORDEM[6], "Gelatina", "Royal", "", "Unidade", 1, 2.99),
    # Setor G
    (33, "#29A", SETORES_ORDEM[7], "Shampoo", 'Seda "Roxo"', "", "Unidade", 1, 0.00),
    (34, "#30A", SETORES_ORDEM[7], "Condicionador", 'Seda "Roxo"', "", "Unidade", 1, 0.00),
    (35, "#29K", SETORES_ORDEM[7], "Kit Shampoo + Condicionador", 'Seda "Roxo"', "", "Unidade", 1, 0.00),
    (36, "#29B", SETORES_ORDEM[7], "Shampoo", "Pantene Liso Extremo", "", "Unidade", 1, 0.00),
    (37, "#30B", SETORES_ORDEM[7], "Condicionador", "Pantene Liso Extremo", "", "Unidade", 1, 0.00),
    (38, "#30K", SETORES_ORDEM[7], "Kit Shampoo + Condicionador", "Pantene Liso Extremo", "", "Unidade", 1, 0.00),
    (39, "#31P", SETORES_ORDEM[7], "Sabonete (Pack c/ 6)", "Protex", "", "Pacote", 1, 19.98),
    (40, "#31U", SETORES_ORDEM[7], "Sabonete (Unidade Avulsa)", "Protex", "", "Unidade", 6, 3.99),
    (41, "#32", SETORES_ORDEM[7], "Cotonetes", "Johnson's", "", "Caixa", 1, 0.00),
    (42, "#33", SETORES_ORDEM[7], "Creme Dental", "Sensodyne", "Colgate", "Unidade", 1, 17.99),
    (43, "#76", SETORES_ORDEM[7], "Desodorante Sem perfume", "--", "", "Lata", 1, 0.00),
    # Setor H
    (44, "#26A", SETORES_ORDEM[8], "Papel Higiênico (16 Rolos)", "Neve", "Personal", "Pacote", 1, 21.98),
    (45, "#26B", SETORES_ORDEM[8], "Papel Higiênico (12 Rolos)", "Neve", "Personal", "Pacote", 1, 0.00),
    (46, "#26C", SETORES_ORDEM[8], "Papel Higiênico (4 Rolos)", "Neve", "Personal", "Pacote", 1, 0.00),
    (47, "#78", SETORES_ORDEM[8], "Pastilhas Pato Purific", "Limão", "", "Caixa", 1, 0.00),
    (48, "#23", SETORES_ORDEM[8], "Rolo de Sacos", "29cm", "", "Rolo", 1, 0.00),
    (49, "#24", SETORES_ORDEM[8], "Filme PVC 30m", "--", "", "Rolo", 1, 0.00),
    # Setor I
    (50, "#11", SETORES_ORDEM[9], "Sabão em Pó", "Omo", "Tixan", "Caixa", 1, 19.98),
    (51, "#13", SETORES_ORDEM[9], "Cloro (Garrafa 2L)", "Pro Water", "Qboa", "Garrafa (2L)", 1, 8.99),
    (52, "#17", SETORES_ORDEM[9], "Desengordurante", "Veja", "Urca", "Unidade", 1, 11.98),
    (53, "#34", SETORES_ORDEM[9], "Detergente Líquido", "Ypê", "Limpol", "Unidade", 3, 2.59),
    (54, "#35", SETORES_ORDEM[9], "Amaciante Concentrado", "Comfort", "Downy", "Frasco", 1, 19.98),
    (55, "#36", SETORES_ORDEM[9], "Esponja de Louça", "Scotch-Brite", "", "Pacote", 1, 6.98),
    (56, "#37", SETORES_ORDEM[9], "Saco de Lixo +Forte Reforçado - 50 Lts.", "Reforçado", "", "Pacote", 1, 8.98),
    (57, "#38", SETORES_ORDEM[9], "Pano de Pia Amarelo", "Scotch-Brite", "", "Pacote", 1, 29.99),
    (58, "#39", SETORES_ORDEM[9], "Lustra Móveis", "Poliflor", "", "Unidade", 1, 14.98),
    # Setor J
    (59, "#45", SETORES_ORDEM[10], "Maionese", "Hellmann's", "", "Unidade", 1, 9.99),
    (60, "#46", SETORES_ORDEM[10], "Atum Sólido em Água", "Gomes da Costa", "", "Lata", 2, 13.98),
    (61, "#47", SETORES_ORDEM[10], "Milho em lata", "Predilecta", "Quero", "Lata", 2, 3.89),
    (62, "#48", SETORES_ORDEM[10], "Vinagre de Maçã", "Castelo", "", "Garrafa (500ml)", 1, 0.00),
    (63, "#49", SETORES_ORDEM[10], "Ketchup", "Predilecta", "Heinz", "Unidade", 1, 5.98),
    (64, "#50", SETORES_ORDEM[10], "Molho Shoyu", "Ajinomoto", "", "Unidade", 2, 5.99),
    (65, "#51", SETORES_ORDEM[10], "Queijo Ralado", "Presidente", "Faixa Azul", "Unidade", 2, 7.99),
    (66, "#52", SETORES_ORDEM[10], "Colorau", "--", "", "Saquinho", 1, 0.00),
    (67, "#53", SETORES_ORDEM[10], "Azeite de Oliva", "Gallo", "Andorinha", "Vidro", 1, 0.00),
    # Setor K
    (68, "#54", SETORES_ORDEM[11], "Arroz Branco 5Kg", "Tio João", "Camil", "Pacote", 1, 28.00),
    (69, "#55", SETORES_ORDEM[11], "Feijão Preto 1Kg", "Camil", "Combrasil", "Pacote", 1, 8.49),
    (70, "#55B", SETORES_ORDEM[11], "Feijão Branco 500g", "Granfino", "", "Pacote", 1, 8.99),
    (71, "#55C", SETORES_ORDEM[11], "Feijão Fradinho 500g", "Camil", "", "Pacote", 1, 4.98),
    (72, "#56", SETORES_ORDEM[11], "Macarrão de Arroz", "Urbano", "", "Pacote (500g)", 1, 7.98),
    (73, "#57", SETORES_ORDEM[11], "Açúcar Refinado 1Kg", "União", "", "Pacote", 5, 3.99),
    (74, "#58", SETORES_ORDEM[11], "Farinha de Trigo 1Kg", "Dona Benta", "Granfino", "Pacote", 1, 3.45),
    (75, "#59", SETORES_ORDEM[11], "Óleo de Soja 900ml", "Soya", "Liza", "Unidade", 2, 7.99),
    # Setor L
    (76, "#81", SETOR_BEBIDAS, "Refrigerante", "Kuat Zero / Coca-Cola", "", "Unidade", 1, 0.01),
]


# ==============================================================================
# 2. ESTILO VISUAL (PRETO PURO AMOLED #000000), LOGO BY TIKO & AUTO-RECOLHER MENU
# ==============================================================================
def aplicar_css_amoled():
    """Aplica tema preto puro AMOLED (#000000) e margem superior segura contra a barra do Streamlit."""
    st.markdown(
        """
<style>
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background-color: #000000 !important;
    color: #f8fafc !important;
}
[data-testid="stHeader"] {
    background-color: rgba(0, 0, 0, 0.92) !important;
}
[data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
    background-color: #050505 !important;
    border-right: 1px solid #1f2937 !important;
}
.block-container {
    max-width: 860px !important;
    padding-top: 3.1rem !important;
    padding-bottom: 4rem !important;
}
.logo-topo-wrap {
    display: flex;
    justify-content: center;
    align-items: center;
    margin-top: 0.2rem;
    margin-bottom: 0.6rem;
}
.logo-topo-wrap img {
    border-radius: 50%;
    filter: drop-shadow(0 0 12px rgba(0, 200, 255, 0.35));
}
[data-testid="stExpander"] {
    background-color: #0a0a0a !important;
    border: 1px solid #262626 !important;
    border-radius: 10px !important;
    margin-bottom: 0.55rem !important;
}
[data-testid="stExpander"] summary {
    background-color: #0d0d0d !important;
    border-radius: 10px !important;
}
.card-resumo-verde {
    background-color: #052e16;
    border: 1px solid #16a34a;
    border-radius: 10px;
    padding: 14px 16px;
    margin: 12px 0;
    color: #dcfce7;
    line-height: 1.55;
}
.card-resumo-azul {
    background-color: #082f49;
    border: 1px solid #0284c7;
    border-radius: 10px;
    padding: 14px 16px;
    margin: 10px 0;
    color: #e0f2fe;
    line-height: 1.55;
}
.card-resumo-neutro {
    background-color: #0a0a0a;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 14px 16px;
    margin: 10px 0;
    color: #e2e8f0;
    line-height: 1.55;
}
.item-titulo {
    font-weight: 700;
    font-size: 0.98rem;
    color: #f8fafc;
    margin-bottom: 1px;
}
.item-meta {
    font-size: 0.78rem;
    color: #94a3b8;
}
</style>
""",
        unsafe_allow_html=True,
    )


def injetar_auto_recolher_sidebar():
    """Recolhe automaticamente a barra lateral no celular assim que uma guia ou período é aplicado."""
    st.components.v1.html(
        """
<script>
(function() {
  try {
    const doc = window.parent.document;
    const isMobile = window.parent.innerWidth <= 900;
    if (!isMobile) return;
    setTimeout(() => {
      const sidebar = doc.querySelector('[data-testid="stSidebar"]');
      if (!sidebar || sidebar.getAttribute('aria-expanded') !== 'true') return;
      const seletores = [
        '[data-testid="stSidebarCollapseButton"] button',
        '[data-testid="stSidebarHeader"] button',
        'button[data-testid="baseButton-headerNoPadding"]',
        'button[kind="header"]',
        'button[aria-label*="Close"]',
        'button[aria-label*="Collapse"]'
      ];
      for (const sel of seletores) {
        const btn = sidebar.querySelector(sel);
        if (btn) { btn.click(); return; }
      }
    }, 140);
  } catch (e) {}
})();
</script>
""",
        height=0,
    )


@st.cache_data(show_spinner=False)
def _carregar_logo_b64_otimizado(caminho: str, mtime: float) -> str:
    """Lê e reduz o logo em memória (256x256 PNG) para carregar rápido online e no HTML Offline."""
    try:
        with open(caminho, "rb") as f:
            raw = f.read()
        if Image is not None:
            img = Image.open(io.BytesIO(raw)).convert("RGBA")
            img.thumbnail((256, 256))
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            raw = buf.getvalue()
        return base64.b64encode(raw).decode("ascii")
    except Exception:
        return ""


def obter_logo_b64() -> str:
    """Localiza 'Logo By Tiko.png' sem manter cache negativo caso o arquivo seja enviado depois."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidatos = [
        os.path.join(base_dir, "Logo By Tiko.png"),
        os.path.join(os.getcwd(), "Logo By Tiko.png"),
        "Logo By Tiko.png",
    ]
    for path in candidatos:
        if os.path.isfile(path):
            return _carregar_logo_b64_otimizado(path, os.path.getmtime(path))
    return ""


def exibir_logo_topo():
    """Exibe o logo By Tiko centralizado no topo do aplicativo."""
    b64 = obter_logo_b64()
    if b64:
        st.markdown(
            f'<div class="logo-topo-wrap"><img src="data:image/png;base64,{b64}" width="{TAMANHO_LOGO_PX}" alt="By Tiko" /></div>',
            unsafe_allow_html=True,
        )


# ==============================================================================
# 3. UTILITÁRIOS DE DATA, MOEDA, FORMATAÇÃO E SANITIZAÇÃO
# ==============================================================================
def agora_brt() -> datetime:
    """Retorna data/hora atual estritamente no fuso horário de Brasília (UTC-3)."""
    return datetime.now(TZ_BRT)


def arredondar_moeda(valor, casas: int = 2) -> float:
    """Arredondamento decimal exato (ROUND_HALF_UP) para eliminar desvios de ponto flutuante."""
    try:
        d = Decimal(str(float(valor)))
        fmt_str = "0." + ("0" * casas) if casas > 0 else "1"
        return float(d.quantize(Decimal(fmt_str), rounding=ROUND_HALF_UP))
    except Exception:
        return 0.0


def para_float(valor, padrao: float = 0.0) -> float:
    """Converte strings numéricas (com R$, vírgula ou ponto) em float com segurança."""
    if valor is None:
        return padrao
    if isinstance(valor, (int, float)):
        if pd.isna(valor):
            return padrao
        return float(valor)
    s = str(valor).strip()
    if not s or s.lower() in ("nan", "none", "null", "--"):
        return padrao
    s = s.replace("R$", "").replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return padrao


def para_bool(valor) -> bool:
    """Interpreta flags booleanas vindas do Google Sheets (SIM/NAO, TRUE/FALSE, 1/0)."""
    if isinstance(valor, bool):
        return valor
    s = str(valor or "").strip().upper()
    return s in ("SIM", "TRUE", "1", "S", "YES", "OK", "X")


def fmt_brl(valor: float) -> str:
    """Formata número em Real brasileiro (R$ 1.234,56)."""
    v = arredondar_moeda(valor, 2)
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def unidade_e_fracionada(unidade: str) -> bool:
    """Identifica se a unidade aceita casas decimais (ex.: Kg, gramas)."""
    u = str(unidade or "").strip().lower()
    return u in ("kg", "quilo", "quilos", "g", "gr", "grama", "gramas")


def normalizar_setor(setor: str) -> str:
    """Converte nomes antigos de setor para o padrão oficial mantendo a ordem do circuito."""
    s = str(setor or "").strip()
    if s in SETORES_ORDEM:
        return s
    if s in SETORES_ALIASES:
        return SETORES_ALIASES[s]
    s_low = s.lower()
    for oficial in SETORES_ORDEM:
        if oficial.lower() == s_low:
            return oficial
    if "farm" in s_low:
        return SETOR_FARMACIA
    if "extra" in s_low or "bebid" in s_low:
        return SETOR_BEBIDAS
    for oficial in SETORES_ORDEM:
        letra = oficial.split(":")[0].strip().lower()
        if letra and letra in s_low:
            return oficial
    return SETOR_BEBIDAS


def sanitizar_celula_sheets(valor):
    """Protege textos que começam com '+', '-', '=' ou '@' para não gerar '#ERROR!' no Sheets."""
    if isinstance(valor, str):
        s = valor.strip()
        if s and s[0] in ("+", "-", "=", "@"):
            try:
                float(s.replace(",", "."))
                return s
            except Exception:
                return "'" + s
        return s
    return valor


def limpar_celula_lida(valor):
    """Remove apóstrofo inicial de proteção caso apareça na leitura da célula."""
    if isinstance(valor, str) and valor.startswith("'"):
        return valor[1:]
    return valor


def item_atendido_por_grupo(codigo: str, comprados_set: set) -> bool:
    """Verifica se o código foi comprado diretamente ou substituído por outro item do mesmo grupo."""
    cod = str(codigo or "").strip()
    if cod in comprados_set:
        return True
    for grp in GRUPOS_SUBSTITUICAO:
        if cod in grp and any(c in comprados_set for c in grp):
            return True
    return False


def mes_anterior(mes: int, ano: int):
    """Retorna (mes_anterior, ano_correspondente) respeitando virada de ano."""
    return (12, ano - 1) if mes == 1 else (mes - 1, ano)


def proximo_mes(mes: int, ano: int):
    """Retorna (mes_seguinte, ano_correspondente) respeitando virada de ano."""
    return (1, ano + 1) if mes == 12 else (mes + 1, ano)


def gerar_proximo_codigo(df_cat: pd.DataFrame, setor: str, codigos_extras: set = None) -> str:
    """Gera próximo código limpo (F# para Farmácia ou #N para Mercado) sem colisão."""
    codigos = [str(c).strip() for c in df_cat["Codigo"].tolist()] if not df_cat.empty else []
    if codigos_extras:
        codigos.extend(str(c).strip() for c in codigos_extras)
    if normalizar_setor(setor) == SETOR_FARMACIA:
        nums = [int(m.group(1)) for c in codigos for m in [re.match(r"^F(\d+)$", c)] if m]
        return f"F{(max(nums) if nums else 0) + 1}"
    nums = [int(m.group(1)) for c in codigos for m in [re.match(r"^#(\d+)$", c)] if m]
    return f"#{(max(nums) if nums else 81) + 1}"


# ==============================================================================
# 4. CONEXÃO E OPERAÇÕES SEGURAS COM GOOGLE SHEETS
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
    """Encontra o nome real da coluna na planilha compatível com o campo canônico."""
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
    para evitar falhas por limite temporário (HTTP 429/500/503) ou expiração de token.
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
    """Autentica na API do Google Sheets / Drive via Service Account em st.secrets."""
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


def obter_pasta_mercado_id(gc):
    """Localiza o ID da pasta 'mercado' no Google Drive sem chamadas extras desnecessárias."""
    url = "https://www.googleapis.com/drive/v3/files"
    params = {
        "q": "mimeType='application/vnd.google-apps.folder' and name='mercado' and trashed=false",
        "fields": "files(id, name)",
        "pageSize": 5,
    }
    try:
        r = executar_com_retry(gc.http_client.request, "get", url, params=params)
        files = r.json().get("files", [])
        if files:
            return files[0]["id"]
    except Exception:
        try:
            r = executar_com_retry(gc.session.get, url, params=params)
            files = r.json().get("files", [])
            if files:
                return files[0]["id"]
        except Exception:
            pass
    return None


def abrir_ou_criar_planilha_anual(gc, ano: int):
    """Abre 'Compras {ano}' no Google Drive ou cria uma nova dentro da pasta 'mercado'."""
    nome_arq = f"Compras {ano}"
    try:
        return executar_com_retry(gc.open, nome_arq)
    except gspread.SpreadsheetNotFound:
        try:
            pasta_id = obter_pasta_mercado_id(gc)
            if pasta_id:
                try:
                    return executar_com_retry(gc.create, nome_arq, folder_id=pasta_id)
                except TypeError:
                    pass
            return executar_com_retry(gc.create, nome_arq)
        except Exception as exc:
            raise RuntimeError(f"Não foi possível abrir nem criar a planilha '{nome_arq}': {exc}")


def abrir_planilha_se_existir(gc, ano: int):
    """Abre 'Compras {ano}' apenas se já existir no Google Drive (sem criar nova)."""
    try:
        return executar_com_retry(gc.open, f"Compras {ano}")
    except Exception:
        return None


def garantir_aba(sh, titulo: str, colunas: list, linhas: int = 250):
    """Retorna a worksheet existente sem leituras redundantes ou cria uma nova se faltar."""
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
    """Lê uma aba do Google Sheets como DataFrame preservando compatibilidade com cabeçalhos antigos."""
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
                col_real = resolver_coluna_existente(header, col)
                if col_real and col_real in df.columns:
                    df[col] = df[col_real]
                else:
                    df[col] = ""
    return df[colunas_esperadas].copy()


def salvar_df_na_ws(ws, df: pd.DataFrame, colunas: list):
    """
    Grava o DataFrame de forma ATÔMICA e SEGURA (sobrescreve a partir de A1 primeiro
    e limpa apenas linhas sobressalentes abaixo do fim, sem risco de perda de dados).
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

    atualizar_celulas_ws(ws, "A1", matriz, value_input_option="USER_ENTERED")

    try:
        if ws.row_count > qtd_linhas_novas:
            fim_limpar = min(ws.row_count, qtd_linhas_novas + 40)
            col_fim = gspread.utils.rowcol_to_a1(1, qtd_cols_novas).rstrip("0123456789")
            executar_com_retry(ws.batch_clear, [f"A{qtd_linhas_novas + 1}:{col_fim}{fim_limpar}"])
    except Exception:
        pass


# ==============================================================================
# 5. CATÁLOGO, CARGA MENSAL, CADEIA DE PREÇOS E RESUMO FINANCEIRO
# ==============================================================================
def preparar_df_catalogo(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Normaliza colunas e tipos do DataFrame do Catálogo preservando integralmente edições do usuário."""
    df = df_raw.copy()
    for c in COLUNAS_CATALOGO:
        if c not in df.columns:
            df[c] = ""
    df["Ordem_num"] = [int(para_float(x, i + 1)) for i, x in enumerate(df["Ordem"])]
    df["Codigo"] = df["Codigo"].astype(str).str.strip().replace(MAPA_MIGRACAO_AV)
    df["Setor"] = df["Setor"].apply(normalizar_setor)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip().replace("", "Unidade")
    df["QtdPadrao_num"] = df["QtdPadrao"].apply(lambda x: para_float(x, 1.0))
    df["UltimoPreco_num"] = df["UltimoPreco"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df = df[df["Codigo"] != ""].drop_duplicates(subset=["Codigo"], keep="first")
    df = df.sort_values(by=["Ordem_num", "Codigo"]).reset_index(drop=True)
    return df


def salvar_catalogo(sh, df_cat: pd.DataFrame):
    """Salva o Catálogo na aba 'Catalogo' sem perder dados."""
    ws = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=250)
    out = pd.DataFrame()
    out["Ordem"] = df_cat["Ordem_num"].astype(int)
    out["Codigo"] = df_cat["Codigo"].astype(str).str.strip()
    out["Setor"] = df_cat["Setor"].apply(normalizar_setor)
    out["Produto"] = df_cat["Produto"].astype(str).str.strip()
    out["Marca1"] = df_cat["Marca1"].astype(str).str.strip()
    out["Marca2"] = df_cat["Marca2"].astype(str).str.strip()
    out["Unidade"] = df_cat["Unidade"].astype(str).str.strip()
    out["QtdPadrao"] = df_cat["QtdPadrao_num"].apply(lambda x: arredondar_moeda(x, 3))
    out["UltimoPreco"] = df_cat["UltimoPreco_num"].apply(lambda x: arredondar_moeda(x, 2))
    salvar_df_na_ws(ws, out, COLUNAS_CATALOGO)


def carregar_ou_criar_catalogo(gc, sh, ano: int) -> pd.DataFrame:
    """
    Carrega o Catálogo do ano atual preservando integralmente edições manuais feitas no Drive.
    Na virada de ano (ex.: 2026 -> 2027), clona fielmente o Catálogo de 2026 (nomes, marcas,
    unidades, quantidades padrão e UltimoPreco) SEM sobrescrever com rótulos antigos de dezembro.
    """
    ws = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=250)
    df_raw = ler_ws_como_df(ws, COLUNAS_CATALOGO)

    if df_raw.empty:
        sh_ant = abrir_planilha_se_existir(gc, ano - 1)
        if sh_ant is not None:
            try:
                ws_ant = executar_com_retry(sh_ant.worksheet, "Catalogo")
                df_ant = ler_ws_como_df(ws_ant, COLUNAS_CATALOGO)
                if not df_ant.empty:
                    df_cat = preparar_df_catalogo(df_ant)
                    # Remove itens aposentados (#E1, #E2, #77 Escova Dental)
                    df_cat = df_cat[~df_cat["Codigo"].isin(CODIGOS_APOSENTADOS)].reset_index(drop=True)
                    # Completa APENAS preços ainda zerados usando Dezembro do ano anterior (nunca sobrescreve rótulos)
                    try:
                        ws_dez = executar_com_retry(sh_ant.worksheet, f"12 {ano - 1} Compras")
                        df_dez = preparar_df_mensal(ler_ws_como_df(ws_dez, COLUNAS_MENSAL))
                        mapa_dez = {str(r["Codigo"]): r for _, r in df_dez.iterrows()}
                        for idx, r in df_cat.iterrows():
                            cod = r["Codigo"]
                            if r["UltimoPreco_num"] <= 0 and cod in mapa_dez:
                                rd = mapa_dez[cod]
                                pr_d = rd["PrecoRealUnit_num"] if rd["PrecoRealUnit_num"] > 0 else rd["PrecoUnit_num"]
                                if pr_d > 0:
                                    df_cat.at[idx, "UltimoPreco_num"] = arredondar_moeda(pr_d, 2)
                    except Exception:
                        pass
                    salvar_catalogo(sh, df_cat)
                    return df_cat
            except Exception:
                pass
        df_init = pd.DataFrame(CATALOGO_INICIAL, columns=COLUNAS_CATALOGO)
        df_cat = preparar_df_catalogo(df_init)
        salvar_catalogo(sh, df_cat)
        return df_cat

    alterou = False
    codigos_raw = set(df_raw["Codigo"].astype(str).str.strip())
    if any(k in codigos_raw for k in MAPA_MIGRACAO_AV):
        alterou = True

    df_cat = preparar_df_catalogo(df_raw)

    # Remove automaticamente itens aposentados (#E1, #E2 e #77 Escova Dental)
    if df_cat["Codigo"].isin(CODIGOS_APOSENTADOS).any():
        df_cat = df_cat[~df_cat["Codigo"].isin(CODIGOS_APOSENTADOS)].reset_index(drop=True)
        alterou = True

    # Garante presença do item #81 (Refrigerante no Setor L: Bebidas e Afins)
    if "#81" not in set(df_cat["Codigo"]):
        nova_ord = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 77
        nova_linha = pd.DataFrame(
            [[nova_ord, "#81", SETOR_BEBIDAS, "Refrigerante", "Kuat Zero / Coca-Cola", "", "Unidade", 1, 0.01]],
            columns=COLUNAS_CATALOGO,
        )
        df_cat = pd.concat([df_cat, preparar_df_catalogo(nova_linha)], ignore_index=True)
        alterou = True

    if alterou:
        salvar_catalogo(sh, df_cat)
    return df_cat


def preparar_df_mensal(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Converte todas as colunas da aba mensal para tipos numéricos e booleanos seguros."""
    df = df_raw.copy()
    for c in COLUNAS_MENSAL:
        if c not in df.columns:
            df[c] = ""
    df["Ordem_num"] = [int(para_float(x, i + 1)) for i, x in enumerate(df["Ordem"])]
    df["Codigo"] = df["Codigo"].astype(str).str.strip().replace(MAPA_MIGRACAO_AV)
    df["Setor"] = df["Setor"].apply(normalizar_setor)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip().replace("", "Unidade")
    df["QtdPadrao_num"] = df["QtdPadrao"].apply(lambda x: para_float(x, 1.0))
    df["Planejado_bool"] = df["Planejado"].apply(para_bool)
    df["QtdPlanejada_num"] = df["QtdPlanejada"].apply(lambda x: para_float(x, 0.0))
    df["PrecoUnit_num"] = df["PrecoUnit"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df["Comprado_bool"] = df["Comprado"].apply(para_bool)
    df["QtdComprada_num"] = df["QtdComprada"].apply(lambda x: para_float(x, 0.0))
    df["PrecoRealUnit_num"] = df["PrecoRealUnit"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df["Observacao"] = df["Obs"].astype(str).str.strip() if "Obs" in df.columns else ""

    for idx, r in df.iterrows():
        if r["QtdPlanejada_num"] <= 0:
            df.at[idx, "QtdPlanejada_num"] = r["QtdPadrao_num"] if r["QtdPadrao_num"] > 0 else 1.0
        if r["QtdComprada_num"] <= 0:
            df.at[idx, "QtdComprada_num"] = df.at[idx, "QtdPlanejada_num"]
        if r["PrecoRealUnit_num"] <= 0 and r["PrecoUnit_num"] > 0:
            df.at[idx, "PrecoRealUnit_num"] = r["PrecoUnit_num"]

    df["SubtotalPlanejado_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    df["SubtotalReal_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    df = df[df["Codigo"] != ""].drop_duplicates(subset=["Codigo"], keep="first")
    df = df.sort_values(by=["Ordem_num", "Codigo"]).reset_index(drop=True)
    return df


def obter_precos_mes_anterior(gc, sh_atual, mes: int, ano: int) -> dict:
    """Lê os preços reais (ou unitários) do mês imediatamente anterior (mes-1), inclusive na virada de ano."""
    m_ant, a_ant = mes_anterior(mes, ano)
    sh_alvo = sh_atual if a_ant == ano else abrir_planilha_se_existir(gc, a_ant)
    if sh_alvo is None:
        return {}
    aba_ant = f"{m_ant:02d} {a_ant} Compras"
    try:
        ws_ant = executar_com_retry(sh_alvo.worksheet, aba_ant)
    except Exception:
        return {}
    df_ant = preparar_df_mensal(ler_ws_como_df(ws_ant, COLUNAS_MENSAL))
    precos = {}
    for _, r in df_ant.iterrows():
        cod = r["Codigo"]
        pr = r["PrecoRealUnit_num"] if r["PrecoRealUnit_num"] > 0 else r["PrecoUnit_num"]
        if pr > 0:
            precos[cod] = arredondar_moeda(pr, 2)
    return precos


def salvar_mes(sh, df_mes: pd.DataFrame, mes: int, ano: int):
    """Persiste a aba mensal 'MM AAAA Compras' preservando formato SIM/NAO e colunas exatas."""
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


def carregar_ou_criar_mes(gc, sh, df_cat: pd.DataFrame, mes: int, ano: int) -> pd.DataFrame:
    """
    Carrega a aba mensal 'MM AAAA Compras':
    - Se for mês novo (ex.: 01 2027), cria a partir do Catálogo (priorizando UltimoPreco do Catálogo
      e usando o mês anterior apenas como complemento se o preço estiver 0,00).
    - Se a aba já existir (ex.: 12 2026), mantém os dados comprados/planejados, mas sincroniza
      automaticamente rótulos (Produto, Marca1, Marca2, Unidade, QtdPadrao) editados no Catálogo,
      remove itens aposentados não comprados e preenche preços zerados.
    """
    aba_mes = f"{mes:02d} {ano} Compras"
    ws_mes = garantir_aba(sh, aba_mes, COLUNAS_MENSAL, linhas=250)
    df_raw = ler_ws_como_df(ws_mes, COLUNAS_MENSAL)
    precos_ant = obter_precos_mes_anterior(gc, sh, mes, ano)

    if df_raw.empty:
        linhas = []
        for _, r in df_cat.iterrows():
            cod = r["Codigo"]
            pr = r["UltimoPreco_num"] if r["UltimoPreco_num"] > 0 else precos_ant.get(cod, 0.0)
            qtd_p = r["QtdPadrao_num"] if r["QtdPadrao_num"] > 0 else 1.0
            linhas.append(
                {
                    "Ordem": int(r["Ordem_num"]),
                    "Codigo": cod,
                    "Setor": r["Setor"],
                    "Produto": r["Produto"],
                    "Marca1": r["Marca1"],
                    "Marca2": r["Marca2"],
                    "Unidade": r["Unidade"],
                    "QtdPadrao": qtd_p,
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
        df_mes = preparar_df_mensal(pd.DataFrame(linhas, columns=COLUNAS_MENSAL))
        salvar_mes(sh, df_mes, mes, ano)
        return df_mes

    df_mes = preparar_df_mensal(df_raw)
    alterou = False
    mapa_cat = {str(r["Codigo"]): r for _, r in df_cat.iterrows()}

    # Remove itens aposentados (ex.: Escova Dental #77) se não foram comprados neste mês
    mask_keep = df_mes.apply(
        lambda r: (r["Codigo"] not in CODIGOS_APOSENTADOS) or bool(r["Comprado_bool"]),
        axis=1,
    )
    if not mask_keep.all():
        df_mes = df_mes[mask_keep].reset_index(drop=True)
        alterou = True

    # Sincroniza rótulos/unidades/QtdPadrao a partir do Catálogo + preenche preços zerados
    for idx, r in df_mes.iterrows():
        cod = r["Codigo"]
        rc = mapa_cat.get(cod)
        if rc is not None:
            for col_txt in ["Setor", "Produto", "Marca1", "Marca2", "Unidade"]:
                if str(df_mes.at[idx, col_txt]) != str(rc[col_txt]):
                    df_mes.at[idx, col_txt] = rc[col_txt]
                    alterou = True
            if abs(float(df_mes.at[idx, "QtdPadrao_num"]) - float(rc["QtdPadrao_num"])) >= 0.001:
                df_mes.at[idx, "QtdPadrao_num"] = float(rc["QtdPadrao_num"])
                if not r["Planejado_bool"] and not r["Comprado_bool"]:
                    df_mes.at[idx, "QtdPlanejada_num"] = float(rc["QtdPadrao_num"])
                    df_mes.at[idx, "QtdComprada_num"] = float(rc["QtdPadrao_num"])
                alterou = True

        pr_cat = float(rc["UltimoPreco_num"]) if rc is not None else 0.0
        ref_pr = pr_cat if pr_cat > 0 else precos_ant.get(cod, 0.0)
        if ref_pr > 0:
            if r["PrecoUnit_num"] <= 0:
                df_mes.at[idx, "PrecoUnit_num"] = arredondar_moeda(ref_pr, 2)
                alterou = True
            if r["PrecoRealUnit_num"] <= 0 and not r["Comprado_bool"]:
                df_mes.at[idx, "PrecoRealUnit_num"] = arredondar_moeda(ref_pr, 2)
                alterou = True

    codigos_existentes = set(df_mes["Codigo"])
    novas_linhas = []
    for _, r in df_cat.iterrows():
        cod = r["Codigo"]
        if cod not in codigos_existentes:
            pr = r["UltimoPreco_num"] if r["UltimoPreco_num"] > 0 else precos_ant.get(cod, 0.0)
            qtd_p = r["QtdPadrao_num"] if r["QtdPadrao_num"] > 0 else 1.0
            novas_linhas.append(
                {
                    "Ordem": int(r["Ordem_num"]),
                    "Codigo": cod,
                    "Setor": r["Setor"],
                    "Produto": r["Produto"],
                    "Marca1": r["Marca1"],
                    "Marca2": r["Marca2"],
                    "Unidade": r["Unidade"],
                    "QtdPadrao": qtd_p,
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

    if novas_linhas:
        df_mes = pd.concat([df_mes, preparar_df_mensal(pd.DataFrame(novas_linhas, columns=COLUNAS_MENSAL))], ignore_index=True)
        df_mes = df_mes.sort_values(by=["Ordem_num", "Codigo"]).reset_index(drop=True)

    if alterou:
        df_mes["SubtotalPlanejado_num"] = df_mes.apply(
            lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
            axis=1,
        )
        df_mes["SubtotalReal_num"] = df_mes.apply(
            lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
            axis=1,
        )
        salvar_mes(sh, df_mes, mes, ano)

    return df_mes


def propagar_precos_para_catalogo_e_proximo_mes(gc, sh, df_cat: pd.DataFrame, precos_upd: dict, mes: int, ano: int) -> pd.DataFrame:
    """Atualiza UltimoPreco no Catálogo e propaga preços novos para o mês seguinte se a aba já existir."""
    if not precos_upd:
        return df_cat

    novo_cat = df_cat.copy()
    mudou_cat = False
    for idx, r in novo_cat.iterrows():
        cod = r["Codigo"]
        if cod in precos_upd and precos_upd[cod] > 0:
            novo_pr = arredondar_moeda(precos_upd[cod], 2)
            if abs(novo_cat.at[idx, "UltimoPreco_num"] - novo_pr) >= 0.005:
                novo_cat.at[idx, "UltimoPreco_num"] = novo_pr
                mudou_cat = True
    if mudou_cat:
        salvar_catalogo(sh, novo_cat)

    m_prox, a_prox = proximo_mes(mes, ano)
    sh_prox = sh if a_prox == ano else abrir_planilha_se_existir(gc, a_prox)
    if sh_prox is not None:
        aba_prox = f"{m_prox:02d} {a_prox} Compras"
        try:
            ws_prox = executar_com_retry(sh_prox.worksheet, aba_prox)
            df_prox = preparar_df_mensal(ler_ws_como_df(ws_prox, COLUNAS_MENSAL))
            mudou_prox = False
            for idx, r in df_prox.iterrows():
                cod = r["Codigo"]
                if cod in precos_upd and precos_upd[cod] > 0 and not r["Comprado_bool"]:
                    novo_pr = arredondar_moeda(precos_upd[cod], 2)
                    if abs(df_prox.at[idx, "PrecoUnit_num"] - novo_pr) >= 0.005:
                        df_prox.at[idx, "PrecoUnit_num"] = novo_pr
                        df_prox.at[idx, "PrecoRealUnit_num"] = novo_pr
                        mudou_prox = True
            if mudou_prox:
                salvar_mes(sh_prox, df_prox, m_prox, a_prox)
        except Exception:
            pass

    return novo_cat


def sincronizar_catalogo_para_mes_ativo(
    sh,
    df_cat: pd.DataFrame,
    df_mes: pd.DataFrame,
    mes: int,
    ano: int,
    forcar_precos_comprados: bool = False,
) -> pd.DataFrame:
    """
    Espelha o Catálogo na aba do Mês Ativo:
    - Atualiza Setor, Produto, Marca1, Marca2, Unidade, Ordem e QtdPadrao.
    - Atualiza PrecoUnit e PrecoRealUnit nos itens não comprados (ou em TODOS os itens
      quando forcar_precos_comprados=True, ideal para aplicar uma revisão manual do Catálogo).
    - Remove do mês itens excluídos do Catálogo (se não estiverem comprados).
    """
    df_upd = df_mes.copy()
    mapa_cat = {str(r["Codigo"]): r for _, r in df_cat.iterrows()}
    cods_cat = set(mapa_cat.keys())
    mudou = False

    mask_manter = df_upd.apply(
        lambda r: (r["Codigo"] in cods_cat) or bool(r["Comprado_bool"]),
        axis=1,
    )
    if not mask_manter.all():
        df_upd = df_upd[mask_manter].reset_index(drop=True)
        mudou = True

    for idx, r in df_upd.iterrows():
        cod = str(r["Codigo"])
        if cod not in mapa_cat:
            continue
        rc = mapa_cat[cod]
        for col_txt in ["Setor", "Produto", "Marca1", "Marca2", "Unidade"]:
            if str(df_upd.at[idx, col_txt]) != str(rc[col_txt]):
                df_upd.at[idx, col_txt] = rc[col_txt]
                mudou = True
        if int(df_upd.at[idx, "Ordem_num"]) != int(rc["Ordem_num"]):
            df_upd.at[idx, "Ordem_num"] = int(rc["Ordem_num"])
            mudou = True
        if abs(float(df_upd.at[idx, "QtdPadrao_num"]) - float(rc["QtdPadrao_num"])) >= 0.001:
            df_upd.at[idx, "QtdPadrao_num"] = float(rc["QtdPadrao_num"])
            if not r["Planejado_bool"] and not r["Comprado_bool"]:
                df_upd.at[idx, "QtdPlanejada_num"] = float(rc["QtdPadrao_num"])
                df_upd.at[idx, "QtdComprada_num"] = float(rc["QtdPadrao_num"])
            mudou = True

        pr_cat = arredondar_moeda(rc["UltimoPreco_num"], 2)
        pode_atualizar_preco = (not r["Comprado_bool"]) or forcar_precos_comprados
        if pode_atualizar_preco and pr_cat > 0:
            if abs(df_upd.at[idx, "PrecoUnit_num"] - pr_cat) >= 0.005:
                df_upd.at[idx, "PrecoUnit_num"] = pr_cat
                mudou = True
            if abs(df_upd.at[idx, "PrecoRealUnit_num"] - pr_cat) >= 0.005:
                df_upd.at[idx, "PrecoRealUnit_num"] = pr_cat
                mudou = True

    cods_mes = set(df_upd["Codigo"].astype(str))
    novos = []
    for _, rc in df_cat.iterrows():
        cod = str(rc["Codigo"])
        if cod not in cods_mes:
            qtd_p = rc["QtdPadrao_num"] if rc["QtdPadrao_num"] > 0 else 1.0
            pr = arredondar_moeda(rc["UltimoPreco_num"], 2)
            novos.append(
                {
                    "Ordem": int(rc["Ordem_num"]),
                    "Codigo": cod,
                    "Setor": rc["Setor"],
                    "Produto": rc["Produto"],
                    "Marca1": rc["Marca1"],
                    "Marca2": rc["Marca2"],
                    "Unidade": rc["Unidade"],
                    "QtdPadrao": qtd_p,
                    "Planejado": "NAO",
                    "QtdPlanejada": qtd_p,
                    "PrecoUnit": pr,
                    "SubtotalPlanejado": 0.0,
                    "Comprado": "NAO",
                    "QtdComprada": qtd_p,
                    "PrecoRealUnit": pr,
                    "SubtotalReal": 0.0,
                    "Obs": "",
                }
            )
            mudou = True

    if novos:
        df_upd = pd.concat([df_upd, preparar_df_mensal(pd.DataFrame(novos, columns=COLUNAS_MENSAL))], ignore_index=True)

    df_upd = df_upd.sort_values(by=["Ordem_num", "Codigo"]).reset_index(drop=True)
    if mudou:
        df_upd["SubtotalPlanejado_num"] = df_upd.apply(
            lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
            axis=1,
        )
        df_upd["SubtotalReal_num"] = df_upd.apply(
            lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
            axis=1,
        )
        salvar_mes(sh, df_upd, mes, ano)
    return df_upd


def fechamento_padrao(mes_ano_str: str) -> dict:
    """Retorna estrutura padrão do fechamento financeiro mensal."""
    return {
        "mes_ano": mes_ano_str,
        "data_compra": agora_brt().strftime("%d/%m/%Y"),
        "desconto_clube": 0.0,
        "pag_farmacia": "Dinheiro",
        "dinheiro": 0.0,
        "brad_deb": 0.0,
        "brad_cred": 0.0,
        "mp_deb": 0.0,
        "mp_cred": 0.0,
        "nu_deb": 0.0,
        "nu_cred": 0.0,
        "transp_ida_val": 0.0,
        "transp_ida_pag": "Bradesco - Débito",
        "transp_volta_val": 0.0,
        "transp_volta_pag": "Bradesco - Débito",
        "plan_dinheiro": 0.0,
        "plan_cartao": 0.0,
    }


def calcular_totais_mes(df_mes: pd.DataFrame, fech: dict) -> dict:
    """Calcula todos os totais previstos, reais, troco/saldo do mercado e totais por meio de pagamento."""
    if df_mes.empty:
        merc_prev = farm_prev = merc_real_bruto = farm_real = 0.0
        itens_plan = itens_comp = 0
    else:
        mask_farm = df_mes["Setor"] == SETOR_FARMACIA
        mask_plan = df_mes["Planejado_bool"]
        mask_comp = df_mes["Comprado_bool"]

        sub_plan = (df_mes["QtdPlanejada_num"] * df_mes["PrecoUnit_num"]).apply(lambda x: arredondar_moeda(x, 2))
        sub_real = (df_mes["QtdComprada_num"] * df_mes["PrecoRealUnit_num"]).apply(lambda x: arredondar_moeda(x, 2))

        farm_prev = arredondar_moeda(sub_plan[mask_farm & mask_plan].sum(), 2)
        merc_prev = arredondar_moeda(sub_plan[(~mask_farm) & mask_plan].sum(), 2)
        farm_real = arredondar_moeda(sub_real[mask_farm & mask_comp].sum(), 2)
        merc_real_bruto = arredondar_moeda(sub_real[(~mask_farm) & mask_comp].sum(), 2)
        itens_plan = int(mask_plan.sum())
        itens_comp = int(mask_comp.sum())

    clube = arredondar_moeda(fech.get("desconto_clube", 0.0), 2)
    merc_real_liq = arredondar_moeda(max(0.0, merc_real_bruto - clube), 2)
    transp_ida = arredondar_moeda(fech.get("transp_ida_val", 0.0), 2)
    transp_volta = arredondar_moeda(fech.get("transp_volta_val", 0.0), 2)
    transp_total = arredondar_moeda(transp_ida + transp_volta, 2)
    total_geral = arredondar_moeda(merc_real_liq + farm_real + transp_total, 2)

    dinheiro_merc = arredondar_moeda(fech.get("dinheiro", 0.0), 2)
    troco_dinheiro = arredondar_moeda(max(0.0, dinheiro_merc - merc_real_liq), 2)
    restante_cartoes = arredondar_moeda(max(0.0, merc_real_liq - dinheiro_merc), 2)
    soma_cartoes_merc = arredondar_moeda(
        fech.get("brad_deb", 0.0)
        + fech.get("brad_cred", 0.0)
        + fech.get("mp_deb", 0.0)
        + fech.get("mp_cred", 0.0)
        + fech.get("nu_deb", 0.0)
        + fech.get("nu_cred", 0.0),
        2,
    )

    por_meio = {fp: 0.0 for fp in FORMAS_PAGAMENTO}
    dinheiro_efetivo_merc = arredondar_moeda(min(dinheiro_merc, merc_real_liq), 2) if dinheiro_merc > 0 else 0.0
    por_meio["Dinheiro"] = arredondar_moeda(por_meio["Dinheiro"] + dinheiro_efetivo_merc, 2)
    por_meio["Bradesco - Débito"] = arredondar_moeda(por_meio["Bradesco - Débito"] + fech.get("brad_deb", 0.0), 2)
    por_meio["Bradesco - Crédito"] = arredondar_moeda(por_meio["Bradesco - Crédito"] + fech.get("brad_cred", 0.0), 2)
    por_meio["Mercado Pago - Débito"] = arredondar_moeda(por_meio["Mercado Pago - Débito"] + fech.get("mp_deb", 0.0), 2)
    por_meio["Mercado Pago - Crédito"] = arredondar_moeda(por_meio["Mercado Pago - Crédito"] + fech.get("mp_cred", 0.0), 2)
    por_meio["Nubank - Débito"] = arredondar_moeda(por_meio["Nubank - Débito"] + fech.get("nu_deb", 0.0), 2)
    por_meio["Nubank - Crédito"] = arredondar_moeda(por_meio["Nubank - Crédito"] + fech.get("nu_cred", 0.0), 2)

    pf = fech.get("pag_farmacia", "Dinheiro")
    if pf in por_meio:
        por_meio[pf] = arredondar_moeda(por_meio[pf] + farm_real, 2)
    p_ida = fech.get("transp_ida_pag", "Bradesco - Débito")
    if p_ida in por_meio:
        por_meio[p_ida] = arredondar_moeda(por_meio[p_ida] + transp_ida, 2)
    p_volta = fech.get("transp_volta_pag", "Bradesco - Débito")
    if p_volta in por_meio:
        por_meio[p_volta] = arredondar_moeda(por_meio[p_volta] + transp_volta, 2)

    return {
        "mercado_prev": merc_prev,
        "farmacia_prev": farm_prev,
        "mercado_real_bruto": merc_real_bruto,
        "desconto_clube": clube,
        "mercado_real_liq": merc_real_liq,
        "farmacia_real": farm_real,
        "transp_total": transp_total,
        "total_geral": total_geral,
        "dinheiro_merc": dinheiro_merc,
        "dinheiro_efetivo_merc": dinheiro_efetivo_merc,
        "troco_dinheiro": troco_dinheiro,
        "restante_cartoes": restante_cartoes,
        "soma_cartoes_merc": soma_cartoes_merc,
        "itens_plan": itens_plan,
        "itens_comp": itens_comp,
        "por_meio": por_meio,
    }


def carregar_resumo_anual(sh) -> pd.DataFrame:
    """Carrega a aba Resumo_Mensal inteira aceitando nomes de colunas antigos e novos."""
    ws = garantir_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=50)
    return ler_ws_como_df(ws, COLUNAS_RESUMO)


def _normalizar_mes_ano_str(val: str) -> str:
    """Padroniza '12/2026', '12-2026' ou '12 2026' para '12 2026'."""
    s = re.sub(r"[/\-_]+", " ", str(val or "").strip())
    partes = s.split()
    if len(partes) == 2 and partes[0].isdigit() and partes[1].isdigit():
        return f"{int(partes[0]):02d} {int(partes[1])}"
    return str(val or "").strip()


def carregar_fechamento_mes(sh, mes_ano_str: str) -> dict:
    """Busca os dados financeiros salvos para o mês ativo em Resumo_Mensal."""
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
            executar_com_retry(
                ws.resize,
                rows=max(ws.row_count, len(matriz) + 20),
                cols=max(ws.col_count, len(headers)),
            )
    except Exception:
        pass
    atualizar_celulas_ws(ws, "A1", matriz, value_input_option="USER_ENTERED")


# ==============================================================================
# 6. STATUS DE SETORES (COMPRAS MERCADO & PRÓXIMO AUTOMÁTICO)
# ==============================================================================
def obter_status_setores_conferencia(df_mes: pd.DataFrame, passados_set: set):
    """
    Calcula o progresso por setor (atendidos, pendentes, valor real, concluído, passado)
    e determina qual setor recebe o selo '⚡ PRÓXIMO'.
    """
    comprados_set = set(df_mes[df_mes["Comprado_bool"]]["Codigo"].tolist()) if not df_mes.empty else set()
    status = {}
    proximo = None

    for setor in SETORES_ORDEM:
        sub = df_mes[df_mes["Setor"] == setor]
        plan = sub[sub["Planejado_bool"]]
        total_plan = len(plan)
        atendidos = sum(1 for c in plan["Codigo"] if item_atendido_por_grupo(c, comprados_set))
        pendentes = max(0, total_plan - atendidos)
        comp = sub[sub["Comprado_bool"]]
        val_real = arredondar_moeda(
            (comp["QtdComprada_num"] * comp["PrecoRealUnit_num"]).apply(lambda x: arredondar_moeda(x, 2)).sum(),
            2,
        )
        concluido = total_plan > 0 and pendentes == 0
        passado = (setor in passados_set) and (pendentes > 0)

        status[setor] = {
            "total_plan": total_plan,
            "atendidos": atendidos,
            "pendentes": pendentes,
            "val_real": val_real,
            "concluido": concluido,
            "passado": passado,
        }
        if proximo is None and total_plan > 0 and not concluido and not passado:
            proximo = setor

    return status, proximo


# ==============================================================================
# 7. MODO OFFLINE (GERADOR HTML AMOLED + IMPORTADOR DE RETORNO JSON)
# ==============================================================================
def gerar_html_offline(df_mes: pd.DataFrame, fech: dict, mes_ano_str: str) -> str:
    """
    Gera um único arquivo HTML 100% offline em Preto Puro AMOLED (#000000),
    com logo By Tiko embutido, limpeza automática do 0,00, step='any' para centavos/pesos,
    seletor de pagamento da Farmácia inline e avanço silencioso do ⚡ PRÓXIMO.
    """
    itens_js = []
    for _, r in df_mes.iterrows():
        itens_js.append(
            {
                "ordem": int(r["Ordem_num"]),
                "codigo": str(r["Codigo"]),
                "setor": normalizar_setor(r["Setor"]),
                "produto": str(r["Produto"]),
                "marca1": str(r["Marca1"]),
                "marca2": str(r["Marca2"]),
                "unidade": str(r["Unidade"]),
                "frac": unidade_e_fracionada(r["Unidade"]),
                "planejado": bool(r["Planejado_bool"]),
                "qtdPlan": float(r["QtdPlanejada_num"]),
                "precoPlan": arredondar_moeda(r["PrecoUnit_num"], 2),
                "comprado": bool(r["Comprado_bool"]),
                "qtdComp": float(r["QtdComprada_num"]),
                "precoReal": arredondar_moeda(r["PrecoRealUnit_num"], 2),
                "extra": str(r["Observacao"]).startswith("Extra"),
            }
        )

    dados_iniciais = {
        "versao": VERSAO_APP,
        "mesAno": mes_ano_str,
        "setorFarmacia": SETOR_FARMACIA,
        "setores": SETORES_ORDEM,
        "formasPag": FORMAS_PAGAMENTO,
        "gruposSub": [list(g) for g in GRUPOS_SUBSTITUICAO],
        "itens": itens_js,
        "fech": fech,
        "setoresPassados": {},
    }

    logo_b64 = obter_logo_b64()
    logo_html = (
        f'<div class="logo-wrap"><img src="data:image/png;base64,{logo_b64}" width="76" alt="By Tiko" /></div>'
        if logo_b64
        else ""
    )
    storage_key = f"compras_offline_v1242_{mes_ano_str.replace(' ', '_')}"
    json_dados = json.dumps(dados_iniciais, ensure_ascii=False).replace("</", "<\\/")

    template = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>Compras Offline — __MES_ANO__</title>
<style>
  :root {
    --bg: #000000;
    --card: #0a0a0a;
    --card2: #111111;
    --border: #262626;
    --txt: #f8fafc;
    --muted: #94a3b8;
    --blue: #00c8ff;
    --green: #22c55e;
    --amber: #f59e0b;
    --red: #ef4444;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body {
    margin: 0; padding: 0;
    background: var(--bg); color: var(--txt);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    padding-bottom: 90px;
  }
  .wrap { max-width: 720px; margin: 0 auto; padding: 12px; }
  .logo-wrap { text-align: center; margin: 6px 0 4px; }
  .logo-wrap img { border-radius: 50%; filter: drop-shadow(0 0 10px rgba(0,200,255,0.45)); }
  h1 { text-align: center; font-size: 1.15rem; margin: 4px 0 2px; }
  .sub { text-align: center; font-size: 0.78rem; color: var(--muted); margin-bottom: 10px; }
  .kpi-bar {
    position: sticky; top: 0; z-index: 50;
    background: rgba(0,0,0,0.96);
    border-bottom: 1px solid #1e293b;
    padding: 8px 6px; margin: 0 -12px 10px;
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px;
  }
  .kpi {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 8px; padding: 6px 8px; text-align: center;
  }
  .kpi .lbl { font-size: 0.68rem; color: var(--muted); }
  .kpi .val { font-size: 0.95rem; font-weight: 700; margin-top: 2px; }
  .kpi.verde .val { color: var(--green); }
  .kpi.azul .val { color: var(--blue); }
  .btn-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 10px; }
  button {
    border: 1px solid var(--border); border-radius: 8px;
    background: var(--card2); color: var(--txt);
    padding: 10px 10px; font-size: 0.85rem; font-weight: 600; cursor: pointer;
  }
  button.active { background: #0c4a6e; border-color: var(--blue); color: #e0f2fe; }
  button.primary { background: #15803d; border-color: #22c55e; color: #fff; width: 100%; margin-top: 8px; }
  button.orange { background: #b45309; border-color: #f59e0b; color: #fff; width: 100%; margin-top: 8px; }
  button.danger { background: #450a0a; border-color: #dc2626; color: #fecaca; width: 100%; margin-top: 10px; }
  .box-card {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 10px; padding: 12px; margin-bottom: 10px;
  }
  details.setor {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 10px; margin-bottom: 8px; overflow: hidden;
  }
  details.setor.proximo { border: 1.5px solid var(--blue); }
  details.setor.concluido { border-color: #166534; }
  details.setor summary {
    list-style: none; padding: 12px; cursor: pointer;
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    font-weight: 700; font-size: 0.9rem; background: #0d0d0d;
  }
  details.setor summary::-webkit-details-marker { display: none; }
  .badge {
    font-size: 0.7rem; padding: 3px 7px; border-radius: 999px;
    white-space: nowrap; font-weight: 700;
  }
  .badge-prox { background: rgba(0,200,255,0.18); color: var(--blue); border: 1px solid var(--blue); }
  .badge-ok { background: rgba(34,197,94,0.18); color: var(--green); border: 1px solid #16a34a; }
  .badge-skip { background: rgba(245,158,11,0.18); color: var(--amber); border: 1px solid #d97706; }
  .setor-body { padding: 8px 10px 10px; border-top: 1px solid #1f2937; }
  .item-row {
    background: var(--card2); border: 1px solid #1f2937;
    border-radius: 8px; padding: 9px; margin-bottom: 8px;
  }
  .item-row.comprado { border-color: #15803d; background: #051c0f; }
  .item-top { display: flex; align-items: flex-start; gap: 10px; }
  .chk-wrap input[type="checkbox"] {
    width: 24px; height: 24px; accent-color: var(--green); margin-top: 2px;
  }
  .item-nome { font-weight: 700; font-size: 0.92rem; }
  .item-meta { font-size: 0.74rem; color: var(--muted); margin-top: 2px; }
  .item-inputs {
    display: grid; grid-template-columns: 1fr 1fr auto; gap: 8px;
    margin-top: 8px; align-items: end;
  }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .field label { display: block; font-size: 0.72rem; color: var(--muted); margin-bottom: 3px; }
  .field input, .field select {
    width: 100%; background: #000; color: #fff;
    border: 1px solid #334155; border-radius: 6px;
    padding: 8px; font-size: 0.92rem;
  }
  .btn-mini {
    background: #27272a; border: 1px solid #52525b; color: #fca5a5;
    padding: 8px 9px; font-size: 0.74rem; border-radius: 6px;
  }
  .btn-setor-prox {
    width: 100%; margin-top: 6px; padding: 9px;
    background: #172554; border: 1px solid #2563eb; color: #bfdbfe;
    font-size: 0.8rem; border-radius: 8px;
  }
  .resumo-dinheiro {
    background: #052e16; border: 1px solid #16a34a; color: #dcfce7;
    border-radius: 8px; padding: 10px 12px; margin: 10px 0;
    font-size: 0.85rem; line-height: 1.5;
  }
  .farm-pag-box {
    background: #0c192c; border: 1px solid #1d4ed8;
    border-radius: 8px; padding: 9px; margin-bottom: 10px;
  }
  #toast {
    position: fixed; bottom: 16px; left: 50%; transform: translateX(-50%);
    background: #0f172a; color: #fff; border: 1px solid var(--blue);
    padding: 10px 16px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
    z-index: 999; display: none; box-shadow: 0 4px 16px rgba(0,0,0,0.8);
    max-width: 92vw; text-align: center;
  }
</style>
</head>
<body>
<div class="wrap">
  __LOGO_HTML__
  <h1>🛒 Compras Offline — __MES_ANO__</h1>
  <div class="sub">Versão __VERSAO__ • Preto AMOLED • Salvamento Automático no Celular</div>

  <div class="kpi-bar">
    <div class="kpi verde"><div class="lbl">Mercado Líq.</div><div class="val" id="kpiMerc">R$ 0,00</div></div>
    <div class="kpi azul"><div class="lbl">Farmácia</div><div class="val" id="kpiFarm">R$ 0,00</div></div>
    <div class="kpi"><div class="lbl">Total Geral</div><div class="val" id="kpiGeral">R$ 0,00</div></div>
  </div>

  <div class="btn-row">
    <button id="btnFiltroPlan" class="active" onclick="setFiltro(true)">🎯 Só Planejados</button>
    <button id="btnFiltroTodos" onclick="setFiltro(false)">📋 Todos (Preços)</button>
  </div>
  <div class="btn-row">
    <button onclick="abrirFecharTodos(true)">📂 Abrir Todos</button>
    <button onclick="abrirFecharTodos(false)">📁 Fechar Todos</button>
  </div>

  <details class="setor" id="detExtra">
    <summary><span>➕ Adicionar Item Extra de Última Hora</span></summary>
    <div class="setor-body">
      <div class="grid-2">
        <div class="field" style="grid-column: span 2;">
          <label>Setor</label>
          <select id="extSetor"></select>
        </div>
        <div class="field" style="grid-column: span 2;">
          <label>Produto</label>
          <input id="extProd" type="text" placeholder="Ex.: Pernil Suíno, Pizza..." />
        </div>
        <div class="field">
          <label>Marca / Obs</label>
          <input id="extMarca" type="text" placeholder="Opcional" />
        </div>
        <div class="field">
          <label>Unidade</label>
          <select id="extUnid">
            <option>Unidade</option><option>Kg</option><option>Pacote</option>
            <option>Caixa</option><option>Garrafa</option><option>Litro</option><option>Lata</option>
          </select>
        </div>
        <div class="field">
          <label>Qtd</label>
          <input id="extQtd" type="number" inputmode="decimal" step="any" value="1" onfocus="limparZero(this)" />
        </div>
        <div class="field">
          <label>Preço Unitário (R$)</label>
          <input id="extPreco" type="number" inputmode="decimal" step="any" value="0.00" onfocus="limparZero(this)" />
        </div>
      </div>
      <button class="primary" onclick="adicionarExtra()">➕ Inserir no Carrinho</button>
    </div>
  </details>

  <div id="listaSetores"></div>

  <details class="setor" id="detFechamento">
    <summary><span>🧾 Fechamento do Caixa, Cartões & Transporte</span></summary>
    <div class="setor-body">
      <div class="grid-2">
        <div class="field">
          <label>📅 Data da Compra</label>
          <input id="fData" type="text" oninput="atualizarFech()" />
        </div>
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
    </div>
  </details>

  <div class="box-card">
    <div style="font-weight:700;margin-bottom:6px;">📤 Exportar Retorno (na volta ao Wi-Fi)</div>
    <button class="primary" onclick="baixarJson()">💾 Baixar Retorno (__MES_ANO__ Compras Retorno.json)</button>
    <button class="orange" onclick="copiarJson()">📋 Copiar Código de Retorno (Colar no App)</button>
    <button class="danger" id="btnReset" onclick="resetarMemoria()">🗑️ Limpar Memória Local deste HTML</button>
  </div>
</div>

<div id="toast"></div>

<script>
const DADOS_ORIGINAIS = __JSON_DADOS__;
const STORAGE_KEY = "__STORAGE_KEY__";

let estado = null;
let apenasPlanejados = true;
let setoresAbertos = {};
let setoresVisitados = {};
let renderizandoSetores = false;
let confirmarReset = false;

function moeda(v) {
  const n = parseFloat(String(v || 0).replace(",", "."));
  return isNaN(n) ? 0 : Math.round((n + 1e-9) * 100) / 100;
}
function num(v) {
  const n = parseFloat(String(v || 0).replace(",", "."));
  return isNaN(n) ? 0 : n;
}
function fmt(v) {
  return "R$ " + moeda(v).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}
function limparZero(el) {
  const val = String(el.value || "").trim();
  if (val === "0" || val === "0.00" || val === "0,00" || val === "0.0") {
    el.value = "";
  } else {
    setTimeout(() => { try { el.select(); } catch(e) {} }, 10);
  }
}
function mostrarToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.style.display = "block";
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => { t.style.display = "none"; }, 2200);
}
function salvarEstado() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(estado)); } catch(e) {}
}
function carregarEstado() {
  try {
    const salvo = localStorage.getItem(STORAGE_KEY);
    if (salvo) {
      estado = JSON.parse(salvo);
      if (!estado.setoresPassados) estado.setoresPassados = {};
      return;
    }
  } catch(e) {}
  estado = JSON.parse(JSON.stringify(DADOS_ORIGINAIS));
  if (!estado.setoresPassados) estado.setoresPassados = {};
}
function itemAtendido(codigo) {
  const comprados = new Set(estado.itens.filter(x => x.comprado).map(x => x.codigo));
  if (comprados.has(codigo)) return true;
  for (const grp of estado.gruposSub) {
    if (grp.includes(codigo) && grp.some(c => comprados.has(c))) return true;
  }
  return false;
}
function calcularProximoSetor() {
  const passados = estado.setoresPassados || {};
  for (const setor of estado.setores) {
    const plan = estado.itens.filter(x => x.setor === setor && x.planejado);
    if (plan.length === 0) continue;
    const pend = plan.some(x => !itemAtendido(x.codigo));
    if (pend && !passados[setor]) return setor;
  }
  return null;
}
function preencherSelectsFixos() {
  const selExt = document.getElementById("extSetor");
  selExt.innerHTML = estado.setores.map(s => `<option value="${s}">${s}</option>`).join("");
  const optsPag = estado.formasPag.map(p => `<option value="${p}">${p}</option>`).join("");
  document.getElementById("fIdaPag").innerHTML = optsPag;
  document.getElementById("fVoltaPag").innerHTML = optsPag;
}
function preencherFechamentoInputs() {
  const f = estado.fech;
  document.getElementById("fData").value = f.data_compra || "";
  document.getElementById("fClube").value = moeda(f.desconto_clube).toFixed(2);
  document.getElementById("fDinheiro").value = moeda(f.dinheiro).toFixed(2);
  document.getElementById("fBradDeb").value = moeda(f.brad_deb).toFixed(2);
  document.getElementById("fBradCred").value = moeda(f.brad_cred).toFixed(2);
  document.getElementById("fMpDeb").value = moeda(f.mp_deb).toFixed(2);
  document.getElementById("fMpCred").value = moeda(f.mp_cred).toFixed(2);
  document.getElementById("fNuDeb").value = moeda(f.nu_deb).toFixed(2);
  document.getElementById("fNuCred").value = moeda(f.nu_cred).toFixed(2);
  document.getElementById("fIdaVal").value = moeda(f.transp_ida_val).toFixed(2);
  document.getElementById("fVoltaVal").value = moeda(f.transp_volta_val).toFixed(2);
  document.getElementById("fIdaPag").value = f.transp_ida_pag || "Bradesco - Débito";
  document.getElementById("fVoltaPag").value = f.transp_volta_pag || "Bradesco - Débito";
}
function atualizarFech() {
  const f = estado.fech;
  f.data_compra = document.getElementById("fData").value;
  f.desconto_clube = moeda(document.getElementById("fClube").value);
  f.dinheiro = moeda(document.getElementById("fDinheiro").value);
  f.brad_deb = moeda(document.getElementById("fBradDeb").value);
  f.brad_cred = moeda(document.getElementById("fBradCred").value);
  f.mp_deb = moeda(document.getElementById("fMpDeb").value);
  f.mp_cred = moeda(document.getElementById("fMpCred").value);
  f.nu_deb = moeda(document.getElementById("fNuDeb").value);
  f.nu_cred = moeda(document.getElementById("fNuCred").value);
  f.transp_ida_val = moeda(document.getElementById("fIdaVal").value);
  f.transp_volta_val = moeda(document.getElementById("fVoltaVal").value);
  f.transp_ida_pag = document.getElementById("fIdaPag").value;
  f.transp_volta_pag = document.getElementById("fVoltaPag").value;
  salvarEstado();
  atualizarKPIs();
}
function alterarPagFarmacia(val) {
  estado.fech.pag_farmacia = val;
  salvarEstado();
  atualizarKPIs();
}
function atualizarCabecalhoSetor(setor) {
  const sIdx = estado.setores.indexOf(setor);
  const el = document.getElementById("sumTxt_" + sIdx);
  if (!el) return;
  const todosSetor = estado.itens.filter(it => it.setor === setor);
  const planSetor = todosSetor.filter(it => it.planejado);
  const atendSetor = planSetor.filter(it => itemAtendido(it.codigo)).length;
  let valSetor = 0;
  todosSetor.forEach(it => {
    if (it.comprado) valSetor += moeda(num(it.qtdComp) * moeda(it.precoReal));
  });
  el.textContent = `${setor} (${atendSetor}/${planSetor.length} • ${fmt(valSetor)})`;
}
function atualizarKPIs() {
  let mercBruto = 0, farmReal = 0;
  estado.itens.forEach(it => {
    if (!it.comprado) return;
    const sub = moeda(num(it.qtdComp) * moeda(it.precoReal));
    if (it.setor === estado.setorFarmacia) farmReal += sub;
    else mercBruto += sub;
  });
  mercBruto = moeda(mercBruto);
  farmReal = moeda(farmReal);
  const clube = moeda(estado.fech.desconto_clube);
  const mercLiq = moeda(Math.max(0, mercBruto - clube));
  const transp = moeda(moeda(estado.fech.transp_ida_val) + moeda(estado.fech.transp_volta_val));
  const geral = moeda(mercLiq + farmReal + transp);

  document.getElementById("kpiMerc").textContent = fmt(mercLiq);
  document.getElementById("kpiFarm").textContent = fmt(farmReal);
  document.getElementById("kpiGeral").textContent = fmt(geral);

  const din = moeda(estado.fech.dinheiro);
  const troco = moeda(Math.max(0, din - mercLiq));
  const rest = moeda(Math.max(0, mercLiq - din));
  const linCaixa = din >= mercLiq
    ? `🪙 Troco previsto no Mercado: <b>${fmt(troco)}</b>`
    : `💳 Restante p/ Cartões no Mercado: <b>${fmt(rest)}</b>`;

  document.getElementById("resumoDinheiro").innerHTML =
    `🛒 <b>Caixa do Supermercado:</b> Bruto ${fmt(mercBruto)} − Clube ${fmt(clube)} = <b>Líquido ${fmt(mercLiq)}</b><br>` +
    `${linCaixa}<br>` +
    `💊 Farmácia (${estado.fech.pag_farmacia || "Dinheiro"}): <b>${fmt(farmReal)}</b> • 🚕 Transporte: <b>${fmt(transp)}</b>`;
}
function setFiltro(soPlan) {
  apenasPlanejados = soPlan;
  document.getElementById("btnFiltroPlan").classList.toggle("active", soPlan);
  document.getElementById("btnFiltroTodos").classList.toggle("active", !soPlan);
  renderizarSetores();
}
function abrirFecharTodos(abrir) {
  estado.setores.forEach(s => { setoresAbertos[s] = abrir; });
  renderizarSetores();
}
function renderizarSetores() {
  const cont = document.getElementById("listaSetores");
  const proxSetor = calcularProximoSetor();
  const passados = estado.setoresPassados || {};
  let html = "";

  estado.setores.forEach((setor, sIdx) => {
    const todosSetor = estado.itens.map((it, idx) => ({ it, idx })).filter(o => o.it.setor === setor);
    const visiveis = apenasPlanejados
      ? todosSetor.filter(o => o.it.planejado || o.it.comprado || o.it.extra)
      : todosSetor;
    if (visiveis.length === 0) return;

    const planSetor = todosSetor.filter(o => o.it.planejado).map(o => o.it);
    const atendSetor = planSetor.filter(x => itemAtendido(x.codigo)).length;
    const concluido = planSetor.length > 0 && atendSetor === planSetor.length;
    const passado = !concluido && Boolean(passados[setor]);
    const ehProx = setor === proxSetor;

    let valSetor = 0;
    todosSetor.forEach(({ it }) => {
      if (it.comprado) valSetor += moeda(num(it.qtdComp) * moeda(it.precoReal));
    });

    const classes = ["setor"];
    let badge = "";
    if (concluido) { classes.push("concluido"); badge = `<span class="badge badge-ok">✅ OK</span>`; }
    else if (ehProx) { classes.push("proximo"); badge = `<span class="badge badge-prox">⚡ PRÓXIMO</span>`; }
    else if (passado) { badge = `<span class="badge badge-skip">⏭️ FECHADO</span>`; }

    const openAttr = setoresAbertos[setor] ? " open" : "";

    let extraFarm = "";
    if (setor === estado.setorFarmacia) {
      const optsF = estado.formasPag.map(p =>
        `<option value="${p}" ${p === (estado.fech.pag_farmacia || "Dinheiro") ? "selected" : ""}>${p}</option>`
      ).join("");
      extraFarm = `
      <div class="farm-pag-box field">
        <label>💊 Forma de Pagamento da Farmácia</label>
        <select onchange="alterarPagFarmacia(this.value)">${optsF}</select>
      </div>`;
    }

    let itensHtml = "";
    visiveis.forEach(({ it, idx }) => {
      const marcaTxt = [it.codigo, it.marca1, it.marca2].filter(x => x && x !== "--").join(" • ");
      const stepQtd = it.frac ? "any" : "1";
      const btnCancel = it.planejado && !it.comprado
        ? `<button class="btn-mini" onclick="cancelarPlan(${idx})">🚫 Cancelar</button>`
        : `<div></div>`;
      itensHtml += `
      <div class="item-row ${it.comprado ? "comprado" : ""}">
        <div class="item-top">
          <div class="chk-wrap">
            <input type="checkbox" ${it.comprado ? "checked" : ""} onchange="toggleComprado(${idx}, this.checked)" />
          </div>
          <div>
            <div class="item-nome">${it.produto}</div>
            <div class="item-meta">${marcaTxt} (${it.unidade})</div>
          </div>
        </div>
        <div class="item-inputs">
          <div class="field">
            <label>Qtd (${it.unidade})</label>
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

    let btnRodape = "";
    if (!concluido && planSetor.length > 0) {
      btnRodape = !passado
        ? `<button class="btn-setor-prox" onclick="passarSetor(${sIdx})">⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte</button>`
        : `<button class="btn-setor-prox" onclick="reativarSetor(${sIdx})">↩️ Voltar ⚡ PRÓXIMO para este setor</button>`;
    }

    html += `
    <details class="${classes.join(" ")}" data-setor="${sIdx}"${openAttr} ontoggle="onToggleSetor(${sIdx}, this.open)">
      <summary>
        <span id="sumTxt_${sIdx}">${setor} (${atendSetor}/${planSetor.length} • ${fmt(valSetor)})</span>
        ${badge}
      </summary>
      <div class="setor-body">${extraFarm}${itensHtml}${btnRodape}</div>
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
    renderizarSetores();
  }
}
function passarSetor(sIdx) {
  const setor = estado.setores[sIdx];
  if (!estado.setoresPassados) estado.setoresPassados = {};
  estado.setoresPassados[setor] = true;
  setoresAbertos[setor] = false;
  salvarEstado();
  renderizarSetores();
}
function reativarSetor(sIdx) {
  const setor = estado.setores[sIdx];
  if (estado.setoresPassados) delete estado.setoresPassados[setor];
  salvarEstado();
  renderizarSetores();
}
function toggleComprado(idx, checked) {
  const it = estado.itens[idx];
  const setor = it.setor;
  const sIdx = estado.setores.indexOf(setor);
  const planAntes = estado.itens.filter(x => x.setor === setor && x.planejado);
  const tinhaPend = planAntes.some(x => !itemAtendido(x.codigo));

  it.comprado = checked;
  if (checked && sIdx > 0) marcarSetoresAnterioresPassados(sIdx);
  salvarEstado();

  const agoraConc = planAntes.length > 0 && planAntes.every(x => itemAtendido(x.codigo));
  if (checked && tinhaPend && agoraConc) {
    setoresAbertos[setor] = false;
  }
  renderizarSetores();
}
function alterarQtd(idx, val) {
  estado.itens[idx].qtdComp = Math.max(0, num(val));
  salvarEstado();
  atualizarCabecalhoSetor(estado.itens[idx].setor);
  atualizarKPIs();
}
function alterarPreco(idx, val) {
  estado.itens[idx].precoReal = Math.max(0, moeda(val));
  salvarEstado();
  atualizarCabecalhoSetor(estado.itens[idx].setor);
  atualizarKPIs();
}
function cancelarPlan(idx) {
  estado.itens[idx].planejado = false;
  salvarEstado();
  renderizarSetores();
}
function adicionarExtra() {
  const prod = document.getElementById("extProd").value.trim();
  if (!prod) { mostrarToast("⚠️ Informe o nome do produto."); return; }
  const setor = document.getElementById("extSetor").value;
  const marca = document.getElementById("extMarca").value.trim();
  const unid = document.getElementById("extUnid").value;
  const qtd = Math.max(0.001, num(document.getElementById("extQtd").value) || 1);
  const preco = Math.max(0, moeda(document.getElementById("extPreco").value));
  const cod = "#EXTRA_" + Math.floor(10000 + Math.random() * 89999);

  estado.itens.push({
    ordem: estado.itens.length + 100,
    codigo: cod,
    setor: setor,
    produto: prod,
    marca1: marca,
    marca2: "",
    unidade: unid,
    frac: unid.toLowerCase() === "kg",
    planejado: true,
    qtdPlan: qtd,
    precoPlan: preco,
    comprado: true,
    qtdComp: qtd,
    precoReal: preco,
    extra: true,
  });
  document.getElementById("extProd").value = "";
  document.getElementById("extMarca").value = "";
  document.getElementById("extQtd").value = "1";
  document.getElementById("extPreco").value = "0.00";
  document.getElementById("detExtra").open = false;
  salvarEstado();
  mostrarToast(`✅ ${prod} adicionado ao carrinho!`);
  renderizarSetores();
}
function montarRetornoJson() {
  return JSON.stringify({
    versao: estado.versao,
    mesAno: estado.mesAno,
    geradoEm: new Date().toISOString(),
    itens: estado.itens,
    fech: estado.fech,
  }, null, 2);
}
function baixarJson() {
  const blob = new Blob([montarRetornoJson()], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "__MES_ANO__ Compras Retorno.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  mostrarToast("💾 Arquivo de retorno baixado!");
}
function copiarJson() {
  const txt = montarRetornoJson();
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(txt).then(() => mostrarToast("📋 Código copiado! Cole no App no Wi-Fi."))
      .catch(() => fallbackCopiar(txt));
  } else {
    fallbackCopiar(txt);
  }
}
function fallbackCopiar(txt) {
  const ta = document.createElement("textarea");
  ta.value = txt;
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); mostrarToast("📋 Código copiado!"); } catch(e) { mostrarToast("⚠️ Use o botão Baixar Retorno."); }
  ta.remove();
}
function resetarMemoria() {
  const btn = document.getElementById("btnReset");
  if (!confirmarReset) {
    confirmarReset = true;
    btn.textContent = "⚠️ Toque novamente para confirmar limpeza";
    setTimeout(() => { confirmarReset = false; btn.textContent = "🗑️ Limpar Memória Local deste HTML"; }, 4000);
    return;
  }
  localStorage.removeItem(STORAGE_KEY);
  confirmarReset = false;
  btn.textContent = "🗑️ Limpar Memória Local deste HTML";
  carregarEstado();
  setoresAbertos = {};
  setoresVisitados = {};
  preencherFechamentoInputs();
  renderizarSetores();
  mostrarToast("🔄 Memória restaurada para o planejamento original.");
}

carregarEstado();
preencherSelectsFixos();
preencherFechamentoInputs();
renderizarSetores();
</script>
</body>
</html>"""

    return (
        template.replace("__MES_ANO__", mes_ano_str)
        .replace("__VERSAO__", VERSAO_APP)
        .replace("__LOGO_HTML__", logo_html)
        .replace("__JSON_DADOS__", json_dados)
        .replace("__STORAGE_KEY__", storage_key)
    )


def sincronizar_retorno_offline(gc, sh, df_cat: pd.DataFrame, df_mes: pd.DataFrame, fech: dict, payload_str: str, mes: int, ano: int):
    """Processa o JSON de retorno offline, gera códigos limpos para extras e salva no Google Drive."""
    dados = json.loads(payload_str)
    itens_ret = dados.get("itens", [])
    fech_ret = dados.get("fech", {})

    df_out = df_mes.copy()
    novo_cat = df_cat.copy()
    mapa_idx = {str(r["Codigo"]): idx for idx, r in df_out.iterrows()}
    precos_upd = {}
    extras_cat = []

    for it in itens_ret:
        cod = str(it.get("codigo", "")).strip()
        cod = MAPA_MIGRACAO_AV.get(cod, cod)
        plan = bool(it.get("planejado", False))
        comp = bool(it.get("comprado", False))
        qtd_comp = para_float(it.get("qtdComp", 1.0), 1.0)
        pr_real = arredondar_moeda(para_float(it.get("precoReal", 0.0), 0.0), 2)

        if cod in mapa_idx:
            idx = mapa_idx[cod]
            df_out.at[idx, "Planejado_bool"] = plan
            df_out.at[idx, "Comprado_bool"] = comp
            df_out.at[idx, "QtdComprada_num"] = qtd_comp
            df_out.at[idx, "PrecoRealUnit_num"] = pr_real
            if df_out.at[idx, "PrecoUnit_num"] <= 0 and pr_real > 0:
                df_out.at[idx, "PrecoUnit_num"] = pr_real
            if pr_real > 0:
                precos_upd[cod] = pr_real
        else:
            setor_it = normalizar_setor(it.get("setor", SETOR_BEBIDAS))
            novo_cod = gerar_proximo_codigo(novo_cat, setor_it, set(df_out["Codigo"].tolist()))
            nova_ord = int(novo_cat["Ordem_num"].max()) + 1 if not novo_cat.empty else 82
            unid_it = str(it.get("unidade", "Unidade")).strip() or "Unidade"
            prod_it = str(it.get("produto", "Extra")).strip()
            m1_it = str(it.get("marca1", "")).strip()
            m2_it = str(it.get("marca2", "")).strip()

            linha_mes = preparar_df_mensal(
                pd.DataFrame(
                    [
                        {
                            "Ordem": nova_ord,
                            "Codigo": novo_cod,
                            "Setor": setor_it,
                            "Produto": prod_it,
                            "Marca1": m1_it,
                            "Marca2": m2_it,
                            "Unidade": unid_it,
                            "QtdPadrao": qtd_comp if qtd_comp > 0 else 1.0,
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
                    ],
                    columns=COLUNAS_MENSAL,
                )
            )
            df_out = pd.concat([df_out, linha_mes], ignore_index=True)

            linha_cat = preparar_df_catalogo(
                pd.DataFrame(
                    [[nova_ord, novo_cod, setor_it, prod_it, m1_it, m2_it, unid_it, qtd_comp if qtd_comp > 0 else 1.0, pr_real]],
                    columns=COLUNAS_CATALOGO,
                )
            )
            novo_cat = pd.concat([novo_cat, linha_cat], ignore_index=True)
            extras_cat.append(novo_cod)
            if pr_real > 0:
                precos_upd[novo_cod] = pr_real

    fech_out = dict(fech)
    for k in fech_out:
        if k in fech_ret:
            fech_out[k] = fech_ret[k]

    salvar_mes(sh, df_out, mes, ano)
    if extras_cat:
        salvar_catalogo(sh, novo_cat)
    novo_cat = propagar_precos_para_catalogo_e_proximo_mes(gc, sh, novo_cat, precos_upd, mes, ano)
    salvar_resumo_mes(sh, f"{mes:02d} {ano}", df_out, fech_out)
    return novo_cat, df_out, fech_out


# ==============================================================================
# 8. INTERFACE PRINCIPAL (BARRA LATERAL COM CALENDÁRIO ÚNICO & CACHE)
# ==============================================================================
aplicar_css_amoled()

try:
    gc = conectar_gspread()
except Exception as exc:
    st.error(f"Erro ao conectar ao Google Drive/Sheets: {exc}")
    st.stop()

with st.sidebar:
    st.markdown("## 🛒 Compras")
    st.caption(f"Versão {VERSAO_APP} • Horário BRT (UTC-3)")
    st.divider()

    st.markdown("### 📅 Mês/Ano Ativo")
    hoje = agora_brt()
    if "mes_sel" not in st.session_state:
        st.session_state["mes_sel"] = hoje.month
    if "ano_sel" not in st.session_state:
        st.session_state["ano_sel"] = hoje.year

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
            if novo_m != st.session_state["mes_sel"] or novo_a != st.session_state["ano_sel"]:
                st.session_state["mes_sel"] = novo_m
                st.session_state["ano_sel"] = novo_a
                st.session_state["recolher_sidebar_agora"] = True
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
        st.session_state.pop("dados_mes_cache", None)
        st.session_state.pop("dados_mes_chave", None)
        st.session_state.pop("conf_draft_chave", None)
        st.rerun()

# Recolhe automaticamente a barra lateral no celular ao trocar de guia ou aplicar novo mês/ano
deve_recolher = False
if st.session_state.get("ultima_pagina_ativa") != pagina:
    st.session_state["ultima_pagina_ativa"] = pagina
    deve_recolher = True
if st.session_state.pop("recolher_sidebar_agora", False):
    deve_recolher = True
if deve_recolher:
    injetar_auto_recolher_sidebar()

chave_cache = (mes_int, ano_int)
if st.session_state.get("dados_mes_chave") != chave_cache or "dados_mes_cache" not in st.session_state:
    with st.spinner(f"Carregando {mes_ano_str} no Google Drive..."):
        try:
            sh = abrir_ou_criar_planilha_anual(gc, ano_int)
            df_cat = carregar_ou_criar_catalogo(gc, sh, ano_int)
            df_mes = carregar_ou_criar_mes(gc, sh, df_cat, mes_int, ano_int)
            fech_mes = carregar_fechamento_mes(sh, mes_ano_str)
            st.session_state["dados_mes_cache"] = (sh, df_cat, df_mes, fech_mes)
            st.session_state["dados_mes_chave"] = chave_cache
        except Exception as exc:
            st.error(f"Erro ao carregar dados de {mes_ano_str}: {exc}")
            st.stop()

sh, df_cat, df_mes, fech_mes = st.session_state["dados_mes_cache"]

exibir_logo_topo()

if st.session_state.get("msg_global"):
    st.success(st.session_state.pop("msg_global"))


def render_box_modo_offline(prefixo_key: str):
    """Bloco reutilizável para baixar o HTML Offline e importar o JSON de retorno."""
    with st.expander("📴 Modo Offline (Usar no Mercado sem Internet e Sincronizar no Wi-Fi)", expanded=False):
        tab_dl, tab_up = st.tabs(["📲 1. Baixar p/ o Celular", "📤 2. Na Volta no Wi-Fi (Sincronizar)"])
        with tab_dl:
            html_str = gerar_html_offline(df_mes, fech_mes, mes_ano_str)
            st.download_button(
                label=f"📲 Baixar Aplicativo Offline ({mes_ano_str} Compras.html)",
                data=html_str.encode("utf-8"),
                file_name=f"{mes_ano_str} Compras.html",
                mime="text/html",
                type="primary",
                use_container_width=True,
                key=f"dl_off_{prefixo_key}_{mes_ano_str}",
            )
            st.caption("Abra o arquivo no celular usando o Google Chrome. Ele salva tudo localmente sem internet.")
        with tab_up:
            arq_json = st.file_uploader(
                "Enviar arquivo JSON de retorno:",
                type=["json"],
                key=f"up_json_{prefixo_key}_{mes_ano_str}",
            )
            txt_json = st.text_area(
                "Ou cole aqui o Código de Retorno copiado no celular:",
                height=110,
                key=f"txt_json_{prefixo_key}_{mes_ano_str}",
            )
            if st.button(
                "🚀 Sincronizar Compra Offline com a Planilha",
                type="primary",
                use_container_width=True,
                key=f"btn_sync_{prefixo_key}_{mes_ano_str}",
            ):
                conteudo = ""
                if arq_json is not None:
                    conteudo = arq_json.read().decode("utf-8")
                elif txt_json.strip():
                    conteudo = txt_json.strip()
                if not conteudo:
                    st.warning("Envie o arquivo .json ou cole o código de retorno antes de sincronizar.")
                else:
                    try:
                        with st.spinner("Sincronizando com Google Sheets..."):
                            gc_s = conectar_gspread()
                            sh_s = abrir_ou_criar_planilha_anual(gc_s, ano_int)
                            n_cat, n_mes, n_fech = sincronizar_retorno_offline(
                                gc_s, sh_s, df_cat, df_mes, fech_mes, conteudo, mes_int, ano_int
                            )
                            st.session_state["dados_mes_cache"] = (sh_s, n_cat, n_mes, n_fech)
                            st.session_state.pop("conf_draft_chave", None)
                            st.session_state["msg_global"] = f"✅ Retorno offline de {mes_ano_str} sincronizado com sucesso!"
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Erro ao sincronizar retorno offline: {exc}")


# ==============================================================================
# 9. GUIA 1 — PLANEJAMENTO EM CASA
# ==============================================================================
if pagina == "1. 📝 Planejamento (Casa)":
    st.markdown(f"## 📝 Planejamento em Casa — `{mes_ano_str}`")
    tot = calcular_totais_mes(df_mes, fech_mes)

    k1, k2, k3 = st.columns(3)
    k1.metric("🛒 Mercado Previsto", fmt_brl(tot["mercado_prev"]))
    k2.metric("💊 Farmácia Prevista", fmt_brl(tot["farmacia_prev"]))
    k3.metric("🔵 Itens Marcados", f"{tot['itens_plan']} itens")

    render_box_modo_offline("plan")

    with st.expander("💵 Planejamento de Caixa (Opcional)", expanded=False):
        c_pd, c_pc = st.columns(2)
        plan_din = c_pd.number_input(
            "Dinheiro disponível (R$)",
            min_value=0.0,
            step=10.0,
            format="%.2f",
            value=float(fech_mes.get("plan_dinheiro", 0.0)),
            key=f"plan_din_{mes_ano_str}",
        )
        plan_car = c_pc.number_input(
            "Reserva em Cartão (R$)",
            min_value=0.0,
            step=10.0,
            format="%.2f",
            value=float(fech_mes.get("plan_cartao", 0.0)),
            key=f"plan_car_{mes_ano_str}",
        )
        disp_total = arredondar_moeda(plan_din + plan_car, 2)
        prev_total = arredondar_moeda(tot["mercado_prev"] + tot["farmacia_prev"], 2)
        saldo_p = arredondar_moeda(disp_total - prev_total, 2)
        if disp_total > 0:
            cor_box = "card-resumo-verde" if saldo_p >= 0 else "card-resumo-azul"
            st.markdown(
                f'<div class="{cor_box}">Disponível: <b>{fmt_brl(disp_total)}</b> • Previsto (Mercado + Farmácia): <b>{fmt_brl(prev_total)}</b> • Saldo: <b>{fmt_brl(saldo_p)}</b></div>',
                unsafe_allow_html=True,
            )

    st.caption("Marque em azul (🔵 Comprar) o que precisa repor na despensa e ajuste as quantidades.")

    if "plan_open_all" not in st.session_state:
        st.session_state["plan_open_all"] = False
    b_ab, b_fe = st.columns(2)
    if b_ab.button("📂 Abrir Todos os Setores", use_container_width=True, key="plan_btn_abrir"):
        st.session_state["plan_open_all"] = True
        st.rerun()
    if b_fe.button("📁 Fechar Todos os Setores", use_container_width=True, key="plan_btn_fechar"):
        st.session_state["plan_open_all"] = False
        st.rerun()

    with st.form(f"form_planejamento_{mes_ano_str}"):
        novos_valores = {}
        for setor in SETORES_ORDEM:
            sub = df_mes[df_mes["Setor"] == setor]
            if sub.empty:
                continue
            qtd_marc = int(sub["Planejado_bool"].sum())
            val_setor = arredondar_moeda(
                (sub[sub["Planejado_bool"]]["QtdPlanejada_num"] * sub[sub["Planejado_bool"]]["PrecoUnit_num"]).sum(),
                2,
            )
            with st.expander(
                f"{setor} — ({qtd_marc} marcados • {fmt_brl(val_setor)})",
                expanded=st.session_state["plan_open_all"],
            ):
                for idx, r in sub.iterrows():
                    cod = r["Codigo"]
                    frac = unidade_e_fracionada(r["Unidade"])
                    c1, c2, c3, c4 = st.columns([0.55, 2.3, 1.15, 1.15])
                    chk = c1.checkbox(
                        "🔵",
                        value=bool(r["Planejado_bool"]),
                        key=f"pl_chk_{mes_ano_str}_{cod}",
                    )
                    meta = " • ".join([x for x in [cod, r["Marca1"], r["Marca2"]] if x and x != "--"])
                    c2.markdown(
                        f'<div class="item-titulo">{r["Produto"]}</div>'
                        f'<div class="item-meta">{meta} ({r["Unidade"]})</div>',
                        unsafe_allow_html=True,
                    )
                    q_val = c3.number_input(
                        f"Qtd ({r['Unidade']})",
                        min_value=0.0,
                        step=0.001 if frac else 1.0,
                        format="%.3f" if frac else "%.0f",
                        value=float(r["QtdPlanejada_num"]),
                        key=f"pl_qtd_{mes_ano_str}_{cod}",
                        label_visibility="collapsed",
                    )
                    p_val = c4.number_input(
                        "Preço (R$)",
                        min_value=0.0,
                        step=0.01,
                        format="%.2f",
                        value=float(r["PrecoUnit_num"]),
                        key=f"pl_pr_{mes_ano_str}_{cod}",
                        label_visibility="collapsed",
                    )
                    novos_valores[idx] = (chk, q_val, arredondar_moeda(p_val, 2))

        if st.form_submit_button("💾 Salvar Planejamento do Mês", type="primary", use_container_width=True):
            try:
                df_upd = df_mes.copy()
                precos_upd = {}
                for idx, (chk, q_val, p_val) in novos_valores.items():
                    df_upd.at[idx, "Planejado_bool"] = bool(chk)
                    df_upd.at[idx, "QtdPlanejada_num"] = float(q_val)
                    df_upd.at[idx, "PrecoUnit_num"] = p_val
                    if not df_upd.at[idx, "Comprado_bool"]:
                        df_upd.at[idx, "QtdComprada_num"] = float(q_val)
                        if df_upd.at[idx, "PrecoRealUnit_num"] <= 0 and p_val > 0:
                            df_upd.at[idx, "PrecoRealUnit_num"] = p_val
                    if p_val > 0:
                        precos_upd[df_upd.at[idx, "Codigo"]] = p_val

                fech_upd = dict(fech_mes)
                fech_upd["plan_dinheiro"] = arredondar_moeda(plan_din, 2)
                fech_upd["plan_cartao"] = arredondar_moeda(plan_car, 2)

                gc_s = conectar_gspread()
                sh_s = abrir_ou_criar_planilha_anual(gc_s, ano_int)
                salvar_mes(sh_s, df_upd, mes_int, ano_int)
                salvar_resumo_mes(sh_s, mes_ano_str, df_upd, fech_upd)
                n_cat = propagar_precos_para_catalogo_e_proximo_mes(gc_s, sh_s, df_cat, precos_upd, mes_int, ano_int)
                st.session_state["dados_mes_cache"] = (sh_s, n_cat, df_upd, fech_upd)
                st.session_state.pop("conf_draft_chave", None)
                st.session_state["msg_global"] = f"✅ Planejamento de {mes_ano_str} salvo no Google Drive!"
                st.rerun()
            except Exception as exc:
                st.error(f"⚠️ Erro ao salvar planejamento ({type(exc).__name__}). Tente novamente em alguns segundos.")


# ==============================================================================
# 10. GUIA 2 — COMPRAS (MERCADO)
# ==============================================================================
elif pagina == "2. ✅ Compras (Mercado)":
    st.markdown(f"## ✅ Compras (Mercado) — `{mes_ano_str}`")

    if st.session_state.get("conf_draft_chave") != chave_cache:
        st.session_state["conf_draft_df"] = df_mes.copy()
        st.session_state["conf_draft_fech"] = dict(fech_mes)
        st.session_state["conf_draft_chave"] = chave_cache
        st.session_state["conf_dirty"] = False
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}
        st.session_state["conf_setores_passados"] = set()

    df_conf = st.session_state["conf_draft_df"]
    fech_conf = st.session_state["conf_draft_fech"]

    def persistir_conferencia() -> bool:
        try:
            df_c = st.session_state["conf_draft_df"]
            f_c = st.session_state["conf_draft_fech"]
            precos_upd = {}
            for _, r in df_c.iterrows():
                if r["PrecoRealUnit_num"] > 0:
                    precos_upd[r["Codigo"]] = arredondar_moeda(r["PrecoRealUnit_num"], 2)

            gc_atual = conectar_gspread()
            sh_atual = abrir_ou_criar_planilha_anual(gc_atual, ano_int)

            # Inclui automaticamente no Catálogo quaisquer itens Extras criados online nesta compra
            novo_cat = df_cat.copy()
            cods_cat_at = set(novo_cat["Codigo"].astype(str))
            novos_extras_cat = []
            for _, r in df_c.iterrows():
                cod = str(r["Codigo"]).strip()
                if cod not in cods_cat_at and cod not in CODIGOS_APOSENTADOS:
                    nova_ord = int(novo_cat["Ordem_num"].max()) + 1 + len(novos_extras_cat) if not novo_cat.empty else 82
                    novos_extras_cat.append(
                        [
                            nova_ord,
                            cod,
                            r["Setor"],
                            r["Produto"],
                            r["Marca1"],
                            r["Marca2"],
                            r["Unidade"],
                            r["QtdPadrao_num"] if r["QtdPadrao_num"] > 0 else 1.0,
                            arredondar_moeda(r["PrecoRealUnit_num"], 2),
                        ]
                    )
            if novos_extras_cat:
                df_ex_cat = preparar_df_catalogo(pd.DataFrame(novos_extras_cat, columns=COLUNAS_CATALOGO))
                novo_cat = pd.concat([novo_cat, df_ex_cat], ignore_index=True)
                salvar_catalogo(sh_atual, novo_cat)

            salvar_mes(sh_atual, df_c, mes_int, ano_int)
            salvar_resumo_mes(sh_atual, mes_ano_str, df_c, f_c)
            novo_cat = propagar_precos_para_catalogo_e_proximo_mes(
                gc_atual, sh_atual, novo_cat, precos_upd, mes_int, ano_int
            )
            st.session_state["dados_mes_cache"] = (sh_atual, novo_cat, df_c.copy(), dict(f_c))
            st.session_state["conf_dirty"] = False
            st.session_state["msg_global"] = f"✅ Compras e fechamento de {mes_ano_str} salvos no Google Drive!"
            return True
        except Exception as exc:
            st.error(
                f"⚠️ O Google Sheets recusou temporariamente a gravação ({type(exc).__name__}). "
                "Suas alterações continuam salvas aqui na tela — aguarde 5 segundos e clique em Salvar novamente."
            )
            return False

    def on_change_item_conf(idx_r: int, setor: str, key_chk: str, key_q: str, key_p: str):
        df_c = st.session_state["conf_draft_df"]
        passados_set = st.session_state["conf_setores_passados"]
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
        st.session_state["conf_open_map"][setor] = True

        if setor in SETORES_ORDEM:
            idx_atual = SETORES_ORDEM.index(setor)
            for s_ant in SETORES_ORDEM[:idx_atual]:
                if status_antes.get(s_ant, {}).get("pendentes", 0) > 0 and s_ant not in passados_set:
                    passados_set.add(s_ant)
                    st.session_state["conf_open_map"][s_ant] = False

        status_depois, _ = obter_status_setores_conferencia(df_c, passados_set)
        agora_concluido = status_depois.get(setor, {}).get("concluido", False)
        if novo_comp and tinha_pend and agora_concluido:
            st.session_state["conf_open_map"][setor] = False

    tot_c = calcular_totais_mes(df_conf, fech_conf)
    m1, m2, m3 = st.columns(3)
    m1.metric("🛒 Mercado Líquido", fmt_brl(tot_c["mercado_real_liq"]), f"Bruto {fmt_brl(tot_c['mercado_real_bruto'])}")
    m2.metric("💊 Farmácia Real", fmt_brl(tot_c["farmacia_real"]), fech_conf.get("pag_farmacia", "Dinheiro"))
    m3.metric("💰 Total Geral", fmt_brl(tot_c["total_geral"]), f"Transp. {fmt_brl(tot_c['transp_total'])}")

    if st.session_state.get("conf_dirty") or (fech_conf != fech_mes):
        c_av, c_sv = st.columns([2.2, 1.2])
        c_av.warning("Você tem alterações ainda não salvas na planilha.")
        if c_sv.button("💾 Salvar Agora", type="primary", use_container_width=True, key="btn_salvar_topo_conf"):
            if persistir_conferencia():
                st.rerun()

    render_box_modo_offline("conf")

    with st.expander("➕ Adicionar Item Extra de Última Hora", expanded=False):
        with st.form(f"form_extra_conf_{mes_ano_str}", clear_on_submit=True):
            e_setor = st.selectbox("Setor", SETORES_ORDEM, index=len(SETORES_ORDEM) - 1)
            ec1, ec2 = st.columns(2)
            e_prod = ec1.text_input("Nome do Produto")
            e_marca = ec2.text_input("Marca / Descrição")
            ec3, ec4, ec5 = st.columns(3)
            e_unid = ec3.selectbox("Unidade", ["Unidade", "Kg", "Pacote", "Caixa", "Garrafa", "Litro", "Lata"])
            e_qtd = ec4.number_input("Quantidade", min_value=0.001, step=0.001, format="%.3f", value=1.0)
            e_pr = ec5.number_input("Preço Unit. (R$)", min_value=0.0, step=0.01, format="%.2f", value=0.0)
            if st.form_submit_button("➕ Inserir no Carrinho", use_container_width=True):
                if not e_prod.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    novo_cod = gerar_proximo_codigo(df_cat, e_setor, set(df_conf["Codigo"].tolist()))
                    nova_ord = int(df_conf["Ordem_num"].max()) + 1 if not df_conf.empty else 90
                    nova_l = preparar_df_mensal(
                        pd.DataFrame(
                            [
                                {
                                    "Ordem": nova_ord,
                                    "Codigo": novo_cod,
                                    "Setor": e_setor,
                                    "Produto": e_prod.strip(),
                                    "Marca1": e_marca.strip(),
                                    "Marca2": "",
                                    "Unidade": e_unid,
                                    "QtdPadrao": e_qtd,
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
                    st.session_state["conf_draft_df"] = pd.concat([df_conf, nova_l], ignore_index=True)
                    st.session_state["conf_dirty"] = True
                    st.rerun()

    so_plan = st.checkbox("🎯 Mostrar apenas itens planejados / comprados", value=True, key=f"conf_so_plan_{mes_ano_str}")

    b_ca, b_cf = st.columns(2)
    if b_ca.button("📂 Abrir Todos os Setores", use_container_width=True, key="conf_btn_abrir"):
        st.session_state["conf_open_map"] = {s: True for s in SETORES_ORDEM}
        st.rerun()
    if b_cf.button("📁 Fechar Todos os Setores", use_container_width=True, key="conf_btn_fechar"):
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}
        st.rerun()

    status_setores, prox_setor = obter_status_setores_conferencia(
        df_conf, st.session_state["conf_setores_passados"]
    )

    for setor in SETORES_ORDEM:
        sub = df_conf[df_conf["Setor"] == setor]
        if so_plan:
            sub = sub[sub["Planejado_bool"] | sub["Comprado_bool"]]
        if sub.empty:
            continue

        st_s = status_setores[setor]
        selo = ""
        if st_s["concluido"]:
            selo = " • ✅ OK"
        elif setor == prox_setor:
            selo = " • ⚡ PRÓXIMO"
        elif st_s["passado"]:
            selo = " • ⏭️ FECHADO"

        titulo_exp = f"{setor} — ({st_s['atendidos']}/{st_s['total_plan']} comprados • {fmt_brl(st_s['val_real'])}){selo}"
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
                pag_atual = fech_conf.get("pag_farmacia", "Dinheiro")
                idx_pf = FORMAS_PAGAMENTO.index(pag_atual) if pag_atual in FORMAS_PAGAMENTO else 0
                novo_pf = st.selectbox(
                    "💊 Forma de Pagamento da Farmácia:",
                    FORMAS_PAGAMENTO,
                    index=idx_pf,
                    key=f"conf_pag_farm_{mes_ano_str}",
                )
                if novo_pf != pag_atual:
                    fech_conf["pag_farmacia"] = novo_pf
                    st.session_state["conf_dirty"] = True

            for idx, r in sub.iterrows():
                cod = r["Codigo"]
                frac = unidade_e_fracionada(r["Unidade"])
                k_chk = f"cf_chk_{mes_ano_str}_{cod}"
                k_q = f"cf_q_{mes_ano_str}_{cod}"
                k_p = f"cf_p_{mes_ano_str}_{cod}"

                c1, c2, c3, c4, c5 = st.columns([0.55, 2.15, 1.05, 1.05, 0.55])
                c1.checkbox(
                    "✅",
                    value=bool(r["Comprado_bool"]),
                    key=k_chk,
                    on_change=on_change_item_conf,
                    args=(idx, setor, k_chk, k_q, k_p),
                )
                meta = " • ".join([x for x in [cod, r["Marca1"], r["Marca2"]] if x and x != "--"])
                c2.markdown(
                    f'<div class="item-titulo">{r["Produto"]}</div>'
                    f'<div class="item-meta">{meta} ({r["Unidade"]})</div>',
                    unsafe_allow_html=True,
                )
                c3.number_input(
                    "Qtd",
                    min_value=0.0,
                    step=0.001 if frac else 1.0,
                    format="%.3f" if frac else "%.0f",
                    value=float(r["QtdComprada_num"]),
                    key=k_q,
                    label_visibility="collapsed",
                    on_change=on_change_item_conf,
                    args=(idx, setor, k_chk, k_q, k_p),
                )
                c4.number_input(
                    "Preço",
                    min_value=0.0,
                    step=0.01,
                    format="%.2f",
                    value=float(r["PrecoRealUnit_num"]),
                    key=k_p,
                    label_visibility="collapsed",
                    on_change=on_change_item_conf,
                    args=(idx, setor, k_chk, k_q, k_p),
                )
                if r["Planejado_bool"] and not r["Comprado_bool"]:
                    if c5.button("🚫", key=f"cf_canc_{mes_ano_str}_{cod}", help="Cancelar item do planejamento"):
                        df_conf.at[idx, "Planejado_bool"] = False
                        st.session_state["conf_dirty"] = True
                        st.rerun()

    st.divider()
    st.markdown("### 🧾 Fechamento Financeiro (Caixa do Supermercado & Transporte)")

    fc1, fc2 = st.columns(2)
    nova_data = fc1.text_input("📅 Data da Compra:", value=fech_conf.get("data_compra", ""), key=f"f_data_{mes_ano_str}")
    novo_clube = fc2.number_input(
        "🏷️ Desconto Clube (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(fech_conf.get("desconto_clube", 0.0)),
        key=f"f_clube_{mes_ano_str}",
    )
    novo_din = st.number_input(
        "💵 1º Pagamento — Dinheiro no Mercado (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(fech_conf.get("dinheiro", 0.0)),
        key=f"f_din_{mes_ano_str}",
    )

    fech_conf["data_compra"] = nova_data
    fech_conf["desconto_clube"] = arredondar_moeda(novo_clube, 2)
    fech_conf["dinheiro"] = arredondar_moeda(novo_din, 2)

    tot_live = calcular_totais_mes(df_conf, fech_conf)
    linha_caixa = (
        f"🪙 <b>Troco previsto em dinheiro (Mercado):</b> {fmt_brl(tot_live['troco_dinheiro'])}"
        if tot_live["dinheiro_merc"] >= tot_live["mercado_real_liq"]
        else f"💳 <b>Saldo restante p/ Cartões no Mercado:</b> {fmt_brl(tot_live['restante_cartoes'])}"
    )
    st.markdown(
        f'<div class="card-resumo-verde">'
        f'🛒 <b>Somente Caixa do Supermercado:</b> Bruto {fmt_brl(tot_live["mercado_real_bruto"])} − Clube {fmt_brl(tot_live["desconto_clube"])} = <b>Líquido {fmt_brl(tot_live["mercado_real_liq"])}</b><br>'
        f'{linha_caixa}<br>'
        f'💊 <b>Farmácia (separada):</b> {fmt_brl(tot_live["farmacia_real"])} ({fech_conf.get("pag_farmacia", "Dinheiro")}) • '
        f'💵 <b>Total gasto em Dinheiro no dia:</b> {fmt_brl(tot_live["por_meio"]["Dinheiro"])}'
        f"</div>",
        unsafe_allow_html=True,
    )

    cc1, cc2 = st.columns(2)
    fech_conf["brad_deb"] = arredondar_moeda(cc1.number_input("Bradesco - Débito (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("brad_deb", 0.0)), key=f"f_bd_{mes_ano_str}"), 2)
    fech_conf["brad_cred"] = arredondar_moeda(cc2.number_input("Bradesco - Crédito (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("brad_cred", 0.0)), key=f"f_bc_{mes_ano_str}"), 2)
    fech_conf["mp_deb"] = arredondar_moeda(cc1.number_input("Mercado Pago - Débito (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("mp_deb", 0.0)), key=f"f_md_{mes_ano_str}"), 2)
    fech_conf["mp_cred"] = arredondar_moeda(cc2.number_input("Mercado Pago - Crédito (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("mp_cred", 0.0)), key=f"f_mc_{mes_ano_str}"), 2)
    fech_conf["nu_deb"] = arredondar_moeda(cc1.number_input("Nubank - Débito (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("nu_deb", 0.0)), key=f"f_nd_{mes_ano_str}"), 2)
    fech_conf["nu_cred"] = arredondar_moeda(cc2.number_input("Nubank - Crédito (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("nu_cred", 0.0)), key=f"f_nc_{mes_ano_str}"), 2)

    ti1, ti2 = st.columns(2)
    p_ida_at = fech_conf.get("transp_ida_pag", "Bradesco - Débito")
    fech_conf["transp_ida_pag"] = ti1.selectbox("🚕 Transporte Ida (Pag.):", FORMAS_PAGAMENTO, index=FORMAS_PAGAMENTO.index(p_ida_at) if p_ida_at in FORMAS_PAGAMENTO else 1, key=f"f_ip_{mes_ano_str}")
    fech_conf["transp_ida_val"] = arredondar_moeda(ti2.number_input("🚕 Transporte Ida (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("transp_ida_val", 0.0)), key=f"f_iv_{mes_ano_str}"), 2)

    tv1, tv2 = st.columns(2)
    p_vol_at = fech_conf.get("transp_volta_pag", "Bradesco - Débito")
    fech_conf["transp_volta_pag"] = tv1.selectbox("🚕 Transporte Volta (Pag.):", FORMAS_PAGAMENTO, index=FORMAS_PAGAMENTO.index(p_vol_at) if p_vol_at in FORMAS_PAGAMENTO else 1, key=f"f_vp_{mes_ano_str}")
    fech_conf["transp_volta_val"] = arredondar_moeda(tv2.number_input("🚕 Transporte Volta (R$):", min_value=0.0, step=0.01, format="%.2f", value=float(fech_conf.get("transp_volta_val", 0.0)), key=f"f_vv_{mes_ano_str}"), 2)

    tot_final = calcular_totais_mes(df_conf, fech_conf)
    linhas_meios = [f"• **{k}:** {fmt_brl(v)}" for k, v in tot_final["por_meio"].items() if v > 0]
    resumo_meios = "<br>".join(linhas_meios) if linhas_meios else "Nenhum pagamento lançado ainda."
    st.markdown(
        f'<div class="card-resumo-neutro">'
        f'<b>📊 Consolidado Geral do Dia ({mes_ano_str}): {fmt_brl(tot_final["total_geral"])}</b><br>'
        f'Mercado Líq.: {fmt_brl(tot_final["mercado_real_liq"])} • Farmácia: {fmt_brl(tot_final["farmacia_real"])} • Transporte: {fmt_brl(tot_final["transp_total"])}<br><br>'
        f'{resumo_meios}'
        f"</div>",
        unsafe_allow_html=True,
    )

    if st.button("💾 Salvar Compras e Fechamento no Google Drive", type="primary", use_container_width=True):
        if persistir_conferencia():
            st.rerun()


# ==============================================================================
# 11. GUIA 3 — O QUE FALTOU COMPRAR
# ==============================================================================
elif pagina == "3. ⚠️ O que Faltou Comprar":
    st.markdown(f"## ⚠️ O que Faltou Comprar — `{mes_ano_str}`")
    comprados_set = set(df_mes[df_mes["Comprado_bool"]]["Codigo"].tolist())
    faltantes = []

    for _, r in df_mes[df_mes["Planejado_bool"]].iterrows():
        cod = r["Codigo"]
        atendido = item_atendido_por_grupo(cod, comprados_set)
        if not atendido:
            est = arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2)
            faltantes.append(
                {
                    "Setor": r["Setor"],
                    "Codigo": cod,
                    "Produto": r["Produto"],
                    "Marca": r["Marca1"],
                    "Faltou": r["QtdPlanejada_num"],
                    "Unidade": r["Unidade"],
                    "Estimado": est,
                }
            )
        elif r["Comprado_bool"] and r["QtdComprada_num"] + 0.001 < r["QtdPlanejada_num"]:
            dif = arredondar_moeda(r["QtdPlanejada_num"] - r["QtdComprada_num"], 3)
            pr = r["PrecoRealUnit_num"] if r["PrecoRealUnit_num"] > 0 else r["PrecoUnit_num"]
            faltantes.append(
                {
                    "Setor": r["Setor"],
                    "Codigo": cod,
                    "Produto": f"{r['Produto']} (Parcial)",
                    "Marca": r["Marca1"],
                    "Faltou": dif,
                    "Unidade": r["Unidade"],
                    "Estimado": arredondar_moeda(dif * pr, 2),
                }
            )

    if not faltantes:
        st.success("🎉 Tudo que foi planejado já foi comprado (ou substituído por kit/pack equivalente)!")
    else:
        df_falt = pd.DataFrame(faltantes)
        st.metric("💸 Custo Estimado dos Itens Faltantes", fmt_brl(df_falt["Estimado"].sum()), f"{len(df_falt)} itens")
        st.dataframe(df_falt, use_container_width=True, hide_index=True)

        linhas_zap = [f"⚠️ *Faltou comprar ({mes_ano_str}):*"]
        for setor in SETORES_ORDEM:
            sub_f = df_falt[df_falt["Setor"] == setor]
            if sub_f.empty:
                continue
            linhas_zap.append(f"\n*{setor}*")
            for _, rf in sub_f.iterrows():
                q_txt = f"{rf['Faltou']:.3f}".rstrip("0").rstrip(".") if rf["Faltou"] % 1 else f"{int(rf['Faltou'])}"
                linhas_zap.append(f"- [ ] {rf['Produto']} ({q_txt} {rf['Unidade']})")
        st.text_area("📲 Lista pronta para copiar no WhatsApp:", value="\n".join(linhas_zap), height=240)


# ==============================================================================
# 12. GUIA 4 — TABELA DE PREÇOS DO MÊS (ATUALIZAÇÃO RÁPIDA DE PREÇOS)
# ==============================================================================
elif pagina == "4. 💲 Tabela de Preços do Mês":
    st.markdown(f"## 💲 Tabela de Preços — `{mes_ano_str}`")
    st.caption(
        "Use esta tela como uma planilha rápida só para digitar ou atualizar os preços de referência do mês "
        "(ele grava no mês atual, no Catálogo e já prepara os próximos meses)."
    )

    f1, f2 = st.columns([1.2, 1.5])
    so_sem_preco = f1.checkbox("Mostrar apenas itens sem preço (R$ 0,00)", value=True)
    setor_filtro = f2.selectbox("Filtrar por Setor:", ["Todos os Setores"] + SETORES_ORDEM)

    df_tab = df_mes.copy()
    if so_sem_preco:
        df_tab = df_tab[(df_tab["PrecoUnit_num"] <= 0) & (df_tab["PrecoRealUnit_num"] <= 0)]
    if setor_filtro != "Todos os Setores":
        df_tab = df_tab[df_tab["Setor"] == setor_filtro]

    df_edit_in = pd.DataFrame(
        {
            "Codigo": df_tab["Codigo"].values,
            "Setor": df_tab["Setor"].values,
            "Produto": df_tab["Produto"].values,
            "Marca": df_tab["Marca1"].values,
            "Unidade": df_tab["Unidade"].values,
            "Preco": [float(r["PrecoRealUnit_num"] if r["PrecoRealUnit_num"] > 0 else r["PrecoUnit_num"]) for _, r in df_tab.iterrows()],
        }
    )

    df_edit_out = st.data_editor(
        df_edit_in,
        use_container_width=True,
        hide_index=True,
        disabled=["Codigo", "Setor", "Produto", "Marca", "Unidade"],
        column_config={
            "Preco": st.column_config.NumberColumn(
                "Preço (R$)",
                min_value=0.0,
                step=0.01,
                format="%.2f",
            )
        },
        key=f"ed_precos_{mes_ano_str}_{so_sem_preco}_{setor_filtro}",
    )

    if st.button("💾 Salvar Tabela de Preços e Atualizar Catálogo", type="primary", use_container_width=True):
        try:
            df_upd = df_mes.copy()
            mapa_cod_idx = {str(r["Codigo"]): i for i, r in df_upd.iterrows()}
            precos_upd = {}
            for _, r in df_edit_out.iterrows():
                cod = str(r["Codigo"]).strip()
                pr = arredondar_moeda(para_float(r["Preco"], 0.0), 2)
                if cod in mapa_cod_idx and pr > 0:
                    idx_m = mapa_cod_idx[cod]
                    df_upd.at[idx_m, "PrecoUnit_num"] = pr
                    if not df_upd.at[idx_m, "Comprado_bool"] or df_upd.at[idx_m, "PrecoRealUnit_num"] <= 0:
                        df_upd.at[idx_m, "PrecoRealUnit_num"] = pr
                    precos_upd[cod] = pr

            gc_s = conectar_gspread()
            sh_s = abrir_ou_criar_planilha_anual(gc_s, ano_int)
            salvar_mes(sh_s, df_upd, mes_int, ano_int)
            n_cat = propagar_precos_para_catalogo_e_proximo_mes(gc_s, sh_s, df_cat, precos_upd, mes_int, ano_int)
            st.session_state["dados_mes_cache"] = (sh_s, n_cat, df_upd, fech_mes)
            st.session_state.pop("conf_draft_chave", None)
            st.session_state["msg_global"] = f"✅ {len(precos_upd)} preço(s) salvo(s) e sincronizado(s) com sucesso!"
            st.rerun()
        except Exception as exc:
            st.error(f"⚠️ Erro ao salvar preços ({type(exc).__name__}). Tente novamente em alguns segundos.")


# ==============================================================================
# 13. GUIA 5 — RELATÓRIO / HISTÓRICO ANUAL
# ==============================================================================
elif pagina == "5. 📊 Relatório / Histórico":
    st.markdown(f"## 📊 Relatório & Histórico — `Compras {ano_int}`")
    df_res = carregar_resumo_anual(sh)

    if df_res.empty:
        st.info("Ainda não há fechamentos registrados na aba Resumo_Mensal deste ano.")
    else:
        for col_n in [
            "TotalMercadoPrev", "TotalFarmaciaPrev", "TotalMercadoRealBruto", "DescontoClube",
            "TotalMercadoRealLiq", "TotalFarmaciaReal", "DinheiroMercado", "BradescoDebito",
            "BradescoCredito", "MercadoPagoDebito", "MercadoPagoCredito", "NubankDebito",
            "NubankCredito", "TranspIdaValor", "TranspVoltaValor", "TotalTransporte", "TotalGeral",
        ]:
            df_res[col_n] = df_res[col_n].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("🛒 Mercado Ano", fmt_brl(df_res["TotalMercadoRealLiq"].sum()))
        r2.metric("💊 Farmácia Ano", fmt_brl(df_res["TotalFarmaciaReal"].sum()))
        r3.metric("🚕 Transporte Ano", fmt_brl(df_res["TotalTransporte"].sum()))
        r4.metric("💰 Total Geral", fmt_brl(df_res["TotalGeral"].sum()))

        st.markdown("### 📅 Histórico Mensal")
        cols_vis = [
            "MesAno", "DataCompra", "TotalMercadoPrev", "TotalMercadoRealBruto",
            "DescontoClube", "TotalMercadoRealLiq", "TotalFarmaciaReal", "TotalTransporte", "TotalGeral",
        ]
        st.dataframe(df_res[cols_vis], use_container_width=True, hide_index=True)

        st.markdown("### 💳 Resumo por Cartão (Mercado no Ano)")
        df_cart = pd.DataFrame(
            [
                {"Cartão": "Bradesco", "Débito": df_res["BradescoDebito"].sum(), "Crédito": df_res["BradescoCredito"].sum()},
                {"Cartão": "Mercado Pago", "Débito": df_res["MercadoPagoDebito"].sum(), "Crédito": df_res["MercadoPagoCredito"].sum()},
                {"Cartão": "Nubank", "Débito": df_res["NubankDebito"].sum(), "Crédito": df_res["NubankCredito"].sum()},
            ]
        )
        st.dataframe(df_cart, use_container_width=True, hide_index=True)


# ==============================================================================
# 14. GUIA 6 — CADASTRO DE PRODUTOS (CATÁLOGO MESTRE)
# ==============================================================================
elif pagina == "6. 🗂️ Cadastro de Produtos":
    st.markdown(f"## 🗂️ Cadastro Permanente de Produtos — `{ano_int}`")
    st.caption(
        "Aqui fica o cadastro mestre (nome, marca, diluição/rótulo, unidade, quantidade padrão e preço base). "
        "Ao salvar, ele atualiza o Catálogo e reflete automaticamente em todos os itens não comprados de "
        f"`{mes_ano_str}` e nos próximos meses (preservando o histórico do que já foi comprado)."
    )

    with st.expander("➕ Cadastrar Novo Produto Fixo no Catálogo", expanded=False):
        with st.form("form_novo_produto", clear_on_submit=True):
            n_setor = st.selectbox("Setor do Circuito:", SETORES_ORDEM)
            nc1, nc2 = st.columns(2)
            n_prod = nc1.text_input("Nome do Produto:")
            n_m1 = nc2.text_input("Marca 1 / Descrição:")
            nc3, nc4, nc5, nc6 = st.columns(4)
            n_m2 = nc3.text_input("Marca 2 / Obs:")
            n_unid = nc4.text_input("Unidade:", value="Unidade")
            n_qtd = nc5.number_input("Qtd Padrão:", min_value=0.001, step=0.001, format="%.3f", value=1.0)
            n_pr = nc6.number_input("Preço Ref. (R$):", min_value=0.0, step=0.01, format="%.2f", value=0.0)
            if st.form_submit_button("💾 Adicionar ao Catálogo", type="primary", use_container_width=True):
                if not n_prod.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    try:
                        novo_cod = gerar_proximo_codigo(df_cat, n_setor)
                        nova_ord = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 1
                        nova_c = preparar_df_catalogo(
                            pd.DataFrame(
                                [[nova_ord, novo_cod, n_setor, n_prod.strip(), n_m1.strip(), n_m2.strip(), n_unid.strip() or "Unidade", n_qtd, arredondar_moeda(n_pr, 2)]],
                                columns=COLUNAS_CATALOGO,
                            )
                        )
                        novo_cat = pd.concat([df_cat, nova_c], ignore_index=True)
                        gc_s = conectar_gspread()
                        sh_s = abrir_ou_criar_planilha_anual(gc_s, ano_int)
                        salvar_catalogo(sh_s, novo_cat)
                        n_mes = carregar_ou_criar_mes(gc_s, sh_s, novo_cat, mes_int, ano_int)
                        st.session_state["dados_mes_cache"] = (sh_s, novo_cat, n_mes, fech_mes)
                        st.session_state.pop("conf_draft_chave", None)
                        st.session_state["msg_global"] = f"✅ Produto '{n_prod.strip()}' ({novo_cod}) cadastrado!"
                        st.rerun()
                    except Exception as exc:
                        st.error(f"⚠️ Erro ao cadastrar produto ({type(exc).__name__}). Tente novamente.")

    st.caption(
        "💡 **Para editar:** clique na célula desejada. **Para excluir um produto**, "
        "clique na caixinha à esquerda da linha e pressione **Delete** (ou toque no ícone da lixeira no topo da tabela), "
        "depois clique em **Salvar Alterações do Catálogo**."
    )
    df_cat_vis = pd.DataFrame(
        {
            "Ordem": df_cat["Ordem_num"].astype(int),
            "Codigo": df_cat["Codigo"],
            "Setor": df_cat["Setor"],
            "Produto": df_cat["Produto"],
            "Marca1": df_cat["Marca1"],
            "Marca2": df_cat["Marca2"],
            "Unidade": df_cat["Unidade"],
            "QtdPadrao": df_cat["QtdPadrao_num"],
            "UltimoPreco": df_cat["UltimoPreco_num"],
        }
    )

    df_cat_ed = st.data_editor(
        df_cat_vis,
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        column_config={
            "Setor": st.column_config.SelectboxColumn("Setor", options=SETORES_ORDEM),
            "QtdPadrao": st.column_config.NumberColumn("Qtd Padrão", min_value=0.001, step=0.001, format="%.3f"),
            "UltimoPreco": st.column_config.NumberColumn("Último Preço (R$)", min_value=0.0, step=0.01, format="%.2f"),
        },
        key=f"ed_catalogo_{ano_int}",
    )

    if st.button("💾 Salvar Alterações do Catálogo", type="primary", use_container_width=True):
        try:
            novo_cat = preparar_df_catalogo(df_cat_ed)
            gc_s = conectar_gspread()
            sh_s = abrir_ou_criar_planilha_anual(gc_s, ano_int)
            salvar_catalogo(sh_s, novo_cat)
            n_mes = sincronizar_catalogo_para_mes_ativo(
                sh_s, novo_cat, df_mes, mes_int, ano_int, forcar_precos_comprados=False
            )
            st.session_state["dados_mes_cache"] = (sh_s, novo_cat, n_mes, fech_mes)
            st.session_state.pop("conf_draft_chave", None)
            st.session_state["msg_global"] = (
                f"✅ Catálogo atualizado e sincronizado com `{mes_ano_str}` (histórico de itens já comprados preservado)!"
            )
            st.rerun()
        except Exception as exc:
            st.error(f"⚠️ Erro ao salvar catálogo ({type(exc).__name__}). Tente novamente.")

    with st.expander(f"🔄 Sincronização Manual: Espelhar Preços do Catálogo em `{mes_ano_str}`", expanded=False):
        st.caption(
            f"Se você editou preços diretamente na aba **Catalogo** no Google Drive e quer aplicar esses novos "
            f"valores também nos itens **já marcados como comprados** em `{mes_ano_str}` (para revisar contra a nota fiscal), "
            f"clique no botão abaixo. As quantidades compradas e o que já está marcado permanecem intactos."
        )
        if st.button(
            f"🔄 Aplicar Catálogo do Drive (Rótulos + Preços) em `{mes_ano_str}`",
            use_container_width=True,
            key=f"btn_forcar_cat_{mes_ano_str}",
        ):
            try:
                gc_s = conectar_gspread()
                sh_s = abrir_ou_criar_planilha_anual(gc_s, ano_int)
                cat_fresco = carregar_ou_criar_catalogo(gc_s, sh_s, ano_int)
                n_mes = sincronizar_catalogo_para_mes_ativo(
                    sh_s, cat_fresco, df_mes, mes_int, ano_int, forcar_precos_comprados=True
                )
                salvar_resumo_mes(sh_s, mes_ano_str, n_mes, fech_mes)
                st.session_state["dados_mes_cache"] = (sh_s, cat_fresco, n_mes, fech_mes)
                st.session_state.pop("conf_draft_chave", None)
                st.session_state["msg_global"] = (
                    f"✅ Todos os rótulos, marcas, unidades e preços do Catálogo foram espelhados em `{mes_ano_str}`!"
                )
                st.rerun()
            except Exception as exc:
                st.error(f"⚠️ Erro ao espelhar catálogo ({type(exc).__name__}). Tente novamente.")

# === FIM DO CÓDIGO - VERSÃO v.1.24.2 ===
