# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.23.4 ===
# Aplicativo completo em arquivo único (Streamlit + Google Sheets + HTML Offline AMOLED)

import base64
import io
import json
import os
import re
import time
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.23.4"
TAMANHO_LOGO_PX = 120
TAMANHO_LOGO_OFFLINE_PX = 76
TZ_BR = timezone(timedelta(hours=-3))

st.set_page_config(
    page_title="Lista de Compras By Tiko",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

SETOR_FARMACIA = "💊 Antes do Mercado: Farmácia"
SETOR_A = "🥩 Setor A: Açougue/Salgados/Congelados"
SETOR_B = "🧀 Setor B: Laticínios/Frios"
SETOR_C = "🍞 Setor C: Padaria"
SETOR_D = "☕ Setor D: Farelos, Café"
SETOR_E = "🧄 Setor E: Hortifruti"
SETOR_F = "🍪 Setor F: Doces, Complementos e Biscoitos"
SETOR_G = "🪥 Setor G: Higiene Pessoal e Perfumaria"
SETOR_H = "🧻 Setor H: Sacos, Papéis e Descartáveis"
SETOR_I = "🧼 Setor I: Limpeza"
SETOR_J = "🥫 Setor J: Mercearia (Latas e Condimentos)"
SETOR_K = "🌾 Setor K: Mercearia (Grãos)"
SETOR_L = "🥤 Setor L: Bebidas e Afins"

SETORES_ORDEM = [
    SETOR_FARMACIA,
    SETOR_A,
    SETOR_B,
    SETOR_C,
    SETOR_D,
    SETOR_E,
    SETOR_F,
    SETOR_G,
    SETOR_H,
    SETOR_I,
    SETOR_J,
    SETOR_K,
    SETOR_L,
]

FORMAS_PAGAMENTO = [
    "Dinheiro",
    "Bradesco - Débito",
    "Bradesco - Crédito",
    "Mercado Pago - Débito",
    "Mercado Pago - Crédito",
    "Nubank - Débito",
    "Nubank - Crédito",
]

# Grupos de troca automática (se comprou uma alternativa, as demais do grupo são atendidas)
GRUPOS_SUBSTITUICAO = [
    # Seda Roxo: Kit atende Shampoo e Condicionador (e vice-versa)
    {"codigos": ["#29A", "#30A", "#29K"], "kits": ["#29K"], "individuais": ["#29A", "#30A"]},
    # Pantene Liso Extremo
    {"codigos": ["#29B", "#30B", "#30K"], "kits": ["#30K"], "individuais": ["#29B", "#30B"]},
    # Sabonete Protex: Pack c/ 6 vs Unidade Avulsa
    {"codigos": ["#31", "#31U"], "kits": ["#31", "#31U"], "individuais": []},
    # Papel Higiênico: 16 vs 12 vs 4 rolos
    {"codigos": ["#26", "#26B", "#26C"], "kits": ["#26", "#26B", "#26C"], "individuais": []},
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
    "Ativo",
]

COLUNAS_MES = [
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
    "TotalMercadoPlan",
    "TotalFarmaciaPlan",
    "TotalMercadoRealBruto",
    "DescontoClube",
    "TotalMercadoRealLiquido",
    "TotalFarmaciaReal",
    "PagFarmacia",
    "Dinheiro",
    "BradescoDebito",
    "BradescoCredito",
    "MPDebito",
    "MPCredito",
    "NubankDebito",
    "NubankCredito",
    "TranspIdaPag",
    "TranspIdaVal",
    "TranspVoltaPag",
    "TranspVoltaVal",
    "TotalGeralPago",
    "ObsResumo",
]

# Catálogo base (Ordem, Codigo, Setor, Produto, Marca1, Marca2, Unidade, QtdPadrao, UltimoPreco)
CATALOGO_INICIAL = [
    # Farmácia
    (1, "F1", SETOR_FARMACIA, "Neosoro", "Sem marca específica", "", "Unidade", 6.0, 5.00),
    (2, "F2", SETOR_FARMACIA, "Alprazolam 0,5mg", "Caixa 30 Comprimidos", "", "Caixa (30 Comprimidos)", 1.0, 8.00),
    (3, "F3", SETOR_FARMACIA, "Bupropiona 150mg - 12H", "Caixa 30 Comprimidos", "", "Caixa (30 Comprimidos)", 1.0, 35.00),
    (4, "F4", SETOR_FARMACIA, "Budesonida 64mcg", "MS", "", "Unidade", 1.0, 30.92),
    # Setor A
    (5, "#62", SETOR_A, "Peito de Frango sem osso", "Sadia", "", "Kg", 4.0, 15.98),
    (6, "#64", SETOR_A, "Patinho ou Chã MOÍDO", "Magro", "No máximo 2,5Kg", "Kg", 2.5, 49.98),
    (7, "#65", SETOR_A, "Costela Magra", "Ref. 1,5Kg", "", "Kg", 1.5, 29.98),
    (8, "#63", SETOR_A, "Bifes", "4 Bifes", "Peso da balança", "Kg", 1.0, 49.98),
    (9, "#61", SETOR_A, "Sal fino", "Lebre", "Ita", "Kg", 1.0, 3.49),
    (10, "#70", SETOR_A, "Batata Pré Frita", "Pacote fechado (1Kg ou 2Kg)", "", "Pacote", 1.0, 29.98),
    (11, "#79", SETOR_A, "Lasanha", "Sadia", "", "Unidade", 2.0, 17.98),
    # Setor B
    (12, "#71", SETOR_B, "Requeijão ZERO LACTOSE", "Pote", "", "Unidade", 4.0, 13.99),
    (13, "#72", SETOR_B, "Leite de soja", "Ades Original", "", "Caixa", 9.0, 8.99),
    (14, "#73", SETOR_B, "Leite Semidesnatado", "Elegê", "Piracanjuba", "Caixa", 6.0, 4.47),
    (15, "#74", SETOR_B, "Leite Integral", "Elegê", "Piracanjuba", "Caixa", 6.0, 4.47),
    (16, "#75", SETOR_B, "Iogurte Natural Integral", "Nestlé", "", "Unidade", 2.0, 5.49),
    # Setor C
    (17, "#66", SETOR_C, "Pão de Forma", "Panco", "Plusvita", "Pacote", 2.0, 8.99),
    (18, "#67", SETOR_C, "Pão Integral", "Wickbold", "Nutrella", "Pacote", 2.0, 13.99),
    (19, "#68", SETOR_C, "Pão Francês / Outros", "Padaria", "", "Pacote", 1.0, 0.0),
    # Setor D
    (20, "#57", SETOR_D, "Aveia", "Quaker", "", "Caixa", 1.0, 0.0),
    (21, "#58", SETOR_D, "Amido de Milho", "Maizena", "", "Caixa", 1.0, 0.0),
    (22, "#59", SETOR_D, "Leite em Pó", "Saquinho 400g", "", "Pacote", 1.0, 11.98),
    (23, "#60", SETOR_D, "Café Solúvel", "Saquinho 50g", "", "Pacote", 1.0, 11.98),
    (24, "#55", SETOR_D, "Café em Pó", "Pilão", "Melitta", "Pacote", 4.0, 12.99),
    (25, "#54", SETOR_D, "Erva Mate Leão", "Caixa 250g", "", "Caixa", 1.0, 11.98),
    # Setor E
    (26, "#69", SETOR_E, "Alho", "Ref. 4 Cabeças", "", "Kg", 0.3, 30.00),
    # Setor F
    (27, "#39", SETOR_F, "Fermento em Pó", "Royal", "", "Unidade", 1.0, 5.99),
    (28, "#40", SETOR_F, "Geléia", "Queensberry", "Predilecta", "Vidro", 1.0, 13.48),
    (29, "#41", SETOR_F, "Goiabada", "Predilecta", "", "Unidade", 1.0, 5.99),
    (30, "#42", SETOR_F, "Leite Condensado", "Itambé", "Moça", "Caixa", 1.0, 4.99),
    (31, "#43", SETOR_F, "Creme de Leite", "Elegê", "Nestlé", "Caixa", 3.0, 2.99),
    (32, "#44", SETOR_F, "Coco Ralado", "Menina", "Sococo", "Saquinho", 1.0, 3.99),
    (33, "#80", SETOR_F, "Gelatina", "Royal", "", "Unidade", 1.0, 2.99),
    # Setor G
    (34, "#29A", SETOR_G, "Shampoo", 'Seda "Roxo"', "", "Unidade", 1.0, 0.0),
    (35, "#30A", SETOR_G, "Condicionador", 'Seda "Roxo"', "", "Unidade", 1.0, 0.0),
    (36, "#29K", SETOR_G, "Kit Shampoo + Condicionador", 'Seda "Roxo"', "", "Unidade", 1.0, 0.0),
    (37, "#29B", SETOR_G, "Shampoo", "Pantene Liso Extremo", "", "Unidade", 1.0, 0.0),
    (38, "#30B", SETOR_G, "Condicionador", "Pantene Liso Extremo", "", "Unidade", 1.0, 0.0),
    (39, "#30K", SETOR_G, "Kit Shampoo + Condicionador", "Pantene Liso Extremo", "", "Unidade", 1.0, 0.0),
    (40, "#28", SETOR_G, "Creme Dental", "Sensodyne", "", "Unidade", 1.0, 17.99),
    (41, "#31", SETOR_G, "Sabonete (Pack c/ 6)", "Protex", "Pack promocional", "Pacote", 1.0, 19.98),
    (42, "#31U", SETOR_G, "Sabonete (Unidade Avulsa)", "Protex", "Compra avulsa", "Unidade", 6.0, 0.0),
    (43, "#32", SETOR_G, "Cotonetes", "Johnson's", "", "Caixa", 1.0, 0.0),
    (44, "#76", SETOR_G, "Desodorante Sem perfume", "--", "", "Lata", 1.0, 0.0),
    (45, "#77", SETOR_G, "Escova Dental", "--", "", "Unidade", 1.0, 0.0),
    # Setor H
    (46, "#26", SETOR_H, "Papel Higiênico (16 Rolos)", "Personal", "Neve", "Pacote", 1.0, 21.98),
    (47, "#26B", SETOR_H, "Papel Higiênico (12 Rolos)", "Personal", "Neve", "Pacote", 1.0, 0.0),
    (48, "#26C", SETOR_H, "Papel Higiênico (4 Rolos)", "Personal", "Neve", "Pacote", 1.0, 0.0),
    (49, "#78", SETOR_H, "Pastilhas Pato Purific", "Limão", "", "Caixa", 1.0, 0.0),
    (50, "#23", SETOR_H, "Rolo de Sacos", "29cm", "", "Rolo", 1.0, 0.0),
    (51, "#24", SETOR_H, "Filme PVC", "30m", "", "Rolo", 1.0, 0.0),
    (52, "#25", SETOR_H, "Papel Toalha", "Snob", "", "Pacote", 1.0, 0.0),
    (53, "#27", SETOR_H, "Guardanapo", "Snob", "", "Pacote", 1.0, 0.0),
    # Setor I
    (54, "#13", SETOR_I, "Cloro", "Garrafa 2 Litros", "", "Garrafa", 1.0, 8.99),
    (55, "#11", SETOR_I, "Sabão em Pó", "Omo", "Brilhante", "Caixa", 1.0, 19.98),
    (56, "#12", SETOR_I, "Amaciante Confort Concentrado", "0,5L / 0,9L", "", "Frasco", 1.0, 19.98),
    (57, "#14", SETOR_I, "Detergente Líquido", "Ypê", "Limpol", "Unidade", 3.0, 2.59),
    (58, "#15", SETOR_I, "Esponja de Pia", "Scotch-Brite", "", "Pacote", 1.0, 6.98),
    (59, "#16", SETOR_I, "Bombril", "Lã de aço", "", "Saquinho", 1.0, 0.0),
    (60, "#17", SETOR_I, "Desengordurante", "Veja", "Uau", "Unidade", 1.0, 11.98),
    (61, "#18", SETOR_I, "Lustra Móveis", "Poliflor", "", "Frasco", 1.0, 14.98),
    (62, "#19", SETOR_I, "“Cheirinho” para chão", "Coala", "Veja", "Vidro", 1.0, 0.0),
    (63, "#20", SETOR_I, "Sabão de coco neutro", "Ypê", "", "Unidade", 1.0, 0.0),
    (64, "#21", SETOR_I, "Sapólio Radium – Cloro pó", "Bombril", "", "Unidade", 1.0, 0.0),
    (65, "#22", SETOR_I, "Álcool com Eucalipto", "Zulu", "", "Litro", 1.0, 0.0),
    (66, "#33", SETOR_I, "Pano de Pia Amarelo", "Scotch-Brite", "", "Saquinho", 1.0, 29.99),
    (67, "#34", SETOR_I, "Saco de Lixo +Forte Reforçado - 50 Lts.", "Dover", "", "Pacote", 1.0, 8.98),
    (68, "#35", SETOR_I, "Saco de Lixo +Forte Reforçado - 100 Lts.", "Dover", "", "Pacote", 1.0, 0.0),
    # Setor J
    (69, "#45", SETOR_J, "Óleo de Soja", "Soya", "Liza", "Garrafa", 2.0, 7.99),
    (70, "#46", SETOR_J, "Molho Shoyu", "Aji-no-moto", "Sakura", "Frasco", 2.0, 5.99),
    (71, "#47", SETOR_J, "Maionese com bico", "Hellmann's", "", "Unidade", 1.0, 9.99),
    (72, "#48", SETOR_J, "Vinagre de Maçã", "Garrafa 500ml", "", "Garrafa", 1.0, 0.0),
    (73, "#49", SETOR_J, "Azeite de Oliva", "Gallo", "Andorinha", "Vidro", 1.0, 0.0),
    (74, "#50", SETOR_J, "Atum Sólido em Água", "Gomes da Costa", "", "Lata", 2.0, 13.98),
    (75, "#51", SETOR_J, "Milho em lata", "Predilecta", "Quero", "Lata", 2.0, 3.89),
    (76, "#52", SETOR_J, "Ketchup", "Predilecta", "Heinz", "Unidade", 1.0, 5.98),
    (77, "#53", SETOR_J, "Mostarda", "Heinz", "Hemmer", "Unidade", 1.0, 0.0),
    (78, "#36", SETOR_J, "Champignon", "Vidro", "", "Vidro", 1.0, 0.0),
    (79, "#37", SETOR_J, "Batata Palha", "Yoki", "", "Saquinho", 1.0, 0.0),
    (80, "#38", SETOR_J, "Queijo ralado", "Pacote 50g / 100g", "", "Pacote", 2.0, 7.99),
    (81, "#10", SETOR_J, "Colorau", "Kitano", "", "Saquinho", 1.0, 0.0),
    # Setor K
    (82, "#01", SETOR_K, "Arroz Branco", "Pacote 5Kg", "Tio João", "Pacote", 1.0, 28.00),
    (83, "#02", SETOR_K, "Feijão Preto", "Pacote 1Kg", "Combrasil", "Pacote", 1.0, 8.49),
    (84, "#03", SETOR_K, "Feijão Carioca", "Pacote 1Kg", "", "Pacote", 1.0, 0.0),
    (85, "#04", SETOR_K, "Feijão Fradinho", "Pacote 500g", "", "Pacote", 1.0, 4.98),
    (86, "#05", SETOR_K, "Feijão Branco", "Pacote 500g", "", "Pacote", 1.0, 8.99),
    (87, "#06", SETOR_K, "Macarrão", "Piraquê", "Barilla", "Pacote", 1.0, 0.0),
    (88, "#56", SETOR_K, "Macarrão de Arroz", "Pacote 500g", "Urbano", "Pacote", 1.0, 7.98),
    (89, "#07", SETOR_K, "Farinha de Trigo", "Dona Benta", "Boa Sorte", "Pacote", 1.0, 3.45),
    (90, "#08", SETOR_K, "Farinha de Mesa", "Yoki", "", "Pacote", 1.0, 6.99),
    (91, "#09", SETOR_K, "Açúcar Refinado", "União", "Caravelas", "Pacote", 5.0, 3.99),
    # Setor L: Bebidas e Afins
    (92, "#81", SETOR_L, "Refrigerante", "Promoção / Clube", "", "Unidade", 1.0, 0.01),
]


# ==============================================================================
# 2. ESTILO CSS GLOBAL — PRETO PURO AMOLED + FOCO NEON AZUL BY TIKO
# ==============================================================================
def injetar_css_amoled():
    """Aplica tema preto puro AMOLED (#000000), margem superior segura e brilho neon azul."""
    st.markdown(
        """
<style>
/* Fundo Preto Puro AMOLED */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background-color: #000000 !important;
    color: #f1f5f9 !important;
}
[data-testid="stHeader"] {
    background-color: rgba(0, 0, 0, 0.85) !important;
}
[data-testid="stSidebar"], [data-testid="stSidebarContent"] {
    background-color: #050505 !important;
    border-right: 1px solid #1e293b !important;
}
/* Espaço superior seguro para logo e título nunca ficarem cortados pela barra do Streamlit */
.block-container {
    padding-top: 2.3rem !important;
    padding-bottom: 3rem !important;
    max-width: 820px !important;
}
/* Logo centralizado no topo */
.logo-topo-wrap {
    display: flex;
    justify-content: center;
    align-items: center;
    margin-top: 0.25rem;
    margin-bottom: 0.75rem;
}
.logo-topo-img {
    border-radius: 50%;
    filter: drop-shadow(0 0 12px rgba(0, 200, 255, 0.45));
}
/* Expanders escuros AMOLED */
div[data-testid="stExpander"] {
    background-color: #07090d !important;
    border: 1px solid #243042 !important;
    border-radius: 10px !important;
    margin-bottom: 0.45rem !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
div[data-testid="stExpander"] summary {
    background-color: #090c12 !important;
    border-radius: 10px !important;
    color: #f8fafc !important;
}
div[data-testid="stExpander"] summary:hover {
    color: #38bdf8 !important;
}
/* Âncora invisível que acende o brilho neon azul By Tiko no próximo setor da vez */
div[data-testid="stElementContainer"]:has(.prox-setor-anchor),
div.element-container:has(.prox-setor-anchor) {
    margin: 0 !important;
    padding: 0 !important;
    height: 0 !important;
    min-height: 0 !important;
    overflow: hidden !important;
}
div[data-testid="stElementContainer"]:has(.prox-setor-anchor) + div[data-testid="stElementContainer"] div[data-testid="stExpander"],
div.element-container:has(.prox-setor-anchor) + div.element-container div[data-testid="stExpander"] {
    border: 2px solid #00c8ff !important;
    box-shadow: 0 0 16px rgba(0, 200, 255, 0.75), inset 0 0 10px rgba(0, 200, 255, 0.22) !important;
    background: linear-gradient(135deg, rgba(0, 140, 255, 0.14), #030712 65%) !important;
}
div[data-testid="stElementContainer"]:has(.prox-setor-anchor) + div[data-testid="stElementContainer"] div[data-testid="stExpander"] summary,
div.element-container:has(.prox-setor-anchor) + div.element-container div[data-testid="stExpander"] summary {
    background: linear-gradient(90deg, rgba(0, 180, 255, 0.20), rgba(0, 24, 48, 0.65)) !important;
    color: #e0f7ff !important;
    font-weight: 700 !important;
}
/* Cards informativos */
.item-titulo {
    font-weight: 700;
    font-size: 0.96rem;
    color: #f8fafc;
    line-height: 1.25;
}
.item-sub {
    font-size: 0.78rem;
    color: #94a3b8;
    line-height: 1.2;
}
.card-dinheiro {
    background: linear-gradient(135deg, #052e16 0%, #02140a 100%);
    border: 1px solid #22c55e;
    border-radius: 10px;
    padding: 0.75rem 1rem;
    margin: 0.5rem 0 0.75rem 0;
    color: #dcfce7;
    font-size: 0.9rem;
}
.card-aviso-dirty {
    background: linear-gradient(135deg, #172554 0%, #090d1a 100%);
    border: 1px solid #38bdf8;
    border-radius: 10px;
    padding: 0.65rem 0.9rem;
    margin-bottom: 0.65rem;
    color: #e0f2fe;
    font-size: 0.88rem;
}
.card-resumo {
    background-color: #070a10;
    border: 1px solid #1e293b;
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.75rem;
}
/* Inputs mais escuros e nítidos no AMOLED */
input, textarea, select, [data-baseweb="select"] > div, [data-baseweb="input"] {
    background-color: #0b0f17 !important;
    color: #f8fafc !important;
}
[data-testid="stMetric"] {
    background-color: #070a10 !important;
    border: 1px solid #1e293b !important;
    border-radius: 10px !important;
    padding: 0.65rem 0.85rem !important;
}
</style>
""",
        unsafe_allow_html=True,
    )


injetar_css_amoled()


# ==============================================================================
# 3. UTILITÁRIOS DE DATA, MOEDA, STRINGS E LOGO OTIMIZADO
# ==============================================================================
def agora_br() -> datetime:
    """Retorna a data e hora atual no fuso horário de Brasília (UTC-3)."""
    return datetime.now(TZ_BR)


def arredondar_moeda(valor, casas: int = 2) -> float:
    """Arredondamento decimal exato (ROUND_HALF_UP), evitando desvios de ponto flutuante."""
    try:
        v = parse_float(valor, 0.0)
        q = Decimal("1") if casas == 0 else Decimal("1." + "0" * casas)
        return float(Decimal(str(v)).quantize(q, rounding=ROUND_HALF_UP))
    except Exception:
        return 0.0


def parse_float(val, default: float = 0.0) -> float:
    """Converte strings brasileiras ou americanas (ex: 'R$ 15,98') para float seguro."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null", "--", "-"):
        return default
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
        return default


def parse_bool(val) -> bool:
    """Converte representações variadas de booleano da planilha para bool."""
    if isinstance(val, bool):
        return val
    s = str(val).strip().upper()
    return s in ("TRUE", "VERDADEIRO", "SIM", "YES", "1", "S", "X", "OK")


def formatar_reais(valor: float) -> str:
    """Formata um número no padrão monetário brasileiro (ex: R$ 1.234,56)."""
    v = arredondar_moeda(valor, 2)
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def eh_fracionado(unidade: str) -> bool:
    """Identifica se a unidade é pesável/fracionada (Kg)."""
    u = str(unidade or "").strip().lower()
    return u in ("kg", "quilo", "quilos", "kilo", "kilos")


def formatar_subtitulo_marcas(m1: str, m2: str) -> str:
    """Monta a legenda de marcas de forma limpa."""
    partes = []
    for m in (m1, m2):
        s = str(m or "").strip()
        if s and s not in ("--", "nan", "None"):
            partes.append(s)
    return " • ".join(partes) if partes else "Sem marca específica"


def sanitizar_celula_sheets(val):
    """Protege textos iniciados por +, =, -, @ para evitar #ERROR! no Google Sheets."""
    if isinstance(val, str):
        s = val.strip()
        if s and s[0] in ("+", "=", "@") and not s.startswith("'"):
            return "'" + s
        return s
    return val


def normalizar_setor(nome_setor: str) -> str:
    """Normaliza nomes legados de setores para a nomenclatura atual."""
    s = str(nome_setor or "").strip()
    if not s:
        return SETOR_L
    if "Extras" in s or s == "➕ Setor L: Extras":
        return SETOR_L
    if s in SETORES_ORDEM:
        return s
    for oficial in SETORES_ORDEM:
        if oficial.lower() in s.lower() or s.lower() in oficial.lower():
            return oficial
    return SETOR_L


def mes_anterior_str(mes_ano: str) -> str:
    """Retorna o mês/ano imediatamente anterior no formato 'MM AAAA'."""
    m_s, a_s = mes_ano.split(" ")
    m, a = int(m_s), int(a_s)
    if m == 1:
        return f"12 {a - 1}"
    return f"{m - 1:02d} {a}"


def mes_seguinte_str(mes_ano: str) -> str:
    """Retorna o mês/ano imediatamente seguinte no formato 'MM AAAA'."""
    m_s, a_s = mes_ano.split(" ")
    m, a = int(m_s), int(a_s)
    if m == 12:
        return f"01 {a + 1}"
    return f"{m + 1:02d} {a}"


def encontrar_caminho_logo() -> str:
    """Localiza o arquivo Logo By Tiko.png na raiz do projeto."""
    base_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    candidatos = [
        os.path.join(base_dir, "Logo By Tiko.png"),
        os.path.join(os.getcwd(), "Logo By Tiko.png"),
        "Logo By Tiko.png",
        os.path.join(base_dir, "logo_by_tiko.png"),
    ]
    for p in candidatos:
        if os.path.isfile(p):
            return p
    return ""


@st.cache_data(show_spinner=False)
def _codificar_logo_base64(caminho: str, mtime: float) -> str:
    """Redimensiona o logo em memória para 256x256 (~30 KB) e retorna Base64."""
    try:
        from PIL import Image

        with Image.open(caminho) as img:
            img_rgba = img.convert("RGBA")
            img_rgba.thumbnail((256, 256), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img_rgba.save(buf, format="PNG", optimize=True)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        try:
            with open(caminho, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except Exception:
            return ""


def obter_logo_base64() -> str:
    """Obtém o Base64 otimizado do logo sem nunca cachear erro negativo."""
    caminho = encontrar_caminho_logo()
    if not caminho:
        return ""
    try:
        return _codificar_logo_base64(caminho, os.path.getmtime(caminho))
    except Exception:
        return ""


def renderizar_logo_topo():
    """Exibe o Logo By Tiko centralizado no topo do aplicativo."""
    b64 = obter_logo_base64()
    if b64:
        st.markdown(
            f'<div class="logo-topo-wrap">'
            f'<img src="data:image/png;base64,{b64}" width="{TAMANHO_LOGO_PX}" '
            f'class="logo-topo-img" alt="By Tiko" />'
            f"</div>",
            unsafe_allow_html=True,
        )


# ==============================================================================
# 4. CONEXÃO COM GOOGLE SHEETS & GOOGLE DRIVE
# ==============================================================================
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


@st.cache_resource(show_spinner=False)
def conectar_gspread():
    """Autentica via Service Account armazenada no st.secrets."""
    cred_info = None
    for chave in ("gcp_service_account", "google_credentials", "GOOGLE_CREDENTIALS", "service_account"):
        if chave in st.secrets:
            raw = st.secrets[chave]
            if isinstance(raw, str):
                cred_info = json.loads(raw)
            else:
                cred_info = dict(raw)
            break
    if not cred_info:
        raise RuntimeError(
            "Credenciais do Google não encontradas em st.secrets "
            "(esperado 'gcp_service_account' ou 'google_credentials')."
        )
    creds = Credentials.from_service_account_info(cred_info, scopes=SCOPES)
    return gspread.authorize(creds)


def _retry_gspread(fn, *args, **kwargs):
    """Executa chamadas à API do Google com reintento simples para limites temporários."""
    for tentativa in range(3):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            msg = str(e).lower()
            if tentativa < 2 and ("429" in msg or "quota" in msg or "503" in msg or "timeout" in msg):
                time.sleep(1.5 * (tentativa + 1))
                continue
            raise


@st.cache_data(ttl=120, show_spinner=False)
def listar_planilhas_compras() -> dict:
    """Lista todas as planilhas 'Compras AAAA' acessíveis pela conta de serviço."""
    gc = conectar_gspread()
    arquivos = _retry_gspread(gc.list_spreadsheet_files)
    mapa = {}
    for arq in arquivos:
        nome = str(arq.get("name", "")).strip()
        m = re.match(r"^Compras\s+(\d{4})$", nome, flags=re.IGNORECASE)
        if m:
            mapa[m.group(1)] = arq.get("id")
    return mapa


def listar_anos_disponiveis() -> list:
    """Retorna os anos disponíveis (existentes no Drive + ano atual + próximo ano)."""
    try:
        mapa = listar_planilhas_compras()
        anos = {int(a) for a in mapa.keys() if a.isdigit()}
    except Exception:
        anos = set()
    ano_atual = agora_br().year
    anos.update({ano_atual, ano_atual + 1})
    return sorted(anos)


@st.cache_resource(show_spinner=False)
def abrir_planilha_ano(ano_str: str):
    """Abre (ou cria automaticamente na virada do ano) a planilha 'Compras AAAA'."""
    gc = conectar_gspread()
    mapa = listar_planilhas_compras()
    nome_alvo = f"Compras {ano_str}"
    if ano_str in mapa:
        return _retry_gspread(gc.open_by_key, mapa[ano_str])
    # Tenta abrir pelo nome diretamente antes de criar
    try:
        return _retry_gspread(gc.open, nome_alvo)
    except gspread.SpreadsheetNotFound:
        folder_id = st.secrets.get("GOOGLE_DRIVE_FOLDER_ID") if hasattr(st, "secrets") else None
        if folder_id:
            sh = _retry_gspread(gc.create, nome_alvo, folder_id=folder_id)
        else:
            sh = _retry_gspread(gc.create, nome_alvo)
        listar_planilhas_compras.clear()
        return sh


def limpar_cache_dados():
    """Limpa caches de leitura da planilha e rascunhos da sessão."""
    carregar_catalogo.clear()
    carregar_df_mes.clear()
    obter_fechamento_mes.clear()
    carregar_resumos_ano.clear()
    listar_planilhas_compras.clear()
    for k in ("conf_draft_mes", "conf_draft_df", "conf_draft_fech", "conf_dirty"):
        st.session_state.pop(k, None)


def _obter_ou_criar_aba(sh, titulo: str, colunas: list, linhas: int = 150):
    """Obtém uma aba da planilha ou cria com cabeçalho padronizado."""
    try:
        return _retry_gspread(sh.worksheet, titulo)
    except gspread.WorksheetNotFound:
        ws = _retry_gspread(sh.add_worksheet, title=titulo, rows=linhas, cols=max(len(colunas), 10))
        _retry_gspread(ws.update, "A1", [colunas], value_input_option="USER_ENTERED")
        return ws


def _escrever_tabela_aba(ws, colunas: list, linhas_valores: list):
    """Sobrescreve toda a aba com cabeçalho e dados sanitizados de forma segura."""
    matriz = [colunas]
    for linha in linhas_valores:
        matriz.append([sanitizar_celula_sheets(v) for v in linha])
    necessario_linhas = max(len(matriz) + 10, 50)
    necessario_cols = max(len(colunas), 10)
    if ws.row_count < necessario_linhas or ws.col_count < necessario_cols:
        _retry_gspread(ws.resize, rows=necessario_linhas, cols=necessario_cols)
    _retry_gspread(ws.clear)
    _retry_gspread(ws.update, "A1", matriz, value_input_option="USER_ENTERED")


# ==============================================================================
# 5. CONFIGURAÇÕES, CATÁLOGO, MIGRAÇÃO SEGURA E CADEIA DE PREÇOS
# ==============================================================================
def obter_mes_ano_ativo(ano_str: str) -> str:
    """Lê o último mês/ano ativo salvo na aba Configuracoes."""
    try:
        sh = abrir_planilha_ano(ano_str)
        ws = _obter_ou_criar_aba(sh, "Configuracoes", ["Chave", "Valor"], linhas=20)
        vals = _retry_gspread(ws.get_all_values)
        for row in vals[1:]:
            if len(row) >= 2 and row[0].strip() == "MesAnoAtivo" and re.match(r"^\d{2}\s+\d{4}$", row[1].strip()):
                return row[1].strip()
    except Exception:
        pass
    return agora_br().strftime("%m %Y")


def salvar_mes_ano_ativo(mes_ano_str: str):
    """Salva o mês/ano ativo na aba Configuracoes do ano correspondente."""
    ano_str = mes_ano_str.split(" ")[-1]
    sh = abrir_planilha_ano(ano_str)
    ws = _obter_ou_criar_aba(sh, "Configuracoes", ["Chave", "Valor"], linhas=20)
    vals = _retry_gspread(ws.get_all_values)
    achou = False
    novas = [["Chave", "Valor"]]
    for row in vals[1:]:
        if not row:
            continue
        k = row[0].strip()
        v = row[1].strip() if len(row) > 1 else ""
        if k == "MesAnoAtivo":
            novas.append(["MesAnoAtivo", mes_ano_str])
            achou = True
        elif k:
            novas.append([k, v])
    if not achou:
        novas.append(["MesAnoAtivo", mes_ano_str])
    _retry_gspread(ws.clear)
    _retry_gspread(ws.update, "A1", novas, value_input_option="USER_ENTERED")


def gerar_proximo_codigo(df_cat: pd.DataFrame, setor: str) -> str:
    """Gera o próximo código limpo (ex: F5 para Farmácia ou #82 para Mercado)."""
    codigos = [str(c).strip().upper() for c in df_cat["Codigo"].tolist()] if not df_cat.empty else []
    if setor == SETOR_FARMACIA:
        nums = [int(m.group(1)) for c in codigos for m in [re.match(r"^F(\d+)$", c)] if m]
        return f"F{(max(nums) + 1) if nums else 1}"
    nums = [int(m.group(1)) for c in codigos for m in [re.match(r"^#(\d+)$", c)] if m]
    return f"#{(max(nums) + 1) if nums else 1}"


def _df_catalogo_padrao() -> pd.DataFrame:
    """Monta DataFrame do catálogo inicial."""
    rows = []
    for ord_i, cod, setor, prod, m1, m2, unid, qpad, preco in CATALOGO_INICIAL:
        rows.append(
            {
                "Ordem": int(ord_i),
                "Codigo": cod,
                "Setor": setor,
                "Produto": prod,
                "Marca1": m1,
                "Marca2": m2,
                "Unidade": unid,
                "QtdPadrao": float(qpad),
                "UltimoPreco": arredondar_moeda(preco, 2),
                "Ativo": "SIM",
            }
        )
    return pd.DataFrame(rows, columns=COLUNAS_CATALOGO)


def _carregar_catalogo_cru(ano_str: str) -> pd.DataFrame:
    """Lê a aba Catalogo da planilha do ano sem acionar migrações recursivas."""
    sh = abrir_planilha_ano(ano_str)
    try:
        ws = _retry_gspread(sh.worksheet, "Catalogo")
        dados = _retry_gspread(ws.get_all_values)
    except gspread.WorksheetNotFound:
        dados = []
    if len(dados) <= 1:
        return pd.DataFrame(columns=COLUNAS_CATALOGO)
    header = dados[0]
    rows = []
    for r in dados[1:]:
        if not any(str(c).strip() for c in r):
            continue
        padded = r + [""] * max(0, len(header) - len(r))
        rec = dict(zip(header, padded))
        rows.append(
            {
                "Ordem": int(parse_float(rec.get("Ordem"), len(rows) + 1)),
                "Codigo": str(rec.get("Codigo", "")).strip(),
                "Setor": normalizar_setor(rec.get("Setor", SETOR_L)),
                "Produto": str(rec.get("Produto", "")).strip(),
                "Marca1": str(rec.get("Marca1", "")).strip(),
                "Marca2": str(rec.get("Marca2", "")).strip(),
                "Unidade": str(rec.get("Unidade", "Unidade")).strip() or "Unidade",
                "QtdPadrao": max(0.05, parse_float(rec.get("QtdPadrao"), 1.0)),
                "UltimoPreco": arredondar_moeda(parse_float(rec.get("UltimoPreco"), 0.0), 2),
                "Ativo": str(rec.get("Ativo", "SIM")).strip().upper() or "SIM",
            }
        )
    return pd.DataFrame(rows, columns=COLUNAS_CATALOGO)


def salvar_catalogo(ano_str: str, df_cat: pd.DataFrame):
    """Persiste o DataFrame do catálogo na aba Catalogo."""
    sh = abrir_planilha_ano(ano_str)
    ws = _obter_ou_criar_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=max(len(df_cat) + 30, 120))
    df_out = df_cat.copy()
    df_out["Ordem"] = range(1, len(df_out) + 1)
    linhas = []
    for _, r in df_out.iterrows():
        linhas.append(
            [
                int(r["Ordem"]),
                str(r["Codigo"]).strip(),
                normalizar_setor(r["Setor"]),
                str(r["Produto"]).strip(),
                str(r["Marca1"]).strip(),
                str(r["Marca2"]).strip(),
                str(r["Unidade"]).strip() or "Unidade",
                round(float(parse_float(r["QtdPadrao"], 1.0)), 2),
                arredondar_moeda(parse_float(r["UltimoPreco"], 0.0), 2),
                str(r.get("Ativo", "SIM")).strip().upper() or "SIM",
            ]
        )
    _escrever_tabela_aba(ws, COLUNAS_CATALOGO, linhas)


def _obter_precos_aba_mes(mes_ano: str) -> dict:
    """Lê o mapa {Codigo: preco} de um mês específico, priorizando PrecoRealUnit > 0."""
    ano = mes_ano.split(" ")[-1]
    mapa_plan = listar_planilhas_compras()
    if ano not in mapa_plan:
        return {}
    try:
        sh = abrir_planilha_ano(ano)
        ws = _retry_gspread(sh.worksheet, f"{mes_ano} Compras")
        dados = _retry_gspread(ws.get_all_values)
    except Exception:
        return {}
    if len(dados) <= 1:
        return {}
    header = dados[0]
    precos = {}
    for r in dados[1:]:
        if not any(str(c).strip() for c in r):
            continue
        padded = r + [""] * max(0, len(header) - len(r))
        rec = dict(zip(header, padded))
        cod = str(rec.get("Codigo", "")).strip()
        if not cod:
            continue
        p_real = arredondar_moeda(parse_float(rec.get("PrecoRealUnit"), 0.0), 2)
        p_plan = arredondar_moeda(parse_float(rec.get("PrecoUnit"), 0.0), 2)
        if p_real > 0:
            precos[cod] = p_real
        elif p_plan > 0:
            precos[cod] = p_plan
    return precos


@st.cache_data(ttl=120, show_spinner=False)
def carregar_catalogo(ano_str: str) -> pd.DataFrame:
    """Carrega o Catálogo do ano, clonando do ano anterior na virada e aplicando migrações seguras."""
    df_cat = _carregar_catalogo_cru(ano_str)
    alterou = False

    if df_cat.empty:
        # Na virada de ano (ex: 2027), tenta clonar catálogo e preços de dezembro do ano anterior
        ano_prev = str(int(ano_str) - 1) if ano_str.isdigit() else ""
        if ano_prev and ano_prev in listar_planilhas_compras():
            df_prev = _carregar_catalogo_cru(ano_prev)
            if not df_prev.empty:
                df_cat = df_prev.copy()
                precos_dez = _obter_precos_aba_mes(f"12 {ano_prev}")
                for idx, row in df_cat.iterrows():
                    c = str(row["Codigo"]).strip()
                    if c in precos_dez and precos_dez[c] > 0:
                        df_cat.at[idx, "UltimoPreco"] = precos_dez[c]
                alterou = True
        if df_cat.empty:
            df_cat = _df_catalogo_padrao()
            alterou = True

    # Migração segura: preserva todas as edições manuais de rótulos/unidades do usuário
    # 1. Converte códigos legados #AV... para códigos limpos
    mapa_av = {"#AV27505": "F4", "#AV88033": "#79", "#AV78312": "#80"}
    for idx, row in df_cat.iterrows():
        c = str(row["Codigo"]).strip()
        if c in mapa_av:
            df_cat.at[idx, "Codigo"] = mapa_av[c]
            alterou = True
        setor_norm = normalizar_setor(row["Setor"])
        if setor_norm != row["Setor"]:
            df_cat.at[idx, "Setor"] = setor_norm
            alterou = True

    # 2. Remove antigos extras #E1 e #E2 (substituídos pelo Setor L Bebidas e Afins)
    if df_cat["Codigo"].isin(["#E1", "#E2"]).any():
        df_cat = df_cat[~df_cat["Codigo"].isin(["#E1", "#E2"])].copy()
        alterou = True

    # 3. Garante inclusão dos novos itens estruturais sem alterar itens já existentes
    codigos_existentes = set(df_cat["Codigo"].astype(str).str.strip().tolist())
    novos_itens_obrigatorios = {"F4", "#79", "#80", "#31U", "#26B", "#26C", "#81"}
    novas_linhas = []
    for ord_i, cod, setor, prod, m1, m2, unid, qpad, preco in CATALOGO_INICIAL:
        if cod in novos_itens_obrigatorios and cod not in codigos_existentes:
            novas_linhas.append(
                {
                    "Ordem": len(df_cat) + len(novas_linhas) + 1,
                    "Codigo": cod,
                    "Setor": setor,
                    "Produto": prod,
                    "Marca1": m1,
                    "Marca2": m2,
                    "Unidade": unid,
                    "QtdPadrao": float(qpad),
                    "UltimoPreco": arredondar_moeda(preco, 2),
                    "Ativo": "SIM",
                }
            )
            codigos_existentes.add(cod)
            alterou = True

    if novas_linhas:
        df_cat = pd.concat([df_cat, pd.DataFrame(novas_linhas)], ignore_index=True)

    # Remove duplicidades acidentais mantendo a primeira ocorrência (preservando edições do usuário)
    antes_len = len(df_cat)
    df_cat = df_cat.drop_duplicates(subset=["Codigo"], keep="first").reset_index(drop=True)
    if len(df_cat) != antes_len:
        alterou = True

    # Ordena conforme ordem física dos setores
    ordem_setor = {s: i for i, s in enumerate(SETORES_ORDEM)}
    df_cat["_ord_s"] = df_cat["Setor"].map(lambda s: ordem_setor.get(s, 99))
    df_cat = df_cat.sort_values(by=["_ord_s", "Ordem"], kind="stable").drop(columns=["_ord_s"]).reset_index(drop=True)
    df_cat["Ordem"] = range(1, len(df_cat) + 1)

    if alterou:
        salvar_catalogo(ano_str, df_cat)

    return df_cat


def _enriquecer_df_mes(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Converte colunas numéricas/booleanas para uso interno consistente."""
    df = df_raw.copy()
    for col in COLUNAS_MES:
        if col not in df.columns:
            df[col] = ""
    df["Ordem"] = [int(parse_float(v, i + 1)) for i, v in enumerate(df["Ordem"])]
    df["Codigo"] = df["Codigo"].astype(str).str.strip()
    df["Setor"] = df["Setor"].map(normalizar_setor)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip().replace("", "Unidade")
    df["Obs"] = df["Obs"].astype(str).replace("nan", "")

    df["QtdPadrao_num"] = df["QtdPadrao"].map(lambda v: max(0.05, parse_float(v, 1.0)))
    df["Planejado_bool"] = df["Planejado"].map(parse_bool)
    df["QtdPlanejada_num"] = df["QtdPlanejada"].map(lambda v: max(0.05, parse_float(v, 1.0)))
    df["PrecoUnit_num"] = df["PrecoUnit"].map(lambda v: arredondar_moeda(parse_float(v, 0.0), 2))
    df["Comprado_bool"] = df["Comprado"].map(parse_bool)
    df["QtdComprada_num"] = df["QtdComprada"].map(lambda v: max(0.0, parse_float(v, 0.0)))
    df["PrecoRealUnit_num"] = df["PrecoRealUnit"].map(lambda v: arredondar_moeda(parse_float(v, 0.0), 2))

    df["SubtotalPlanejado_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    df["SubtotalReal_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    return df


def salvar_df_mes(mes_ano_str: str, df_mes: pd.DataFrame):
    """Salva o DataFrame do mês na aba 'MM AAAA Compras'."""
    ano_str = mes_ano_str.split(" ")[-1]
    sh = abrir_planilha_ano(ano_str)
    aba = f"{mes_ano_str} Compras"
    ws = _obter_ou_criar_aba(sh, aba, COLUNAS_MES, linhas=max(len(df_mes) + 30, 140))

    ordem_setor = {s: i for i, s in enumerate(SETORES_ORDEM)}
    df_out = df_mes.copy()
    df_out["_ord_s"] = df_out["Setor"].map(lambda s: ordem_setor.get(s, 99))
    df_out = df_out.sort_values(by=["_ord_s", "Ordem"], kind="stable").drop(columns=["_ord_s"]).reset_index(drop=True)

    linhas = []
    for i, r in df_out.iterrows():
        plan = bool(r["Planejado_bool"])
        comp = bool(r["Comprado_bool"])
        q_plan = round(float(r["QtdPlanejada_num"]), 3)
        p_plan = arredondar_moeda(float(r["PrecoUnit_num"]), 2)
        sub_plan = arredondar_moeda(q_plan * p_plan, 2) if plan else 0.0
        q_comp = round(float(r["QtdComprada_num"]), 3)
        p_real = arredondar_moeda(float(r["PrecoRealUnit_num"]), 2)
        sub_real = arredondar_moeda(q_comp * p_real, 2) if comp else 0.0
        linhas.append(
            [
                i + 1,
                str(r["Codigo"]).strip(),
                normalizar_setor(r["Setor"]),
                str(r["Produto"]).strip(),
                str(r["Marca1"]).strip(),
                str(r["Marca2"]).strip(),
                str(r["Unidade"]).strip() or "Unidade",
                round(float(r["QtdPadrao_num"]), 3),
                "SIM" if plan else "NAO",
                q_plan,
                p_plan,
                sub_plan,
                "SIM" if comp else "NAO",
                q_comp,
                p_real,
                sub_real,
                str(r.get("Obs", "")).strip(),
            ]
        )
    _escrever_tabela_aba(ws, COLUNAS_MES, linhas)


@st.cache_data(ttl=120, show_spinner=False)
def carregar_df_mes(mes_ano_str: str) -> pd.DataFrame:
    """Carrega a aba do mês ativo, sincronizando novos itens do catálogo e herdando preços do mês anterior."""
    ano_str = mes_ano_str.split(" ")[-1]
    sh = abrir_planilha_ano(ano_str)
    df_cat = carregar_catalogo(ano_str)
    aba = f"{mes_ano_str} Compras"

    # Preços do mês imediatamente anterior (cadeia contínua Mês N-1 -> Mês N)
    precos_prev = _obter_precos_aba_mes(mes_anterior_str(mes_ano_str))
    precos_cat = {
        str(r["Codigo"]).strip(): arredondar_moeda(parse_float(r["UltimoPreco"], 0.0), 2)
        for _, r in df_cat.iterrows()
    }

    try:
        ws = _retry_gspread(sh.worksheet, aba)
        dados = _retry_gspread(ws.get_all_values)
    except gspread.WorksheetNotFound:
        dados = []

    alterou = False

    if len(dados) <= 1:
        rows = []
        for i, r in df_cat.iterrows():
            if str(r.get("Ativo", "SIM")).upper() == "NAO":
                continue
            cod = str(r["Codigo"]).strip()
            preco_ref = precos_prev.get(cod) or precos_cat.get(cod) or 0.0
            qpad = float(r["QtdPadrao"])
            rows.append(
                {
                    "Ordem": i + 1,
                    "Codigo": cod,
                    "Setor": r["Setor"],
                    "Produto": r["Produto"],
                    "Marca1": r["Marca1"],
                    "Marca2": r["Marca2"],
                    "Unidade": r["Unidade"],
                    "QtdPadrao": qpad,
                    "Planejado": "NAO",
                    "QtdPlanejada": qpad,
                    "PrecoUnit": preco_ref,
                    "SubtotalPlanejado": 0.0,
                    "Comprado": "NAO",
                    "QtdComprada": qpad,
                    "PrecoRealUnit": preco_ref,
                    "SubtotalReal": 0.0,
                    "Obs": "",
                }
            )
        df = _enriquecer_df_mes(pd.DataFrame(rows, columns=COLUNAS_MES))
        salvar_df_mes(mes_ano_str, df)
        return df

    header = dados[0]
    rows = []
    for r in dados[1:]:
        if not any(str(c).strip() for c in r):
            continue
        padded = r + [""] * max(0, len(header) - len(r))
        rows.append(dict(zip(header, padded)))
    df = _enriquecer_df_mes(pd.DataFrame(rows, columns=COLUNAS_MES))

    # Migração segura de códigos legados e setores antigos
    mapa_av = {"#AV27505": "F4", "#AV88033": "#79", "#AV78312": "#80"}
    for idx, r in df.iterrows():
        c = str(r["Codigo"]).strip()
        if c in mapa_av:
            df.at[idx, "Codigo"] = mapa_av[c]
            alterou = True
        if str(r["Setor"]).strip() != normalizar_setor(r["Setor"]):
            df.at[idx, "Setor"] = normalizar_setor(r["Setor"])
            alterou = True

    # Remove #E1 e #E2 somente se não foram comprados neste mês
    mask_rem_e = df["Codigo"].isin(["#E1", "#E2"]) & (~df["Comprado_bool"])
    if mask_rem_e.any():
        df = df[~mask_rem_e].copy()
        alterou = True

    # Herda preços zerados da cadeia (Mês N-1 -> Catálogo) sem sobrescrever preços já preenchidos
    for idx, r in df.iterrows():
        c = str(r["Codigo"]).strip()
        p_herdado = precos_prev.get(c) or precos_cat.get(c) or 0.0
        if p_herdado > 0:
            if r["PrecoUnit_num"] <= 0:
                df.at[idx, "PrecoUnit_num"] = p_herdado
                if r["Planejado_bool"]:
                    df.at[idx, "SubtotalPlanejado_num"] = arredondar_moeda(r["QtdPlanejada_num"] * p_herdado, 2)
                alterou = True
            if r["PrecoRealUnit_num"] <= 0 and not r["Comprado_bool"]:
                df.at[idx, "PrecoRealUnit_num"] = p_herdado
                alterou = True

    # Adiciona itens do catálogo que ainda não existem nesta aba mensal
    codigos_mes = set(df["Codigo"].tolist())
    novas_rows = []
    for _, r_cat in df_cat.iterrows():
        if str(r_cat.get("Ativo", "SIM")).upper() == "NAO":
            continue
        cod = str(r_cat["Codigo"]).strip()
        if cod and cod not in codigos_mes:
            preco_ref = precos_prev.get(cod) or precos_cat.get(cod) or 0.0
            qpad = float(r_cat["QtdPadrao"])
            novas_rows.append(
                {
                    "Ordem": len(df) + len(novas_rows) + 1,
                    "Codigo": cod,
                    "Setor": r_cat["Setor"],
                    "Produto": r_cat["Produto"],
                    "Marca1": r_cat["Marca1"],
                    "Marca2": r_cat["Marca2"],
                    "Unidade": r_cat["Unidade"],
                    "QtdPadrao": qpad,
                    "Planejado": "NAO",
                    "QtdPlanejada": qpad,
                    "PrecoUnit": preco_ref,
                    "SubtotalPlanejado": 0.0,
                    "Comprado": "NAO",
                    "QtdComprada": qpad,
                    "PrecoRealUnit": preco_ref,
                    "SubtotalReal": 0.0,
                    "Obs": "",
                }
            )
            codigos_mes.add(cod)
            alterou = True

    if novas_rows:
        df_novas = _enriquecer_df_mes(pd.DataFrame(novas_rows, columns=COLUNAS_MES))
        df = pd.concat([df, df_novas], ignore_index=True)

    # Mantém a ordenação pelo circuito
    ordem_setor = {s: i for i, s in enumerate(SETORES_ORDEM)}
    df["_ord_s"] = df["Setor"].map(lambda s: ordem_setor.get(s, 99))
    df = df.sort_values(by=["_ord_s", "Ordem"], kind="stable").drop(columns=["_ord_s"]).reset_index(drop=True)

    if alterou:
        salvar_df_mes(mes_ano_str, df)

    return df


def atualizar_precos_catalogo_de_mes(mes_ano_str: str, df_mes: pd.DataFrame):
    """Atualiza UltimoPreco no Catálogo e propaga preços novos para o mês seguinte (Mês N+1)."""
    ano_str = mes_ano_str.split(" ")[-1]
    df_cat = carregar_catalogo(ano_str).copy()
    precos_novos = {}

    for _, r in df_mes.iterrows():
        cod = str(r["Codigo"]).strip()
        p_real = arredondar_moeda(float(r["PrecoRealUnit_num"]), 2)
        p_plan = arredondar_moeda(float(r["PrecoUnit_num"]), 2)
        if bool(r["Comprado_bool"]) and p_real > 0:
            precos_novos[cod] = p_real
        elif p_real > 0:
            precos_novos[cod] = p_real
        elif p_plan > 0:
            precos_novos[cod] = p_plan

    alterou_cat = False
    codigos_cat = set(df_cat["Codigo"].astype(str).str.strip().tolist())

    for idx, r_c in df_cat.iterrows():
        cod = str(r_c["Codigo"]).strip()
        if cod in precos_novos and precos_novos[cod] > 0:
            if abs(float(r_c["UltimoPreco"]) - precos_novos[cod]) >= 0.005:
                df_cat.at[idx, "UltimoPreco"] = precos_novos[cod]
                alterou_cat = True

    # Inclui no Catálogo eventuais itens extras adicionados neste mês
    novos_cat = []
    for _, r in df_mes.iterrows():
        cod = str(r["Codigo"]).strip()
        if cod and cod not in codigos_cat:
            novos_cat.append(
                {
                    "Ordem": len(df_cat) + len(novos_cat) + 1,
                    "Codigo": cod,
                    "Setor": normalizar_setor(r["Setor"]),
                    "Produto": str(r["Produto"]).strip(),
                    "Marca1": str(r["Marca1"]).strip(),
                    "Marca2": str(r["Marca2"]).strip(),
                    "Unidade": str(r["Unidade"]).strip() or "Unidade",
                    "QtdPadrao": round(float(r["QtdPadrao_num"]), 2),
                    "UltimoPreco": precos_novos.get(cod, 0.0),
                    "Ativo": "SIM",
                }
            )
            codigos_cat.add(cod)
            alterou_cat = True

    if novos_cat:
        df_cat = pd.concat([df_cat, pd.DataFrame(novos_cat)], ignore_index=True)

    if alterou_cat:
        salvar_catalogo(ano_str, df_cat)

    # Propaga automaticamente para o mês seguinte (N+1) se a aba já existir
    prox_mes = mes_seguinte_str(mes_ano_str)
    prox_ano = prox_mes.split(" ")[-1]
    try:
        if prox_ano in listar_planilhas_compras():
            sh_prox = abrir_planilha_ano(prox_ano)
            ws_prox = _retry_gspread(sh_prox.worksheet, f"{prox_mes} Compras")
            dados_p = _retry_gspread(ws_prox.get_all_values)
            if len(dados_p) > 1:
                header_p = dados_p[0]
                rows_p = [
                    dict(zip(header_p, r + [""] * max(0, len(header_p) - len(r))))
                    for r in dados_p[1:]
                    if any(str(c).strip() for c in r)
                ]
                df_prox = _enriquecer_df_mes(pd.DataFrame(rows_p, columns=COLUNAS_MES))
                alterou_prox = False
                for idx, rp in df_prox.iterrows():
                    cod = str(rp["Codigo"]).strip()
                    if not bool(rp["Comprado_bool"]) and cod in precos_novos and precos_novos[cod] > 0:
                        novo_p = precos_novos[cod]
                        if abs(float(rp["PrecoUnit_num"]) - novo_p) >= 0.005:
                            df_prox.at[idx, "PrecoUnit_num"] = novo_p
                            df_prox.at[idx, "PrecoRealUnit_num"] = novo_p
                            if bool(rp["Planejado_bool"]):
                                df_prox.at[idx, "SubtotalPlanejado_num"] = arredondar_moeda(
                                    float(rp["QtdPlanejada_num"]) * novo_p, 2
                                )
                            alterou_prox = True
                if alterou_prox:
                    salvar_df_mes(prox_mes, df_prox)
    except Exception:
        pass


# ==============================================================================
# 6. RESUMO FINANCEIRO, FECHAMENTO E GRUPOS DE SUBSTITUIÇÃO
# ==============================================================================
def fechamento_padrao() -> dict:
    """Retorna estrutura padrão de fechamento financeiro com Farmácia em Dinheiro."""
    return {
        "data_compra": agora_br().strftime("%d/%m/%Y"),
        "desconto_clube": 0.0,
        "pag_farmacia": "Dinheiro",
        "dinheiro": 0.0,
        "bradesco_debito": 0.0,
        "bradesco_credito": 0.0,
        "mp_debito": 0.0,
        "mp_credito": 0.0,
        "nubank_debito": 0.0,
        "nubank_credito": 0.0,
        "transp_ida_pag": "Bradesco - Débito",
        "transp_ida_val": 0.0,
        "transp_volta_pag": "Bradesco - Débito",
        "transp_volta_val": 0.0,
        "obs_resumo": "",
    }


@st.cache_data(ttl=120, show_spinner=False)
def carregar_resumos_ano(ano_str: str) -> pd.DataFrame:
    """Carrega a aba Resumo_Mensal do ano."""
    sh = abrir_planilha_ano(ano_str)
    ws = _obter_ou_criar_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=40)
    dados = _retry_gspread(ws.get_all_values)
    if len(dados) <= 1:
        return pd.DataFrame(columns=COLUNAS_RESUMO)
    header = dados[0]
    rows = []
    for r in dados[1:]:
        if not any(str(c).strip() for c in r):
            continue
        padded = r + [""] * max(0, len(header) - len(r))
        rows.append(dict(zip(header, padded)))
    return pd.DataFrame(rows, columns=COLUNAS_RESUMO)


@st.cache_data(ttl=120, show_spinner=False)
def obter_fechamento_mes(mes_ano_str: str) -> dict:
    """Obtém os dados de fechamento financeiro salvos para o mês ativo."""
    ano_str = mes_ano_str.split(" ")[-1]
    df_res = carregar_resumos_ano(ano_str)
    base = fechamento_padrao()
    if df_res.empty:
        return base
    sub = df_res[df_res["MesAno"].astype(str).str.strip() == mes_ano_str]
    if sub.empty:
        return base
    r = sub.iloc[-1]
    pf = str(r.get("PagFarmacia", "Dinheiro")).strip()
    ti = str(r.get("TranspIdaPag", "Bradesco - Débito")).strip()
    tv = str(r.get("TranspVoltaPag", "Bradesco - Débito")).strip()
    base.update(
        {
            "data_compra": str(r.get("DataCompra", "")).strip() or agora_br().strftime("%d/%m/%Y"),
            "desconto_clube": arredondar_moeda(parse_float(r.get("DescontoClube"), 0.0), 2),
            "pag_farmacia": pf if pf in FORMAS_PAGAMENTO else "Dinheiro",
            "dinheiro": arredondar_moeda(parse_float(r.get("Dinheiro"), 0.0), 2),
            "bradesco_debito": arredondar_moeda(parse_float(r.get("BradescoDebito"), 0.0), 2),
            "bradesco_credito": arredondar_moeda(parse_float(r.get("BradescoCredito"), 0.0), 2),
            "mp_debito": arredondar_moeda(parse_float(r.get("MPDebito"), 0.0), 2),
            "mp_credito": arredondar_moeda(parse_float(r.get("MPCredito"), 0.0), 2),
            "nubank_debito": arredondar_moeda(parse_float(r.get("NubankDebito"), 0.0), 2),
            "nubank_credito": arredondar_moeda(parse_float(r.get("NubankCredito"), 0.0), 2),
            "transp_ida_pag": ti if ti in FORMAS_PAGAMENTO else "Bradesco - Débito",
            "transp_ida_val": arredondar_moeda(parse_float(r.get("TranspIdaVal"), 0.0), 2),
            "transp_volta_pag": tv if tv in FORMAS_PAGAMENTO else "Bradesco - Débito",
            "transp_volta_val": arredondar_moeda(parse_float(r.get("TranspVoltaVal"), 0.0), 2),
            "obs_resumo": str(r.get("ObsResumo", "")).strip(),
        }
    )
    return base


def calcular_totais_mes(df_mes: pd.DataFrame, fech: dict) -> dict:
    """Calcula todos os totais consolidados (Mercado, Farmácia, Transporte e Geral)."""
    mask_farm = df_mes["Setor"] == SETOR_FARMACIA
    df_farm = df_mes[mask_farm]
    df_merc = df_mes[~mask_farm]

    mercado_plan = arredondar_moeda(df_merc["SubtotalPlanejado_num"].sum(), 2)
    farmacia_plan = arredondar_moeda(df_farm["SubtotalPlanejado_num"].sum(), 2)
    mercado_real_bruto = arredondar_moeda(df_merc["SubtotalReal_num"].sum(), 2)
    farmacia_real = arredondar_moeda(df_farm["SubtotalReal_num"].sum(), 2)

    desconto = arredondar_moeda(fech.get("desconto_clube", 0.0), 2)
    mercado_real_liq = arredondar_moeda(max(0.0, mercado_real_bruto - desconto), 2)

    transp_total = arredondar_moeda(
        parse_float(fech.get("transp_ida_val"), 0.0) + parse_float(fech.get("transp_volta_val"), 0.0), 2
    )
    total_geral = arredondar_moeda(mercado_real_liq + farmacia_real + transp_total, 2)

    # Pagamentos informados do mercado (dinheiro + cartões)
    total_pag_mercado = arredondar_moeda(
        parse_float(fech.get("dinheiro"), 0.0)
        + parse_float(fech.get("bradesco_debito"), 0.0)
        + parse_float(fech.get("bradesco_credito"), 0.0)
        + parse_float(fech.get("mp_debito"), 0.0)
        + parse_float(fech.get("mp_credito"), 0.0)
        + parse_float(fech.get("nubank_debito"), 0.0)
        + parse_float(fech.get("nubank_credito"), 0.0),
        2,
    )

    return {
        "mercado_plan": mercado_plan,
        "farmacia_plan": farmacia_plan,
        "mercado_real_bruto": mercado_real_bruto,
        "desconto_clube": desconto,
        "mercado_real_liq": mercado_real_liq,
        "farmacia_real": farmacia_real,
        "transp_total": transp_total,
        "total_geral": total_geral,
        "total_pag_mercado": total_pag_mercado,
        "qtd_plan": int(df_mes["Planejado_bool"].sum()),
        "qtd_comp": int(df_mes["Comprado_bool"].sum()),
    }


def salvar_resumo_mes(mes_ano_str: str, df_mes: pd.DataFrame, fech: dict):
    """Atualiza ou insere a linha do mês na aba Resumo_Mensal."""
    ano_str = mes_ano_str.split(" ")[-1]
    sh = abrir_planilha_ano(ano_str)
    ws = _obter_ou_criar_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=40)
    tot = calcular_totais_mes(df_mes, fech)

    nova_linha = {
        "MesAno": mes_ano_str,
        "DataCompra": fech.get("data_compra", agora_br().strftime("%d/%m/%Y")),
        "TotalMercadoPlan": tot["mercado_plan"],
        "TotalFarmaciaPlan": tot["farmacia_plan"],
        "TotalMercadoRealBruto": tot["mercado_real_bruto"],
        "DescontoClube": tot["desconto_clube"],
        "TotalMercadoRealLiquido": tot["mercado_real_liq"],
        "TotalFarmaciaReal": tot["farmacia_real"],
        "PagFarmacia": fech.get("pag_farmacia", "Dinheiro"),
        "Dinheiro": arredondar_moeda(fech.get("dinheiro", 0.0), 2),
        "BradescoDebito": arredondar_moeda(fech.get("bradesco_debito", 0.0), 2),
        "BradescoCredito": arredondar_moeda(fech.get("bradesco_credito", 0.0), 2),
        "MPDebito": arredondar_moeda(fech.get("mp_debito", 0.0), 2),
        "MPCredito": arredondar_moeda(fech.get("mp_credito", 0.0), 2),
        "NubankDebito": arredondar_moeda(fech.get("nubank_debito", 0.0), 2),
        "NubankCredito": arredondar_moeda(fech.get("nubank_credito", 0.0), 2),
        "TranspIdaPag": fech.get("transp_ida_pag", "Bradesco - Débito"),
        "TranspIdaVal": arredondar_moeda(fech.get("transp_ida_val", 0.0), 2),
        "TranspVoltaPag": fech.get("transp_volta_pag", "Bradesco - Débito"),
        "TranspVoltaVal": arredondar_moeda(fech.get("transp_volta_val", 0.0), 2),
        "TotalGeralPago": tot["total_geral"],
        "ObsResumo": str(fech.get("obs_resumo", "")).strip(),
    }

    dados = _retry_gspread(ws.get_all_values)
    registros = []
    atualizou = False
    if len(dados) > 1:
        header = dados[0]
        for r in dados[1:]:
            if not any(str(c).strip() for c in r):
                continue
            rec = dict(zip(header, r + [""] * max(0, len(header) - len(r))))
            if str(rec.get("MesAno", "")).strip() == mes_ano_str:
                registros.append(nova_linha)
                atualizou = True
            else:
                registros.append({col: rec.get(col, "") for col in COLUNAS_RESUMO})
    if not atualizou:
        registros.append(nova_linha)

    registros.sort(key=lambda x: str(x.get("MesAno", "")))
    linhas = [[rec.get(col, "") for col in COLUNAS_RESUMO] for rec in registros]
    _escrever_tabela_aba(ws, COLUNAS_RESUMO, linhas)


def obter_codigos_mesmo_grupo(codigo: str) -> set:
    """Retorna todos os códigos pertencentes ao mesmo grupo de substituição."""
    c = str(codigo).strip()
    for g in GRUPOS_SUBSTITUICAO:
        if c in g["codigos"]:
            return set(g["codigos"])
    return {c}


def item_atendido_por_grupo(codigo: str, df_mes: pd.DataFrame) -> bool:
    """Retorna True se o item foi comprado diretamente OU atendido por substituto do mesmo grupo."""
    c = str(codigo).strip()
    comprados = set(df_mes[df_mes["Comprado_bool"]]["Codigo"].astype(str).str.strip().tolist())
    if c in comprados:
        return True
    for g in GRUPOS_SUBSTITUICAO:
        if c in g["codigos"]:
            # Qualquer kit/alternativa comprado atende o grupo
            if any(k in comprados for k in g["kits"]):
                return True
            # Se era um kit e comprou todos os individuais
            if c in g["kits"] and g["individuais"] and all(i in comprados for i in g["individuais"]):
                return True
    return False


def obter_status_setores_conferencia(df_mes: pd.DataFrame) -> tuple:
    """
    Calcula o progresso de cada setor na Conferência e identifica o próximo setor da vez.
    Retorna: (dict_status_por_setor, nome_proximo_setor)
    """
    status = {}
    proximo_setor = None
    for setor in SETORES_ORDEM:
        sub = df_mes[df_mes["Setor"] == setor]
        if sub.empty:
            continue
        plan_df = sub[sub["Planejado_bool"]]
        comp_df = sub[sub["Comprado_bool"]]
        total_plan = len(plan_df)
        atendidos = sum(1 for _, r in plan_df.iterrows() if item_atendido_por_grupo(r["Codigo"], df_mes))
        pendentes = max(0, total_plan - atendidos)
        concluido = (total_plan > 0 and pendentes == 0)
        val_real = arredondar_moeda(comp_df["SubtotalReal_num"].sum(), 2)
        status[setor] = {
            "total_plan": total_plan,
            "atendidos": atendidos,
            "comprados_total": len(comp_df),
            "pendentes": pendentes,
            "concluido": concluido,
            "val_real": val_real,
        }
        if proximo_setor is None and pendentes > 0:
            proximo_setor = setor
    return status, proximo_setor


def filtrar_itens_conferencia_setor(df_mes: pd.DataFrame, setor: str, apenas_planejados: bool) -> pd.DataFrame:
    """Retorna os itens visíveis de um setor na Conferência (incluindo alternativas do mesmo grupo)."""
    sub = df_mes[df_mes["Setor"] == setor]
    if not apenas_planejados:
        return sub
    cods_plan = set(df_mes[df_mes["Planejado_bool"]]["Codigo"].astype(str).str.strip().tolist())
    cods_expandidos = set(cods_plan)
    for c in cods_plan:
        cods_expandidos.update(obter_codigos_mesmo_grupo(c))
    mask = sub["Planejado_bool"] | sub["Comprado_bool"] | sub["Codigo"].isin(cods_expandidos)
    return sub[mask]


# ==============================================================================
# 7. GERADOR DO APLICATIVO HTML OFFLINE (AMOLED + LOGO + AUTO-FECHAR + NEON)
# ==============================================================================
def gerar_html_offline(mes_ano_str: str, df_mes: pd.DataFrame, fech: dict) -> str:
    """Gera um arquivo HTML 100% autônomo para uso no celular sem internet no supermercado."""
    itens_json = []
    for _, r in df_mes.iterrows():
        itens_json.append(
            {
                "codigo": str(r["Codigo"]).strip(),
                "setor": str(r["Setor"]).strip(),
                "produto": str(r["Produto"]).strip(),
                "marca1": str(r["Marca1"]).strip(),
                "marca2": str(r["Marca2"]).strip(),
                "unidade": str(r["Unidade"]).strip(),
                "frac": eh_fracionado(r["Unidade"]),
                "qtdPlan": round(float(r["QtdPlanejada_num"]), 3),
                "precoPlan": arredondar_moeda(float(r["PrecoUnit_num"]), 2),
                "planejado": bool(r["Planejado_bool"]),
                "comprado": bool(r["Comprado_bool"]),
                "qtdComp": round(float(r["QtdComprada_num"]), 3),
                "precoReal": arredondar_moeda(float(r["PrecoRealUnit_num"]), 2),
                "obs": str(r.get("Obs", "")).strip(),
                "extra": False,
            }
        )

    payload = {
        "versao": VERSAO_APP,
        "mesAno": mes_ano_str,
        "setores": SETORES_ORDEM,
        "setorFarmacia": SETOR_FARMACIA,
        "formasPagamento": FORMAS_PAGAMENTO,
        "gruposSubst": GRUPOS_SUBSTITUICAO,
        "itens": itens_json,
        "fech": fech,
    }
    payload_str = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    logo_b64 = obter_logo_base64()
    logo_html = (
        f'<div class="logo-wrap"><img src="data:image/png;base64,{logo_b64}" '
        f'width="{TAMANHO_LOGO_OFFLINE_PX}" class="logo-img" alt="By Tiko" /></div>'
        if logo_b64
        else ""
    )
    storage_key = f"compras_offline_v1234_{mes_ano_str.replace(' ', '_')}"

    template = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0" />
<title>__MES_ANO__ Compras Offline (__VERSAO__)</title>
<style>
:root {
  --bg: #000000;
  --card: #070a10;
  --card2: #0b1018;
  --border: #1e293b;
  --text: #f8fafc;
  --muted: #94a3b8;
  --blue: #38bdf8;
  --neon: #00c8ff;
  --green: #22c55e;
  --orange: #f59e0b;
  --red: #ef4444;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 12px 10px 44px 10px;
  background: var(--bg);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  max-width: 720px;
  margin-left: auto;
  margin-right: auto;
}
.logo-wrap { display: flex; justify-content: center; margin: 4px 0 8px 0; }
.logo-img { border-radius: 50%; filter: drop-shadow(0 0 12px rgba(0,200,255,0.55)); }
h1 { font-size: 1.15rem; text-align: center; margin: 2px 0 4px 0; }
.subtitulo { text-align: center; font-size: 0.78rem; color: var(--muted); margin-bottom: 10px; }
.kpis {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  position: sticky;
  top: 0;
  z-index: 50;
  background: rgba(0, 0, 0, 0.96);
  padding: 8px 0;
  border-bottom: 1px solid var(--border);
  margin-bottom: 10px;
}
.kpi {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 7px 6px;
  text-align: center;
}
.kpi-label { font-size: 0.7rem; color: var(--muted); }
.kpi-val { font-size: 0.98rem; font-weight: 800; margin-top: 2px; }
.kpi-val.verde { color: #4ade80; }
.kpi-val.azul { color: #38bdf8; }
.toolbar {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-bottom: 8px;
}
.btn {
  background: var(--card2);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 8px;
  font-size: 0.85rem;
  font-weight: 700;
  cursor: pointer;
  text-align: center;
}
.btn.ativo {
  border-color: var(--neon);
  background: rgba(0, 200, 255, 0.16);
  color: #e0f7ff;
}
.btn.primario { background: #16a34a; border-color: #22c55e; color: #fff; }
.btn.laranja { background: #d97706; border-color: #f59e0b; color: #fff; }
.btn.perigo { background: #1f0a0a; border-color: #7f1d1d; color: #fca5a5; }
details.setor-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  margin-bottom: 9px;
  overflow: hidden;
  transition: border-color 0.25s ease, box-shadow 0.25s ease;
}
details.setor-card.setor-proximo {
  border: 2px solid var(--neon);
  box-shadow: 0 0 16px rgba(0, 200, 255, 0.75), inset 0 0 10px rgba(0, 200, 255, 0.2);
}
details.setor-card.setor-concluido {
  border-color: #14532d;
}
details.setor-card > summary {
  list-style: none;
  padding: 12px 12px;
  font-weight: 700;
  font-size: 0.92rem;
  cursor: pointer;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  background: #080c14;
}
details.setor-card.setor-proximo > summary {
  background: linear-gradient(90deg, rgba(0, 180, 255, 0.22), rgba(0, 24, 48, 0.7));
  color: #e0f7ff;
}
details.setor-card > summary::-webkit-details-marker { display: none; }
.badge-prox {
  background: #00c8ff;
  color: #00101c;
  font-size: 0.68rem;
  font-weight: 900;
  padding: 2px 7px;
  border-radius: 999px;
  white-space: nowrap;
}
.badge-ok {
  background: #14532d;
  color: #86efac;
  font-size: 0.7rem;
  font-weight: 800;
  padding: 2px 7px;
  border-radius: 999px;
  white-space: nowrap;
}
.setor-body { padding: 8px 10px 10px 10px; }
.farm-pag-box {
  background: #050b14;
  border: 1px solid #1e3a5f;
  border-radius: 10px;
  padding: 10px;
  margin-bottom: 10px;
}
.farm-pag-box label { display: block; font-size: 0.8rem; color: #93c5fd; font-weight: 700; margin-bottom: 5px; }
.item-row {
  background: #04060a;
  border: 1px solid #1a2333;
  border-radius: 10px;
  padding: 9px;
  margin-bottom: 8px;
}
.item-row.comprado {
  border-color: #166534;
  background: #031108;
}
.item-row.atendido-sub {
  border-color: #0e4a63;
  opacity: 0.72;
}
.item-top {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 7px;
}
.chk-comp {
  width: 24px;
  height: 24px;
  accent-color: #22c55e;
  margin-top: 2px;
  flex-shrink: 0;
}
.item-info { flex: 1; }
.item-nome { font-weight: 700; font-size: 0.94rem; line-height: 1.25; }
.item-meta { font-size: 0.75rem; color: var(--muted); margin-top: 2px; }
.item-controls {
  display: grid;
  grid-template-columns: 1fr 1fr auto;
  gap: 7px;
  align-items: end;
}
.campo label { display: block; font-size: 0.69rem; color: var(--muted); margin-bottom: 3px; }
input[type="number"], input[type="text"], select {
  width: 100%;
  background: #0b111c;
  color: #f8fafc;
  border: 1px solid #334155;
  border-radius: 8px;
  padding: 8px 9px;
  font-size: 0.95rem;
}
input:focus, select:focus {
  outline: none;
  border-color: var(--neon);
  box-shadow: 0 0 0 2px rgba(0, 200, 255, 0.25);
}
.subtotal-pill {
  font-size: 0.84rem;
  font-weight: 800;
  color: #4ade80;
  padding: 8px 6px;
  min-width: 74px;
  text-align: right;
}
.btn-cancel-plan {
  margin-top: 6px;
  background: transparent;
  color: #fca5a5;
  border: 1px solid #7f1d1d;
  border-radius: 7px;
  padding: 4px 8px;
  font-size: 0.72rem;
  cursor: pointer;
}
.card-box {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px;
  margin-top: 12px;
}
.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
.destaque-dinheiro {
  background: linear-gradient(135deg, #052e16, #021208);
  border: 1px solid #22c55e;
  border-radius: 10px;
  padding: 10px;
  margin: 8px 0;
  font-size: 0.85rem;
  color: #dcfce7;
}
.toast {
  position: fixed;
  bottom: 18px;
  left: 50%;
  transform: translateX(-50%);
  background: #022c22;
  color: #d1fae5;
  border: 1px solid #10b981;
  padding: 10px 16px;
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 700;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.85);
  z-index: 999;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.25s ease;
  max-width: 92vw;
  text-align: center;
}
.toast.show { opacity: 1; }
</style>
</head>
<body>
__LOGO_HTML__
<h1>🛒 Compras Offline — __MES_ANO__</h1>
<div class="subtitulo">Versão __VERSAO__ • 100% Preto AMOLED • Salva automático no celular</div>

<div class="kpis">
  <div class="kpi"><div class="kpi-label">🛒 Mercado Líq.</div><div class="kpi-val verde" id="kpiMerc">R$ 0,00</div></div>
  <div class="kpi"><div class="kpi-label">💊 Farmácia</div><div class="kpi-val azul" id="kpiFarm">R$ 0,00</div></div>
  <div class="kpi"><div class="kpi-label">✅ Progresso</div><div class="kpi-val" id="kpiProg">0/0</div></div>
</div>

<div class="toolbar">
  <button class="btn ativo" id="btnFiltroPlan" onclick="mudarFiltro(true)">🎯 Só Planejados</button>
  <button class="btn" id="btnFiltroTodos" onclick="mudarFiltro(false)">📋 Todos (Preços)</button>
  <button class="btn" onclick="abrirOuFecharTodos(true)">📂 Abrir Todos</button>
  <button class="btn" onclick="abrirOuFecharTodos(false)">📁 Fechar Todos</button>
</div>

<details class="setor-card" id="boxExtra">
  <summary><span>➕ Adicionar Item Extra de Última Hora</span></summary>
  <div class="setor-body">
    <div class="grid-2">
      <div class="campo"><label>Produto</label><input type="text" id="exProd" placeholder="Ex: Manteiga" /></div>
      <div class="campo"><label>Marca / Detalhe</label><input type="text" id="exMarca" placeholder="Ex: Itambé 200g" /></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>Setor</label><select id="exSetor"></select></div>
      <div class="campo"><label>Unidade</label><select id="exUnid"><option>Unidade</option><option>Pacote</option><option>Caixa</option><option>Garrafa</option><option>Vidro</option><option>Kg</option></select></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>Qtd</label><input type="number" id="exQtd" step="0.05" min="0.05" value="1" onfocus="focoLimpo(this)" /></div>
      <div class="campo"><label>Preço Unit. (R$)</label><input type="number" id="exPreco" step="0.01" min="0" value="0.00" onfocus="focoLimpo(this)" /></div>
    </div>
    <button class="btn primario" style="width:100%" onclick="adicionarExtra()">➕ Inserir no Carrinho</button>
  </div>
</details>

<div id="listaSetores"></div>

<details class="setor-card" id="boxFechamento">
  <summary><span>🧾 Fechamento do Caixa, Clube &amp; Transporte</span></summary>
  <div class="setor-body">
    <div class="grid-2">
      <div class="campo"><label>📅 Data da Compra</label><input type="text" id="fData" oninput="atualizarFech()" /></div>
      <div class="campo"><label>🏷️ Desconto Clube (R$)</label><input type="number" id="fClube" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
    </div>
    <div class="destaque-dinheiro" id="resumoDinheiro">💵 Dinheiro em espécie: R$ 0,00</div>
    <div class="grid-2">
      <div class="campo"><label>💵 Dinheiro no Mercado (R$)</label><input type="number" id="fDin" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
      <div class="campo"><label>💊 Pagamento Farmácia</label><select id="fPagFarm" onchange="atualizarFech()"></select></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>Bradesco Débito</label><input type="number" id="fBradD" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
      <div class="campo"><label>Bradesco Crédito</label><input type="number" id="fBradC" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>Mercado Pago Débito</label><input type="number" id="fMpD" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
      <div class="campo"><label>Mercado Pago Crédito</label><input type="number" id="fMpC" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>Nubank Débito</label><input type="number" id="fNuD" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
      <div class="campo"><label>Nubank Crédito</label><input type="number" id="fNuC" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>🚕 Transporte Ida (Pag.)</label><select id="fTiPag" onchange="atualizarFech()"></select></div>
      <div class="campo"><label>🚕 Transporte Ida (R$)</label><input type="number" id="fTiVal" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
    </div>
    <div class="grid-2">
      <div class="campo"><label>🚕 Transporte Volta (Pag.)</label><select id="fTvPag" onchange="atualizarFech()"></select></div>
      <div class="campo"><label>🚕 Transporte Volta (R$)</label><input type="number" id="fTvVal" step="0.01" min="0" onfocus="focoLimpo(this)" oninput="atualizarFech()" /></div>
    </div>
    <div class="campo"><label>📝 Observações</label><input type="text" id="fObs" oninput="atualizarFech()" /></div>
    <div style="margin-top:10px;font-size:0.86rem;line-height:1.5;color:#cbd5e1" id="resumoFinalCaixa"></div>
  </div>
</details>

<div class="card-box">
  <div style="font-weight:700;margin-bottom:8px;">📤 Ao Voltar para Casa (Wi-Fi)</div>
  <div class="toolbar">
    <button class="btn primario" onclick="baixarRetorno()">💾 Baixar Retorno (.json)</button>
    <button class="btn laranja" onclick="copiarRetorno()">📋 Copiar Código</button>
  </div>
  <button class="btn perigo" id="btnReset" style="width:100%;margin-top:4px;" onclick="resetarMemoria()">🗑️ Limpar Rascunho do Celular</button>
</div>

<div class="toast" id="toastBox"></div>

<script>
const DADOS_INICIAIS = __PAYLOAD_JSON__;
const STORAGE_KEY = "__STORAGE_KEY__";
let estado = null;
let apenasPlanejados = true;
let setoresAbertos = {};
let confirmarReset = false;

function mostrarToast(msg) {
  const el = document.getElementById("toastBox");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("show"), 2600);
}

function fmt(v) {
  const n = Number(v || 0);
  return "R$ " + n.toFixed(2).replace(".", ",").replace(/\\B(?=(\\d{3})+(?!\\d))/g, ".");
}

function num(v) {
  const n = parseFloat(String(v || "0").replace(",", "."));
  return isNaN(n) ? 0 : Math.round(n * 1000) / 1000;
}

function moeda(v) {
  return Math.round(num(v) * 100) / 100;
}

function focoLimpo(el) {
  try {
    const val = parseFloat(String(el.value || "0").replace(",", "."));
    if (!isNaN(val) && val === 0) {
      el.value = "";
    } else {
      setTimeout(() => el.select(), 10);
    }
  } catch (e) {}
}

function carregarEstado() {
  try {
    const salvo = localStorage.getItem(STORAGE_KEY);
    if (salvo) {
      const parsed = JSON.parse(salvo);
      if (parsed && Array.isArray(parsed.itens)) {
        estado = parsed;
        return;
      }
    }
  } catch (e) {}
  estado = JSON.parse(JSON.stringify(DADOS_INICIAIS));
}

function salvarEstado() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(estado));
  } catch (e) {}
}

function codigosGrupo(cod) {
  for (const g of estado.gruposSubst) {
    if (g.codigos.includes(cod)) return g.codigos;
  }
  return [cod];
}

function itemAtendido(cod) {
  const comprados = new Set(estado.itens.filter(i => i.comprado).map(i => i.codigo));
  if (comprados.has(cod)) return true;
  for (const g of estado.gruposSubst) {
    if (g.codigos.includes(cod)) {
      if (g.kits.some(k => comprados.has(k))) return true;
      if (g.kits.includes(cod) && g.individuais.length > 0 && g.individuais.every(i => comprados.has(i))) return true;
    }
  }
  return false;
}

function calcularProximoSetor() {
  for (const s of estado.setores) {
    const sub = estado.itens.filter(i => i.setor === s && i.planejado);
    if (sub.some(i => !itemAtendido(i.codigo))) return s;
  }
  return null;
}

function preencherSelects() {
  const exSetor = document.getElementById("exSetor");
  exSetor.innerHTML = estado.setores.map(s => `<option value="${s}">${s}</option>`).join("");
  const optsPag = estado.formasPagamento.map(p => `<option value="${p}">${p}</option>`).join("");
  ["fPagFarm", "fTiPag", "fTvPag"].forEach(id => {
    document.getElementById(id).innerHTML = optsPag;
  });
}

function preencherFechamentoInputs() {
  const f = estado.fech;
  document.getElementById("fData").value = f.data_compra || "";
  document.getElementById("fClube").value = Number(f.desconto_clube || 0).toFixed(2);
  document.getElementById("fDin").value = Number(f.dinheiro || 0).toFixed(2);
  document.getElementById("fPagFarm").value = f.pag_farmacia || "Dinheiro";
  document.getElementById("fBradD").value = Number(f.bradesco_debito || 0).toFixed(2);
  document.getElementById("fBradC").value = Number(f.bradesco_credito || 0).toFixed(2);
  document.getElementById("fMpD").value = Number(f.mp_debito || 0).toFixed(2);
  document.getElementById("fMpC").value = Number(f.mp_credito || 0).toFixed(2);
  document.getElementById("fNuD").value = Number(f.nubank_debito || 0).toFixed(2);
  document.getElementById("fNuC").value = Number(f.nubank_credito || 0).toFixed(2);
  document.getElementById("fTiPag").value = f.transp_ida_pag || "Bradesco - Débito";
  document.getElementById("fTiVal").value = Number(f.transp_ida_val || 0).toFixed(2);
  document.getElementById("fTvPag").value = f.transp_volta_pag || "Bradesco - Débito";
  document.getElementById("fTvVal").value = Number(f.transp_volta_val || 0).toFixed(2);
  document.getElementById("fObs").value = f.obs_resumo || "";
}

function atualizarKPIs() {
  let mercBruto = 0, farm = 0, totPlan = 0, totAtend = 0;
  for (const it of estado.itens) {
    const sub = it.comprado ? moeda(num(it.qtdComp) * moeda(it.precoReal)) : 0;
    if (it.setor === estado.setorFarmacia) farm += sub;
    else mercBruto += sub;
    if (it.planejado) {
      totPlan++;
      if (itemAtendido(it.codigo)) totAtend++;
    }
  }
  const desc = moeda(estado.fech.desconto_clube);
  const mercLiq = Math.max(0, moeda(mercBruto - desc));
  const transp = moeda(num(estado.fech.transp_ida_val) + num(estado.fech.transp_volta_val));
  const geral = moeda(mercLiq + farm + transp);

  document.getElementById("kpiMerc").textContent = fmt(mercLiq);
  document.getElementById("kpiFarm").textContent = fmt(farm);
  document.getElementById("kpiProg").textContent = `${totAtend}/${totPlan}`;

  const din = moeda(estado.fech.dinheiro);
  const saldoCartao = Math.max(0, moeda(mercLiq - din));
  const troco = Math.max(0, moeda(din - mercLiq));
  document.getElementById("resumoDinheiro").innerHTML =
    `<strong>💵 1º Pagamento (Dinheiro):</strong> ${fmt(din)}<br>` +
    (troco > 0
      ? `🪙 Troco previsto no caixa: <strong>${fmt(troco)}</strong>`
      : `💳 Saldo restante p/ cartões: <strong>${fmt(saldoCartao)}</strong>`);

  document.getElementById("resumoFinalCaixa").innerHTML =
    `Mercado Bruto: <strong>${fmt(mercBruto)}</strong> − Clube: <strong>${fmt(desc)}</strong> = <strong>${fmt(mercLiq)}</strong><br>` +
    `Farmácia (${estado.fech.pag_farmacia}): <strong>${fmt(farm)}</strong> • Transporte: <strong>${fmt(transp)}</strong><br>` +
    `<span style="color:#4ade80;font-size:0.98rem">TOTAL GERAL: <strong>${fmt(geral)}</strong></span>`;
}

function atualizarFech() {
  const f = estado.fech;
  f.data_compra = document.getElementById("fData").value;
  f.desconto_clube = moeda(document.getElementById("fClube").value);
  f.dinheiro = moeda(document.getElementById("fDin").value);
  f.pag_farmacia = document.getElementById("fPagFarm").value;
  f.bradesco_debito = moeda(document.getElementById("fBradD").value);
  f.bradesco_credito = moeda(document.getElementById("fBradC").value);
  f.mp_debito = moeda(document.getElementById("fMpD").value);
  f.mp_credito = moeda(document.getElementById("fMpC").value);
  f.nubank_debito = moeda(document.getElementById("fNuD").value);
  f.nubank_credito = moeda(document.getElementById("fNuC").value);
  f.transp_ida_pag = document.getElementById("fTiPag").value;
  f.transp_ida_val = moeda(document.getElementById("fTiVal").value);
  f.transp_volta_pag = document.getElementById("fTvPag").value;
  f.transp_volta_val = moeda(document.getElementById("fTvVal").value);
  f.obs_resumo = document.getElementById("fObs").value;
  const selInline = document.getElementById("selPagFarmInline");
  if (selInline && selInline.value !== f.pag_farmacia) selInline.value = f.pag_farmacia;
  salvarEstado();
  atualizarKPIs();
}

function mudarPagFarmInline(val) {
  estado.fech.pag_farmacia = val;
  document.getElementById("fPagFarm").value = val;
  salvarEstado();
  atualizarKPIs();
}

function renderizarSetores() {
  const cont = document.getElementById("listaSetores");
  const proxSetor = calcularProximoSetor();
  const codsPlan = new Set(estado.itens.filter(i => i.planejado).map(i => i.codigo));
  const codsExp = new Set(codsPlan);
  codsPlan.forEach(c => codigosGrupo(c).forEach(x => codsExp.add(x)));

  let html = "";
  estado.setores.forEach((setor, sIdx) => {
    const todosDoSetor = estado.itens.map((it, idx) => ({ it, idx })).filter(o => o.it.setor === setor);
    const visiveis = apenasPlanejados
      ? todosDoSetor.filter(o => o.it.planejado || o.it.comprado || codsExp.has(o.it.codigo))
      : todosDoSetor;
    if (visiveis.length === 0) return;

    const planSetor = todosDoSetor.filter(o => o.it.planejado);
    const atendSetor = planSetor.filter(o => itemAtendido(o.it.codigo)).length;
    const concluido = planSetor.length > 0 && atendSetor === planSetor.length;
    const ehProx = setor === proxSetor;
    const valSetor = todosDoSetor.reduce((acc, o) => acc + (o.it.comprado ? moeda(num(o.it.qtdComp) * moeda(o.it.precoReal)) : 0), 0);

    const classes = ["setor-card"];
    if (ehProx) classes.push("setor-proximo");
    else if (concluido) classes.push("setor-concluido");
    const openAttr = setoresAbertos[setor] ? " open" : "";

    let badge = "";
    if (ehProx) badge = `<span class="badge-prox">⚡ PRÓXIMO</span>`;
    else if (concluido) badge = `<span class="badge-ok">✅ FEITO</span>`;

    let extraFarm = "";
    if (setor === estado.setorFarmacia) {
      const opts = estado.formasPagamento.map(p => `<option value="${p}" ${p === estado.fech.pag_farmacia ? "selected" : ""}>${p}</option>`).join("");
      extraFarm = `<div class="farm-pag-box"><label>💊 Forma de Pagamento da Farmácia:</label><select id="selPagFarmInline" onchange="mudarPagFarmInline(this.value)">${opts}</select></div>`;
    }

    let itensHtml = "";
    visiveis.forEach(({ it, idx }) => {
      const sub = it.comprado ? moeda(num(it.qtdComp) * moeda(it.precoReal)) : 0;
      const atendidoPorOutro = !it.comprado && it.planejado && itemAtendido(it.codigo);
      const cls = ["item-row"];
      if (it.comprado) cls.push("comprado");
      else if (atendidoPorOutro) cls.push("atendido-sub");
      const marcas = [it.marca1, it.marca2].filter(x => x && x !== "--").join(" • ");
      const stepQ = it.frac ? "0.05" : "1";
      const valQ = it.frac ? Number(it.qtdComp || 0).toFixed(2) : Math.round(Number(it.qtdComp || 1));
      const btnCancel = (it.planejado && !it.comprado)
        ? `<button class="btn-cancel-plan" onclick="cancelarPlan(${idx})">🚫 Cancelar Plan.</button>`
        : "";
      const tagSub = atendidoPorOutro ? `<span style="color:#38bdf8;font-size:0.72rem;font-weight:700"> • 🔄 Atendido por substituto</span>` : "";

      itensHtml += `
      <div class="${cls.join(" ")}" id="item_${idx}">
        <div class="item-top">
          <input type="checkbox" class="chk-comp" ${it.comprado ? "checked" : ""} onchange="toggleComprado(${idx}, this.checked)" />
          <div class="item-info">
            <div class="item-nome">${it.produto}${tagSub}</div>
            <div class="item-meta">${it.codigo} • ${marcas || "Sem marca"} (${it.unidade})${it.planejado ? " • Plan: " + it.qtdPlan : ""}</div>
            ${btnCancel}
          </div>
        </div>
        <div class="item-controls">
          <div class="campo">
            <label>${it.frac ? "Peso (Kg)" : "Qtd (" + it.unidade + ")"}</label>
            <input type="number" step="${stepQ}" min="0" value="${valQ}" onfocus="focoLimpo(this)" oninput="editarItem(${idx}, 'qtd', this.value)" />
          </div>
          <div class="campo">
            <label>Preço Unit. (R$)</label>
            <input type="number" step="0.01" min="0" value="${Number(it.precoReal || 0).toFixed(2)}" onfocus="focoLimpo(this)" oninput="editarItem(${idx}, 'preco', this.value)" />
          </div>
          <div class="subtotal-pill" id="sub_${idx}">${fmt(sub)}</div>
        </div>
      </div>`;
    });

    html += `
    <details class="${classes.join(" ")}" data-setor="${sIdx}"${openAttr} ontoggle="onToggleSetor(${sIdx}, this.open)">
      <summary>
        <span>${setor} (${atendSetor}/${planSetor.length} • ${fmt(valSetor)})</span>
        ${badge}
      </summary>
      <div class="setor-body">${extraFarm}${itensHtml}</div>
    </details>`;
  });

  cont.innerHTML = html || `<div class="card-box" style="text-align:center;color:#94a3b8">Nenhum item planejado para exibir. Toque em "📋 Todos (Preços)" para ver toda a lista.</div>`;
  atualizarKPIs();
}

function onToggleSetor(sIdx, aberto) {
  setoresAbertos[estado.setores[sIdx]] = aberto;
}

function toggleComprado(idx, checked) {
  const it = estado.itens[idx];
  const setor = it.setor;
  const planSetor = estado.itens.filter(x => x.setor === setor && x.planejado);
  const tinhaPendAntes = planSetor.some(x => !itemAtendido(x.codigo));

  it.comprado = checked;
  if (checked && num(it.qtdComp) <= 0) it.qtdComp = it.qtdPlan || 1;
  salvarEstado();

  const temPendAgora = planSetor.some(x => !itemAtendido(x.codigo));
  if (checked && tinhaPendAntes && !temPendAgora && planSetor.length > 0) {
    setoresAbertos[setor] = false;
    mostrarToast(`✅ ${setor.split(":")[0]} concluído! Próximo setor destacado.`);
  }
  renderizarSetores();
}

function editarItem(idx, campo, valor) {
  const it = estado.itens[idx];
  if (campo === "qtd") it.qtdComp = num(valor);
  else it.precoReal = moeda(valor);
  const sub = it.comprado ? moeda(num(it.qtdComp) * moeda(it.precoReal)) : 0;
  const subEl = document.getElementById("sub_" + idx);
  if (subEl) subEl.textContent = fmt(sub);
  salvarEstado();
  atualizarKPIs();
}

function cancelarPlan(idx) {
  const it = estado.itens[idx];
  const setor = it.setor;
  it.planejado = false;
  salvarEstado();
  const planRest = estado.itens.filter(x => x.setor === setor && x.planejado);
  if (planRest.length === 0 || planRest.every(x => itemAtendido(x.codigo))) {
    setoresAbertos[setor] = false;
  }
  mostrarToast(`🚫 "${it.produto}" removido do planejamento.`);
  renderizarSetores();
}

function adicionarExtra() {
  const prod = document.getElementById("exProd").value.trim();
  if (!prod) { mostrarToast("Digite o nome do produto."); return; }
  const marca = document.getElementById("exMarca").value.trim();
  const setor = document.getElementById("exSetor").value;
  const unid = document.getElementById("exUnid").value;
  const qtd = Math.max(0.05, num(document.getElementById("exQtd").value) || 1);
  const preco = moeda(document.getElementById("exPreco").value);

  const codTemp = "EX" + Math.floor(1000 + Math.random() * 9000);
  estado.itens.push({
    codigo: codTemp,
    setor: setor,
    produto: prod,
    marca1: marca,
    marca2: "",
    unidade: unid,
    frac: unid.toLowerCase() === "kg",
    qtdPlan: qtd,
    precoPlan: preco,
    planejado: true,
    comprado: true,
    qtdComp: qtd,
    precoReal: preco,
    obs: "Extra Offline",
    extra: true,
  });
  document.getElementById("exProd").value = "";
  document.getElementById("exMarca").value = "";
  document.getElementById("exQtd").value = "1";
  document.getElementById("exPreco").value = "0.00";
  document.getElementById("boxExtra").open = false;
  salvarEstado();
  mostrarToast(`✅ "${prod}" adicionado ao carrinho!`);
  renderizarSetores();
}

function mudarFiltro(soPlan) {
  apenasPlanejados = soPlan;
  document.getElementById("btnFiltroPlan").classList.toggle("ativo", soPlan);
  document.getElementById("btnFiltroTodos").classList.toggle("ativo", !soPlan);
  renderizarSetores();
}

function abrirOuFecharTodos(abrir) {
  estado.setores.forEach(s => { setoresAbertos[s] = abrir; });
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

function baixarRetorno() {
  const blob = new Blob([montarRetornoJson()], { type: "application/json;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${estado.mesAno} Compras Retorno.json`;
  a.click();
  mostrarToast("💾 Arquivo de retorno baixado!");
}

async function copiarRetorno() {
  const txt = montarRetornoJson();
  try {
    await navigator.clipboard.writeText(txt);
    mostrarToast("📋 Código de retorno copiado!");
  } catch (e) {
    const ta = document.createElement("textarea");
    ta.value = txt;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
    mostrarToast("📋 Código de retorno copiado!");
  }
}

function resetarMemoria() {
  const btn = document.getElementById("btnReset");
  if (!confirmarReset) {
    confirmarReset = true;
    btn.textContent = "⚠️ Toque novamente para confirmar limpeza";
    setTimeout(() => {
      confirmarReset = false;
      btn.textContent = "🗑️ Limpar Rascunho do Celular";
    }, 4500);
    return;
  }
  localStorage.removeItem(STORAGE_KEY);
  estado = JSON.parse(JSON.stringify(DADOS_INICIAIS));
  setoresAbertos = {};
  confirmarReset = false;
  btn.textContent = "🗑️ Limpar Rascunho do Celular";
  preencherFechamentoInputs();
  renderizarSetores();
  mostrarToast("🔄 Rascunho restaurado para a lista original.");
}

carregarEstado();
preencherSelects();
preencherFechamentoInputs();
renderizarSetores();
</script>
</body>
</html>
"""
    return (
        template.replace("__MES_ANO__", mes_ano_str)
        .replace("__VERSAO__", VERSAO_APP)
        .replace("__LOGO_HTML__", logo_html)
        .replace("__PAYLOAD_JSON__", payload_str)
        .replace("__STORAGE_KEY__", storage_key)
    )


def sincronizar_retorno_offline(dados_json: dict) -> str:
    """Sincroniza os dados retornados do HTML Offline com a planilha do Google Drive."""
    mes_sinc = str(dados_json.get("mesAno", "")).strip()
    if not re.match(r"^\d{2}\s+\d{4}$", mes_sinc):
        raise ValueError("Mês/Ano inválido no arquivo de retorno.")
    ano_sinc = mes_sinc.split(" ")[-1]

    df_atual = carregar_df_mes(mes_sinc).copy()
    df_cat = carregar_catalogo(ano_sinc).copy()
    fech_atual = obter_fechamento_mes(mes_sinc)

    itens_ret = dados_json.get("itens", [])
    mapa_idx = {str(r["Codigo"]).strip(): idx for idx, r in df_atual.iterrows()}
    novos_extras = []

    for it in itens_ret:
        cod = str(it.get("codigo", "")).strip()
        if cod in mapa_idx:
            idx = mapa_idx[cod]
            df_atual.at[idx, "Planejado_bool"] = bool(it.get("planejado", df_atual.at[idx, "Planejado_bool"]))
            df_atual.at[idx, "Comprado_bool"] = bool(it.get("comprado", False))
            df_atual.at[idx, "QtdComprada_num"] = max(0.0, parse_float(it.get("qtdComp"), df_atual.at[idx, "QtdPlanejada_num"]))
            p_real = arredondar_moeda(parse_float(it.get("precoReal"), 0.0), 2)
            if p_real > 0:
                df_atual.at[idx, "PrecoRealUnit_num"] = p_real
                # Protege PrecoUnit original se já estava preenchido
                if float(df_atual.at[idx, "PrecoUnit_num"]) <= 0:
                    df_atual.at[idx, "PrecoUnit_num"] = p_real
            obs = str(it.get("obs", "")).strip()
            if obs:
                df_atual.at[idx, "Obs"] = obs
        elif it.get("extra") or cod.startswith("EX") or cod.startswith("#AV"):
            setor_ex = normalizar_setor(it.get("setor", SETOR_L))
            cod_limpo = gerar_proximo_codigo(df_cat, setor_ex)
            q_ex = max(0.05, parse_float(it.get("qtdComp"), 1.0))
            p_ex = arredondar_moeda(parse_float(it.get("precoReal"), 0.0), 2)
            df_cat = pd.concat(
                [
                    df_cat,
                    pd.DataFrame(
                        [
                            {
                                "Ordem": len(df_cat) + 1,
                                "Codigo": cod_limpo,
                                "Setor": setor_ex,
                                "Produto": str(it.get("produto", "Extra")).strip(),
                                "Marca1": str(it.get("marca1", "")).strip(),
                                "Marca2": str(it.get("marca2", "")).strip(),
                                "Unidade": str(it.get("unidade", "Unidade")).strip() or "Unidade",
                                "QtdPadrao": q_ex,
                                "UltimoPreco": p_ex,
                                "Ativo": "SIM",
                            }
                        ]
                    ),
                ],
                ignore_index=True,
            )
            novos_extras.append(
                {
                    "Ordem": len(df_atual) + len(novos_extras) + 1,
                    "Codigo": cod_limpo,
                    "Setor": setor_ex,
                    "Produto": str(it.get("produto", "Extra")).strip(),
                    "Marca1": str(it.get("marca1", "")).strip(),
                    "Marca2": str(it.get("marca2", "")).strip(),
                    "Unidade": str(it.get("unidade", "Unidade")).strip() or "Unidade",
                    "QtdPadrao": q_ex,
                    "Planejado": "SIM" if it.get("planejado", True) else "NAO",
                    "QtdPlanejada": q_ex,
                    "PrecoUnit": p_ex,
                    "SubtotalPlanejado": arredondar_moeda(q_ex * p_ex, 2),
                    "Comprado": "SIM" if it.get("comprado", True) else "NAO",
                    "QtdComprada": q_ex,
                    "PrecoRealUnit": p_ex,
                    "SubtotalReal": arredondar_moeda(q_ex * p_ex, 2) if it.get("comprado", True) else 0.0,
                    "Obs": str(it.get("obs", "Extra Offline")).strip(),
                }
            )

    if novos_extras:
        df_ex = _enriquecer_df_mes(pd.DataFrame(novos_extras, columns=COLUNAS_MES))
        df_atual = pd.concat([df_atual, df_ex], ignore_index=True)
        salvar_catalogo(ano_sinc, df_cat)

    df_atual["SubtotalPlanejado_num"] = df_atual.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    df_atual["SubtotalReal_num"] = df_atual.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )

    fech_ret = dados_json.get("fech", {})
    if isinstance(fech_ret, dict):
        for k in fech_atual.keys():
            if k in fech_ret:
                fech_atual[k] = fech_ret[k]

    salvar_df_mes(mes_sinc, df_atual)
    atualizar_precos_catalogo_de_mes(mes_sinc, df_atual)
    salvar_resumo_mes(mes_sinc, df_atual, fech_atual)
    limpar_cache_dados()
    return mes_sinc


def renderizar_gaveta_offline(mes_ano_str: str, df_mes: pd.DataFrame, fech_mes: dict, prefixo: str):
    """Renderiza a gaveta do Modo Offline (Download do HTML + Upload/Cola do Retorno)."""
    with st.expander("📴 Modo Offline (Usar no Mercado sem Internet e Sincronizar no Wi-Fi)", expanded=False):
        tab_dl, tab_up = st.tabs(["📲 1. Antes de Sair (Baixar HTML)", "📤 2. Na Volta no Wi-Fi (Sincronizar)"])
        with tab_dl:
            st.caption(
                "Baixe este arquivo no celular (abra com o Google Chrome no mercado). "
                "Ele funciona 100% sem internet, em Preto AMOLED, com auto-fechar e brilho neon azul."
            )
            html_bytes = gerar_html_offline(mes_ano_str, df_mes, fech_mes).encode("utf-8")
            st.download_button(
                label=f"📲 Baixar Aplicativo Offline ({mes_ano_str} Compras.html)",
                data=html_bytes,
                file_name=f"{mes_ano_str} Compras.html",
                mime="text/html",
                use_container_width=True,
                key=f"dl_offline_{prefixo}_{mes_ano_str}",
            )
        with tab_up:
            st.caption("Envie o arquivo `.json` de retorno OU cole o código copiado no botão laranja.")
            arq_up = st.file_uploader(
                "Enviar arquivo Retorno (.json):",
                type=["json"],
                key=f"up_json_{prefixo}_{mes_ano_str}",
            )
            txt_colado = st.text_area(
                "Ou cole aqui o Código de Retorno:",
                height=100,
                key=f"txt_json_{prefixo}_{mes_ano_str}",
            )
            if st.button(
                "🚀 Sincronizar Compra Offline com a Planilha",
                type="primary",
                use_container_width=True,
                key=f"btn_sinc_{prefixo}_{mes_ano_str}",
            ):
                try:
                    if arq_up is not None:
                        dados_ret = json.loads(arq_up.read().decode("utf-8"))
                    elif txt_colado.strip():
                        dados_ret = json.loads(txt_colado.strip())
                    else:
                        st.warning("Envie o arquivo .json ou cole o código de retorno antes de sincronizar.")
                        return
                    with st.spinner("Sincronizando compra offline com o Google Drive..."):
                        mes_sinc = sincronizar_retorno_offline(dados_ret)
                    st.session_state["msg_global"] = (
                        f"✅ Compra offline de **{mes_sinc}** sincronizada com sucesso no Google Drive!"
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Não foi possível ler os dados de retorno: {e}")


# ==============================================================================
# 8. BARRA LATERAL, LOGO NO TOPO E CARREGAMENTO DO MÊS ATIVO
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
        for k_d in ("conf_draft_mes", "conf_draft_df", "conf_draft_fech", "conf_dirty", "conf_open_map"):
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
# 9. GUIA 1: PLANEJAMENTO EM CASA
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
            idx_pf_p = (
                FORMAS_PAGAMENTO.index(fech_mes["pag_farmacia"])
                if fech_mes["pag_farmacia"] in FORMAS_PAGAMENTO
                else 0
            )
            pl_pfarm = st.selectbox("💊 Pagamento previsto da Farmácia:", FORMAS_PAGAMENTO, index=idx_pf_p)
            c_ti1, c_ti2 = st.columns(2)
            idx_ti_p = (
                FORMAS_PAGAMENTO.index(fech_mes["transp_ida_pag"])
                if fech_mes["transp_ida_pag"] in FORMAS_PAGAMENTO
                else 1
            )
            pl_ti_pag = c_ti1.selectbox("🚕 Transporte Ida (Pag.):", FORMAS_PAGAMENTO, index=idx_ti_p)
            pl_ti_val = c_ti2.number_input(
                "🚕 Transporte Ida (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_mes["transp_ida_val"]), 2),
                format="%.2f",
            )
            c_tv1, c_tv2 = st.columns(2)
            idx_tv_p = (
                FORMAS_PAGAMENTO.index(fech_mes["transp_volta_pag"])
                if fech_mes["transp_volta_pag"] in FORMAS_PAGAMENTO
                else 1
            )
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
                fech_novo.update(
                    {
                        "data_compra": pl_data.strip() or agora_br().strftime("%d/%m/%Y"),
                        "dinheiro": arredondar_moeda(pl_din, 2),
                        "pag_farmacia": pl_pfarm,
                        "transp_ida_pag": pl_ti_pag,
                        "transp_ida_val": arredondar_moeda(pl_ti_val, 2),
                        "transp_volta_pag": pl_tv_pag,
                        "transp_volta_val": arredondar_moeda(pl_tv_val, 2),
                    }
                )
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
                lambda row: arredondar_moeda(row["QtdPlanejada_num"] * row["PrecoUnit_num"], 2)
                if row["Planejado_bool"]
                else 0.0,
                axis=1,
            )
            df_upd["SubtotalReal_num"] = df_upd.apply(
                lambda row: arredondar_moeda(row["QtdComprada_num"] * row["PrecoRealUnit_num"], 2)
                if row["Comprado_bool"]
                else 0.0,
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
# 10. GUIA 2: CONFERÊNCIA (MERCADO) — INTERATIVA COM AUTO-FECHAR E FOCO NEON AZUL
# ==============================================================================
elif pagina == "2. ✅ Conferência (Mercado)":
    st.markdown(f"### ✅ Conferência no Mercado — `{mes_ano_str}`")

    # Inicializa rascunho interativo em memória para o mês ativo
    if st.session_state.get("conf_draft_mes") != mes_ano_str or "conf_draft_df" not in st.session_state:
        st.session_state["conf_draft_mes"] = mes_ano_str
        st.session_state["conf_draft_df"] = df_mes.copy()
        st.session_state["conf_draft_fech"] = dict(fech_mes)
        st.session_state["conf_dirty"] = False
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}

    df_conf = st.session_state["conf_draft_df"]
    fech_conf = st.session_state["conf_draft_fech"]
    if "conf_open_map" not in st.session_state:
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}

    def salvar_tudo_conferencia():
        with st.spinner("Gravando conferência, preços e fechamento no Google Drive..."):
            df_salvar = st.session_state["conf_draft_df"].copy()
            fech_salvar = dict(st.session_state["conf_draft_fech"])
            salvar_df_mes(mes_ano_str, df_salvar)
            atualizar_precos_catalogo_de_mes(mes_ano_str, df_salvar)
            salvar_resumo_mes(mes_ano_str, df_salvar, fech_salvar)
            limpar_cache_dados()
        st.session_state["msg_global"] = f"✅ Conferência e fechamento de **{mes_ano_str}** salvos com sucesso!"
        st.rerun()

    def on_change_item_conf(idx_r: int, setor: str, key_chk: str, key_q: str, key_p: str):
        df_c = st.session_state["conf_draft_df"]
        status_antes, _ = obter_status_setores_conferencia(df_c)
        tinha_pend = status_antes.get(setor, {}).get("pendentes", 0) > 0

        novo_comp = bool(st.session_state.get(key_chk, False))
        nova_q = float(st.session_state.get(key_q, df_c.at[idx_r, "QtdComprada_num"]))
        novo_p = arredondar_moeda(float(st.session_state.get(key_p, df_c.at[idx_r, "PrecoRealUnit_num"])), 2)

        df_c.at[idx_r, "Comprado_bool"] = novo_comp
        df_c.at[idx_r, "QtdComprada_num"] = nova_q
        df_c.at[idx_r, "PrecoRealUnit_num"] = novo_p
        df_c.at[idx_r, "SubtotalReal_num"] = arredondar_moeda(nova_q * novo_p, 2) if novo_comp else 0.0
        st.session_state["conf_dirty"] = True

        status_depois, prox_depois = obter_status_setores_conferencia(df_c)
        agora_concluido = status_depois.get(setor, {}).get("concluido", False)
        if novo_comp and tinha_pend and agora_concluido:
            st.session_state["conf_open_map"][setor] = False
            msg_prox = f" Próximo: {prox_depois.split(':')[0]}" if prox_depois else " Todos os setores concluídos!"
            st.toast(f"✅ {setor.split(':')[0]} concluído!{msg_prox}", icon="⚡")

    def on_change_pag_farm_inline():
        st.session_state["conf_draft_fech"]["pag_farmacia"] = st.session_state[f"conf_pag_farm_inline_{mes_ano_str}"]
        st.session_state["conf_dirty"] = True

    tot_conf = calcular_totais_mes(df_conf, fech_conf)
    status_setores, proximo_setor = obter_status_setores_conferencia(df_conf)
    tot_atend = sum(v["atendidos"] for v in status_setores.values())
    tot_plan_conf = sum(v["total_plan"] for v in status_setores.values())

    k1, k2, k3 = st.columns(3)
    k1.metric("🛒 Mercado Líquido", formatar_reais(tot_conf["mercado_real_liq"]))
    k2.metric("💊 Farmácia", formatar_reais(tot_conf["farmacia_real"]))
    k3.metric("✅ Progresso", f"{tot_atend}/{tot_plan_conf}")

    if st.session_state.get("conf_dirty"):
        c_av, c_bt = st.columns([3.2, 1.3])
        c_av.markdown(
            "<div class='card-aviso-dirty'>⚡ Há alterações em andamento na memória. "
            "Continue marcando e clique em <strong>Salvar Agora</strong> quando finalizar.</div>",
            unsafe_allow_html=True,
        )
        if c_bt.button("💾 Salvar Agora", type="primary", use_container_width=True, key="btn_salvar_topo_conf"):
            salvar_tudo_conferencia()

    renderizar_gaveta_offline(mes_ano_str, df_conf, fech_conf, "conf")

    # Adição rápida de item extra durante a compra
    with st.expander("➕ Adicionar Item Extra de Última Hora", expanded=False):
        with st.form("form_extra_conf", clear_on_submit=True):
            ce1, ce2 = st.columns(2)
            ex_prod = ce1.text_input("Nome do Produto:")
            ex_marca = ce2.text_input("Marca / Detalhe:")
            ce3, ce4 = st.columns(2)
            ex_setor = ce3.selectbox("Setor:", SETORES_ORDEM, index=len(SETORES_ORDEM) - 1)
            ex_unid = ce4.selectbox("Unidade:", ["Unidade", "Pacote", "Caixa", "Garrafa", "Vidro", "Kg"])
            ce5, ce6 = st.columns(2)
            ex_qtd = ce5.number_input("Qtd:", min_value=0.05, step=0.05, value=1.0, format="%.2f")
            ex_preco = ce6.number_input("Preço Unit. (R$):", min_value=0.0, step=0.01, value=0.0, format="%.2f")
            if st.form_submit_button("➕ Inserir Extra no Carrinho", use_container_width=True):
                if not ex_prod.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    df_cat_tmp = carregar_catalogo(ano_str)
                    cod_novo = gerar_proximo_codigo(
                        pd.concat([df_cat_tmp[["Codigo"]], df_conf[["Codigo"]]], ignore_index=True),
                        ex_setor,
                    )
                    nova_linha = _enriquecer_df_mes(
                        pd.DataFrame(
                            [
                                {
                                    "Ordem": len(df_conf) + 1,
                                    "Codigo": cod_novo,
                                    "Setor": ex_setor,
                                    "Produto": ex_prod.strip(),
                                    "Marca1": ex_marca.strip(),
                                    "Marca2": "",
                                    "Unidade": ex_unid,
                                    "QtdPadrao": float(ex_qtd),
                                    "Planejado": "SIM",
                                    "QtdPlanejada": float(ex_qtd),
                                    "PrecoUnit": arredondar_moeda(ex_preco, 2),
                                    "SubtotalPlanejado": arredondar_moeda(ex_qtd * ex_preco, 2),
                                    "Comprado": "SIM",
                                    "QtdComprada": float(ex_qtd),
                                    "PrecoRealUnit": arredondar_moeda(ex_preco, 2),
                                    "SubtotalReal": arredondar_moeda(ex_qtd * ex_preco, 2),
                                    "Obs": "Extra",
                                }
                            ],
                            columns=COLUNAS_MES,
                        )
                    )
                    st.session_state["conf_draft_df"] = pd.concat([df_conf, nova_linha], ignore_index=True)
                    st.session_state["conf_dirty"] = True
                    st.toast(f"✅ {ex_prod.strip()} ({cod_novo}) inserido!", icon="🛒")
                    st.rerun()

    # Filtros e controles de abrir/fechar setores
    apenas_plan_conf = st.toggle(
        "🎯 Mostrar apenas itens planejados (e alternativas de troca automática)",
        value=True,
        key="toggle_apenas_plan_conf",
    )
    cc_b1, cc_b2 = st.columns(2)
    if cc_b1.button("📂 Abrir Todos os Setores", use_container_width=True, key="btn_abrir_todos_conf"):
        st.session_state["conf_open_map"] = {s: True for s in SETORES_ORDEM}
        st.rerun()
    if cc_b2.button("📁 Fechar Todos os Setores", use_container_width=True, key="btn_fechar_todos_conf"):
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}
        st.rerun()

    # Lista de setores com destaque neon azul no próximo setor da vez
    for setor in SETORES_ORDEM:
        sub_vis = filtrar_itens_conferencia_setor(df_conf, setor, apenas_plan_conf)
        if sub_vis.empty:
            continue
        st_s = status_setores.get(setor, {"atendidos": 0, "total_plan": 0, "val_real": 0.0, "concluido": False})
        eh_prox = setor == proximo_setor

        if eh_prox:
            # Âncora invisível que ativa o brilho neon azul By Tiko no expander imediatamente seguinte
            st.markdown("<div class='prox-setor-anchor'></div>", unsafe_allow_html=True)
            tag_titulo = " ⚡ PRÓXIMO"
        elif st_s["concluido"]:
            tag_titulo = " ✅"
        else:
            tag_titulo = ""

        titulo_exp = (
            f"{setor} — ({st_s['atendidos']}/{st_s['total_plan']} comprados • "
            f"{formatar_reais(st_s['val_real'])}){tag_titulo}"
        )

        # Sempre inicia fechado até o usuário abrir (ou fecha automaticamente ao concluir)
        aberto_agora = bool(st.session_state["conf_open_map"].get(setor, False))
        with st.expander(titulo_exp, expanded=aberto_agora):
            if setor == SETOR_FARMACIA:
                with st.container(border=True):
                    pf_atual = fech_conf.get("pag_farmacia", "Dinheiro")
                    idx_pf = FORMAS_PAGAMENTO.index(pf_atual) if pf_atual in FORMAS_PAGAMENTO else 0
                    st.selectbox(
                        "💊 Forma de Pagamento da Farmácia:",
                        FORMAS_PAGAMENTO,
                        index=idx_pf,
                        key=f"conf_pag_farm_inline_{mes_ano_str}",
                        on_change=on_change_pag_farm_inline,
                    )

            for idx_r, r in sub_vis.iterrows():
                cod = str(r["Codigo"]).strip()
                frac = eh_fracionado(r["Unidade"])
                sub_txt = formatar_subtitulo_marcas(r["Marca1"], r["Marca2"])
                atendido_sub = (not bool(r["Comprado_bool"])) and bool(r["Planejado_bool"]) and item_atendido_por_grupo(cod, df_conf)

                k_chk = f"cf_chk_{mes_ano_str}_{idx_r}_{cod}"
                k_q = f"cf_q_{mes_ano_str}_{idx_r}_{cod}"
                k_p = f"cf_p_{mes_ano_str}_{idx_r}_{cod}"

                c_chk, c_txt, c_qtd, c_pr = st.columns([0.55, 2.75, 1.35, 1.35])
                c_chk.checkbox(
                    "✅",
                    value=bool(r["Comprado_bool"]),
                    key=k_chk,
                    on_change=on_change_item_conf,
                    args=(idx_r, setor, k_chk, k_q, k_p),
                )
                extra_info = " • 🔄 Atendido por substituto" if atendido_sub else ""
                c_txt.markdown(
                    f"<div class='item-titulo'>{r['Produto']}<span style='color:#38bdf8;font-size:0.78rem'>{extra_info}</span></div>"
                    f"<div class='item-sub'>{cod} • {sub_txt} ({r['Unidade']}) • Sub: {formatar_reais(r['SubtotalReal_num'])}</div>",
                    unsafe_allow_html=True,
                )
                if frac:
                    c_qtd.number_input(
                        "Kg",
                        min_value=0.0,
                        step=0.05,
                        value=float(r["QtdComprada_num"]),
                        format="%.3f",
                        key=k_q,
                        label_visibility="collapsed",
                        on_change=on_change_item_conf,
                        args=(idx_r, setor, k_chk, k_q, k_p),
                    )
                else:
                    c_qtd.number_input(
                        "Qtd",
                        min_value=0,
                        step=1,
                        value=int(round(r["QtdComprada_num"])),
                        key=k_q,
                        label_visibility="collapsed",
                        on_change=on_change_item_conf,
                        args=(idx_r, setor, k_chk, k_q, k_p),
                    )
                c_pr.number_input(
                    "Preço",
                    min_value=0.0,
                    step=0.01,
                    value=arredondar_moeda(float(r["PrecoRealUnit_num"]), 2),
                    format="%.2f",
                    key=k_p,
                    label_visibility="collapsed",
                    on_change=on_change_item_conf,
                    args=(idx_r, setor, k_chk, k_q, k_p),
                )

    st.divider()
    st.markdown("### 🧾 Fechamento do Caixa, Clube & Transporte")

    with st.container(border=True):
        cf1, cf2 = st.columns(2)
        f_data = cf1.text_input("📅 Data da Compra:", value=fech_conf["data_compra"], key=f"fc_data_{mes_ano_str}")
        f_clube = cf2.number_input(
            "🏷️ Desconto Clube (R$):",
            min_value=0.0,
            step=0.01,
            value=arredondar_moeda(float(fech_conf["desconto_clube"]), 2),
            format="%.2f",
            key=f"fc_clube_{mes_ano_str}",
        )
        fech_conf["data_compra"] = f_data.strip() or agora_br().strftime("%d/%m/%Y")
        fech_conf["desconto_clube"] = arredondar_moeda(f_clube, 2)

        tot_pos_clube = calcular_totais_mes(df_conf, fech_conf)

        f_din = st.number_input(
            "💵 1º Pagamento — Dinheiro no Mercado (R$):",
            min_value=0.0,
            step=0.01,
            value=arredondar_moeda(float(fech_conf["dinheiro"]), 2),
            format="%.2f",
            key=f"fc_din_{mes_ano_str}",
        )
        fech_conf["dinheiro"] = arredondar_moeda(f_din, 2)

        troco_est = arredondar_moeda(max(0.0, fech_conf["dinheiro"] - tot_pos_clube["mercado_real_liq"]), 2)
        saldo_cart = arredondar_moeda(max(0.0, tot_pos_clube["mercado_real_liq"] - fech_conf["dinheiro"]), 2)
        st.markdown(
            f"<div class='card-dinheiro'>"
            f"<strong>🛒 Mercado Bruto:</strong> {formatar_reais(tot_pos_clube['mercado_real_bruto'])} "
            f"− <strong>Clube:</strong> {formatar_reais(tot_pos_clube['desconto_clube'])} "
            f"= <strong>Líquido: {formatar_reais(tot_pos_clube['mercado_real_liq'])}</strong><br>"
            + (
                f"🪙 Troco previsto em dinheiro: <strong>{formatar_reais(troco_est)}</strong>"
                if troco_est > 0
                else f"💳 Saldo restante p/ cartões: <strong>{formatar_reais(saldo_cart)}</strong>"
            )
            + "</div>",
            unsafe_allow_html=True,
        )

        cb1, cb2 = st.columns(2)
        fech_conf["bradesco_debito"] = arredondar_moeda(
            cb1.number_input(
                "Bradesco - Débito (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["bradesco_debito"]), 2),
                format="%.2f",
                key=f"fc_bd_{mes_ano_str}",
            ),
            2,
        )
        fech_conf["bradesco_credito"] = arredondar_moeda(
            cb2.number_input(
                "Bradesco - Crédito (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["bradesco_credito"]), 2),
                format="%.2f",
                key=f"fc_bc_{mes_ano_str}",
            ),
            2,
        )

        cm1, cm2 = st.columns(2)
        fech_conf["mp_debito"] = arredondar_moeda(
            cm1.number_input(
                "Mercado Pago - Débito (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["mp_debito"]), 2),
                format="%.2f",
                key=f"fc_mpd_{mes_ano_str}",
            ),
            2,
        )
        fech_conf["mp_credito"] = arredondar_moeda(
            cm2.number_input(
                "Mercado Pago - Crédito (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["mp_credito"]), 2),
                format="%.2f",
                key=f"fc_mpc_{mes_ano_str}",
            ),
            2,
        )

        cn1, cn2 = st.columns(2)
        fech_conf["nubank_debito"] = arredondar_moeda(
            cn1.number_input(
                "Nubank - Débito (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["nubank_debito"]), 2),
                format="%.2f",
                key=f"fc_nud_{mes_ano_str}",
            ),
            2,
        )
        fech_conf["nubank_credito"] = arredondar_moeda(
            cn2.number_input(
                "Nubank - Crédito (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["nubank_credito"]), 2),
                format="%.2f",
                key=f"fc_nuc_{mes_ano_str}",
            ),
            2,
        )

        ct1, ct2 = st.columns(2)
        idx_ti = (
            FORMAS_PAGAMENTO.index(fech_conf["transp_ida_pag"])
            if fech_conf["transp_ida_pag"] in FORMAS_PAGAMENTO
            else 1
        )
        fech_conf["transp_ida_pag"] = ct1.selectbox(
            "🚕 Transporte Ida (Pag.):", FORMAS_PAGAMENTO, index=idx_ti, key=f"fc_tip_{mes_ano_str}"
        )
        fech_conf["transp_ida_val"] = arredondar_moeda(
            ct2.number_input(
                "🚕 Transporte Ida (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["transp_ida_val"]), 2),
                format="%.2f",
                key=f"fc_tiv_{mes_ano_str}",
            ),
            2,
        )

        ct3, ct4 = st.columns(2)
        idx_tv = (
            FORMAS_PAGAMENTO.index(fech_conf["transp_volta_pag"])
            if fech_conf["transp_volta_pag"] in FORMAS_PAGAMENTO
            else 1
        )
        fech_conf["transp_volta_pag"] = ct3.selectbox(
            "🚕 Transporte Volta (Pag.):", FORMAS_PAGAMENTO, index=idx_tv, key=f"fc_tvp_{mes_ano_str}"
        )
        fech_conf["transp_volta_val"] = arredondar_moeda(
            ct4.number_input(
                "🚕 Transporte Volta (R$):",
                min_value=0.0,
                step=0.01,
                value=arredondar_moeda(float(fech_conf["transp_volta_val"]), 2),
                format="%.2f",
                key=f"fc_tvv_{mes_ano_str}",
            ),
            2,
        )

        fech_conf["obs_resumo"] = st.text_input(
            "📝 Observações da compra:", value=fech_conf["obs_resumo"], key=f"fc_obs_{mes_ano_str}"
        )

        tot_final = calcular_totais_mes(df_conf, fech_conf)
        st.markdown(
            f"<div class='card-resumo'>"
            f"<strong>💊 Farmácia ({fech_conf['pag_farmacia']}):</strong> {formatar_reais(tot_final['farmacia_real'])} • "
            f"<strong>🚕 Transporte:</strong> {formatar_reais(tot_final['transp_total'])}<br>"
            f"<strong style='color:#4ade80;font-size:1.05rem'>💰 TOTAL GERAL PAGO: {formatar_reais(tot_final['total_geral'])}</strong>"
            f"</div>",
            unsafe_allow_html=True,
        )

    if st.button("💾 Salvar Conferência e Fechamento no Google Drive", type="primary", use_container_width=True):
        salvar_tudo_conferencia()


# ==============================================================================
# 11. GUIA 3: O QUE FALTOU COMPRAR
# ==============================================================================
elif pagina == "3. ⚠️ O que Faltou Comprar":
    st.markdown(f"### ⚠️ O que Faltou Comprar — `{mes_ano_str}`")

    faltantes = []
    for _, r in df_mes[df_mes["Planejado_bool"]].iterrows():
        cod = str(r["Codigo"]).strip()
        if not bool(r["Comprado_bool"]):
            if item_atendido_por_grupo(cod, df_mes):
                continue
            qtd_f = float(r["QtdPlanejada_num"])
            preco_ref = float(r["PrecoUnit_num"]) or float(r["PrecoRealUnit_num"])
            faltantes.append(
                {
                    "Setor": r["Setor"],
                    "Codigo": cod,
                    "Produto": r["Produto"],
                    "Marca": formatar_subtitulo_marcas(r["Marca1"], r["Marca2"]),
                    "Unidade": r["Unidade"],
                    "Qtd Faltante": qtd_f,
                    "Tipo": "Não comprado",
                    "Custo Est. (R$)": arredondar_moeda(qtd_f * preco_ref, 2),
                }
            )
        else:
            dif = round(float(r["QtdPlanejada_num"]) - float(r["QtdComprada_num"]), 3)
            if dif > 0.01 and not eh_fracionado(r["Unidade"]):
                preco_ref = float(r["PrecoRealUnit_num"]) or float(r["PrecoUnit_num"])
                faltantes.append(
                    {
                        "Setor": r["Setor"],
                        "Codigo": cod,
                        "Produto": r["Produto"],
                        "Marca": formatar_subtitulo_marcas(r["Marca1"], r["Marca2"]),
                        "Unidade": r["Unidade"],
                        "Qtd Faltante": dif,
                        "Tipo": "Compra parcial",
                        "Custo Est. (R$)": arredondar_moeda(dif * preco_ref, 2),
                    }
                )

    if not faltantes:
        st.success("🎉 Parabéns! Tudo o que foi planejado para este mês foi comprado ou substituído!")
    else:
        df_falt = pd.DataFrame(faltantes)
        custo_falt = arredondar_moeda(df_falt["Custo Est. (R$)"].sum(), 2)
        c1, c2 = st.columns(2)
        c1.metric("⚠️ Itens Pendentes", f"{len(df_falt)} itens")
        c2.metric("💵 Custo Estimado", formatar_reais(custo_falt))

        st.dataframe(df_falt, use_container_width=True, hide_index=True)

        linhas_zap = [f"🛒 *O que faltou comprar ({mes_ano_str})*"]
        for setor in SETORES_ORDEM:
            sub_f = df_falt[df_falt["Setor"] == setor]
            if sub_f.empty:
                continue
            linhas_zap.append(f"\n*{setor}*")
            for _, rf in sub_f.iterrows():
                q_str = (
                    f"{rf['Qtd Faltante']:.2f}".replace(".", ",")
                    if eh_fracionado(rf["Unidade"])
                    else f"{int(round(rf['Qtd Faltante']))}"
                )
                linhas_zap.append(f"- {q_str}x {rf['Produto']} ({rf['Marca']}) — est. {formatar_reais(rf['Custo Est. (R$)'])}")
        linhas_zap.append(f"\n*Total estimado:* {formatar_reais(custo_falt)}")
        st.markdown("#### 📋 Lista pronta para copiar (WhatsApp)")
        st.code("\n".join(linhas_zap), language=None)


# ==============================================================================
# 12. GUIA 4: TABELA DE PREÇOS DO MÊS (CENTAVOS 100% LIBERADOS: step=0.01)
# ==============================================================================
elif pagina == "4. 💲 Tabela de Preços do Mês":
    st.markdown(f"### 💲 Tabela de Preços — `{mes_ano_str}`")
    st.caption("Atualize rapidamente os preços unitários do mês (centavos liberados) e sincronize com o catálogo e os próximos meses.")

    c_f1, c_f2 = st.columns([1.2, 1.3])
    so_zerados = c_f1.checkbox("Mostrar apenas itens sem preço (R$ 0,00)", value=False)
    setor_filtro = c_f2.selectbox("Filtrar por Setor:", ["Todos os Setores"] + SETORES_ORDEM)

    df_tab = df_mes[["Codigo", "Setor", "Produto", "Marca1", "Unidade", "PrecoUnit_num", "PrecoRealUnit_num"]].copy()
    df_tab = df_tab.rename(
        columns={
            "Marca1": "Marca",
            "PrecoUnit_num": "PrecoRef",
            "PrecoRealUnit_num": "PrecoReal",
        }
    )
    if so_zerados:
        df_tab = df_tab[(df_tab["PrecoRef"] <= 0) & (df_tab["PrecoReal"] <= 0)]
    if setor_filtro != "Todos os Setores":
        df_tab = df_tab[df_tab["Setor"] == setor_filtro]

    editado_tab = st.data_editor(
        df_tab,
        use_container_width=True,
        hide_index=True,
        disabled=["Codigo", "Setor", "Produto", "Marca", "Unidade"],
        column_config={
            "PrecoRef": st.column_config.NumberColumn(
                "Preço Ref. (R$)",
                min_value=0.0,
                step=0.01,
                format="%.2f",
            ),
            "PrecoReal": st.column_config.NumberColumn(
                "Preço Real (R$)",
                min_value=0.0,
                step=0.01,
                format="%.2f",
            ),
        },
        key=f"editor_precos_{mes_ano_str}_{so_zerados}_{setor_filtro}",
    )

    if st.button("💾 Salvar Tabela de Preços e Atualizar Catálogo", type="primary", use_container_width=True):
        df_upd = df_mes.copy()
        mapa_cod_idx = {str(r["Codigo"]).strip(): idx for idx, r in df_upd.iterrows()}
        for _, re_row in editado_tab.iterrows():
            cod = str(re_row["Codigo"]).strip()
            if cod in mapa_cod_idx:
                idx = mapa_cod_idx[cod]
                p_ref = arredondar_moeda(parse_float(re_row["PrecoRef"], 0.0), 2)
                p_real = arredondar_moeda(parse_float(re_row["PrecoReal"], 0.0), 2)
                if p_ref > 0 and p_real <= 0:
                    p_real = p_ref
                elif p_real > 0 and p_ref <= 0:
                    p_ref = p_real
                df_upd.at[idx, "PrecoUnit_num"] = p_ref
                df_upd.at[idx, "PrecoRealUnit_num"] = p_real

        df_upd["SubtotalPlanejado_num"] = df_upd.apply(
            lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
            axis=1,
        )
        df_upd["SubtotalReal_num"] = df_upd.apply(
            lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
            axis=1,
        )
        with st.spinner("Salvando preços e propagando para o Catálogo e próximo mês..."):
            salvar_df_mes(mes_ano_str, df_upd)
            atualizar_precos_catalogo_de_mes(mes_ano_str, df_upd)
            salvar_resumo_mes(mes_ano_str, df_upd, fech_mes)
            limpar_cache_dados()
        st.session_state["msg_global"] = "✅ Tabela de preços salva e sincronizada!"
        st.rerun()


# ==============================================================================
# 13. GUIA 5: RELATÓRIO / HISTÓRICO
# ==============================================================================
elif pagina == "5. 📊 Relatório / Histórico":
    st.markdown(f"### 📊 Relatório & Histórico — `{ano_str}`")
    tot = calcular_totais_mes(df_mes, fech_mes)

    r1, r2, r3 = st.columns(3)
    r1.metric("🛒 Mercado Real Líq.", formatar_reais(tot["mercado_real_liq"]), f"Prev: {formatar_reais(tot['mercado_plan'])}")
    r2.metric("💊 Farmácia Real", formatar_reais(tot["farmacia_real"]), f"Pag: {fech_mes['pag_farmacia']}")
    r3.metric("💰 Total Geral Pago", formatar_reais(tot["total_geral"]), f"Transp: {formatar_reais(tot['transp_total'])}")

    # Quebra consolidada por forma de pagamento no mês ativo
    pagamentos_totais = {p: 0.0 for p in FORMAS_PAGAMENTO}
    pagamentos_totais["Dinheiro"] += arredondar_moeda(fech_mes["dinheiro"], 2)
    pagamentos_totais["Bradesco - Débito"] += arredondar_moeda(fech_mes["bradesco_debito"], 2)
    pagamentos_totais["Bradesco - Crédito"] += arredondar_moeda(fech_mes["bradesco_credito"], 2)
    pagamentos_totais["Mercado Pago - Débito"] += arredondar_moeda(fech_mes["mp_debito"], 2)
    pagamentos_totais["Mercado Pago - Crédito"] += arredondar_moeda(fech_mes["mp_credito"], 2)
    pagamentos_totais["Nubank - Débito"] += arredondar_moeda(fech_mes["nubank_debito"], 2)
    pagamentos_totais["Nubank - Crédito"] += arredondar_moeda(fech_mes["nubank_credito"], 2)

    pf = fech_mes["pag_farmacia"]
    if pf in pagamentos_totais:
        pagamentos_totais[pf] = arredondar_moeda(pagamentos_totais[pf] + tot["farmacia_real"], 2)
    ti = fech_mes["transp_ida_pag"]
    if ti in pagamentos_totais:
        pagamentos_totais[ti] = arredondar_moeda(pagamentos_totais[ti] + fech_mes["transp_ida_val"], 2)
    tv = fech_mes["transp_volta_pag"]
    if tv in pagamentos_totais:
        pagamentos_totais[tv] = arredondar_moeda(pagamentos_totais[tv] + fech_mes["transp_volta_val"], 2)

    st.markdown(f"#### 💳 Consolidação por Meio de Pagamento — `{mes_ano_str}`")
    df_pags = pd.DataFrame(
        [
            {"Forma de Pagamento": k, "Total (R$)": formatar_reais(v)}
            for k, v in pagamentos_totais.items()
            if v > 0
        ]
    )
    if not df_pags.empty:
        st.dataframe(df_pags, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum pagamento registrado neste mês ainda.")

    st.markdown(f"#### 📅 Histórico Anual Consolidado (`Compras {ano_str}`)")
    df_hist = carregar_resumos_ano(ano_str)
    if df_hist.empty:
        st.info("Ainda não há meses fechados registrados em Resumo_Mensal neste ano.")
    else:
        df_show = pd.DataFrame(
            {
                "Mês/Ano": df_hist["MesAno"],
                "Data": df_hist["DataCompra"],
                "Mercado Líq.": df_hist["TotalMercadoRealLiquido"].map(lambda v: formatar_reais(parse_float(v))),
                "Clube": df_hist["DescontoClube"].map(lambda v: formatar_reais(parse_float(v))),
                "Farmácia": df_hist["TotalFarmaciaReal"].map(lambda v: formatar_reais(parse_float(v))),
                "Total Geral": df_hist["TotalGeralPago"].map(lambda v: formatar_reais(parse_float(v))),
            }
        )
        st.dataframe(df_show, use_container_width=True, hide_index=True)
        soma_ano = arredondar_moeda(df_hist["TotalGeralPago"].map(parse_float).sum(), 2)
        st.success(f"💰 **Total acumulado em {ano_str}:** {formatar_reais(soma_ano)}")


# ==============================================================================
# 14. GUIA 6: CADASTRO DE PRODUTOS (CATÁLOGO MESTRE)
# ==============================================================================
elif pagina == "6. 🗂️ Cadastro de Produtos":
    st.markdown(f"### 🗂️ Cadastro de Produtos — Catálogo `{ano_str}`")
    df_cat = carregar_catalogo(ano_str)

    with st.expander("➕ Cadastrar Novo Produto Fixo no Catálogo", expanded=False):
        with st.form("form_novo_prod_cat", clear_on_submit=True):
            np1, np2 = st.columns(2)
            n_prod = np1.text_input("Nome do Produto:")
            n_setor = np2.selectbox("Setor:", SETORES_ORDEM)
            np3, np4 = st.columns(2)
            n_m1 = np3.text_input("Marca / Detalhe 1:")
            n_m2 = np4.text_input("Marca / Detalhe 2 (opcional):")
            np5, np6, np7 = st.columns(3)
            n_unid = np5.text_input("Unidade:", value="Unidade")
            n_qpad = np6.number_input("Qtd Padrão:", min_value=0.05, step=0.05, value=1.0, format="%.2f")
            n_prec = np7.number_input("Preço Base (R$):", min_value=0.0, step=0.01, value=0.0, format="%.2f")
            if st.form_submit_button("💾 Adicionar ao Catálogo", type="primary", use_container_width=True):
                if not n_prod.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    cod_novo = gerar_proximo_codigo(df_cat, n_setor)
                    nova_r = pd.DataFrame(
                        [
                            {
                                "Ordem": len(df_cat) + 1,
                                "Codigo": cod_novo,
                                "Setor": n_setor,
                                "Produto": n_prod.strip(),
                                "Marca1": n_m1.strip(),
                                "Marca2": n_m2.strip(),
                                "Unidade": n_unid.strip() or "Unidade",
                                "QtdPadrao": float(n_qpad),
                                "UltimoPreco": arredondar_moeda(n_prec, 2),
                                "Ativo": "SIM",
                            }
                        ]
                    )
                    df_cat_upd = pd.concat([df_cat, nova_r], ignore_index=True)
                    with st.spinner("Salvando novo produto no catálogo..."):
                        salvar_catalogo(ano_str, df_cat_upd)
                        limpar_cache_dados()
                    st.session_state["msg_global"] = f"✅ Produto **{n_prod.strip()}** (`{cod_novo}`) cadastrado!"
                    st.rerun()

    st.caption("Edite rótulos, marcas, unidades, quantidades padrão ou preços (centavos liberados: 0,01).")
    editado_cat = st.data_editor(
        df_cat,
        use_container_width=True,
        hide_index=True,
        disabled=["Ordem", "Codigo"],
        column_config={
            "Setor": st.column_config.SelectboxColumn("Setor", options=SETORES_ORDEM),
            "QtdPadrao": st.column_config.NumberColumn("Qtd Padrão", min_value=0.05, step=0.05, format="%.2f"),
            "UltimoPreco": st.column_config.NumberColumn("Último Preço (R$)", min_value=0.0, step=0.01, format="%.2f"),
            "Ativo": st.column_config.SelectboxColumn("Ativo", options=["SIM", "NAO"]),
        },
        key=f"editor_catalogo_{ano_str}",
    )

    if st.button("💾 Salvar Alterações do Catálogo", type="primary", use_container_width=True):
        with st.spinner("Salvando catálogo atualizado no Google Drive..."):
            salvar_catalogo(ano_str, editado_cat)
            limpar_cache_dados()
        st.session_state["msg_global"] = "✅ Catálogo salvo com sucesso!"
        st.rerun()

# === FIM DO CÓDIGO - VERSÃO v.1.23.4 ===
