# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.23.6 ===
# Aplicativo completo em arquivo único (Streamlit + Google Sheets + HTML Offline AMOLED)

import base64
import io
import json
import os
import re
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
VERSAO_APP = "v.1.23.6"
TAMANHO_LOGO_PX = 120
FUSO_BRT = timezone(timedelta(hours=-3))
NOME_PASTA_DRIVE = "mercado"
ANOS_DISPONIVEIS = [2026, 2027, 2028, 2029, 2030]
MESES_DISPONIVEIS = [f"{m:02d}" for m in range(1, 13)]

st.set_page_config(
    page_title="Lista de Compras • By Tiko",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

SETOR_FARMACIA = "💊 Antes do Mercado: Farmácia"
SETOR_BEBIDAS = "🥤 Setor L: Bebidas e Afins"
SETOR_EXTRAS_LEGADO = "➕ Setor L: Extras"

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

FORMAS_PAGAMENTO = [
    "Dinheiro",
    "Bradesco - Débito",
    "Bradesco - Crédito",
    "Mercado Pago - Débito",
    "Mercado Pago - Crédito",
    "Nubank - Débito",
    "Nubank - Crédito",
]

# Grupos de troca automática: se comprar uma alternativa, as demais do grupo são atendidas
GRUPOS_SUBSTITUICAO = [
    # Seda Roxo: Kit atende Shampoo e Condicionador (e vice-versa)
    {"codigos": ["#29A", "#30A", "#29K"], "kits": ["#29K"], "individuais": ["#29A", "#30A"]},
    # Pantene Liso Extremo
    {"codigos": ["#29B", "#30B", "#30K"], "kits": ["#30K"], "individuais": ["#29B", "#30B"]},
    # Sabonete Protex: Pack c/ 6 (#31 ou #31P) vs Unidade Avulsa (#31U)
    {"codigos": ["#31", "#31P", "#31U"], "kits": ["#31", "#31P", "#31U"], "individuais": []},
    # Papel Higiênico: 16 (#26 ou #26A) vs 12 (#26B) vs 4 rolos (#26C)
    {"codigos": ["#26", "#26A", "#26B", "#26C"], "kits": ["#26", "#26A", "#26B", "#26C"], "individuais": []},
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
    "SubtotalPrev",
    "Comprado",
    "QtdComprada",
    "PrecoRealUnit",
    "SubtotalReal",
    "Observacao",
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

# Catálogo base (usado apenas na criação inicial de uma planilha virgem)
# Tupla: (Ordem, Codigo, Setor, Produto, Marca1, Marca2, Unidade, QtdPadrao, UltimoPreco)
CATALOGO_INICIAL = [
    # Farmácia
    (1, "F1", SETOR_FARMACIA, "Neosoro", "Sem marca específica", "", "Unidade", 6.0, 5.00),
    (2, "F2", SETOR_FARMACIA, "Alprazolam 0,5mg", "Caixa 30 Comprimidos", "", "Caixa (30 Comprimidos)", 1.0, 8.00),
    (3, "F3", SETOR_FARMACIA, "Bupropiona 150mg - 12H", "Caixa 30 Comprimidos", "", "Caixa (30 Comprimidos)", 1.0, 35.00),
    (4, "F4", SETOR_FARMACIA, "Budesonida 64mcg", "MS", "", "Unidade", 1.0, 30.92),
    # Setor A: Açougue/Salgados/Congelados
    (10, "#62", "🥩 Setor A: Açougue/Salgados/Congelados", "Peito de Frango sem osso", "Sadia", "", "Kg", 4.0, 15.98),
    (11, "#64", "🥩 Setor A: Açougue/Salgados/Congelados", "Patinho ou Chã MOÍDO", "Magro", "No máximo 2,5Kg", "Kg", 2.5, 49.98),
    (12, "#65", "🥩 Setor A: Açougue/Salgados/Congelados", "Costela Magra", "Ref. 1,5Kg", "", "Kg", 1.5, 29.98),
    (13, "#63", "🥩 Setor A: Açougue/Salgados/Congelados", "Bifes", "4 Bifes", "Peso da balança", "Kg", 0.5, 49.98),
    (14, "#61", "🥩 Setor A: Açougue/Salgados/Congelados", "Sal fino", "Lebre", "Ita", "Kg", 1.0, 3.49),
    (15, "#70", "🥩 Setor A: Açougue/Salgados/Congelados", "Batata Pré Frita", "Pacote fechado (1Kg ou 2Kg)", "", "Pacote", 1.0, 29.98),
    (16, "#79", "🥩 Setor A: Açougue/Salgados/Congelados", "Lasanha", "Sadia", "", "Unidade", 2.0, 17.98),
    # Setor B: Laticínios/Frios
    (20, "#66", "🧀 Setor B: Laticínios/Frios", "Requeijão Zero Lactose", "Pote", "", "Unidade", 4.0, 13.99),
    (21, "#67", "🧀 Setor B: Laticínios/Frios", "Leite de Soja Original", "Ades", "1L", "Unidade", 9.0, 8.99),
    (22, "#68", "🧀 Setor B: Laticínios/Frios", "Leite Desnatado", "Elegê", "1L", "Unidade", 6.0, 4.47),
    (23, "#68A", "🧀 Setor B: Laticínios/Frios", "Leite Integral", "Elegê", "1L", "Unidade", 4.0, 4.47),
    (24, "#68B", "🧀 Setor B: Laticínios/Frios", "Leite Zero Lactose", "Elegê", "1L", "Unidade", 2.0, 4.47),
    (25, "#71", "🧀 Setor B: Laticínios/Frios", "Iogurte Natural", "Nestlé", "170g", "Unidade", 2.0, 5.49),
    (26, "#72", "🧀 Setor B: Laticínios/Frios", "Manteiga Zero Lactose", "Itambé", "200g", "Unidade", 1.0, 14.99),
    # Setor C: Padaria
    (30, "#73", "🍞 Setor C: Padaria", "Pão de Forma Tradicional", "Panco", "500g", "Pacote", 2.0, 8.99),
    (31, "#74", "🍞 Setor C: Padaria", "Pão de Forma Integral", "Nutrella", "350g", "Pacote", 2.0, 13.99),
    # Setor D: Farelos, Café
    (40, "#40", "☕ Setor D: Farelos, Café", "Aveia em Flocos", "Quaker", "Caixa", "Caixa", 1.0, 0.0),
    (41, "#41", "☕ Setor D: Farelos, Café", "Amido de Milho (Maizena)", "Maizena", "Caixa", "Caixa", 1.0, 0.0),
    (42, "#42", "☕ Setor D: Farelos, Café", "Leite em Pó", "Saquinho 400g", "", "Pacote", 1.0, 11.98),
    (43, "#43", "☕ Setor D: Farelos, Café", "Café Solúvel", "Saquinho 50g", "", "Pacote", 1.0, 11.98),
    (44, "#44", "☕ Setor D: Farelos, Café", "Café em Pó", "Melitta", "250g", "Caixa", 4.0, 12.99),
    (45, "#45", "☕ Setor D: Farelos, Café", "Erva Mate Leão", "Leão", "Caixa 250g", "Caixa", 1.0, 11.98),
    # Setor E: Hortifruti
    (50, "#69", "🧄 Setor E: Hortifruti", "Alho", "Ref. 4 Cabeças", "Peso da balança", "Kg", 0.3, 30.00),
    # Setor F: Doces, Complementos e Biscoitos
    (60, "#46", "🍪 Setor F: Doces, Complementos e Biscoitos", "Fermento em Pó", "Royal", "100g", "Unidade", 1.0, 5.99),
    (61, "#47", "🍪 Setor F: Doces, Complementos e Biscoitos", "Geleia", "Vidro", "", "Unidade", 1.0, 13.48),
    (62, "#80", "🍪 Setor F: Doces, Complementos e Biscoitos", "Gelatina", "Royal", "", "Unidade", 1.0, 2.99),
    (63, "#50", "🍪 Setor F: Doces, Complementos e Biscoitos", "Leite Condensado", "Itambé", "395g", "Unidade", 1.0, 4.99),
    (64, "#51", "🍪 Setor F: Doces, Complementos e Biscoitos", "Creme de Leite", "Elegê", "200g", "Unidade", 3.0, 2.99),
    (65, "#52", "🍪 Setor F: Doces, Complementos e Biscoitos", "Goiabada", "Predilecta", "300g", "Unidade", 1.0, 5.99),
    (66, "#53", "🍪 Setor F: Doces, Complementos e Biscoitos", "Coco Ralado", "Menina", "50g", "Pacote", 1.0, 3.99),
    # Setor G: Higiene Pessoal e Perfumaria
    (70, "#29A", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Shampoo", "Seda \"Roxo\"", "", "Unidade", 1.0, 0.0),
    (71, "#30A", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Condicionador", "Seda \"Roxo\"", "", "Unidade", 1.0, 0.0),
    (72, "#29K", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Kit Shampoo + Condicionador", "Seda \"Roxo\"", "", "Unidade", 1.0, 0.0),
    (73, "#29B", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Shampoo", "Pantene Liso Extremo", "", "Unidade", 1.0, 0.0),
    (74, "#30B", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Condicionador", "Pantene Liso Extremo", "", "Unidade", 1.0, 0.0),
    (75, "#30K", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Kit Shampoo + Condicionador", "Pantene Liso Extremo", "", "Unidade", 1.0, 0.0),
    (76, "#31P", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Sabonete (Pack c/ 6)", "Protex", "Pacote promocional", "Pacote", 1.0, 19.98),
    (77, "#31U", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Sabonete (Unidade Avulsa)", "Protex", "Avulso", "Unidade", 6.0, 3.99),
    (78, "#32", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Cotonetes", "Johnson's", "", "Caixa", 1.0, 0.0),
    (79, "#33", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Creme Dental", "Sensodyne", "90g", "Unidade", 1.0, 17.99),
    (80, "#76", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Desodorante Sem perfume", "--", "", "Lata", 1.0, 0.0),
    (81, "#77", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Escova Dental", "--", "", "Unidade", 1.0, 0.0),
    # Setor H: Sacos, Papéis e Descartáveis
    (90, "#26A", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Higiênico (16 Rolos)", "Folha Dupla", "Pacote 16 rolos", "Pacote", 1.0, 21.98),
    (91, "#26B", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Higiênico (12 Rolos)", "Folha Dupla", "Pacote 12 rolos", "Pacote", 1.0, 0.0),
    (92, "#26C", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Higiênico (4 Rolos)", "Folha Dupla", "Pacote 4 rolos", "Pacote", 1.0, 0.0),
    (93, "#78", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Pastilhas Pato Purific", "Limão", "", "Caixa", 1.0, 0.0),
    (94, "#23", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Rolo de Sacos", "29cm", "", "Rolo", 1.0, 0.0),
    (95, "#24", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Filme PVC", "30m", "", "Rolo", 1.0, 0.0),
    # Setor I: Limpeza
    (100, "#11", "🧼 Setor I: Limpeza", "Sabão em Pó", "Caixa", "", "Caixa", 1.0, 19.98),
    (101, "#12", "🧼 Setor I: Limpeza", "Detergente Líquido", "Ypê", "500ml", "Unidade", 3.0, 2.59),
    (102, "#13", "🧼 Setor I: Limpeza", "Cloro", "Garrafa 2 Litros", "", "Garrafa (2L)", 1.0, 8.99),
    (103, "#14", "🧼 Setor I: Limpeza", "Amaciante Concentrado", "Comfort", "500ml ou 900ml", "Frasco", 1.0, 19.98),
    (104, "#15", "🧼 Setor I: Limpeza", "Esponja de Louça", "Pacote", "", "Pacote", 1.0, 6.98),
    (105, "#16", "🧼 Setor I: Limpeza", "Pano de Pia", "Pacote", "", "Pacote", 1.0, 29.99),
    (106, "#17", "🧼 Setor I: Limpeza", "Desengordurante", "Uau / Veja", "450ml", "Unidade", 1.0, 11.98),
    (107, "#18", "🧼 Setor I: Limpeza", "Saco de Lixo +Forte Reforçado - 50 Lts.", "+Forte Reforçado", "50 Lts.", "Pacote", 1.0, 8.98),
    (108, "#19", "🧼 Setor I: Limpeza", "Lustra Móveis", "Poliflor", "200ml", "Unidade", 1.0, 14.98),
    (109, "#20", "🧼 Setor I: Limpeza", "Álcool com Eucalipto", "Litro", "", "Litro", 1.0, 0.0),
    (110, "#21", "🧼 Setor I: Limpeza", "Bombril", "Lã de aço", "", "Saquinho", 1.0, 0.0),
    (111, "#22", "🧼 Setor I: Limpeza", "Sabão de coco neutro", "Barra", "", "Unidade", 1.0, 0.0),
    # Setor J: Mercearia (Latas e Condimentos)
    (120, "#35", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Óleo de Soja", "Soya", "900ml", "Garrafa", 2.0, 7.99),
    (121, "#36", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Molho Shoyu", "Ajinomoto", "150ml", "Frasco", 2.0, 5.99),
    (122, "#37", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Maionese com bico", "Hellmann's", "500g", "Unidade", 1.0, 9.99),
    (123, "#38", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Atum Sólido em Água", "Gomes da Costa", "170g", "Lata", 2.0, 13.98),
    (124, "#39", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Milho em lata", "Predilecta", "170g", "Lata", 2.0, 3.89),
    (125, "#48", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Vinagre de Maçã", "Garrafa 500ml", "", "Garrafa (500ml)", 1.0, 0.0),
    (126, "#49", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Azeite de Oliva", "Vidro", "", "Vidro", 1.0, 0.0),
    (127, "#54", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Ketchup", "Predilecta", "400g", "Unidade", 1.0, 5.98),
    (128, "#55", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Mostarda", "Frasco", "", "Unidade", 1.0, 0.0),
    (129, "#56", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Macarrão de Arroz", "Urbano", "Pacote 500g", "Pacote (500g)", 1.0, 7.98),
    (130, "#57", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Queijo Ralado", "50g", "", "Pacote", 2.0, 7.99),
    (131, "#58", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Colorau", "Saquinho", "", "Saquinho", 1.0, 0.0),
    # Setor K: Mercearia (Grãos)
    (140, "#01", "🌾 Setor K: Mercearia (Grãos)", "Arroz Branco", "Pacote 5Kg", "", "Pacote (5Kg)", 1.0, 28.00),
    (141, "#02", "🌾 Setor K: Mercearia (Grãos)", "Feijão Preto", "Pacote 1Kg", "", "Pacote (1Kg)", 1.0, 8.49),
    (142, "#03", "🌾 Setor K: Mercearia (Grãos)", "Feijão Branco", "Pacote 500g", "", "Pacote (500g)", 1.0, 8.99),
    (143, "#04", "🌾 Setor K: Mercearia (Grãos)", "Feijão Fradinho", "Pacote 500g", "", "Pacote (500g)", 1.0, 4.98),
    (144, "#05", "🌾 Setor K: Mercearia (Grãos)", "Açúcar Refinado", "União", "1Kg", "Pacote (1Kg)", 5.0, 3.99),
    (145, "#06", "🌾 Setor K: Mercearia (Grãos)", "Farinha de Trigo", "1Kg", "", "Pacote (1Kg)", 1.0, 3.45),
    # Setor L: Bebidas e Afins
    (150, "#81", SETOR_BEBIDAS, "Refrigerante", "Kuat Zero 2L", "", "Unidade", 1.0, 0.01),
]


# ==============================================================================
# 2. CSS GLOBAL (PRETO PURO AMOLED #000000 + MARGEM SEGURA NO TOPO)
# ==============================================================================
CSS_AMOLED = """
<style>
/* Fundo Preto Puro AMOLED para economia real de bateria em telas OLED */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
section.main, [data-testid="stHeader"] {
    background-color: #000000 !important;
    color: #f8fafc !important;
}
[data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
    background-color: #050505 !important;
    border-right: 1px solid #1e293b !important;
}
/* Espaço generoso no topo para a barra do Streamlit nunca cortar o logo/título */
.block-container {
    max-width: 840px !important;
    padding-top: 3.1rem !important;
    padding-bottom: 3rem !important;
}
/* Logo centralizado no topo */
.logo-topo-wrap {
    display: flex;
    justify-content: center;
    align-items: center;
    margin-top: 0.25rem;
    margin-bottom: 0.75rem;
}
.logo-topo-wrap img {
    border-radius: 50%;
    filter: drop-shadow(0 0 12px rgba(0, 200, 255, 0.35));
}
/* Expanders elegantes em AMOLED */
div[data-testid="stExpander"] {
    background-color: #06080d !important;
    border: 1px solid #1e293b !important;
    border-radius: 12px !important;
    margin-bottom: 0.55rem !important;
}
div[data-testid="stExpander"] summary {
    font-weight: 700 !important;
    color: #f1f5f9 !important;
}
div[data-testid="stExpander"] summary:hover {
    color: #38bdf8 !important;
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
    line-height: 1.25;
}
.card-dinheiro {
    background: linear-gradient(135deg, #052e16 0%, #071f13 100%);
    border: 1px solid #16a34a;
    border-radius: 12px;
    padding: 14px 16px;
    color: #dcfce7;
    margin: 10px 0 14px 0;
    line-height: 1.55;
    font-size: 0.92rem;
}
.card-resumo {
    background: #070b14;
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 14px 16px;
    color: #e2e8f0;
    margin: 12px 0 16px 0;
    line-height: 1.6;
    font-size: 0.93rem;
}
.card-alerta {
    background: #1c1005;
    border: 1px solid #f59e0b;
    border-radius: 12px;
    padding: 12px 14px;
    color: #fef3c7;
    margin: 10px 0;
    font-size: 0.88rem;
}
.farm-pag-label {
    font-size: 0.84rem;
    font-weight: 700;
    color: #7dd3fc;
    margin-bottom: 4px;
}
</style>
"""
st.markdown(CSS_AMOLED, unsafe_allow_html=True)


# ==============================================================================
# 3. FUNÇÕES UTILITÁRIAS (NÚMEROS, DATAS, MOEDA, LOGO E SANITIZAÇÃO)
# ==============================================================================
def agora_brt() -> datetime:
    """Retorna a data/hora atual no fuso oficial de Brasília (UTC-3)."""
    return datetime.now(FUSO_BRT)


def arredondar_moeda(valor: float, casas: int = 2) -> float:
    """Arredonda com precisão segura para evitar ruído de ponto flutuante."""
    try:
        return round(float(valor) + 1e-12, casas)
    except Exception:
        return 0.0


def para_float(val, padrao: float = 0.0) -> float:
    """Converte textos numéricos (vírgula ou ponto, com ou sem R$) para float."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return padrao
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "--"):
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


def para_bool(val) -> bool:
    """Interpreta valores booleanos vindos da planilha ou JSON."""
    if isinstance(val, bool):
        return val
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return False
    return str(val).strip().lower() in ("true", "sim", "1", "s", "yes", "ok", "x", "verdadeiro")


def formatar_reais(valor: float) -> str:
    """Formata um float no padrão monetário brasileiro R$ 1.234,56."""
    v = arredondar_moeda(valor, 2)
    texto = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def unidade_eh_fracionada(unidade: str) -> bool:
    """Define se o item aceita quantidades decimais (ex.: Kg, Litro)."""
    u = str(unidade or "").strip().lower()
    return u in ("kg", "quilo", "quilos", "l", "litro", "litros", "g", "gr", "ml")


def sanitizar_celula_sheets(valor):
    """
    Evita o erro #ERROR! no Google Sheets quando um texto começa com '+', '-', '=' ou '@'
    (por exemplo, '+Forte Reforçado'), mantendo números intactos.
    """
    if isinstance(valor, (int, float, bool)):
        return valor
    s = str(valor if valor is not None else "")
    if s and s[0] in ("+", "-", "=", "@"):
        return "'" + s
    return s


def limpar_celula_lida(valor) -> str:
    """Remove apóstrofo inicial de escape caso exista."""
    s = str(valor if valor is not None else "").strip()
    if s.startswith("'") and len(s) > 1 and s[1] in ("+", "-", "=", "@"):
        return s[1:]
    return s


def mes_anterior(mes: int, ano: int) -> tuple:
    """Retorna (mes_ant, ano_ant) do mês imediatamente anterior."""
    if mes == 1:
        return 12, ano - 1
    return mes - 1, ano


def mes_seguinte(mes: int, ano: int) -> tuple:
    """Retorna (mes_seg, ano_seg) do mês imediatamente seguinte."""
    if mes == 12:
        return 1, ano + 1
    return mes + 1, ano


def normalizar_setor(setor_raw: str) -> str:
    """Mapeia nomes legados de setor (como Extras) para o circuito atual."""
    s = str(setor_raw or "").strip()
    if s == SETOR_EXTRAS_LEGADO or "Setor L" in s:
        return SETOR_BEBIDAS
    for padrao in SETORES_ORDEM:
        if s == padrao:
            return padrao
    return s if s else SETOR_BEBIDAS


def carregar_logo_base64() -> str:
    """
    Lê 'Logo By Tiko.png' da raiz do repositório, redimensiona em memória para
    256x256 RGBA (~30 KB) para carregamento ultrarrápido no Streamlit e no HTML Offline.
    """
    candidatos = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "Logo By Tiko.png"),
        "Logo By Tiko.png",
    ]
    caminho = None
    for c in candidatos:
        if os.path.exists(c):
            caminho = c
            break
    if not caminho:
        return ""

    mtime = os.path.getmtime(caminho)
    cache_key = f"{caminho}:{mtime}"
    if st.session_state.get("_logo_cache_key") == cache_key and st.session_state.get("_logo_b64"):
        return st.session_state["_logo_b64"]

    try:
        if Image is not None:
            with Image.open(caminho) as img:
                img_rgba = img.convert("RGBA")
                img_rgba.thumbnail((256, 256), Image.LANCZOS)
                buf = io.BytesIO()
                img_rgba.save(buf, format="PNG", optimize=True)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        else:
            with open(caminho, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
        st.session_state["_logo_cache_key"] = cache_key
        st.session_state["_logo_b64"] = b64
        return b64
    except Exception:
        return ""


def renderizar_logo_topo():
    """Renderiza o logo By Tiko centralizado no topo da página."""
    b64 = carregar_logo_base64()
    if b64:
        st.markdown(
            f'<div class="logo-topo-wrap">'
            f'<img src="data:image/png;base64,{b64}" width="{TAMANHO_LOGO_PX}" alt="By Tiko" />'
            f'</div>',
            unsafe_allow_html=True,
        )


def gerar_proximo_codigo(codigos_existentes: list, setor: str) -> str:
    """Gera o próximo código limpo sequencial ('F5', '#82', etc.) evitando '#AV...'."""
    if setor == SETOR_FARMACIA:
        nums = []
        for c in codigos_existentes:
            m = re.match(r"^F(\d+)$", str(c).strip().upper())
            if m:
                nums.append(int(m.group(1)))
        prox = max(nums) + 1 if nums else 1
        return f"F{prox}"
    nums = []
    for c in codigos_existentes:
        m = re.match(r"^#(\d+)$", str(c).strip().upper())
        if m:
            nums.append(int(m.group(1)))
    prox = max(nums) + 1 if nums else 82
    return f"#{prox}"


# ==============================================================================
# 4. CONEXÃO E OPERAÇÕES COM GOOGLE SHEETS
# ==============================================================================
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
        return gc.open(nome_arq)
    except gspread.SpreadsheetNotFound:
        # Tenta criar dentro da pasta 'mercado' se existir
        folder_id = None
        try:
            pastas = gc.list_spreadsheet_files()
            _ = pastas
        except Exception:
            pass
        try:
            sh = gc.create(nome_arq, folder_id=folder_id) if folder_id else gc.create(nome_arq)
            return sh
        except Exception as exc:
            raise RuntimeError(f"Não foi possível abrir nem criar a planilha '{nome_arq}': {exc}")


def garantir_aba(sh, titulo: str, colunas: list, linhas: int = 250):
    """Retorna a worksheet existente ou cria uma nova com o cabeçalho informado."""
    try:
        ws = sh.worksheet(titulo)
        vals = ws.get_all_values()
        if not vals:
            ws.update("A1", [colunas], value_input_option="RAW")
        return ws
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=titulo, rows=linhas, cols=max(len(colunas) + 2, 12))
        ws.update("A1", [colunas], value_input_option="RAW")
        return ws


def ler_ws_como_df(ws, colunas_esperadas: list) -> pd.DataFrame:
    """Lê uma aba do Google Sheets como DataFrame preservando todas as colunas esperadas."""
    vals = ws.get_all_values()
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

    # Mapeamento de compatibilidade para planilhas antigas
    aliases = {
        "Marca1": ["Marca 1", "Marca", "Descricao"],
        "Marca2": ["Marca 2", "ObsMarca"],
        "UltimoPreco": ["PrecoUnit", "PrecoRef", "UltimoPrecoUnit"],
        "QtdPadrao": ["Qtd", "QtdRef"],
        "PrecoUnit": ["PrecoPrevUnit", "UltimoPreco"],
        "PrecoRealUnit": ["PrecoReal"],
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
                df[col] = ""
    return df[colunas_esperadas].copy()


def salvar_df_na_ws(ws, df: pd.DataFrame, colunas: list):
    """Grava o DataFrame inteiro na aba com sanitização contra '#ERROR!'."""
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

    ws.clear()
    ws.update("A1", matriz, value_input_option="USER_ENTERED")


def ler_configuracoes(sh) -> dict:
    """Lê o dicionário Chave->Valor da aba Configuracoes."""
    ws = garantir_aba(sh, "Configuracoes", ["Chave", "Valor"], linhas=50)
    vals = ws.get_all_values()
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
    ws.clear()
    ws.update("A1", matriz, value_input_option="USER_ENTERED")


def normalizar_df_catalogo(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Converte tipos e padroniza colunas do Catálogo."""
    df = df_raw.copy()
    for c in COLUNAS_CATALOGO:
        if c not in df.columns:
            df[c] = ""
    df["Ordem_num"] = df["Ordem"].apply(lambda x: int(para_float(x, 999)))
    df["Codigo"] = df["Codigo"].astype(str).str.strip()
    df["Setor"] = df["Setor"].apply(normalizar_setor)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip()
    df["QtdPadrao_num"] = df["QtdPadrao"].apply(lambda x: para_float(x, 1.0))
    df["UltimoPreco_num"] = df["UltimoPreco"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df = df[df["Produto"] != ""].reset_index(drop=True)
    return df


def carregar_catalogo(gc, sh, ano: int) -> pd.DataFrame:
    """
    Carrega a aba Catalogo. Se a planilha do ano for nova (virada de ano),
    tenta clonar automaticamente o Catalogo do ano anterior antes de usar o padrão.
    """
    ws_cat = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=250)
    df_cat = ler_ws_como_df(ws_cat, COLUNAS_CATALOGO)

    if df_cat.empty:
        # Tenta herdar o catálogo completo do ano anterior (virada de ano)
        df_herdado = pd.DataFrame(columns=COLUNAS_CATALOGO)
        try:
            sh_ant = gc.open(f"Compras {ano - 1}")
            ws_ant = sh_ant.worksheet("Catalogo")
            df_herdado = ler_ws_como_df(ws_ant, COLUNAS_CATALOGO)
        except Exception:
            pass

        if not df_herdado.empty:
            df_cat = df_herdado.copy()
        else:
            df_cat = pd.DataFrame(CATALOGO_INICIAL, columns=COLUNAS_CATALOGO)
        salvar_df_na_ws(ws_cat, df_cat, COLUNAS_CATALOGO)

    df_norm = normalizar_df_catalogo(df_cat)

    # Migração única e segura da v.1.23+: remove #E1/#E2 legados e garante #81 Refrigerante no Setor L
    cfg = ler_configuracoes(sh)
    if cfg.get("Mig_SetorL_v123") != "OK":
        alterou = False
        cods_remover = {"#E1", "#E2"}
        if df_norm["Codigo"].isin(cods_remover).any():
            df_norm = df_norm[~df_norm["Codigo"].isin(cods_remover)].reset_index(drop=True)
            alterou = True
        if "#81" not in set(df_norm["Codigo"]):
            novo_refri = {
                "Ordem": 150,
                "Codigo": "#81",
                "Setor": SETOR_BEBIDAS,
                "Produto": "Refrigerante",
                "Marca1": "Kuat Zero 2L",
                "Marca2": "",
                "Unidade": "Unidade",
                "QtdPadrao": 1.0,
                "UltimoPreco": 0.01,
                "Ordem_num": 150,
                "QtdPadrao_num": 1.0,
                "UltimoPreco_num": 0.01,
            }
            df_norm = pd.concat([df_norm, pd.DataFrame([novo_refri])], ignore_index=True)
            alterou = True
        # Renomeia códigos temporários #AV... já salvos no catálogo
        for idx, r in df_norm.iterrows():
            if str(r["Codigo"]).startswith("#AV"):
                novo_c = gerar_proximo_codigo(df_norm["Codigo"].tolist(), r["Setor"])
                df_norm.at[idx, "Codigo"] = novo_c
                alterou = True

        if alterou:
            salvar_catalogo(sh, df_norm)
        salvar_configuracao(sh, "Mig_SetorL_v123", "OK")

    return df_norm


def salvar_catalogo(sh, df_cat: pd.DataFrame):
    """Salva o DataFrame normalizado na aba Catalogo."""
    ws_cat = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=250)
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
    salvar_df_na_ws(ws_cat, out, COLUNAS_CATALOGO)


def buscar_precos_mes_anterior(gc, sh_atual, mes: int, ano: int) -> dict:
    """
    Busca os preços mais recentes (priorizando PrecoRealUnit > 0, depois PrecoUnit > 0)
    da aba do mês imediatamente anterior (inclusive atravessando virada de ano).
    """
    m_ant, a_ant = mes_anterior(mes, ano)
    aba_ant = f"{m_ant:02d} {a_ant} Compras"
    precos = {}
    try:
        sh_alvo = sh_atual if a_ant == ano else gc.open(f"Compras {a_ant}")
        ws_ant = sh_alvo.worksheet(aba_ant)
        df_ant = ler_ws_como_df(ws_ant, COLUNAS_MENSAL)
        for _, r in df_ant.iterrows():
            cod = str(r["Codigo"]).strip()
            if not cod:
                continue
            pr_real = arredondar_moeda(para_float(r["PrecoRealUnit"], 0.0), 2)
            pr_plan = arredondar_moeda(para_float(r["PrecoUnit"], 0.0), 2)
            pr = pr_real if pr_real > 0 else pr_plan
            if pr > 0:
                precos[cod] = pr
    except Exception:
        pass
    return precos


def normalizar_df_mensal(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Padroniza tipos numéricos e booleanos de uma aba mensal."""
    df = df_raw.copy()
    for c in COLUNAS_MENSAL:
        if c not in df.columns:
            df[c] = ""
    df["Ordem_num"] = df["Ordem"].apply(lambda x: int(para_float(x, 999)))
    df["Codigo"] = df["Codigo"].astype(str).str.strip()
    df["Setor"] = df["Setor"].apply(normalizar_setor)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip()
    df["QtdPadrao_num"] = df["QtdPadrao"].apply(lambda x: para_float(x, 1.0))
    df["Planejado_bool"] = df["Planejado"].apply(para_bool)
    df["QtdPlanejada_num"] = df["QtdPlanejada"].apply(lambda x: para_float(x, 0.0))
    df["PrecoUnit_num"] = df["PrecoUnit"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df["Comprado_bool"] = df["Comprado"].apply(para_bool)
    df["QtdComprada_num"] = df["QtdComprada"].apply(lambda x: para_float(x, 0.0))
    df["PrecoRealUnit_num"] = df["PrecoRealUnit"].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))
    df["Observacao"] = df["Observacao"].astype(str).str.strip()

    # Garante consistência dos valores padrão de quantidade e preço real
    for idx, r in df.iterrows():
        if r["QtdPlanejada_num"] <= 0:
            df.at[idx, "QtdPlanejada_num"] = r["QtdPadrao_num"] if r["QtdPadrao_num"] > 0 else 1.0
        if r["QtdComprada_num"] <= 0:
            df.at[idx, "QtdComprada_num"] = df.at[idx, "QtdPlanejada_num"]
        if r["PrecoRealUnit_num"] <= 0 and r["PrecoUnit_num"] > 0:
            df.at[idx, "PrecoRealUnit_num"] = r["PrecoUnit_num"]

    df["SubtotalPrev_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    df["SubtotalReal_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    df = df[df["Produto"] != ""].reset_index(drop=True)
    return df


def carregar_mes(gc, sh, df_cat: pd.DataFrame, mes: int, ano: int) -> pd.DataFrame:
    """
    Carrega a aba 'MM AAAA Compras'.
    - Se não existir, cria a partir do Catálogo já herdando preços do mês imediatamente anterior.
    - Se já existir, adiciona itens novos do Catálogo e preenche preços zerados com o mês anterior / catálogo
      sem sobrescrever edições manuais nem compras já realizadas.
    """
    aba_mes = f"{mes:02d} {ano} Compras"
    precos_ant = buscar_precos_mes_anterior(gc, sh, mes, ano)
    mapa_cat_preco = {r["Codigo"]: r["UltimoPreco_num"] for _, r in df_cat.iterrows()}

    ws_mes = garantir_aba(sh, aba_mes, COLUNAS_MENSAL, linhas=250)
    df_raw = ler_ws_como_df(ws_mes, COLUNAS_MENSAL)

    if df_raw.empty:
        linhas = []
        for _, r in df_cat.iterrows():
            cod = r["Codigo"]
            pr = precos_ant.get(cod, mapa_cat_preco.get(cod, 0.0))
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
                    "Planejado": "FALSE",
                    "QtdPlanejada": qtd_p,
                    "PrecoUnit": arredondar_moeda(pr, 2),
                    "SubtotalPrev": 0.0,
                    "Comprado": "FALSE",
                    "QtdComprada": qtd_p,
                    "PrecoRealUnit": arredondar_moeda(pr, 2),
                    "SubtotalReal": 0.0,
                    "Observacao": "",
                }
            )
        df_novo = pd.DataFrame(linhas, columns=COLUNAS_MENSAL)
        salvar_df_na_ws(ws_mes, df_novo, COLUNAS_MENSAL)
        return normalizar_df_mensal(df_novo)

    df_mes = normalizar_df_mensal(df_raw)
    alterou = False

    # Inclui itens presentes no Catálogo que ainda não existam nesta aba mensal
    cods_mes = set(df_mes["Codigo"])
    novos_rows = []
    for _, r in df_cat.iterrows():
        cod = r["Codigo"]
        if cod not in cods_mes:
            pr = precos_ant.get(cod, mapa_cat_preco.get(cod, 0.0))
            qtd_p = r["QtdPadrao_num"] if r["QtdPadrao_num"] > 0 else 1.0
            novos_rows.append(
                {
                    "Ordem": int(r["Ordem_num"]),
                    "Codigo": cod,
                    "Setor": r["Setor"],
                    "Produto": r["Produto"],
                    "Marca1": r["Marca1"],
                    "Marca2": r["Marca2"],
                    "Unidade": r["Unidade"],
                    "QtdPadrao": qtd_p,
                    "Planejado": "FALSE",
                    "QtdPlanejada": qtd_p,
                    "PrecoUnit": arredondar_moeda(pr, 2),
                    "SubtotalPrev": 0.0,
                    "Comprado": "FALSE",
                    "QtdComprada": qtd_p,
                    "PrecoRealUnit": arredondar_moeda(pr, 2),
                    "SubtotalReal": 0.0,
                    "Observacao": "",
                }
            )
            alterou = True

    if novos_rows:
        df_add = normalizar_df_mensal(pd.DataFrame(novos_rows, columns=COLUNAS_MENSAL))
        df_mes = pd.concat([df_mes, df_add], ignore_index=True)

    # Preenche preços ainda zerados (R$ 0,00) com a referência do mês anterior ou do catálogo
    for idx, r in df_mes.iterrows():
        cod = r["Codigo"]
        pr_ref = precos_ant.get(cod, mapa_cat_preco.get(cod, 0.0))
        if pr_ref > 0 and r["PrecoUnit_num"] <= 0:
            df_mes.at[idx, "PrecoUnit_num"] = arredondar_moeda(pr_ref, 2)
            if r["PrecoRealUnit_num"] <= 0:
                df_mes.at[idx, "PrecoRealUnit_num"] = arredondar_moeda(pr_ref, 2)
            if r["Planejado_bool"]:
                df_mes.at[idx, "SubtotalPrev_num"] = arredondar_moeda(
                    r["QtdPlanejada_num"] * df_mes.at[idx, "PrecoUnit_num"], 2
                )
            alterou = True

    if alterou:
        salvar_mes(sh, df_mes, mes, ano)

    return df_mes


def salvar_mes(sh, df_mes: pd.DataFrame, mes: int, ano: int):
    """Persiste a aba mensal 'MM AAAA Compras' no Google Sheets."""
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
    out["Planejado"] = df_mes["Planejado_bool"].apply(lambda b: "TRUE" if b else "FALSE")
    out["QtdPlanejada"] = df_mes["QtdPlanejada_num"].apply(lambda x: arredondar_moeda(x, 3))
    out["PrecoUnit"] = df_mes["PrecoUnit_num"].apply(lambda x: arredondar_moeda(x, 2))
    out["SubtotalPrev"] = df_mes.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    out["Comprado"] = df_mes["Comprado_bool"].apply(lambda b: "TRUE" if b else "FALSE")
    out["QtdComprada"] = df_mes["QtdComprada_num"].apply(lambda x: arredondar_moeda(x, 3))
    out["PrecoRealUnit"] = df_mes["PrecoRealUnit_num"].apply(lambda x: arredondar_moeda(x, 2))
    out["SubtotalReal"] = df_mes.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    out["Observacao"] = df_mes["Observacao"].astype(str).str.strip()
    salvar_df_na_ws(ws_mes, out, COLUNAS_MENSAL)


def propagar_precos_para_catalogo_e_proximo_mes(
    gc, sh_atual, df_cat: pd.DataFrame, precos_atualizados: dict, mes: int, ano: int
) -> pd.DataFrame:
    """
    Atualiza o UltimoPreco no Catálogo e, se a aba do mês seguinte já existir,
    propaga os preços atualizados para itens ainda não comprados nela.
    """
    if not precos_atualizados:
        return df_cat

    cat_mod = False
    df_cat = df_cat.copy()
    for idx, r in df_cat.iterrows():
        cod = r["Codigo"]
        if cod in precos_atualizados and precos_atualizados[cod] > 0:
            novo_p = arredondar_moeda(precos_atualizados[cod], 2)
            if abs(r["UltimoPreco_num"] - novo_p) >= 0.005:
                df_cat.at[idx, "UltimoPreco_num"] = novo_p
                cat_mod = True
    if cat_mod:
        salvar_catalogo(sh_atual, df_cat)

    # Propaga para Mês N+1 se a aba já existir
    m_seg, a_seg = mes_seguinte(mes, ano)
    aba_seg = f"{m_seg:02d} {a_seg} Compras"
    try:
        sh_seg = sh_atual if a_seg == ano else gc.open(f"Compras {a_seg}")
        ws_seg = sh_seg.worksheet(aba_seg)
        df_seg = normalizar_df_mensal(ler_ws_como_df(ws_seg, COLUNAS_MENSAL))
        seg_mod = False
        for idx, r in df_seg.iterrows():
            cod = r["Codigo"]
            if not r["Comprado_bool"] and cod in precos_atualizados and precos_atualizados[cod] > 0:
                novo_p = arredondar_moeda(precos_atualizados[cod], 2)
                if abs(r["PrecoUnit_num"] - novo_p) >= 0.005:
                    df_seg.at[idx, "PrecoUnit_num"] = novo_p
                    df_seg.at[idx, "PrecoRealUnit_num"] = novo_p
                    if r["Planejado_bool"]:
                        df_seg.at[idx, "SubtotalPrev_num"] = arredondar_moeda(r["QtdPlanejada_num"] * novo_p, 2)
                    seg_mod = True
        if seg_mod:
            salvar_mes(sh_seg, df_seg, m_seg, a_seg)
    except Exception:
        pass

    return df_cat


def fechamento_padrao(mes_ano_str: str) -> dict:
    """Retorna estrutura padrão de fechamento financeiro para um mês."""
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


def carregar_resumo_anual(sh) -> pd.DataFrame:
    """Carrega a aba Resumo_Mensal inteira."""
    ws = garantir_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=50)
    return ler_ws_como_df(ws, COLUNAS_RESUMO)


def carregar_fechamento_mes(sh, mes_ano_str: str) -> dict:
    """Busca os dados financeiros salvos para o mês ativo em Resumo_Mensal."""
    fech = fechamento_padrao(mes_ano_str)
    df_res = carregar_resumo_anual(sh)
    if df_res.empty:
        return fech
    sub = df_res[df_res["MesAno"].astype(str).str.strip() == mes_ano_str]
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
    """Atualiza ou insere a linha do mês ativo na aba Resumo_Mensal."""
    ws = garantir_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=50)
    df_res = ler_ws_como_df(ws, COLUNAS_RESUMO)
    tot = calcular_totais_mes(df_mes, fech)

    nova_linha = {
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

    if not df_res.empty and (df_res["MesAno"].astype(str).str.strip() == mes_ano_str).any():
        df_res = df_res[df_res["MesAno"].astype(str).str.strip() != mes_ano_str]
    df_res = pd.concat([df_res, pd.DataFrame([nova_linha])], ignore_index=True)
    salvar_df_na_ws(ws, df_res, COLUNAS_RESUMO)


# ==============================================================================
# 5. REGRAS DE NEGÓCIO: GRUPOS DE TROCA, TOTAIS E PROGRESSO DOS SETORES
# ==============================================================================
def obter_grupo_codigo(codigo: str):
    """Retorna o grupo de substituição ao qual o código pertence (ou None)."""
    c = str(codigo).strip()
    for g in GRUPOS_SUBSTITUICAO:
        if c in g["codigos"]:
            return g
    return None


def item_atendido_por_grupo(codigo: str, df_mes: pd.DataFrame) -> bool:
    """
    Verifica se o item foi comprado diretamente OU substituído automaticamente por
    outra opção válida do mesmo grupo (Kit Shampoo, Pack Sabonete, Papel Higiênico).
    """
    c = str(codigo).strip()
    comprados = set(df_mes.loc[df_mes["Comprado_bool"], "Codigo"].astype(str).str.strip())
    if c in comprados:
        return True
    g = obter_grupo_codigo(c)
    if not g:
        return False
    # Se comprou qualquer kit/alternativa equivalente do grupo, atende
    if any(k in comprados for k in g["kits"]):
        return True
    # Para kits de shampoo/condicionador, comprar ambos individuais também atende o kit
    if c in g["kits"] and g["individuais"] and all(ind in comprados for ind in g["individuais"]):
        return True
    return False


def calcular_totais_mes(df_mes: pd.DataFrame, fech: dict) -> dict:
    """Calcula todos os totais financeiros previstos e reais do mês."""
    eh_farm = df_mes["Setor"] == SETOR_FARMACIA
    farm_prev = arredondar_moeda(df_mes.loc[eh_farm & df_mes["Planejado_bool"], "SubtotalPrev_num"].sum(), 2)
    merc_prev = arredondar_moeda(df_mes.loc[(~eh_farm) & df_mes["Planejado_bool"], "SubtotalPrev_num"].sum(), 2)

    farm_real = arredondar_moeda(df_mes.loc[eh_farm & df_mes["Comprado_bool"], "SubtotalReal_num"].sum(), 2)
    merc_bruto = arredondar_moeda(df_mes.loc[(~eh_farm) & df_mes["Comprado_bool"], "SubtotalReal_num"].sum(), 2)

    desc_clube = arredondar_moeda(max(0.0, para_float(fech.get("desconto_clube", 0.0))), 2)
    merc_liq = arredondar_moeda(max(0.0, merc_bruto - desc_clube), 2)

    t_ida = arredondar_moeda(max(0.0, para_float(fech.get("transp_ida_val", 0.0))), 2)
    t_volta = arredondar_moeda(max(0.0, para_float(fech.get("transp_volta_val", 0.0))), 2)
    transp_total = arredondar_moeda(t_ida + t_volta, 2)

    total_geral = arredondar_moeda(merc_liq + farm_real + transp_total, 2)
    return {
        "farmacia_prev": farm_prev,
        "mercado_prev": merc_prev,
        "farmacia_real": farm_real,
        "mercado_real_bruto": merc_bruto,
        "desconto_clube": desc_clube,
        "mercado_real_liq": merc_liq,
        "transp_total": transp_total,
        "total_geral": total_geral,
        "qtd_planejados": int(df_mes["Planejado_bool"].sum()),
        "qtd_comprados": int(df_mes["Comprado_bool"].sum()),
    }


def obter_status_setores_conferencia(df_mes: pd.DataFrame, setores_passados: set = None) -> tuple:
    """
    Calcula o progresso de cada setor na Conferência e identifica o próximo setor da vez.
    Setores já concluídos OU fechados/passados pelo usuário são pulados pelo indicador ⚡ PRÓXIMO.
    """
    passados = set(setores_passados or set())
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
        concluido = total_plan > 0 and pendentes == 0
        passado = setor in passados
        val_real = arredondar_moeda(comp_df["SubtotalReal_num"].sum(), 2)
        status[setor] = {
            "total_plan": total_plan,
            "atendidos": atendidos,
            "comprados_total": len(comp_df),
            "pendentes": pendentes,
            "concluido": concluido,
            "passado": passado,
            "val_real": val_real,
        }
        if proximo_setor is None and pendentes > 0 and not passado:
            proximo_setor = setor
    return status, proximo_setor


def filtrar_itens_conferencia_setor(df_mes: pd.DataFrame, setor: str, apenas_planejados: bool) -> pd.DataFrame:
    """
    Filtra os itens de um setor para exibição na Conferência.
    Em 'apenas_planejados', inclui automaticamente as alternativas do mesmo grupo de substituição
    (ex.: se planejou Sabonete Pack, mostra também a Unidade Avulsa; se planejou Papel 16, mostra 12 e 4).
    """
    sub = df_mes[df_mes["Setor"] == setor].sort_values("Ordem_num")
    if not apenas_planejados:
        return sub

    cods_ativos = set(sub.loc[sub["Planejado_bool"] | sub["Comprado_bool"], "Codigo"])
    cods_expandidos = set(cods_ativos)
    for c in list(cods_ativos):
        g = obter_grupo_codigo(c)
        if g:
            cods_expandidos.update(g["codigos"])
    return sub[sub["Codigo"].isin(cods_expandidos)]


def formatar_subtitulo_item(r: pd.Series) -> str:
    """Monta a legenda compacta abaixo do nome do produto."""
    partes = [str(r["Codigo"]).strip()]
    m1 = str(r["Marca1"]).strip()
    m2 = str(r["Marca2"]).strip()
    if m1 and m1 != "--":
        partes.append(m1)
    if m2 and m2 != "--":
        partes.append(m2)
    un = str(r["Unidade"]).strip()
    base = " • ".join(partes)
    return f"{base} ({un})" if un else base


# ==============================================================================
# 6. GERADOR DE HTML OFFLINE (AMOLED #000000 + AUTO-FECHAR + PULAR SETOR)
# ==============================================================================
def gerar_html_offline(df_mes: pd.DataFrame, fech: dict, mes_ano_str: str) -> str:
    """
    Gera um arquivo HTML 100% autônomo para uso no celular sem internet no mercado.
    Salva automaticamente no localStorage a cada toque e exporta o retorno em JSON ou texto.
    """
    itens_payload = []
    for _, r in df_mes.sort_values("Ordem_num").iterrows():
        itens_payload.append(
            {
                "ordem": int(r["Ordem_num"]),
                "codigo": str(r["Codigo"]).strip(),
                "setor": str(r["Setor"]).strip(),
                "produto": str(r["Produto"]).strip(),
                "marca1": str(r["Marca1"]).strip(),
                "marca2": str(r["Marca2"]).strip(),
                "unidade": str(r["Unidade"]).strip(),
                "frac": unidade_eh_fracionada(r["Unidade"]),
                "planejado": bool(r["Planejado_bool"]),
                "qtdPlan": float(r["QtdPlanejada_num"]),
                "precoPlan": arredondar_moeda(float(r["PrecoUnit_num"]), 2),
                "comprado": bool(r["Comprado_bool"]),
                "qtdComp": float(r["QtdComprada_num"]),
                "precoReal": arredondar_moeda(float(r["PrecoRealUnit_num"]), 2),
                "obs": str(r["Observacao"]).strip(),
                "extra": False,
            }
        )

    dados_iniciais = {
        "versao": VERSAO_APP,
        "mesAno": mes_ano_str,
        "setorFarmacia": SETOR_FARMACIA,
        "setores": SETORES_ORDEM,
        "formasPagamento": FORMAS_PAGAMENTO,
        "grupos": GRUPOS_SUBSTITUICAO,
        "itens": itens_payload,
        "fech": fech,
    }

    logo_b64 = carregar_logo_base64()
    logo_html = (
        f'<div class="logo-wrap"><img src="data:image/png;base64,{logo_b64}" width="76" alt="By Tiko" /></div>'
        if logo_b64
        else ""
    )
    storage_key = f"compras_offline_v1236_{mes_ano_str.replace(' ', '_')}"
    json_dados = json.dumps(dados_iniciais, ensure_ascii=False).replace("</", "<\\/")

    template = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>Compras Offline • __MES_ANO__</title>
<style>
* { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
body {
  margin: 0;
  padding: 12px 10px 80px 10px;
  background: #000000;
  color: #f8fafc;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
}
.container { max-width: 720px; margin: 0 auto; }
.logo-wrap { display: flex; justify-content: center; margin: 4px 0 8px 0; }
.logo-wrap img { border-radius: 50%; filter: drop-shadow(0 0 10px rgba(0, 200, 255, 0.45)); }
.top-header { text-align: center; margin-bottom: 10px; }
.top-header h1 { margin: 0; font-size: 1.18rem; color: #f8fafc; }
.top-header .sub { font-size: 0.76rem; color: #94a3b8; margin-top: 2px; }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-bottom: 10px;
  position: sticky;
  top: 0;
  z-index: 50;
  background: #000000;
  padding: 6px 0;
  border-bottom: 1px solid #1e293b;
}
.kpi-box {
  background: #070b14;
  border: 1px solid #1e293b;
  border-radius: 10px;
  padding: 8px 6px;
  text-align: center;
}
.kpi-lbl { font-size: 0.68rem; color: #94a3b8; }
.kpi-val { font-size: 0.98rem; font-weight: 800; color: #4ade80; margin-top: 2px; }
.kpi-val.blue { color: #38bdf8; }
.toolbar {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-bottom: 8px;
}
button {
  font-family: inherit;
  border-radius: 10px;
  border: 1px solid #334155;
  background: #0f172a;
  color: #f8fafc;
  padding: 10px 8px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
}
button.active {
  background: #0369a1;
  border-color: #38bdf8;
  color: #ffffff;
}
button.btn-green {
  background: #15803d;
  border-color: #22c55e;
  color: #ffffff;
}
button.btn-orange {
  background: #c2410c;
  border-color: #fb923c;
  color: #ffffff;
}
button.btn-danger {
  background: #450a0a;
  border-color: #ef4444;
  color: #fecaca;
}
.setor-card {
  background: #060911;
  border: 1px solid #1e293b;
  border-radius: 12px;
  margin-bottom: 9px;
  overflow: hidden;
  transition: border-color 0.2s, box-shadow 0.2s;
}
.setor-card.setor-proximo {
  border: 1.5px solid #00c8ff;
  box-shadow: 0 0 12px rgba(0, 200, 255, 0.32);
}
.setor-card.setor-concluido {
  border-color: #166534;
}
.setor-card summary {
  list-style: none;
  padding: 12px 12px;
  font-size: 0.9rem;
  font-weight: 700;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  background: #080c16;
}
.setor-card summary::-webkit-details-marker { display: none; }
.badge-prox {
  background: linear-gradient(135deg, #0284c7, #00c8ff);
  color: #001018;
  font-size: 0.7rem;
  font-weight: 900;
  padding: 3px 8px;
  border-radius: 999px;
  white-space: nowrap;
}
.badge-ok {
  background: #14532d;
  color: #86efac;
  font-size: 0.7rem;
  font-weight: 800;
  padding: 3px 8px;
  border-radius: 999px;
  white-space: nowrap;
}
.badge-skip {
  background: #1e293b;
  color: #cbd5e1;
  font-size: 0.7rem;
  font-weight: 800;
  padding: 3px 8px;
  border-radius: 999px;
  white-space: nowrap;
}
.setor-body { padding: 8px 10px 10px 10px; }
.item-row {
  background: #0a0f1c;
  border: 1px solid #1e293b;
  border-radius: 10px;
  padding: 10px;
  margin-bottom: 8px;
}
.item-row.comprado {
  border-color: #16a34a;
  background: #04190d;
}
.item-top {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.chk-wrap input[type="checkbox"] {
  width: 24px;
  height: 24px;
  accent-color: #22c55e;
  margin-top: 2px;
}
.item-info { flex: 1; }
.item-nome { font-weight: 800; font-size: 0.94rem; color: #f8fafc; }
.item-meta { font-size: 0.75rem; color: #94a3b8; margin-top: 2px; }
.item-inputs {
  display: grid;
  grid-template-columns: 1fr 1fr auto;
  gap: 8px;
  margin-top: 8px;
  align-items: end;
}
.field label {
  display: block;
  font-size: 0.68rem;
  color: #94a3b8;
  margin-bottom: 3px;
}
.field input, .field select {
  width: 100%;
  background: #000000;
  color: #f8fafc;
  border: 1px solid #334155;
  border-radius: 8px;
  padding: 8px 8px;
  font-size: 0.92rem;
  font-weight: 700;
}
.field input:focus, .field select:focus {
  outline: none;
  border-color: #00c8ff;
}
.btn-mini {
  padding: 8px 8px;
  font-size: 0.72rem;
  background: #1e293b;
  color: #cbd5e1;
  border: 1px solid #334155;
}
.btn-setor-prox {
  width: 100%;
  margin-top: 6px;
  background: #0a1929;
  color: #7dd3fc;
  border: 1px solid #0284c7;
  border-radius: 9px;
  padding: 9px 10px;
  font-size: 0.82rem;
  font-weight: 700;
}
.box-card {
  background: #060911;
  border: 1px solid #1e293b;
  border-radius: 12px;
  padding: 12px;
  margin: 10px 0;
}
.box-card summary {
  font-weight: 800;
  font-size: 0.92rem;
  cursor: pointer;
}
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-top: 8px;
}
.resumo-dinheiro {
  background: linear-gradient(135deg, #052e16 0%, #071f13 100%);
  border: 1px solid #16a34a;
  border-radius: 10px;
  padding: 12px;
  margin: 10px 0;
  color: #dcfce7;
  font-size: 0.86rem;
  line-height: 1.5;
}
.resumo-final {
  background: #070b14;
  border: 1px solid #334155;
  border-radius: 10px;
  padding: 12px;
  margin: 10px 0;
  color: #e2e8f0;
  font-size: 0.88rem;
  line-height: 1.55;
}
.toast {
  position: fixed;
  bottom: 18px;
  left: 50%;
  transform: translateX(-50%);
  background: #0284c7;
  color: #ffffff;
  font-weight: 800;
  font-size: 0.84rem;
  padding: 10px 16px;
  border-radius: 999px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.7);
  z-index: 999;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.25s;
}
.toast.show { opacity: 1; }
.farm-inline {
  background: #041322;
  border: 1px solid #0284c7;
  border-radius: 10px;
  padding: 9px 10px;
  margin-bottom: 10px;
}
</style>
</head>
<body>
<div class="container">
  __LOGO_HTML__
  <div class="top-header">
    <h1>🛒 Compras Offline — __MES_ANO__</h1>
    <div class="sub">Versão __VERSAO__ • Salvo automaticamente na memória do celular</div>
  </div>

  <div class="kpi-grid">
    <div class="kpi-box">
      <div class="kpi-lbl">🛒 Mercado Líq.</div>
      <div class="kpi-val" id="kpiMercado">R$ 0,00</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-lbl">💊 Farmácia</div>
      <div class="kpi-val blue" id="kpiFarmacia">R$ 0,00</div>
    </div>
    <div class="kpi-box">
      <div class="kpi-lbl">✅ Comprados</div>
      <div class="kpi-val blue" id="kpiItens">0/0</div>
    </div>
  </div>

  <div class="toolbar">
    <button id="btnFiltroPlan" class="active" onclick="setFiltro(true)">🎯 Só Planejados</button>
    <button id="btnFiltroTodos" onclick="setFiltro(false)">📋 Todos (Cadastrar Preços)</button>
  </div>
  <div class="toolbar">
    <button onclick="abrirFecharTodos(true)">📂 Abrir Todos os Setores</button>
    <button onclick="abrirFecharTodos(false)">📁 Fechar Todos os Setores</button>
  </div>

  <details class="box-card" id="boxExtra">
    <summary>➕ Adicionar Item Extra de Última Hora</summary>
    <div class="grid-2">
      <div class="field" style="grid-column: span 2;">
        <label>Setor</label>
        <select id="extSetor"></select>
      </div>
      <div class="field">
        <label>Produto</label>
        <input id="extProd" type="text" placeholder="Ex: Lasanha" />
      </div>
      <div class="field">
        <label>Marca</label>
        <input id="extMarca" type="text" placeholder="Ex: Sadia" />
      </div>
      <div class="field">
        <label>Unidade</label>
        <input id="extUnid" type="text" value="Unidade" />
      </div>
      <div class="field">
        <label>Qtd</label>
        <input id="extQtd" type="number" inputmode="decimal" step="0.01" value="1" onfocus="limparZero(this)" />
      </div>
      <div class="field" style="grid-column: span 2;">
        <label>Preço Unitário (R$)</label>
        <input id="extPreco" type="number" inputmode="decimal" step="0.01" value="0.00" onfocus="limparZero(this)" />
      </div>
    </div>
    <div style="margin-top:10px;">
      <button class="btn-green" style="width:100%;" onclick="adicionarExtra()">➕ Inserir e Marcar como Comprado</button>
    </div>
  </details>

  <div id="listaSetores"></div>

  <details class="box-card" id="boxFechamento">
    <summary>🧾 Fechamento do Caixa, Clube & Transporte</summary>
    <div class="grid-2">
      <div class="field">
        <label>📅 Data da Compra</label>
        <input id="fData" type="text" onchange="atualizarFech()" />
      </div>
      <div class="field">
        <label>🏷️ Desconto Clube (R$)</label>
        <input id="fClube" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" />
      </div>
      <div class="field" style="grid-column: span 2;">
        <label>💵 1º Pagamento — Dinheiro no Mercado (R$)</label>
        <input id="fDinheiro" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" />
      </div>
    </div>

    <div class="resumo-dinheiro" id="resumoDinheiro"></div>

    <div class="grid-2">
      <div class="field"><label>Bradesco - Débito</label><input id="fBradDeb" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Bradesco - Crédito</label><input id="fBradCred" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Mercado Pago - Débito</label><input id="fMpDeb" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Mercado Pago - Crédito</label><input id="fMpCred" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Nubank - Débito</label><input id="fNuDeb" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>Nubank - Crédito</label><input id="fNuCred" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>🚕 Transp. Ida (Pag.)</label><select id="fIdaPag" onchange="atualizarFech()"></select></div>
      <div class="field"><label>🚕 Transp. Ida (R$)</label><input id="fIdaVal" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      <div class="field"><label>🚕 Transp. Volta (Pag.)</label><select id="fVoltaPag" onchange="atualizarFech()"></select></div>
      <div class="field"><label>🚕 Transp. Volta (R$)</label><input id="fVoltaVal" type="number" inputmode="decimal" step="0.01" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
    </div>

    <div class="resumo-final" id="resumoFinalCaixa"></div>
  </details>

  <div class="box-card">
    <div style="font-weight:800;margin-bottom:8px;">📤 Retorno para o Wi-Fi (Sincronizar no App)</div>
    <div style="display:grid;gap:8px;">
      <button class="btn-green" onclick="baixarRetorno()">💾 Baixar Retorno (__MES_ANO__ Compras Retorno.json)</button>
      <button class="btn-orange" onclick="copiarRetorno()">📋 Copiar Código de Retorno (Colar no App)</button>
      <button class="btn-danger" id="btnReset" onclick="resetarMemoria()">🔄 Restaurar Dados Originais do Arquivo</button>
    </div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const DADOS_INICIAIS = __JSON_DADOS__;
const STORAGE_KEY = "__STORAGE_KEY__";

let estado = null;
let apenasPlanejados = true;
let setoresAbertos = {};
let setoresVisitados = {};
let confirmarReset = false;

function num(v) {
  if (typeof v === "number") return isNaN(v) ? 0 : v;
  const s = String(v || "").replace(",", ".").trim();
  const n = parseFloat(s);
  return isNaN(n) ? 0 : n;
}
function moeda(v) {
  return Math.round((num(v) + 1e-12) * 100) / 100;
}
function fmt(v) {
  return "R$ " + moeda(v).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}
function limparZero(el) {
  const v = num(el.value);
  if (v === 0) {
    el.value = "";
  } else {
    setTimeout(() => { try { el.select(); } catch(e) {} }, 10);
  }
}
function mostrarToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(window._tToast);
  window._tToast = setTimeout(() => t.classList.remove("show"), 2600);
}
function carregarEstado() {
  try {
    const salvo = localStorage.getItem(STORAGE_KEY);
    if (salvo) {
      const parsed = JSON.parse(salvo);
      if (parsed && Array.isArray(parsed.itens)) {
        estado = parsed;
        if (!estado.setoresPassados) estado.setoresPassados = {};
        return;
      }
    }
  } catch (e) {}
  estado = JSON.parse(JSON.stringify(DADOS_INICIAIS));
  estado.setoresPassados = {};
}
function salvarEstado() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(estado));
  } catch (e) {}
}
function obterGrupo(codigo) {
  for (const g of estado.grupos) {
    if (g.codigos.includes(codigo)) return g;
  }
  return null;
}
function itemAtendido(codigo) {
  const comprados = new Set(estado.itens.filter(i => i.comprado).map(i => i.codigo));
  if (comprados.has(codigo)) return true;
  const g = obterGrupo(codigo);
  if (!g) return false;
  if (g.kits.some(k => comprados.has(k))) return true;
  if (g.kits.includes(codigo) && g.individuais.length > 0 && g.individuais.every(x => comprados.has(x))) return true;
  return false;
}
function calcularProximoSetor() {
  const passados = estado.setoresPassados || {};
  for (const s of estado.setores) {
    if (passados[s]) continue;
    const sub = estado.itens.filter(i => i.setor === s && i.planejado);
    if (sub.some(i => !itemAtendido(i.codigo))) return s;
  }
  return null;
}
function atualizarKPIs() {
  let mercBruto = 0;
  let farm = 0;
  let totPlan = 0;
  let totAtend = 0;
  estado.itens.forEach(it => {
    if (it.planejado) {
      totPlan++;
      if (itemAtendido(it.codigo)) totAtend++;
    }
    if (it.comprado) {
      const sub = moeda(num(it.qtdComp) * moeda(it.precoReal));
      if (it.setor === estado.setorFarmacia) farm = moeda(farm + sub);
      else mercBruto = moeda(mercBruto + sub);
    }
  });
  const desc = moeda(Math.max(0, num(estado.fech.desconto_clube)));
  const mercLiq = moeda(Math.max(0, mercBruto - desc));
  const transp = moeda(Math.max(0, num(estado.fech.transp_ida_val)) + Math.max(0, num(estado.fech.transp_volta_val)));
  const geral = moeda(mercLiq + farm + transp);

  document.getElementById("kpiMercado").textContent = fmt(mercLiq);
  document.getElementById("kpiFarmacia").textContent = fmt(farm);
  document.getElementById("kpiItens").textContent = `${totAtend}/${totPlan}`;

  const din = moeda(estado.fech.dinheiro);
  const saldoCartao = Math.max(0, moeda(mercLiq - din));
  const troco = Math.max(0, moeda(din - mercLiq));
  const dinTotalDia = estado.fech.pag_farmacia === "Dinheiro" ? moeda(mercLiq + farm) : mercLiq;

  document.getElementById("resumoDinheiro").innerHTML =
    `<strong>🧾 Caixa — SOMENTE SUPERMERCADO</strong><br>` +
    `Bruto: <strong>${fmt(mercBruto)}</strong> − Clube: <strong>${fmt(desc)}</strong> = <strong>Líquido: ${fmt(mercLiq)}</strong><br>` +
    `💵 Dinheiro entregue no Mercado: <strong>${fmt(din)}</strong><br>` +
    (troco > 0
      ? `🪙 Troco no Mercado: <strong>${fmt(troco)}</strong>`
      : `💳 Saldo restante p/ cartões: <strong>${fmt(saldoCartao)}</strong>`) +
    (desc > 0
      ? `<br><span style="font-size:0.74rem;color:#bbf7d0">💡 Com Desconto Clube preenchido, lance os itens da promoção pelo preço cheio da nota (sem desconto).</span>`
      : "");

  document.getElementById("resumoFinalCaixa").innerHTML =
    `🛒 Supermercado Líquido: <strong>${fmt(mercLiq)}</strong><br>` +
    `💊 Farmácia (${estado.fech.pag_farmacia}): <strong>${fmt(farm)}</strong> • 🚕 Transporte: <strong>${fmt(transp)}</strong><br>` +
    (estado.fech.pag_farmacia === "Dinheiro"
      ? `💵 Total real gasto em Dinheiro (Mercado Líq. + Farmácia): <strong>${fmt(dinTotalDia)}</strong><br>`
      : "") +
    `<span style="color:#4ade80;font-size:0.96rem">💰 TOTAL GERAL DO DIA: <strong>${fmt(geral)}</strong></span>`;
}
function renderizarSetores() {
  const cont = document.getElementById("listaSetores");
  const proxSetor = calcularProximoSetor();
  let html = "";

  estado.setores.forEach((setor, sIdx) => {
    const todosDoSetor = [];
    estado.itens.forEach((it, idx) => {
      if (it.setor === setor) todosDoSetor.push({ it, idx });
    });
    if (todosDoSetor.length === 0) return;

    let visiveis = todosDoSetor;
    if (apenasPlanejados) {
      const ativos = new Set(todosDoSetor.filter(o => o.it.planejado || o.it.comprado).map(o => o.it.codigo));
      const expand = new Set(ativos);
      ativos.forEach(c => {
        const g = obterGrupo(c);
        if (g) g.codigos.forEach(x => expand.add(x));
      });
      visiveis = todosDoSetor.filter(o => expand.has(o.it.codigo));
    }
    if (visiveis.length === 0) return;

    const planSetor = todosDoSetor.filter(o => o.it.planejado);
    const atendSetor = planSetor.filter(o => itemAtendido(o.it.codigo)).length;
    const concluido = planSetor.length > 0 && atendSetor === planSetor.length;
    const passado = Boolean((estado.setoresPassados || {})[setor]);
    const ehProx = setor === proxSetor;
    const valSetor = todosDoSetor.reduce(
      (acc, o) => acc + (o.it.comprado ? moeda(num(o.it.qtdComp) * moeda(o.it.precoReal)) : 0),
      0
    );

    const classes = ["setor-card"];
    if (ehProx) classes.push("setor-proximo");
    else if (concluido) classes.push("setor-concluido");
    const openAttr = setoresAbertos[setor] ? " open" : "";

    let badge = "";
    if (ehProx) badge = `<span class="badge-prox">⚡ PRÓXIMO</span>`;
    else if (concluido) badge = `<span class="badge-ok">✅ FEITO</span>`;
    else if (passado) badge = `<span class="badge-skip">⏭️ FECHADO</span>`;

    let extraFarm = "";
    if (setor === estado.setorFarmacia) {
      const opts = estado.formasPagamento.map(fp =>
        `<option value="${fp}" ${estado.fech.pag_farmacia === fp ? "selected" : ""}>${fp}</option>`
      ).join("");
      extraFarm = `
      <div class="farm-inline field">
        <label style="color:#7dd3fc;font-weight:700;">💊 Forma de Pagamento da Farmácia</label>
        <select onchange="alterarPagFarmacia(this.value)">${opts}</select>
      </div>`;
    }

    let itensHtml = "";
    visiveis.forEach(({ it, idx }) => {
      const marcaTxt = [it.codigo, it.marca1, it.marca2].filter(x => x && x !== "--").join(" • ");
      const stepQtd = it.frac ? "0.05" : "1";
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
            <input type="number" inputmode="decimal" step="0.01" value="${moeda(it.precoReal).toFixed(2)}" onfocus="limparZero(this)" onchange="alterarPreco(${idx}, this.value)" />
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

  cont.innerHTML = html || `<div class="box-card" style="text-align:center;color:#94a3b8;">Nenhum item neste filtro.</div>`;
  atualizarKPIs();
}
function onToggleSetor(sIdx, aberto) {
  const setor = estado.setores[sIdx];
  setoresAbertos[setor] = aberto;
  if (aberto) {
    setoresVisitados[setor] = true;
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
  const planAntes = estado.itens.filter(x => x.setor === setor && x.planejado);
  const tinhaPend = planAntes.some(x => !itemAtendido(x.codigo));

  it.comprado = checked;
  salvarEstado();

  const agoraConc = planAntes.length > 0 && planAntes.every(x => itemAtendido(x.codigo));
  if (checked && tinhaPend && agoraConc) {
    setoresAbertos[setor] = false;
    const prox = calcularProximoSetor();
    mostrarToast(prox ? `✅ Setor concluído! Próximo: ${prox.split(":")[0]}` : "✅ Todos os setores concluídos!");
  }
  renderizarSetores();
}
function alterarQtd(idx, val) {
  estado.itens[idx].qtdComp = Math.max(0, num(val));
  salvarEstado();
  atualizarKPIs();
}
function alterarPreco(idx, val) {
  estado.itens[idx].precoReal = moeda(Math.max(0, num(val)));
  salvarEstado();
  atualizarKPIs();
}
function cancelarPlan(idx) {
  estado.itens[idx].planejado = false;
  salvarEstado();
  mostrarToast("🚫 Item retirado do planejamento de hoje.");
  renderizarSetores();
}
function alterarPagFarmacia(val) {
  estado.fech.pag_farmacia = val;
  salvarEstado();
  atualizarKPIs();
  mostrarToast(`💊 Farmácia: ${val}`);
}
function setFiltro(somentePlan) {
  apenasPlanejados = somentePlan;
  document.getElementById("btnFiltroPlan").classList.toggle("active", somentePlan);
  document.getElementById("btnFiltroTodos").classList.toggle("active", !somentePlan);
  renderizarSetores();
}
function abrirFecharTodos(abrir) {
  estado.setores.forEach(s => { setoresAbertos[s] = abrir; });
  renderizarSetores();
}
function adicionarExtra() {
  const setor = document.getElementById("extSetor").value;
  const prod = document.getElementById("extProd").value.trim();
  const marca = document.getElementById("extMarca").value.trim();
  const unid = document.getElementById("extUnid").value.trim() || "Unidade";
  const qtd = Math.max(0.01, num(document.getElementById("extQtd").value) || 1);
  const preco = moeda(Math.max(0, num(document.getElementById("extPreco").value)));
  if (!prod) {
    mostrarToast("⚠️ Digite o nome do produto.");
    return;
  }
  const codTemp = "#AV" + Math.floor(10000 + Math.random() * 89999);
  const frac = ["kg", "quilo", "l", "litro", "g", "ml"].includes(unid.toLowerCase());
  estado.itens.push({
    ordem: 900 + estado.itens.length,
    codigo: codTemp,
    setor,
    produto: prod,
    marca1: marca,
    marca2: "",
    unidade: unid,
    frac,
    planejado: true,
    qtdPlan: qtd,
    precoPlan: preco,
    comprado: true,
    qtdComp: qtd,
    precoReal: preco,
    obs: "Adicionado no Mercado",
    extra: true,
  });
  // Limpa os campos imediatamente após inserir
  document.getElementById("extProd").value = "";
  document.getElementById("extMarca").value = "";
  document.getElementById("extUnid").value = "Unidade";
  document.getElementById("extQtd").value = "1";
  document.getElementById("extPreco").value = "0.00";
  document.getElementById("boxExtra").open = false;

  salvarEstado();
  mostrarToast(`➕ ${prod} inserido e marcado!`);
  renderizarSetores();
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
  document.getElementById("fIdaPag").value = f.transp_ida_pag || "Bradesco - Débito";
  document.getElementById("fIdaVal").value = moeda(f.transp_ida_val).toFixed(2);
  document.getElementById("fVoltaPag").value = f.transp_volta_pag || "Bradesco - Débito";
  document.getElementById("fVoltaVal").value = moeda(f.transp_volta_val).toFixed(2);
}
function atualizarFech() {
  const f = estado.fech;
  f.data_compra = document.getElementById("fData").value.trim();
  f.desconto_clube = moeda(Math.max(0, num(document.getElementById("fClube").value)));
  f.dinheiro = moeda(Math.max(0, num(document.getElementById("fDinheiro").value)));
  f.brad_deb = moeda(Math.max(0, num(document.getElementById("fBradDeb").value)));
  f.brad_cred = moeda(Math.max(0, num(document.getElementById("fBradCred").value)));
  f.mp_deb = moeda(Math.max(0, num(document.getElementById("fMpDeb").value)));
  f.mp_cred = moeda(Math.max(0, num(document.getElementById("fMpCred").value)));
  f.nu_deb = moeda(Math.max(0, num(document.getElementById("fNuDeb").value)));
  f.nu_cred = moeda(Math.max(0, num(document.getElementById("fNuCred").value)));
  f.transp_ida_pag = document.getElementById("fIdaPag").value;
  f.transp_ida_val = moeda(Math.max(0, num(document.getElementById("fIdaVal").value)));
  f.transp_volta_pag = document.getElementById("fVoltaPag").value;
  f.transp_volta_val = moeda(Math.max(0, num(document.getElementById("fVoltaVal").value)));
  salvarEstado();
  atualizarKPIs();
}
function montarPayloadRetorno() {
  return JSON.stringify({
    versao: estado.versao,
    mesAno: estado.mesAno,
    itens: estado.itens,
    fech: estado.fech,
  }, null, 2);
}
function baixarRetorno() {
  const blob = new Blob([montarPayloadRetorno()], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${estado.mesAno} Compras Retorno.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  mostrarToast("💾 Arquivo de retorno baixado!");
}
function copiarRetorno() {
  const txt = montarPayloadRetorno();
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(txt).then(() => {
      mostrarToast("📋 Código copiado! Cole no App no Wi-Fi.");
    }).catch(() => fallbackCopy(txt));
  } else {
    fallbackCopy(txt);
  }
}
function fallbackCopy(txt) {
  const ta = document.createElement("textarea");
  ta.value = txt;
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); mostrarToast("📋 Código copiado!"); }
  catch (e) { mostrarToast("⚠️ Use o botão Baixar Retorno."); }
  document.body.removeChild(ta);
}
function resetarMemoria() {
  const btn = document.getElementById("btnReset");
  if (!confirmarReset) {
    confirmarReset = true;
    btn.textContent = "⚠️ Toque novamente para confirmar restauração";
    setTimeout(() => {
      confirmarReset = false;
      btn.textContent = "🔄 Restaurar Dados Originais do Arquivo";
    }, 5000);
    return;
  }
  localStorage.removeItem(STORAGE_KEY);
  estado = JSON.parse(JSON.stringify(DADOS_INICIAIS));
  estado.setoresPassados = {};
  setoresAbertos = {};
  setoresVisitados = {};
  confirmarReset = false;
  btn.textContent = "🔄 Restaurar Dados Originais do Arquivo";
  preencherFechamentoInputs();
  renderizarSetores();
  mostrarToast("🔄 Dados originais restaurados.");
}

// Inicialização
carregarEstado();
const selExt = document.getElementById("extSetor");
estado.setores.forEach(s => {
  const o = document.createElement("option");
  o.value = s;
  o.textContent = s;
  selExt.appendChild(o);
});
["fIdaPag", "fVoltaPag"].forEach(id => {
  const sel = document.getElementById(id);
  estado.formasPagamento.forEach(fp => {
    const o = document.createElement("option");
    o.value = fp;
    o.textContent = fp;
    sel.appendChild(o);
  });
});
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
        .replace("__STORAGE_KEY__", storage_key)
        .replace("__JSON_DADOS__", json_dados)
    )


def aplicar_sincronizacao_offline(
    gc, sh, df_cat: pd.DataFrame, df_mes: pd.DataFrame, fech_atual: dict, payload: dict, mes: int, ano: int
) -> tuple:
    """
    Aplica o retorno JSON vindo do HTML Offline:
    - Atualiza itens comprados, quantidades, preços reais e cancelamentos (preservando PrecoUnit planejado).
    - Converte itens extras (#AV...) em códigos sequenciais limpos (F... / #...) e cadastra no Catálogo.
    - Propaga preços atualizados para o Catálogo e para o mês seguinte.
    """
    itens_ret = payload.get("itens", [])
    fech_ret = payload.get("fech", {})
    df_mes = df_mes.copy()
    df_cat = df_cat.copy()

    mapa_idx = {str(r["Codigo"]).strip(): idx for idx, r in df_mes.iterrows()}
    precos_atualizados = {}
    novos_cat = []
    novos_mes = []

    cods_atuais = list(set(df_cat["Codigo"].tolist() + df_mes["Codigo"].tolist()))

    for it in itens_ret:
        cod = str(it.get("codigo", "")).strip()
        setor = normalizar_setor(it.get("setor", SETOR_BEBIDAS))
        pr_real = arredondar_moeda(para_float(it.get("precoReal", 0.0), 0.0), 2)
        qtd_comp = para_float(it.get("qtdComp", 1.0), 1.0)
        comp = bool(it.get("comprado", False))
        plan = bool(it.get("planejado", False))

        if cod in mapa_idx:
            i = mapa_idx[cod]
            df_mes.at[i, "Planejado_bool"] = plan
            df_mes.at[i, "Comprado_bool"] = comp
            df_mes.at[i, "QtdComprada_num"] = qtd_comp
            if pr_real > 0:
                df_mes.at[i, "PrecoRealUnit_num"] = pr_real
                # Protege o preço planejado original se já existia (> 0)
                if df_mes.at[i, "PrecoUnit_num"] <= 0:
                    df_mes.at[i, "PrecoUnit_num"] = pr_real
                precos_atualizados[cod] = pr_real
            df_mes.at[i, "SubtotalPrev_num"] = (
                arredondar_moeda(df_mes.at[i, "QtdPlanejada_num"] * df_mes.at[i, "PrecoUnit_num"], 2) if plan else 0.0
            )
            df_mes.at[i, "SubtotalReal_num"] = arredondar_moeda(qtd_comp * df_mes.at[i, "PrecoRealUnit_num"], 2) if comp else 0.0
        else:
            # Item extra criado no mercado: atribui código limpo (sem #AV...)
            prod = str(it.get("produto", "")).strip()
            if not prod:
                continue
            novo_cod = gerar_proximo_codigo(cods_atuais, setor) if (not cod or cod.startswith("#AV")) else cod
            cods_atuais.append(novo_cod)
            marca1 = str(it.get("marca1", "")).strip()
            marca2 = str(it.get("marca2", "")).strip()
            unid = str(it.get("unidade", "Unidade")).strip() or "Unidade"
            ordem_nova = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 200

            novos_cat.append(
                {
                    "Ordem": ordem_nova,
                    "Codigo": novo_cod,
                    "Setor": setor,
                    "Produto": prod,
                    "Marca1": marca1,
                    "Marca2": marca2,
                    "Unidade": unid,
                    "QtdPadrao": qtd_comp if qtd_comp > 0 else 1.0,
                    "UltimoPreco": pr_real,
                    "Ordem_num": ordem_nova,
                    "QtdPadrao_num": qtd_comp if qtd_comp > 0 else 1.0,
                    "UltimoPreco_num": pr_real,
                }
            )
            novos_mes.append(
                {
                    "Ordem": ordem_nova,
                    "Codigo": novo_cod,
                    "Setor": setor,
                    "Produto": prod,
                    "Marca1": marca1,
                    "Marca2": marca2,
                    "Unidade": unid,
                    "QtdPadrao": qtd_comp if qtd_comp > 0 else 1.0,
                    "Planejado": "TRUE" if plan else "FALSE",
                    "QtdPlanejada": qtd_comp if qtd_comp > 0 else 1.0,
                    "PrecoUnit": pr_real,
                    "SubtotalPrev": arredondar_moeda(qtd_comp * pr_real, 2) if plan else 0.0,
                    "Comprado": "TRUE" if comp else "FALSE",
                    "QtdComprada": qtd_comp,
                    "PrecoRealUnit": pr_real,
                    "SubtotalReal": arredondar_moeda(qtd_comp * pr_real, 2) if comp else 0.0,
                    "Observacao": "Extra Offline",
                }
            )
            if pr_real > 0:
                precos_atualizados[novo_cod] = pr_real

    if novos_cat:
        df_cat = pd.concat([df_cat, pd.DataFrame(novos_cat)], ignore_index=True)
        salvar_catalogo(sh, df_cat)
    if novos_mes:
        df_mes = pd.concat([df_mes, normalizar_df_mensal(pd.DataFrame(novos_mes, columns=COLUNAS_MENSAL))], ignore_index=True)

    fech_novo = dict(fech_atual)
    for k in (
        "data_compra",
        "desconto_clube",
        "pag_farmacia",
        "dinheiro",
        "brad_deb",
        "brad_cred",
        "mp_deb",
        "mp_cred",
        "nu_deb",
        "nu_cred",
        "transp_ida_val",
        "transp_ida_pag",
        "transp_volta_val",
        "transp_volta_pag",
    ):
        if k in fech_ret:
            fech_novo[k] = fech_ret[k]

    salvar_mes(sh, df_mes, mes, ano)
    salvar_resumo_mes(sh, f"{mes:02d} {ano}", df_mes, fech_novo)
    df_cat = propagar_precos_para_catalogo_e_proximo_mes(gc, sh, df_cat, precos_atualizados, mes, ano)
    return df_cat, df_mes, fech_novo, len(novos_mes)


def renderizar_box_modo_offline(gc, sh, df_cat, df_mes, fech_mes, mes: int, ano: int, chave_prefixo: str):
    """Renderiza o painel retrátil do Modo Offline (Gerar HTML e Sincronizar Retorno)."""
    mes_ano_str = f"{mes:02d} {ano}"
    with st.expander("📴 Modo Offline (Usar no Mercado sem Internet e Sincronizar no Wi-Fi)", expanded=False):
        tab_dl, tab_up = st.tabs(["📲 1. Antes de Sair (Baixar HTML)", "📤 2. Na Volta no Wi-Fi (Sincronizar)"])

        with tab_dl:
            st.caption(
                "Baixe o arquivo abaixo no celular e abra com o **Google Chrome** dentro do mercado "
                "(funciona 100% sem internet e em fundo Preto Puro AMOLED)."
            )
            html_str = gerar_html_offline(df_mes, fech_mes, mes_ano_str)
            st.download_button(
                label=f"📲 Baixar Aplicativo Offline ({mes_ano_str} Compras.html)",
                data=html_str.encode("utf-8"),
                file_name=f"{mes_ano_str} Compras.html",
                mime="text/html",
                use_container_width=True,
                key=f"{chave_prefixo}_dl_html_{mes_ano_str}",
            )

        with tab_up:
            st.caption("Envie o arquivo `.json` de retorno OU cole o código copiado do celular:")
            arq_json = st.file_uploader(
                "Arquivo de Retorno (.json)",
                type=["json"],
                key=f"{chave_prefixo}_up_json_{mes_ano_str}",
            )
            txt_json = st.text_area(
                "Ou cole aqui o Código de Retorno:",
                height=110,
                key=f"{chave_prefixo}_txt_json_{mes_ano_str}",
            )
            if st.button(
                "🚀 Sincronizar Compra Offline com a Planilha",
                type="primary",
                use_container_width=True,
                key=f"{chave_prefixo}_btn_sync_{mes_ano_str}",
            ):
                try:
                    if arq_json is not None:
                        payload = json.loads(arq_json.read().decode("utf-8"))
                    elif txt_json.strip():
                        payload = json.loads(txt_json.strip())
                    else:
                        st.warning("Envie um arquivo `.json` ou cole o código de retorno antes de sincronizar.")
                        payload = None

                    if payload is not None:
                        _, _, _, qtd_novos = aplicar_sincronizacao_offline(
                            gc, sh, df_cat, df_mes, fech_mes, payload, mes, ano
                        )
                        for k_limpar in (
                            "dados_mes_cache",
                            "conf_draft_mes",
                            "conf_draft_df",
                            "conf_draft_fech",
                            "conf_dirty",
                            "conf_open_map",
                            "conf_setores_passados",
                        ):
                            st.session_state.pop(k_limpar, None)
                        extra_msg = f" ({qtd_novos} item(ns) extra(s) cadastrado(s) no Catálogo!)" if qtd_novos else ""
                        st.session_state["msg_global"] = (
                            f"✅ Compra offline de {mes_ano_str} sincronizada com sucesso!{extra_msg}"
                        )
                        st.rerun()
                except Exception as exc:
                    st.error(f"Erro ao sincronizar retorno offline: {exc}")


# ==============================================================================
# 7. CARREGAMENTO INICIAL & BARRA LATERAL
# ==============================================================================
try:
    gc = conectar_gspread()
except Exception as erro_conn:
    st.error(f"Erro de conexão com o Google Sheets: {erro_conn}")
    st.stop()

# Inicializa Mês/Ano ativo padrão (horário BRT)
hoje = agora_brt()
if "ano_ativo" not in st.session_state:
    st.session_state["ano_ativo"] = hoje.year if hoje.year in ANOS_DISPONIVEIS else 2026
if "mes_ativo" not in st.session_state:
    st.session_state["mes_ativo"] = f"{hoje.month:02d}"

with st.sidebar:
    st.markdown("## 🛒 Compras")
    st.caption(f"Versão {VERSAO_APP} • Horário BRT (UTC-3)")
    st.divider()
    st.markdown("### 📅 Mês/Ano Ativo")
    col_m, col_a = st.columns(2)
    mes_sel = col_m.selectbox(
        "Mês",
        MESES_DISPONIVEIS,
        index=MESES_DISPONIVEIS.index(st.session_state["mes_ativo"]),
        key="sb_mes",
    )
    ano_sel = col_a.selectbox(
        "Ano",
        ANOS_DISPONIVEIS,
        index=ANOS_DISPONIVEIS.index(st.session_state["ano_ativo"]),
        key="sb_ano",
    )
    if mes_sel != st.session_state["mes_ativo"] or ano_sel != st.session_state["ano_ativo"]:
        st.session_state["mes_ativo"] = mes_sel
        st.session_state["ano_ativo"] = ano_sel
        for k_d in (
            "dados_mes_cache",
            "conf_draft_mes",
            "conf_draft_df",
            "conf_draft_fech",
            "conf_dirty",
            "conf_open_map",
            "conf_setores_passados",
        ):
            st.session_state.pop(k_d, None)
        st.rerun()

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
        key="sb_pagina",
    )
    st.divider()
    if st.button("🔄 Recarregar Planilha", use_container_width=True):
        for k_d in (
            "dados_mes_cache",
            "conf_draft_mes",
            "conf_draft_df",
            "conf_draft_fech",
            "conf_dirty",
            "conf_open_map",
            "conf_setores_passados",
        ):
            st.session_state.pop(k_d, None)
        st.rerun()

mes_int = int(st.session_state["mes_ativo"])
ano_int = int(st.session_state["ano_ativo"])
mes_ano_str = f"{mes_int:02d} {ano_int}"

# Carrega dados do mês ativo (em cache na sessão para fluidez)
cache_chave = f"{mes_ano_str}"
if st.session_state.get("dados_mes_cache_key") != cache_chave or "dados_mes_cache" not in st.session_state:
    with st.spinner(f"Carregando planilha Compras {ano_int} ({mes_ano_str})..."):
        try:
            sh = abrir_ou_criar_planilha_anual(gc, ano_int)
            df_cat = carregar_catalogo(gc, sh, ano_int)
            df_mes = carregar_mes(gc, sh, df_cat, mes_int, ano_int)
            fech_mes = carregar_fechamento_mes(sh, mes_ano_str)
            st.session_state["dados_mes_cache_key"] = cache_chave
            st.session_state["dados_mes_cache"] = (sh, df_cat, df_mes, fech_mes)
        except Exception as exc:
            st.error(f"Erro ao carregar dados do Google Sheets: {exc}")
            st.stop()

sh, df_cat, df_mes, fech_mes = st.session_state["dados_mes_cache"]

# Logo centralizado no topo de todas as páginas
renderizar_logo_topo()

if st.session_state.get("msg_global"):
    st.success(st.session_state.pop("msg_global"))


# ==============================================================================
# GUIA 1: 📝 PLANEJAMENTO (CASA)
# ==============================================================================
if pagina == "1. 📝 Planejamento (Casa)":
    st.markdown(f"## 📝 Planejamento em Casa — `{mes_ano_str}`")
    tot_plan = calcular_totais_mes(df_mes, fech_mes)

    k1, k2, k3 = st.columns(3)
    k1.metric("🛒 Mercado Previsto", formatar_reais(tot_plan["mercado_prev"]))
    k2.metric("💊 Farmácia Prevista", formatar_reais(tot_plan["farmacia_prev"]))
    k3.metric("🔵 Itens Marcados", f"{tot_plan['qtd_planejados']} itens")

    renderizar_box_modo_offline(gc, sh, df_cat, df_mes, fech_mes, mes_int, ano_int, "plan")

    with st.expander("💵 Planejamento de Caixa (Opcional)", expanded=False):
        c_pd, c_pc = st.columns(2)
        plan_din = c_pd.number_input(
            "💵 Dinheiro previsto levar (R$)",
            min_value=0.0,
            step=10.0,
            value=float(fech_mes.get("plan_dinheiro", 0.0)),
            format="%.2f",
            key=f"plan_din_{mes_ano_str}",
        )
        plan_cart = c_pc.number_input(
            "💳 Reserva em Cartão (R$)",
            min_value=0.0,
            step=10.0,
            value=float(fech_mes.get("plan_cartao", 0.0)),
            format="%.2f",
            key=f"plan_cart_{mes_ano_str}",
        )
        total_prev_geral = arredondar_moeda(tot_plan["mercado_prev"] + tot_plan["farmacia_prev"], 2)
        disponivel = arredondar_moeda(plan_din + plan_cart, 2)
        if disponivel > 0:
            saldo_prev = arredondar_moeda(disponivel - total_prev_geral, 2)
            st.info(
                f"Total Previsto (Mercado + Farmácia): **{formatar_reais(total_prev_geral)}** • "
                f"Disponível: **{formatar_reais(disponivel)}** • "
                f"Saldo estimado: **{formatar_reais(saldo_prev)}**"
            )

    st.caption("Marque em azul (🔵 Comprar) o que precisa repor na despensa e ajuste as quantidades.")

    if "plan_expand_all" not in st.session_state:
        st.session_state["plan_expand_all"] = False

    b_ab, b_fe = st.columns(2)
    if b_ab.button("📂 Abrir Todos os Setores", use_container_width=True, key="plan_btn_abrir"):
        st.session_state["plan_expand_all"] = True
        st.rerun()
    if b_fe.button("📁 Fechar Todos os Setores", use_container_width=True, key="plan_btn_fechar"):
        st.session_state["plan_expand_all"] = False
        st.rerun()

    with st.form(f"form_planejamento_{mes_ano_str}"):
        novas_marcacoes = {}
        novas_qtds = {}
        novos_precos = {}

        for setor in SETORES_ORDEM:
            sub = df_mes[df_mes["Setor"] == setor].sort_values("Ordem_num")
            if sub.empty:
                continue
            qtd_marc = int(sub["Planejado_bool"].sum())
            val_setor = arredondar_moeda(sub.loc[sub["Planejado_bool"], "SubtotalPrev_num"].sum(), 2)
            titulo = f"{setor} — ({qtd_marc} marcados • {formatar_reais(val_setor)})"

            with st.expander(titulo, expanded=bool(st.session_state["plan_expand_all"])):
                for idx_r, r in sub.iterrows():
                    c_chk, c_txt, c_qtd, c_pr = st.columns([0.9, 3.6, 1.5, 1.6])
                    novas_marcacoes[idx_r] = c_chk.checkbox(
                        "🔵",
                        value=bool(r["Planejado_bool"]),
                        key=f"pl_chk_{mes_ano_str}_{idx_r}",
                    )
                    c_txt.markdown(
                        f"<div class='item-titulo'>{r['Produto']}</div>"
                        f"<div class='item-sub'>{formatar_subtitulo_item(r)}</div>",
                        unsafe_allow_html=True,
                    )
                    eh_frac = unidade_eh_fracionada(r["Unidade"])
                    if eh_frac:
                        novas_qtds[idx_r] = c_qtd.number_input(
                            "Qtd",
                            min_value=0.0,
                            step=0.1,
                            value=float(r["QtdPlanejada_num"]),
                            format="%.2f",
                            key=f"pl_q_{mes_ano_str}_{idx_r}",
                            label_visibility="collapsed",
                        )
                    else:
                        novas_qtds[idx_r] = float(
                            c_qtd.number_input(
                                "Qtd",
                                min_value=0,
                                step=1,
                                value=int(round(float(r["QtdPlanejada_num"]))),
                                key=f"pl_q_{mes_ano_str}_{idx_r}",
                                label_visibility="collapsed",
                            )
                        )
                    novos_precos[idx_r] = c_pr.number_input(
                        "Preço",
                        min_value=0.0,
                        step=0.01,
                        value=arredondar_moeda(float(r["PrecoUnit_num"]), 2),
                        format="%.2f",
                        key=f"pl_p_{mes_ano_str}_{idx_r}",
                        label_visibility="collapsed",
                    )

        salvar_pl = st.form_submit_button(
            "💾 Salvar Planejamento do Mês", type="primary", use_container_width=True
        )

    if salvar_pl:
        df_upd = df_mes.copy()
        precos_upd = {}
        for idx_r in novas_marcacoes:
            marc = bool(novas_marcacoes[idx_r])
            qtd_n = float(novas_qtds[idx_r])
            pr_n = arredondar_moeda(float(novos_precos[idx_r]), 2)
            df_upd.at[idx_r, "Planejado_bool"] = marc
            df_upd.at[idx_r, "QtdPlanejada_num"] = qtd_n
            if not df_upd.at[idx_r, "Comprado_bool"]:
                df_upd.at[idx_r, "QtdComprada_num"] = qtd_n
            df_upd.at[idx_r, "PrecoUnit_num"] = pr_n
            if not df_upd.at[idx_r, "Comprado_bool"] or df_upd.at[idx_r, "PrecoRealUnit_num"] <= 0:
                df_upd.at[idx_r, "PrecoRealUnit_num"] = pr_n
            df_upd.at[idx_r, "SubtotalPrev_num"] = arredondar_moeda(qtd_n * pr_n, 2) if marc else 0.0
            if pr_n > 0:
                precos_upd[df_upd.at[idx_r, "Codigo"]] = pr_n

        fech_upd = dict(fech_mes)
        fech_upd["plan_dinheiro"] = arredondar_moeda(plan_din, 2)
        fech_upd["plan_cartao"] = arredondar_moeda(plan_cart, 2)

        salvar_mes(sh, df_upd, mes_int, ano_int)
        salvar_resumo_mes(sh, mes_ano_str, df_upd, fech_upd)
        df_cat = propagar_precos_para_catalogo_e_proximo_mes(gc, sh, df_cat, precos_upd, mes_int, ano_int)
        st.session_state["dados_mes_cache"] = (sh, df_cat, df_upd, fech_upd)
        st.session_state.pop("conf_draft_df", None)
        st.session_state["msg_global"] = f"✅ Planejamento de {mes_ano_str} salvo com sucesso!"
        st.rerun()


# ==============================================================================
# GUIA 2: ✅ CONFERÊNCIA (MERCADO)
# ==============================================================================
elif pagina == "2. ✅ Conferência (Mercado)":
    st.markdown(f"## ✅ Conferência no Mercado — `{mes_ano_str}`")

    # Inicializa rascunho interativo em memória para o mês ativo
    if st.session_state.get("conf_draft_mes") != mes_ano_str or "conf_draft_df" not in st.session_state:
        st.session_state["conf_draft_mes"] = mes_ano_str
        st.session_state["conf_draft_df"] = df_mes.copy()
        st.session_state["conf_draft_fech"] = dict(fech_mes)
        st.session_state["conf_dirty"] = False
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}
        st.session_state["conf_setores_passados"] = set()

    df_conf = st.session_state["conf_draft_df"]
    fech_conf = st.session_state["conf_draft_fech"]
    if "conf_open_map" not in st.session_state:
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}
    if "conf_setores_passados" not in st.session_state:
        st.session_state["conf_setores_passados"] = set()

    def persistir_conferencia():
        df_c = st.session_state["conf_draft_df"]
        f_c = st.session_state["conf_draft_fech"]
        precos_upd = {}
        for _, r in df_c.iterrows():
            if r["PrecoRealUnit_num"] > 0:
                precos_upd[r["Codigo"]] = arredondar_moeda(r["PrecoRealUnit_num"], 2)
        salvar_mes(sh, df_c, mes_int, ano_int)
        salvar_resumo_mes(sh, mes_ano_str, df_c, f_c)
        novo_cat = propagar_precos_para_catalogo_e_proximo_mes(gc, sh, df_cat, precos_upd, mes_int, ano_int)
        st.session_state["dados_mes_cache"] = (sh, novo_cat, df_c.copy(), dict(f_c))
        st.session_state["conf_dirty"] = False
        st.session_state["msg_global"] = f"✅ Conferência e fechamento de {mes_ano_str} salvos no Google Drive!"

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

        status_depois, prox_depois = obter_status_setores_conferencia(df_c, passados_set)
        agora_concluido = status_depois.get(setor, {}).get("concluido", False)
        if novo_comp and tinha_pend and agora_concluido:
            st.session_state["conf_open_map"][setor] = False
            msg_prox = f" Próximo: {prox_depois.split(':')[0]}" if prox_depois else " Todos os setores concluídos!"
            st.toast(f"✅ {setor.split(':')[0]} concluído!{msg_prox}", icon="⚡")

    def on_change_pag_farm_inline():
        st.session_state["conf_draft_fech"]["pag_farmacia"] = st.session_state[f"conf_pag_farm_inline_{mes_ano_str}"]
        st.session_state["conf_dirty"] = True

    tot_conf = calcular_totais_mes(df_conf, fech_conf)
    status_setores, proximo_setor = obter_status_setores_conferencia(
        df_conf, st.session_state["conf_setores_passados"]
    )
    tot_atend = sum(v["atendidos"] for v in status_setores.values())
    tot_plan_itens = sum(v["total_plan"] for v in status_setores.values())

    c1, c2, c3 = st.columns(3)
    c1.metric("🛒 Mercado Líquido", formatar_reais(tot_conf["mercado_real_liq"]))
    c2.metric("💊 Farmácia Real", formatar_reais(tot_conf["farmacia_real"]))
    c3.metric("✅ Progresso", f"{tot_atend}/{tot_plan_itens} itens")

    if st.session_state.get("conf_dirty"):
        c_av, c_sv = st.columns([2.2, 1.2])
        c_av.warning("Você tem alterações ainda não salvas na planilha.")
        if c_sv.button("💾 Salvar Agora", type="primary", use_container_width=True, key="btn_salvar_topo_conf"):
            persistir_conferencia()
            st.rerun()

    renderizar_box_modo_offline(gc, sh, df_cat, df_conf, fech_conf, mes_int, ano_int, "conf")

    # Adicionar item extra rápido direto na Conferência Online
    with st.expander("➕ Adicionar Item Extra de Última Hora", expanded=False):
        with st.form(f"form_extra_online_{mes_ano_str}", clear_on_submit=True):
            e_setor = st.selectbox("Setor", SETORES_ORDEM)
            ec1, ec2 = st.columns(2)
            e_prod = ec1.text_input("Produto")
            e_marca = ec2.text_input("Marca")
            ec3, ec4, ec5 = st.columns(3)
            e_unid = ec3.text_input("Unidade", value="Unidade")
            e_qtd = ec4.number_input("Quantidade", min_value=0.01, step=0.1, value=1.0, format="%.2f")
            e_pr = ec5.number_input("Preço Unit. (R$)", min_value=0.0, step=0.01, value=0.0, format="%.2f")
            add_ok = st.form_submit_button("➕ Inserir no Carrinho e no Catálogo", use_container_width=True)
        if add_ok and e_prod.strip():
            novo_cod = gerar_proximo_codigo(list(set(df_cat["Codigo"].tolist() + df_conf["Codigo"].tolist())), e_setor)
            nova_ord = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 200
            linha_cat = pd.DataFrame(
                [
                    {
                        "Ordem": nova_ord,
                        "Codigo": novo_cod,
                        "Setor": e_setor,
                        "Produto": e_prod.strip(),
                        "Marca1": e_marca.strip(),
                        "Marca2": "",
                        "Unidade": e_unid.strip() or "Unidade",
                        "QtdPadrao": e_qtd,
                        "UltimoPreco": arredondar_moeda(e_pr, 2),
                        "Ordem_num": nova_ord,
                        "QtdPadrao_num": e_qtd,
                        "UltimoPreco_num": arredondar_moeda(e_pr, 2),
                    }
                ]
            )
            df_cat = pd.concat([df_cat, linha_cat], ignore_index=True)
            salvar_catalogo(sh, df_cat)

            linha_mes = normalizar_df_mensal(
                pd.DataFrame(
                    [
                        {
                            "Ordem": nova_ord,
                            "Codigo": novo_cod,
                            "Setor": e_setor,
                            "Produto": e_prod.strip(),
                            "Marca1": e_marca.strip(),
                            "Marca2": "",
                            "Unidade": e_unid.strip() or "Unidade",
                            "QtdPadrao": e_qtd,
                            "Planejado": "TRUE",
                            "QtdPlanejada": e_qtd,
                            "PrecoUnit": arredondar_moeda(e_pr, 2),
                            "SubtotalPrev": arredondar_moeda(e_qtd * e_pr, 2),
                            "Comprado": "TRUE",
                            "QtdComprada": e_qtd,
                            "PrecoRealUnit": arredondar_moeda(e_pr, 2),
                            "SubtotalReal": arredondar_moeda(e_qtd * e_pr, 2),
                            "Observacao": "Extra Online",
                        }
                    ],
                    columns=COLUNAS_MENSAL,
                )
            )
            st.session_state["conf_draft_df"] = pd.concat([df_conf, linha_mes], ignore_index=True)
            st.session_state["conf_dirty"] = True
            st.session_state["dados_mes_cache"] = (sh, df_cat, st.session_state["conf_draft_df"], fech_conf)
            st.toast(f"➕ {e_prod.strip()} ({novo_cod}) inserido!", icon="🛒")
            st.rerun()

    apenas_plan_conf = st.checkbox(
        "🎯 Mostrar apenas itens planejados (e alternativas de troca)",
        value=True,
        key=f"chk_so_plan_{mes_ano_str}",
    )

    b_c1, b_c2 = st.columns(2)
    if b_c1.button("📂 Abrir Todos os Setores", use_container_width=True, key="conf_btn_abrir"):
        st.session_state["conf_open_map"] = {s: True for s in SETORES_ORDEM}
        st.rerun()
    if b_c2.button("📁 Fechar Todos os Setores", use_container_width=True, key="conf_btn_fechar"):
        st.session_state["conf_open_map"] = {s: False for s in SETORES_ORDEM}
        st.rerun()

    # Lista de setores com indicador ⚡ PRÓXIMO e opção de encerrar/pular setor
    for setor in SETORES_ORDEM:
        sub_vis = filtrar_itens_conferencia_setor(df_conf, setor, apenas_plan_conf)
        if sub_vis.empty:
            continue
        st_s = status_setores.get(
            setor,
            {"atendidos": 0, "total_plan": 0, "val_real": 0.0, "concluido": False, "passado": False},
        )
        eh_prox = setor == proximo_setor

        if eh_prox:
            tag_titulo = " ⚡ PRÓXIMO"
        elif st_s["concluido"]:
            tag_titulo = " ✅"
        elif st_s["passado"]:
            tag_titulo = " ⏭️ FECHADO"
        else:
            tag_titulo = ""

        titulo_exp = (
            f"{setor} — ({st_s['atendidos']}/{st_s['total_plan']} comprados • "
            f"{formatar_reais(st_s['val_real'])}){tag_titulo}"
        )

        aberto_agora = bool(st.session_state["conf_open_map"].get(setor, False))
        with st.expander(titulo_exp, expanded=aberto_agora):
            if setor == SETOR_FARMACIA:
                st.markdown(
                    "<div class='farm-pag-label'>💊 Forma de Pagamento da Farmácia:</div>",
                    unsafe_allow_html=True,
                )
                pag_atual = fech_conf.get("pag_farmacia", "Dinheiro")
                idx_pf = FORMAS_PAGAMENTO.index(pag_atual) if pag_atual in FORMAS_PAGAMENTO else 0
                st.selectbox(
                    "Pagamento da Farmácia",
                    FORMAS_PAGAMENTO,
                    index=idx_pf,
                    key=f"conf_pag_farm_inline_{mes_ano_str}",
                    label_visibility="collapsed",
                    on_change=on_change_pag_farm_inline,
                )
                st.divider()

            for idx_r, r in sub_vis.iterrows():
                k_chk = f"cf_chk_{mes_ano_str}_{idx_r}"
                k_q = f"cf_q_{mes_ano_str}_{idx_r}"
                k_p = f"cf_p_{mes_ano_str}_{idx_r}"

                c_chk, c_txt, c_qtd, c_pr = st.columns([0.9, 3.6, 1.5, 1.6])
                c_chk.checkbox(
                    "✅",
                    value=bool(r["Comprado_bool"]),
                    key=k_chk,
                    on_change=on_change_item_conf,
                    args=(idx_r, setor, k_chk, k_q, k_p),
                )
                c_txt.markdown(
                    f"<div class='item-titulo'>{r['Produto']}</div>"
                    f"<div class='item-sub'>{formatar_subtitulo_item(r)}</div>",
                    unsafe_allow_html=True,
                )
                eh_frac = unidade_eh_fracionada(r["Unidade"])
                if eh_frac:
                    c_qtd.number_input(
                        "Qtd",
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
                        value=int(round(float(r["QtdComprada_num"]))),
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

            # Botão para fechar/encerrar o setor mesmo quando algum item faltou no mercado
            if st_s["total_plan"] > 0 and not st_s["concluido"]:
                if not st_s["passado"]:
                    if st.button(
                        "⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte",
                        key=f"btn_pular_setor_{mes_ano_str}_{setor}",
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
                        key=f"btn_reativar_setor_{mes_ano_str}_{setor}",
                        use_container_width=True,
                    ):
                        st.session_state["conf_setores_passados"].discard(setor)
                        st.rerun()

    st.divider()
    st.markdown("### 🧾 Fechamento do Caixa, Clube & Transporte")

    cf1, cf2 = st.columns(2)
    fech_conf["data_compra"] = cf1.text_input(
        "📅 Data da Compra:",
        value=str(fech_conf.get("data_compra", agora_brt().strftime("%d/%m/%Y"))),
        key=f"f_data_{mes_ano_str}",
    )
    fech_conf["desconto_clube"] = cf2.number_input(
        "🏷️ Desconto Clube (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("desconto_clube", 0.0)), 2),
        format="%.2f",
        key=f"f_clube_{mes_ano_str}",
    )
    fech_conf["dinheiro"] = st.number_input(
        "💵 1º Pagamento — Dinheiro no Mercado (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("dinheiro", 0.0)), 2),
        format="%.2f",
        key=f"f_din_{mes_ano_str}",
    )

    tot_pos_clube = calcular_totais_mes(df_conf, fech_conf)
    troco_est = arredondar_moeda(max(0.0, fech_conf["dinheiro"] - tot_pos_clube["mercado_real_liq"]), 2)
    saldo_cart = arredondar_moeda(max(0.0, tot_pos_clube["mercado_real_liq"] - fech_conf["dinheiro"]), 2)
    dica_clube = (
        "<br><span style='font-size:0.78rem;color:#bbf7d0'>💡 Lembrete Clube: ao preencher o Desconto Clube da nota, "
        "lance os itens da promoção pelo preço cheio da nota (sem desconto) para não abater duas vezes.</span>"
        if tot_pos_clube["desconto_clube"] > 0
        else ""
    )
    st.markdown(
        f"<div class='card-dinheiro'>"
        f"<strong>🧾 Conferência do Caixa — SOMENTE SUPERMERCADO</strong><br>"
        f"🛒 <strong>Mercado Bruto:</strong> {formatar_reais(tot_pos_clube['mercado_real_bruto'])} "
        f"− <strong>Clube:</strong> {formatar_reais(tot_pos_clube['desconto_clube'])} "
        f"= <strong>Líquido a Pagar: {formatar_reais(tot_pos_clube['mercado_real_liq'])}</strong><br>"
        f"💵 <strong>Dinheiro entregue no Mercado:</strong> {formatar_reais(fech_conf['dinheiro'])} • "
        + (
            f"🪙 <strong>Troco no Mercado:</strong> {formatar_reais(troco_est)}"
            if troco_est > 0
            else f"💳 <strong>Saldo restante p/ cartões:</strong> {formatar_reais(saldo_cart)}"
        )
        + dica_clube
        + "</div>",
        unsafe_allow_html=True,
    )

    cc1, cc2 = st.columns(2)
    fech_conf["brad_deb"] = cc1.number_input(
        "Bradesco - Débito (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("brad_deb", 0.0)), 2),
        format="%.2f",
        key=f"f_bd_{mes_ano_str}",
    )
    fech_conf["brad_cred"] = cc2.number_input(
        "Bradesco - Crédito (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("brad_cred", 0.0)), 2),
        format="%.2f",
        key=f"f_bc_{mes_ano_str}",
    )
    fech_conf["mp_deb"] = cc1.number_input(
        "Mercado Pago - Débito (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("mp_deb", 0.0)), 2),
        format="%.2f",
        key=f"f_md_{mes_ano_str}",
    )
    fech_conf["mp_cred"] = cc2.number_input(
        "Mercado Pago - Crédito (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("mp_cred", 0.0)), 2),
        format="%.2f",
        key=f"f_mc_{mes_ano_str}",
    )
    fech_conf["nu_deb"] = cc1.number_input(
        "Nubank - Débito (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("nu_deb", 0.0)), 2),
        format="%.2f",
        key=f"f_nd_{mes_ano_str}",
    )
    fech_conf["nu_cred"] = cc2.number_input(
        "Nubank - Crédito (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("nu_cred", 0.0)), 2),
        format="%.2f",
        key=f"f_nc_{mes_ano_str}",
    )

    ct1, ct2 = st.columns(2)
    p_ida_cur = fech_conf.get("transp_ida_pag", "Bradesco - Débito")
    fech_conf["transp_ida_pag"] = ct1.selectbox(
        "🚕 Transporte Ida (Pag.):",
        FORMAS_PAGAMENTO,
        index=FORMAS_PAGAMENTO.index(p_ida_cur) if p_ida_cur in FORMAS_PAGAMENTO else 1,
        key=f"f_idap_{mes_ano_str}",
    )
    fech_conf["transp_ida_val"] = ct2.number_input(
        "🚕 Transporte Ida (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("transp_ida_val", 0.0)), 2),
        format="%.2f",
        key=f"f_idav_{mes_ano_str}",
    )
    p_vol_cur = fech_conf.get("transp_volta_pag", "Bradesco - Débito")
    fech_conf["transp_volta_pag"] = ct1.selectbox(
        "🚕 Transporte Volta (Pag.):",
        FORMAS_PAGAMENTO,
        index=FORMAS_PAGAMENTO.index(p_vol_cur) if p_vol_cur in FORMAS_PAGAMENTO else 1,
        key=f"f_volp_{mes_ano_str}",
    )
    fech_conf["transp_volta_val"] = ct2.number_input(
        "🚕 Transporte Volta (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_conf.get("transp_volta_val", 0.0)), 2),
        format="%.2f",
        key=f"f_volv_{mes_ano_str}",
    )

    tot_final = calcular_totais_mes(df_conf, fech_conf)
    linha_din_total = ""
    if fech_conf.get("pag_farmacia") == "Dinheiro":
        din_total_real = arredondar_moeda(tot_final["mercado_real_liq"] + tot_final["farmacia_real"], 2)
        linha_din_total = (
            f"💵 <strong>Total real gasto em Dinheiro (Mercado Líq. + Farmácia):</strong> "
            f"{formatar_reais(din_total_real)}<br>"
        )
    st.markdown(
        f"<div class='card-resumo'>"
        f"🛒 <strong>Supermercado Líquido:</strong> {formatar_reais(tot_final['mercado_real_liq'])} • "
        f"💊 <strong>Farmácia ({fech_conf.get('pag_farmacia', 'Dinheiro')}):</strong> {formatar_reais(tot_final['farmacia_real'])} • "
        f"🚕 <strong>Transporte:</strong> {formatar_reais(tot_final['transp_total'])}<br>"
        f"{linha_din_total}"
        f"<strong style='color:#4ade80;font-size:1.05rem'>💰 TOTAL GERAL DO DIA: {formatar_reais(tot_final['total_geral'])}</strong>"
        f"</div>",
        unsafe_allow_html=True,
    )

    if st.button("💾 Salvar Conferência e Fechamento no Google Drive", type="primary", use_container_width=True):
        persistir_conferencia()
        st.rerun()


# ==============================================================================
# GUIA 3: ⚠️ O QUE FALTOU COMPRAR
# ==============================================================================
elif pagina == "3. ⚠️ O que Faltou Comprar":
    st.markdown(f"## ⚠️ O que Faltou Comprar — `{mes_ano_str}`")
    df_base = st.session_state.get("conf_draft_df", df_mes)
    plan_df = df_base[df_base["Planejado_bool"]].sort_values("Ordem_num")

    faltantes = []
    for _, r in plan_df.iterrows():
        atendido = item_atendido_por_grupo(r["Codigo"], df_base)
        if not atendido:
            est = arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2)
            faltantes.append(
                {
                    "Setor": r["Setor"],
                    "Codigo": r["Codigo"],
                    "Produto": r["Produto"],
                    "Marca": " • ".join([x for x in (r["Marca1"], r["Marca2"]) if x and x != "--"]),
                    "Faltou": f"{r['QtdPlanejada_num']:g} {r['Unidade']}",
                    "Tipo": "Não comprado",
                    "Estimado": est,
                }
            )
        elif r["Comprado_bool"] and r["QtdComprada_num"] + 1e-6 < r["QtdPlanejada_num"]:
            dif = arredondar_moeda(r["QtdPlanejada_num"] - r["QtdComprada_num"], 3)
            pr_ref = r["PrecoRealUnit_num"] if r["PrecoRealUnit_num"] > 0 else r["PrecoUnit_num"]
            est = arredondar_moeda(dif * pr_ref, 2)
            faltantes.append(
                {
                    "Setor": r["Setor"],
                    "Codigo": r["Codigo"],
                    "Produto": r["Produto"],
                    "Marca": " • ".join([x for x in (r["Marca1"], r["Marca2"]) if x and x != "--"]),
                    "Faltou": f"{dif:g} {r['Unidade']} (trouxe {r['QtdComprada_num']:g}/{r['QtdPlanejada_num']:g})",
                    "Tipo": "Parcial",
                    "Estimado": est,
                }
            )

    if not faltantes:
        st.success("🎉 Parabéns! Todos os itens planejados deste mês foram comprados ou substituídos.")
    else:
        df_falt = pd.DataFrame(faltantes)
        total_falt = arredondar_moeda(df_falt["Estimado"].sum(), 2)
        m1, m2 = st.columns(2)
        m1.metric("⚠️ Itens Pendentes", f"{len(df_falt)} itens")
        m2.metric("💲 Custo Estimado", formatar_reais(total_falt))

        df_show = df_falt.copy()
        df_show["Estimado"] = df_show["Estimado"].apply(formatar_reais)
        st.dataframe(df_show, use_container_width=True, hide_index=True)

        # Lista pronta para copiar no WhatsApp
        linhas_wpp = [f"🛒 *O que faltou comprar ({mes_ano_str}):*"]
        for setor in SETORES_ORDEM:
            sub_f = df_falt[df_falt["Setor"] == setor]
            if sub_f.empty:
                continue
            linhas_wpp.append(f"\n*{setor}*")
            for _, rf in sub_f.iterrows():
                marca_s = f" ({rf['Marca']})" if rf["Marca"] else ""
                val_s = f" ~ {formatar_reais(rf['Estimado'])}" if rf["Estimado"] > 0 else ""
                linhas_wpp.append(f"- [ ] {rf['Produto']}{marca_s} — {rf['Faltou']}{val_s}")
        linhas_wpp.append(f"\n💰 *Total estimado:* {formatar_reais(total_falt)}")
        st.markdown("### 📲 Lista Pronta para Copiar (WhatsApp)")
        st.code("\n".join(linhas_wpp), language="text")


# ==============================================================================
# GUIA 4: 💲 TABELA DE PREÇOS DO MÊS (step=0.01 LIBERADO!)
# ==============================================================================
elif pagina == "4. 💲 Tabela de Preços do Mês":
    st.markdown(f"## 💲 Tabela de Preços — `{mes_ano_str}`")
    st.caption("Atualize rapidamente os preços unitários do mês (centavos liberados!) e sincronize com o catálogo e o próximo mês.")

    cf_1, cf_2 = st.columns([1.2, 1.5])
    so_sem_preco = cf_1.checkbox("Mostrar apenas itens sem preço (R$ 0,00)", value=False)
    setor_filtro = cf_2.selectbox("Filtrar por Setor:", ["Todos os Setores"] + SETORES_ORDEM)

    df_tab = df_mes.sort_values("Ordem_num").copy()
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
            "Preco": df_tab.apply(
                lambda r: arredondar_moeda(
                    r["PrecoRealUnit_num"] if r["PrecoRealUnit_num"] > 0 else r["PrecoUnit_num"], 2
                ),
                axis=1,
            ).values,
        }
    )

    df_edit_out = st.data_editor(
        df_edit_in,
        use_container_width=True,
        hide_index=True,
        disabled=["Codigo", "Setor", "Produto", "Marca", "Unidade"],
        column_config={
            "Codigo": st.column_config.TextColumn("Código", width="small"),
            "Setor": st.column_config.TextColumn("Setor", width="medium"),
            "Produto": st.column_config.TextColumn("Produto", width="medium"),
            "Marca": st.column_config.TextColumn("Marca", width="medium"),
            "Unidade": st.column_config.TextColumn("Unidade", width="small"),
            "Preco": st.column_config.NumberColumn(
                "Preço (R$)",
                min_value=0.0,
                step=0.01,
                format="%.2f",
                width="small",
            ),
        },
        key=f"editor_precos_{mes_ano_str}",
    )

    if st.button("💾 Salvar Tabela de Preços e Atualizar Catálogo", type="primary", use_container_width=True):
        mapa_novos = {}
        for _, r in df_edit_out.iterrows():
            pr = arredondar_moeda(para_float(r["Preco"], 0.0), 2)
            mapa_novos[str(r["Codigo"]).strip()] = pr

        df_upd = df_mes.copy()
        precos_validos = {}
        for idx_r, r in df_upd.iterrows():
            cod = str(r["Codigo"]).strip()
            if cod in mapa_novos:
                pr = mapa_novos[cod]
                df_upd.at[idx_r, "PrecoUnit_num"] = pr
                if not df_upd.at[idx_r, "Comprado_bool"] or df_upd.at[idx_r, "PrecoRealUnit_num"] <= 0:
                    df_upd.at[idx_r, "PrecoRealUnit_num"] = pr
                if df_upd.at[idx_r, "Planejado_bool"]:
                    df_upd.at[idx_r, "SubtotalPrev_num"] = arredondar_moeda(r["QtdPlanejada_num"] * pr, 2)
                if pr > 0:
                    precos_validos[cod] = pr

        salvar_mes(sh, df_upd, mes_int, ano_int)
        df_cat = propagar_precos_para_catalogo_e_proximo_mes(gc, sh, df_cat, precos_validos, mes_int, ano_int)
        st.session_state["dados_mes_cache"] = (sh, df_cat, df_upd, fech_mes)
        st.session_state.pop("conf_draft_df", None)
        st.session_state["msg_global"] = "✅ Tabela de preços atualizada (com centavos) e sincronizada!"
        st.rerun()


# ==============================================================================
# GUIA 5: 📊 RELATÓRIO / HISTÓRICO ANUAL
# ==============================================================================
elif pagina == "5. 📊 Relatório / Histórico":
    st.markdown(f"## 📊 Relatório & Histórico — `Compras {ano_int}`")
    df_res = carregar_resumo_anual(sh)

    if df_res.empty:
        st.info("Ainda não há fechamentos registrados neste ano.")
    else:
        num_cols = [
            "TotalMercadoPrev",
            "TotalFarmaciaPrev",
            "TotalMercadoRealBruto",
            "DescontoClube",
            "TotalMercadoRealLiq",
            "TotalFarmaciaReal",
            "DinheiroMercado",
            "BradescoDebito",
            "BradescoCredito",
            "MercadoPagoDebito",
            "MercadoPagoCredito",
            "NubankDebito",
            "NubankCredito",
            "TranspIdaValor",
            "TranspVoltaValor",
            "TotalTransporte",
            "TotalGeral",
        ]
        df_r = df_res.copy()
        for c in num_cols:
            df_r[c] = df_r[c].apply(lambda x: arredondar_moeda(para_float(x, 0.0), 2))

        k1, k2, k3 = st.columns(3)
        k1.metric("🛒 Total Mercado (Ano)", formatar_reais(df_r["TotalMercadoRealLiq"].sum()))
        k2.metric("💊 Total Farmácia (Ano)", formatar_reais(df_r["TotalFarmaciaReal"].sum()))
        k3.metric("💰 Total Geral (Ano)", formatar_reais(df_r["TotalGeral"].sum()))

        st.markdown("### 📅 Resumo por Mês")
        vis = pd.DataFrame(
            {
                "Mês/Ano": df_r["MesAno"],
                "Data": df_r["DataCompra"],
                "Mercado Prev.": df_r["TotalMercadoPrev"].apply(formatar_reais),
                "Mercado Líq.": df_r["TotalMercadoRealLiq"].apply(formatar_reais),
                "Clube": df_r["DescontoClube"].apply(formatar_reais),
                "Farmácia": df_r["TotalFarmaciaReal"].apply(formatar_reais),
                "Transporte": df_r["TotalTransporte"].apply(formatar_reais),
                "Total Geral": df_r["TotalGeral"].apply(formatar_reais),
            }
        )
        st.dataframe(vis, use_container_width=True, hide_index=True)

        st.markdown("### 💳 Abertura por Forma de Pagamento (Ano)")
        totais_pag = {fp: 0.0 for fp in FORMAS_PAGAMENTO}
        for _, r in df_r.iterrows():
            # Mercado em dinheiro usa o líquido até o limite entregue, ou valor líquido se tudo dinheiro
            merc_din = min(r["DinheiroMercado"], r["TotalMercadoRealLiq"]) if r["DinheiroMercado"] > 0 else 0.0
            totais_pag["Dinheiro"] += merc_din
            totais_pag["Bradesco - Débito"] += r["BradescoDebito"]
            totais_pag["Bradesco - Crédito"] += r["BradescoCredito"]
            totais_pag["Mercado Pago - Débito"] += r["MercadoPagoDebito"]
            totais_pag["Mercado Pago - Crédito"] += r["MercadoPagoCredito"]
            totais_pag["Nubank - Débito"] += r["NubankDebito"]
            totais_pag["Nubank - Crédito"] += r["NubankCredito"]

            pf = str(r["PagFarmacia"]).strip()
            if pf in totais_pag:
                totais_pag[pf] += r["TotalFarmaciaReal"]
            pi = str(r["TranspIdaPag"]).strip()
            if pi in totais_pag:
                totais_pag[pi] += r["TranspIdaValor"]
            pv = str(r["TranspVoltaPag"]).strip()
            if pv in totais_pag:
                totais_pag[pv] += r["TranspVoltaValor"]

        df_pag = pd.DataFrame(
            [
                {"Forma de Pagamento": k, "Total Acumulado": formatar_reais(v)}
                for k, v in totais_pag.items()
                if v > 0
            ]
        )
        if not df_pag.empty:
            st.dataframe(df_pag, use_container_width=True, hide_index=True)


# ==============================================================================
# GUIA 6: 🗂️ CADASTRO DE PRODUTOS (step=0.01 LIBERADO!)
# ==============================================================================
elif pagina == "6. 🗂️ Cadastro de Produtos":
    st.markdown("## 🗂️ Cadastro de Produtos (Catálogo Mestre)")

    with st.expander("➕ Cadastrar Novo Produto Fixo", expanded=False):
        with st.form("form_novo_produto", clear_on_submit=True):
            n_setor = st.selectbox("Setor:", SETORES_ORDEM)
            nc1, nc2 = st.columns(2)
            n_prod = nc1.text_input("Nome do Produto:")
            n_m1 = nc2.text_input("Marca 1 / Descrição:")
            nc3, nc4 = st.columns(2)
            n_m2 = nc3.text_input("Marca 2 / Observação:")
            n_un = nc4.text_input("Unidade:", value="Unidade")
            nc5, nc6 = st.columns(2)
            n_qtd = nc5.number_input("Qtd Padrão:", min_value=0.01, step=0.1, value=1.0, format="%.2f")
            n_pr = nc6.number_input("Preço Referência (R$):", min_value=0.0, step=0.01, value=0.0, format="%.2f")
            ok_novo = st.form_submit_button("💾 Adicionar ao Catálogo", type="primary", use_container_width=True)

        if ok_novo and n_prod.strip():
            novo_cod = gerar_proximo_codigo(df_cat["Codigo"].tolist(), n_setor)
            nova_ord = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 200
            nova_linha = pd.DataFrame(
                [
                    {
                        "Ordem": nova_ord,
                        "Codigo": novo_cod,
                        "Setor": n_setor,
                        "Produto": n_prod.strip(),
                        "Marca1": n_m1.strip(),
                        "Marca2": n_m2.strip(),
                        "Unidade": n_un.strip() or "Unidade",
                        "QtdPadrao": n_qtd,
                        "UltimoPreco": arredondar_moeda(n_pr, 2),
                        "Ordem_num": nova_ord,
                        "QtdPadrao_num": n_qtd,
                        "UltimoPreco_num": arredondar_moeda(n_pr, 2),
                    }
                ]
            )
            df_cat = pd.concat([df_cat, nova_linha], ignore_index=True)
            salvar_catalogo(sh, df_cat)
            st.session_state.pop("dados_mes_cache", None)
            st.session_state["msg_global"] = f"✅ Produto '{n_prod.strip()}' ({novo_cod}) cadastrado!"
            st.rerun()

    st.caption("Edite rótulos, marcas, unidades, quantidades padrão ou preços de referência abaixo:")
    df_cat_edit_in = pd.DataFrame(
        {
            "Ordem": df_cat["Ordem_num"].astype(int).values,
            "Codigo": df_cat["Codigo"].values,
            "Setor": df_cat["Setor"].values,
            "Produto": df_cat["Produto"].values,
            "Marca1": df_cat["Marca1"].values,
            "Marca2": df_cat["Marca2"].values,
            "Unidade": df_cat["Unidade"].values,
            "QtdPadrao": df_cat["QtdPadrao_num"].values,
            "UltimoPreco": df_cat["UltimoPreco_num"].values,
        }
    )

    df_cat_edit_out = st.data_editor(
        df_cat_edit_in,
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        column_config={
            "Ordem": st.column_config.NumberColumn("Ordem", step=1, format="%d", width="small"),
            "Codigo": st.column_config.TextColumn("Código", width="small"),
            "Setor": st.column_config.SelectboxColumn("Setor", options=SETORES_ORDEM, width="medium"),
            "Produto": st.column_config.TextColumn("Produto", width="medium"),
            "Marca1": st.column_config.TextColumn("Marca 1", width="medium"),
            "Marca2": st.column_config.TextColumn("Marca 2", width="medium"),
            "Unidade": st.column_config.TextColumn("Unidade", width="small"),
            "QtdPadrao": st.column_config.NumberColumn("Qtd Padrão", min_value=0.0, step=0.1, format="%.2f"),
            "UltimoPreco": st.column_config.NumberColumn("Último Preço (R$)", min_value=0.0, step=0.01, format="%.2f"),
        },
        key="editor_catalogo_mestre",
    )

    if st.button("💾 Salvar Alterações do Catálogo", type="primary", use_container_width=True):
        df_cat_novo = normalizar_df_catalogo(df_cat_edit_out)
        salvar_catalogo(sh, df_cat_novo)
        # Sincroniza rótulos/unidades alterados com o mês ativo sem perder marcações/compras
        mapa_cat = {r["Codigo"]: r for _, r in df_cat_novo.iterrows()}
        df_m_upd = df_mes.copy()
        for idx_r, r in df_m_upd.iterrows():
            cod = str(r["Codigo"]).strip()
            if cod in mapa_cat:
                rc = mapa_cat[cod]
                df_m_upd.at[idx_r, "Ordem_num"] = rc["Ordem_num"]
                df_m_upd.at[idx_r, "Setor"] = rc["Setor"]
                df_m_upd.at[idx_r, "Produto"] = rc["Produto"]
                df_m_upd.at[idx_r, "Marca1"] = rc["Marca1"]
                df_m_upd.at[idx_r, "Marca2"] = rc["Marca2"]
                df_m_upd.at[idx_r, "Unidade"] = rc["Unidade"]
                df_m_upd.at[idx_r, "QtdPadrao_num"] = rc["QtdPadrao_num"]
        salvar_mes(sh, df_m_upd, mes_int, ano_int)
        st.session_state.pop("dados_mes_cache", None)
        st.session_state.pop("conf_draft_df", None)
        st.session_state["msg_global"] = "✅ Catálogo Mestre salvo e sincronizado com o mês ativo!"
        st.rerun()

# === FIM DO CÓDIGO - VERSÃO v.1.23.6 ===
