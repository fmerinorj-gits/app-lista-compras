# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.23.2 ===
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

VERSAO_APP = "v.1.23.2"
FUSO_BR = timezone(timedelta(hours=-3))
TAMANHO_LOGO_PX = 120  # Ajuste aqui o tamanho do logo "By Tiko" no topo se desejar

st.set_page_config(
    page_title="Lista de Compras & Mercado",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ==============================================================================
# LOGO BY TIKO (CARREGAMENTO E OTIMIZAÇÃO AUTOMÁTICA NO REPOSITÓRIO)
# ==============================================================================
def localizar_arquivo_logo():
    base_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    candidatos = [
        "Logo By Tiko.png",
        "logo_by_tiko.png",
        "Logo_By_Tiko.png",
        "logo.png",
        os.path.join("assets", "Logo By Tiko.png"),
        os.path.join("assets", "logo_by_tiko.png"),
    ]
    for pasta in (base_dir, os.getcwd()):
        for nome in candidatos:
            caminho = os.path.join(pasta, nome)
            if os.path.isfile(caminho):
                return caminho
    for pasta in (base_dir, os.getcwd()):
        try:
            for arq in os.listdir(pasta):
                low = arq.lower()
                if low.endswith((".png", ".jpg", ".jpeg", ".webp")) and ("tiko" in low or "logo" in low):
                    caminho = os.path.join(pasta, arq)
                    if os.path.isfile(caminho):
                        return caminho
        except Exception:
            pass
    return ""


@st.cache_data(show_spinner=False)
def _otimizar_logo_base64(caminho, mtime):
    try:
        from PIL import Image

        with Image.open(caminho) as img:
            img = img.convert("RGBA")
            img.thumbnail((256, 256), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        try:
            with open(caminho, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except Exception:
            return ""


def carregar_logo_base64():
    caminho = localizar_arquivo_logo()
    if not caminho:
        return ""
    try:
        mtime = os.path.getmtime(caminho)
    except Exception:
        mtime = 0
    return _otimizar_logo_base64(caminho, mtime)


def renderizar_logo_topo():
    b64 = carregar_logo_base64()
    if b64:
        html_logo = (
            f'<div class="logo-topo-wrap">'
            f'<img class="logo-topo-img" src="data:image/png;base64,{b64}" '
            f'width="{TAMANHO_LOGO_PX}" height="{TAMANHO_LOGO_PX}" alt="By Tiko" />'
            f'</div>'
        )
        st.markdown(html_logo, unsafe_allow_html=True)


# ==============================================================================
# ESTILO AMOLED 100% PRETO (#000000), ESPAÇAMENTO SUPERIOR E FOCO NEON BY TIKO
# ==============================================================================
st.markdown(
    """
    <style>
        /* Fundo 100% Preto Puro AMOLED (economia real de bateria em telas OLED) */
        html, body, .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"],
        [data-testid="stHeader"],
        [data-testid="stBottom"],
        [data-testid="stToolbar"] {
            background-color: #000000 !important;
        }
        [data-testid="stSidebar"],
        [data-testid="stSidebarContent"],
        section[data-testid="stSidebar"] > div {
            background-color: #000000 !important;
            border-right: 1px solid #1f2937 !important;
        }
        /* Espaço seguro no topo para a barra do Streamlit não cortar o logo/título */
        .block-container {
            padding-top: 3.3rem !important;
            padding-bottom: 3rem !important;
            max-width: 820px;
            background-color: #000000 !important;
        }
        /* Superfícies escuras puras para inputs, cartões e expanders */
        div[data-testid="stExpander"] details {
            background-color: #000000 !important;
            border: 1px solid #262626 !important;
            border-radius: 10px !important;
            transition: box-shadow 0.25s ease, border-color 0.25s ease;
        }
        div[data-testid="stExpander"] details summary {
            background-color: #050505 !important;
            border-radius: 10px !important;
        }
        div[data-testid="stExpander"] details summary p {
            font-weight: 700;
            font-size: 0.96rem;
        }
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div,
        div[data-baseweb="textarea"] > div {
            background-color: #080808 !important;
            border-color: #262626 !important;
        }
        div[data-testid="stMetric"] {
            background-color: #050505 !important;
            border: 1px solid #1f2937 !important;
            border-radius: 10px !important;
            padding: 8px 10px !important;
        }
        /* Logo By Tiko centralizado no topo */
        .logo-topo-wrap {
            display: flex;
            justify-content: center;
            align-items: center;
            margin: 0 auto 10px auto;
        }
        .logo-topo-img {
            border-radius: 50%;
            object-fit: cover;
            filter: drop-shadow(0 0 12px rgba(0, 180, 255, 0.55));
        }
        .card-dinheiro {
            background: rgba(20, 83, 45, 0.28);
            border: 1px solid #22c55e;
            border-radius: 10px;
            padding: 10px 14px;
            margin: 8px 0 12px 0;
            font-size: 0.92rem;
        }
        .badge-azul {
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            background: rgba(59, 130, 246, 0.25);
            color: #93c5fd;
            border: 1px solid #3b82f6;
            border-radius: 6px;
            padding: 1px 6px;
            margin-left: 4px;
        }
        .item-titulo {
            font-weight: 700;
            font-size: 0.98rem;
            line-height: 1.25;
        }
        .item-sub {
            font-size: 0.80rem;
            opacity: 0.78;
        }
        /* Marcadores invisíveis para o Foco Neon Azul By Tiko (interno + externo para 100% de compatibilidade) */
        .marcador-foco-dentro, .marcador-ok-dentro,
        .marcador-foco-fora, .marcador-ok-fora {
            display: none !important;
        }
        div[data-testid="stElementContainer"]:has(.marcador-foco-dentro),
        div[data-testid="stElementContainer"]:has(.marcador-ok-dentro),
        div[data-testid="stElementContainer"]:has(.marcador-foco-fora),
        div[data-testid="stElementContainer"]:has(.marcador-ok-fora),
        div.element-container:has(.marcador-foco-dentro),
        div.element-container:has(.marcador-ok-dentro),
        div.element-container:has(.marcador-foco-fora),
        div.element-container:has(.marcador-ok-fora) {
            display: none !important;
            height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }
        /* FOCO BRILHANTE NEON AZUL BY TIKO NO PRÓXIMO SETOR DA VEZ */
        div[data-testid="stExpander"]:has(.marcador-foco-dentro) details,
        div[data-testid="stElementContainer"]:has(.marcador-foco-fora) + div[data-testid="stElementContainer"] div[data-testid="stExpander"] details,
        div.element-container:has(.marcador-foco-fora) + div.element-container div[data-testid="stExpander"] details {
            border: 2px solid #00c8ff !important;
            border-radius: 10px !important;
            box-shadow:
                0 0 18px rgba(0, 168, 255, 0.92),
                0 0 6px rgba(0, 229, 255, 1.0),
                inset 0 0 12px rgba(0, 180, 255, 0.28) !important;
            background: linear-gradient(90deg, rgba(0, 102, 255, 0.22), rgba(0, 200, 255, 0.08)) !important;
        }
        div[data-testid="stExpander"]:has(.marcador-foco-dentro) details summary,
        div[data-testid="stElementContainer"]:has(.marcador-foco-fora) + div[data-testid="stElementContainer"] div[data-testid="stExpander"] details summary {
            background: linear-gradient(90deg, rgba(0, 102, 255, 0.28), rgba(0, 200, 255, 0.12)) !important;
            color: #ffffff !important;
        }
        /* Setor já 100% concluído (verde discreto sobre preto AMOLED) */
        div[data-testid="stExpander"]:has(.marcador-ok-dentro) details,
        div[data-testid="stElementContainer"]:has(.marcador-ok-fora) + div[data-testid="stElementContainer"] div[data-testid="stExpander"] details {
            border: 1px solid rgba(34, 197, 94, 0.48) !important;
            background-color: #020804 !important;
            opacity: 0.78;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# CONSTANTES, SETORES E CATÁLOGO OFICIAL (v.1.23)
# ==============================================================================
SETOR_FARMACIA = "💊 Antes do Mercado: Farmácia"
SETOR_L_ANTIGO = "➕ Setor L: Extras"
SETOR_L_NOVO = "🥤 Setor L: Bebidas e Afins"

SETORES_ORDEM = [
    "💊 Antes do Mercado: Farmácia",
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
    "🥤 Setor L: Bebidas e Afins",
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

UNIDADES_DISPONIVEIS = [
    "Unidade",
    "Kg",
    "Pacote (1Kg)",
    "Pacote (5Kg)",
    "Pacote (0,5Kg)",
    "Pacote (500g)",
    "Pacote (6 Unid.)",
    "Pacote (16 Rolos)",
    "Pacote (12 Rolos)",
    "Pacote (4 Rolos)",
    "Garrafa (2L)",
    "Garrafa (500ml)",
    "Litro",
    "Lata",
    "Pacote",
    "Caixa",
    "Caixa Pequena",
    "Saco",
    "Saco / Unidade",
    "Vidro",
    "Refil",
    "Rolo",
    "Saquinho",
    "Tubo",
    "Pote",
    "Bifes",
    "Caixa (30 Comprimidos)",
    "Frasco (0,5 Litro)",
    "Unidade (100g)",
    "Unidade / Kit",
]

COLUNAS_CATALOGO = [
    "Ordem", "Codigo", "Setor", "Produto", "Marca1", "Marca2",
    "QtdPadrao", "Unidade", "PrecoRef", "Ativo"
]

COLUNAS_MES = [
    "Ordem", "Codigo", "Setor", "Produto", "Marca1", "Marca2", "Unidade",
    "Planejado", "QtdPlanejada", "PrecoUnit", "SubtotalPlanejado",
    "Comprado", "QtdComprada", "PrecoRealUnit", "SubtotalReal", "ObsMes"
]

COLUNAS_RESUMO = [
    "MesAno", "DataCompra",
    "TotalMercadoPlan", "TotalMercadoRealBruto", "DescontoClube", "TotalMercadoRealLiq",
    "TotalFarmaciaPlan", "TotalFarmaciaReal", "PagFarmacia",
    "Dinheiro", "BradescoDeb", "BradescoCred", "MPDeb", "MPCred", "NubankDeb", "NubankCred",
    "TranspIdaPag", "TranspIdaVal", "TranspVoltaPag", "TranspVoltaVal",
    "TotalGeralReal", "ObsFechamento"
]

# Tuplas: (Ordem, Codigo, Setor, Produto, Marca1, Marca2_Obs, QtdPadrao, Unidade)
CATALOGO_INICIAL = [
    # 💊 ANTES DO MERCADO: FARMÁCIA
    (1, "F1", "💊 Antes do Mercado: Farmácia", "Neosoro", "--", "-", 9.0, "Unidade"),
    (2, "F2", "💊 Antes do Mercado: Farmácia", "Alprazolam 0,5mg", "--", "Caixa 30 Comprimidos", 1.0, "Caixa (30 Comprimidos)"),
    (3, "F3", "💊 Antes do Mercado: Farmácia", "Bupropiona 150mg - 12H", "--", "Caixa 30 Comprimidos", 1.0, "Caixa (30 Comprimidos)"),

    # 🥩 SETOR A: AÇOUGUE / SALGADOS / CONGELADOS
    (4, "#62", "🥩 Setor A: Açougue/Salgados/Congelados", "Peito de Frango sem osso", "Sadia", "-", 4.0, "Kg"),
    (5, "#64", "🥩 Setor A: Açougue/Salgados/Congelados", "Patinho ou Chã MOÍDO", "Magro", "No máximo 2,5Kg", 2.5, "Kg"),
    (6, "#65", "🥩 Setor A: Açougue/Salgados/Congelados", "Costela Magra", "--", "Ref. 1,5Kg", 1.5, "Kg"),
    (7, "#63", "🥩 Setor A: Açougue/Salgados/Congelados", "Bifes", "4 Bifes", "Peso da balança", 1.0, "Kg"),
    (8, "#61", "🥩 Setor A: Açougue/Salgados/Congelados", "Sal fino", "Lebre", "Ita", 1.0, "Kg"),
    (9, "#70", "🥩 Setor A: Açougue/Salgados/Congelados", "Batata Pré Frita", "--", "Pacote fechado (1Kg ou 2Kg)", 1.0, "Pacote"),

    # 🧀 SETOR B: LATICÍNIOS / FRIOS
    (10, "#58", "🧀 Setor B: Laticínios/Frios", "Requeijão Light", "Itambé", "200gr", 4.0, "Unidade"),
    (11, "#59", "🧀 Setor B: Laticínios/Frios", "Requeijão Zero lactose", "Itambé", "200gr", 8.0, "Unidade"),
    (12, "#60", "🧀 Setor B: Laticínios/Frios", "Iogurte Natural", "--", "-", 2.0, "Unidade"),
    (13, "#9", "🧀 Setor B: Laticínios/Frios", "Leite Molico ou Desnatado", "--", "-", 14.0, "Litro"),
    (14, "#10", "🧀 Setor B: Laticínios/Frios", "Leite de sem Lactose ou de Soja", "--", "-", 12.0, "Litro"),

    # 🍞 SETOR C: PADARIA
    (15, "#67", "🍞 Setor C: Padaria", "Pão de forma milho ou leite", "--", "-", 2.0, "Saco"),
    (16, "#68", "🍞 Setor C: Padaria", "Pão de forma Integral 67%", "Wickbold", "-", 2.0, "Saco"),

    # ☕ SETOR D: FARELOS, CAFÉ
    (17, "#44", "☕ Setor D: Farelos, Café", "Aveia em flocos ou farinha", "Quaker", "-", 2.0, "Caixa"),
    (18, "#35", "☕ Setor D: Farelos, Café", "Farinha Láctea", "Nestlé", "Genérica", 1.0, "Saco"),
    (19, "#39", "☕ Setor D: Farelos, Café", "Ovomaltine", "--", "-", 1.0, "Saco"),
    (20, "#71", "☕ Setor D: Farelos, Café", "Amido", "--", "-", 1.0, "Caixa Pequena"),
    (21, "#72", "☕ Setor D: Farelos, Café", "Leite em pó integral", "--", "-", 1.0, "Saco / Unidade"),
    (22, "#73", "☕ Setor D: Farelos, Café", "Café solúvel", "Matinal", "-", 1.0, "Saco / Unidade"),
    (23, "#33", "☕ Setor D: Farelos, Café", "Pó de café", "Evoluto Premium", "Pacote 0,5 Kg", 1.0, "Pacote (0,5Kg)"),
    (24, "#34", "☕ Setor D: Farelos, Café", "Filtro de café - 102", "Melitta", "Pimpinela", 1.0, "Caixa"),
    (25, "#36", "☕ Setor D: Farelos, Café", "Erva Mate", "Leão", "Gr", 1.0, "Caixa"),

    # 🧄 SETOR E: HORTIFRUTI
    (26, "#69", "🧄 Setor E: Hortifruti", "Alho", "Ref. 4 Cabeças", "Peso da balança", 0.3, "Kg"),

    # 🍪 SETOR F: DOCES, COMPLEMENTOS E BISCOITOS
    (27, "#74", "🍪 Setor F: Doces, Complementos e Biscoitos", "Fermento em pó", "Royal", "-", 1.0, "Pote"),
    (28, "#42", "🍪 Setor F: Doces, Complementos e Biscoitos", "Geleia - Uva - Pêssego - Morango - Damasco", "Ritter", "Predilecta", 3.0, "Unidade"),
    (29, "#43", "🍪 Setor F: Doces, Complementos e Biscoitos", "Goiabada Fina – Não cascão", "Predilecta", "-", 1.0, "Unidade"),
    (30, "#40", "🍪 Setor F: Doces, Complementos e Biscoitos", "Creme de Leite SEM LACTOSE", "--", "-", 1.0, "Caixa"),
    (31, "#41", "🍪 Setor F: Doces, Complementos e Biscoitos", "Leite Condensado SEM LACTOSE", "--", "-", 1.0, "Caixa"),
    (32, "#75", "🍪 Setor F: Doces, Complementos e Biscoitos", "Coco ralado", "Sococo", "-", 1.0, "Saco"),
    (33, "#37", "🍪 Setor F: Doces, Complementos e Biscoitos", "Biscoito Cristal", "Marilan", "(3X Econômico)", 1.0, "Pacote"),
    (34, "#38", "🍪 Setor F: Doces, Complementos e Biscoitos", "Biscoito Maisena", "--", "-", 1.0, "Pacote"),

    # 🪥 SETOR G: HIGIENE PESSOAL E PERFUMARIA
    (35, "#28", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Creme dental", "Sensodyne “Original”", "-", 1.0, "Tubo"),
    (36, "#29A", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Shampoo", 'Seda "Roxo"', "Individual", 1.0, "Unidade"),
    (37, "#30A", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Condicionador", 'Seda "Roxo"', "Individual", 1.0, "Unidade"),
    (38, "#29K", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Kit Shampoo + Condicionador", 'Seda "Roxo"', "Embalagem Econômica", 1.0, "Unidade"),
    (39, "#29B", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Shampoo", "Pantene Liso Extremo", "Individual", 1.0, "Unidade"),
    (40, "#30B", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Condicionador", "Pantene Liso Extremo", "Individual", 1.0, "Unidade"),
    (41, "#30K", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Kit Shampoo + Condicionador", "Pantene Liso Extremo", "Embalagem Econômica", 1.0, "Unidade"),
    (42, "#31P", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Sabonete (Pack c/ 6)", "Protex", "Erva Doce - Pacote Fechado", 1.0, "Pacote (6 Unid.)"),
    (43, "#31U", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Sabonete (Unidade Avulsa)", "Protex", "Erva Doce - Se não houver Pack", 6.0, "Unidade"),
    (44, "#32", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Cotonetes", "Johnson’s", "-", 1.0, "Caixa"),
    (45, "#76", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Desodorante Sem perfume", "--", "-", 1.0, "Lata"),
    (46, "#77", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Escova Dental", "--", "-", 1.0, "Unidade"),

    # 🧻 SETOR H: SACOS, PAPÉIS E DESCARTÁVEIS
    (47, "#78", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Pastilhas Pato Purific", "Limão", "-", 1.0, "Caixa"),
    (48, "#23", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Rolo de Sacos", "29cm", "-", 1.0, "Rolo"),
    (49, "#24", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Toalha", "Snob", "Social", 1.0, "Pacote"),
    (50, "#25", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Filme PVC - 30 mts - Sem picotes", "--", "-", 1.0, "Rolo"),
    (51, "#26A", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Hig. (Pacote 16 Rolos)", "Personal VIP - Mimmo", "Urso Bege c/Lilás", 1.0, "Pacote (16 Rolos)"),
    (52, "#26B", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Hig. (Pacote 12 Rolos)", "Personal VIP - Mimmo", "Urso Bege c/Lilás", 1.0, "Pacote (12 Rolos)"),
    (53, "#26C", "🧻 Setor H: Sacos, Papéis e Descartáveis", "Papel Hig. (Pacote 4 Rolos)", "Personal VIP - Mimmo", "Urso Bege c/Lilás", 1.0, "Pacote (4 Rolos)"),

    # 🧼 SETOR I: LIMPEZA
    (54, "#13", "🧼 Setor I: Limpeza", "Cloro (não água sanitária)", "Pró Water", "Garrafa 2 Litros", 1.0, "Garrafa (2L)"),
    (55, "#14", "🧼 Setor I: Limpeza", "“Cheirinho” para chão", "Casa & Perfume", "-", 1.0, "Vidro"),
    (56, "#16", "🧼 Setor I: Limpeza", "Sabão de coco neutro", "Ypê", "Palmeira", 1.0, "Unidade"),
    (57, "#17", "🧼 Setor I: Limpeza", "Desengordurante", "Veja", "Cif", 1.0, "Refil"),
    (58, "#18", "🧼 Setor I: Limpeza", "Sapólio Radium – Cloro pó", "--", "-", 1.0, "Unidade"),
    (59, "#27", "🧼 Setor I: Limpeza", "Álcool com Eucalipto", "--", "-", 1.0, "Litro"),
    (60, "#15", "🧼 Setor I: Limpeza", "Detergente - Transparente", "Ypê", "-", 3.0, "Unidade"),
    (61, "#11", "🧼 Setor I: Limpeza", "Sabão em pó AZUL", "Ypê", "Caixa / Pacote fechado", 1.0, "Caixa"),
    (62, "#12", "🧼 Setor I: Limpeza", "Amaciante Confort Concent.", "Bebê Hipoalergênico", "Frasco 0,5 Litro", 1.0, "Frasco (0,5 Litro)"),
    (63, "#19", "🧼 Setor I: Limpeza", "Bombril", "--", "-", 1.0, "Saquinho"),
    (64, "#20", "🧼 Setor I: Limpeza", "Pano de Pia - Amarelo", "3M", "-", 1.0, "Saquinho"),
    (65, "#21", "🧼 Setor I: Limpeza", "Esponja 3 ou 4 unidades", "Ypê", "3M", 1.0, "Saquinho"),
    (66, "#22A", "🧼 Setor I: Limpeza", "Saco de Lixo", "+Forte Reforçado - 50 Lts.", "-", 1.0, "Pacote"),
    (67, "#22B", "🧼 Setor I: Limpeza", "Saco de Lixo", "+Forte Reforçado - 100 Lts.", "-", 1.0, "Pacote"),

    # 🥫 SETOR J: MERCEARIA (LATAS E CONDIMENTOS)
    (68, "#66", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Colorau", "--", "-", 1.0, "Saquinho"),
    (69, "#45", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Maionese (com bico)", "Hellmann's", "Heinz (2 Pequenas / 1 Grande / Pote)", 1.0, "Unidade"),
    (70, "#46", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Atum – Água (Light) - Sólido", "Gomes da Costa", "-", 2.0, "Lata"),
    (71, "#47", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Óleo de soja", "--", "-", 1.0, "Litro"),
    (72, "#48", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Vinagre de Maçã", "--", "Garrafa 500ml", 1.0, "Garrafa (500ml)"),
    (73, "#49", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Azeite de Oliva 0,2% ou 0,5%", "Andorinha", "Gallo", 1.0, "Vidro"),
    (74, "#50", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Milho em lata", "Pramesa", "Predilecta", 2.0, "Lata"),
    (75, "#51", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Molho Shoyo Premium", "Sakura", "Ajinoshoyo", 1.0, "Pote"),
    (76, "#52", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Ketchup - Sem pimenta", "Pramesa", "Hellmann's", 1.0, "Unidade"),
    (77, "#53", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Mostarda", "Pramesa", "Hellmann's", 1.0, "Unidade"),
    (78, "#54", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Champignon", "Pramesa", "1 Pequeno", 1.0, "Vidro"),
    (79, "#55", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Batata Palha – não fina", "Elma Chips", "Sacos Grandes", 3.0, "Saquinho"),
    (80, "#56", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Macarrão de Arroz", "Urbano", "Pacote 500g", 1.0, "Pacote (500g)"),
    (81, "#57", "🥫 Setor J: Mercearia (Latas e Condimentos)", "Queijo ralado", "Vigor", "Président (100g)", 1.0, "Unidade (100g)"),

    # 🌾 SETOR K: MERCEARIA (GRÃOS)
    (82, "#1", "🌾 Setor K: Mercearia (Grãos)", "Arroz Branco", "Tio João", "Tio Mingote", 1.0, "Pacote (5Kg)"),
    (83, "#2", "🌾 Setor K: Mercearia (Grãos)", "Feijão manteiga ou vermelho", "--", "Pacote 0,5 Kg", 1.0, "Pacote (0,5Kg)"),
    (84, "#3", "🌾 Setor K: Mercearia (Grãos)", "Feijão Branco", "--", "Pacote 0,5 Kg", 1.0, "Pacote (0,5Kg)"),
    (85, "#4", "🌾 Setor K: Mercearia (Grãos)", "Feijão preto", "Tio João", "Máximo", 1.0, "Pacote (1Kg)"),
    (86, "#5", "🌾 Setor K: Mercearia (Grãos)", "Farinha de Mesa Fina Torrada", "Granfino", "Pacote 0,5 Kg", 1.0, "Pacote (0,5Kg)"),
    (87, "#6", "🌾 Setor K: Mercearia (Grãos)", "Farinha de Trigo (sem fermento)", "D. Benta", "Boa Sorte", 1.0, "Pacote (1Kg)"),
    (88, "#7", "🌾 Setor K: Mercearia (Grãos)", "Milharina ou Fubá Mimoso", "Granfino", "Pacote 0,5 Kg", 1.0, "Pacote (0,5Kg)"),
    (89, "#8", "🌾 Setor K: Mercearia (Grãos)", "Açúcar", "União", "Neve", 3.0, "Pacote (1Kg)"),

    # 🥤 SETOR L: BEBIDAS E AFINS (SOMADO AO MERCADO)
    (90, "#81", "🥤 Setor L: Bebidas e Afins", "Refrigerante", "Kuat Zero / Guaraná / Coca", "Pet 2L", 1.0, "Garrafa (2L)"),
]

GRUPOS_SHAMPOO_EQUIV = [
    {"avulsos": ["#29A", "#30A"], "kit": "#29K", "todos": {"#29A", "#30A", "#29K"}},
    {"avulsos": ["#29B", "#30B"], "kit": "#30K", "todos": {"#29B", "#30B", "#30K"}},
]

GRUPOS_ALTERNATIVAS = [
    {"nome": "Sabonete Protex", "codigos": ["#31P", "#31U"]},
    {"nome": "Papel Higiênico", "codigos": ["#26A", "#26B", "#26C"]},
]


# ==============================================================================
# UTILITÁRIOS DE FORMATAÇÃO, CONVERSÃO, DATAS E PROTEÇÃO GOOGLE SHEETS
# ==============================================================================
def agora_br():
    return datetime.now(FUSO_BR)


def obter_mes_ano_anterior(mes_ano_str):
    try:
        m_s, a_s = str(mes_ano_str).strip().split(" ")
        m, a = int(m_s), int(a_s)
        if m == 1:
            return f"12 {a - 1}"
        return f"{m - 1:02d} {a}"
    except Exception:
        return ""


def obter_mes_ano_seguinte(mes_ano_str):
    try:
        m_s, a_s = str(mes_ano_str).strip().split(" ")
        m, a = int(m_s), int(a_s)
        if m == 12:
            return f"01 {a + 1}"
        return f"{m + 1:02d} {a}"
    except Exception:
        return ""


def arredondar_moeda(valor, casas=2):
    try:
        d = Decimal(str(float(valor)))
        fmt = "0." + ("0" * casas) if casas > 0 else "0"
        return float(d.quantize(Decimal(fmt), rounding=ROUND_HALF_UP))
    except Exception:
        return 0.0


def safe_float(val, padrao=0.0):
    if val is None:
        return padrao
    if isinstance(val, (int, float)):
        if pd.isna(val):
            return padrao
        return float(val)
    s = str(val).strip()
    if not s or s in ("-", "--", "None", "nan", "NaN"):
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


def safe_bool(val):
    if isinstance(val, bool):
        return val
    s = str(val).strip().upper()
    return s in ("TRUE", "VERDADEIRO", "1", "SIM", "YES", "S", "X")


def formatar_reais(val):
    v = arredondar_moeda(safe_float(val), 2)
    texto = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def formatar_num_planilha(val, casas=2):
    v = arredondar_moeda(safe_float(val), casas)
    if casas == 3:
        s = f"{v:.3f}".rstrip("0").rstrip(".")
        if not s:
            s = "0"
        return s.replace(".", ",")
    return f"{v:.2f}".replace(".", ",")


def eh_fracionado(unidade):
    return str(unidade).strip().lower() == "kg"


def normalizar_nome_setor(setor_str):
    s = str(setor_str or "").strip()
    if s == SETOR_L_ANTIGO:
        return SETOR_L_NOVO
    return s if s else SETOR_L_NOVO


def escapar_texto_sheets(texto):
    s = str(texto if texto is not None else "").strip()
    if s.startswith(("+", "=")):
        return "'" + s
    return s


def limpar_marca_lida(marca, codigo=""):
    s = str(marca if marca is not None else "").strip()
    if s.startswith("'"):
        s = s[1:]
    cod = str(codigo).strip()
    if any(err in s.upper() for err in ("#ERROR", "#NAME", "#REF", "#VALUE", "ERROR!")):
        if cod == "#22A":
            return "+Forte Reforçado - 50 Lts."
        if cod == "#22B":
            return "+Forte Reforçado - 100 Lts."
        return "--"
    return s


def formatar_subtitulo_marcas(m1, m2):
    partes = []
    for m in (m1, m2):
        s = str(m if m is not None else "").strip()
        if s and s not in ("-", "--", "Sem marca específica"):
            partes.append(s)
    if not partes:
        return "Sem marca específica"
    return " • ".join(partes)


def executar_com_retry(func, *args, tentativas=5, espera_base=1.5, **kwargs):
    ultimo_erro = None
    for i in range(tentativas):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            ultimo_erro = e
            msg = str(e)
            if any(k in msg for k in ("429", "Quota", "Rate", "500", "502", "503", "504", "Connection")):
                time.sleep(espera_base * (i + 1))
            else:
                raise
    raise ultimo_erro


# ==============================================================================
# CONEXÃO GOOGLE SHEETS / DRIVE
# ==============================================================================
@st.cache_resource(show_spinner=False)
def conectar_gspread():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_dict = None
    for chave in (
        "gcp_service_account",
        "google_service_account",
        "service_account",
        "google_credentials",
        "google",
    ):
        if chave in st.secrets:
            creds_dict = dict(st.secrets[chave])
            break
    if creds_dict is None:
        if "private_key" in st.secrets:
            creds_dict = dict(st.secrets)
        else:
            raise ValueError(
                "Credenciais do robô Google não encontradas em st.secrets "
                "(esperado bloco [gcp_service_account])."
            )
    if "private_key" in creds_dict and isinstance(creds_dict["private_key"], str):
        creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)


def obter_pasta_mercado_id(client):
    for k in ("pasta_mercado_id", "folder_id", "drive_folder_id"):
        if k in st.secrets and st.secrets[k]:
            return str(st.secrets[k]).strip()
    try:
        url = "https://www.googleapis.com/drive/v3/files"
        params = {
            "q": "mimeType='application/vnd.google-apps.folder' and trashed=false",
            "fields": "files(id, name)",
            "pageSize": 100,
        }
        resp = client.http_client.request("get", url, params=params)
        dados = resp.json()
        for f in dados.get("files", []):
            if str(f.get("name", "")).strip().lower() == "mercado":
                return f.get("id")
    except Exception:
        pass
    return None


@st.cache_data(ttl=120, show_spinner=False)
def listar_anos_disponiveis():
    ano_atual = agora_br().year
    anos = {ano_atual, 2026}
    try:
        client = conectar_gspread()
        arquivos = executar_com_retry(client.list_spreadsheet_files)
        for arq in arquivos:
            nome = str(arq.get("name", "")).strip()
            if nome.startswith("Compras "):
                partes = nome.split(" ")
                if len(partes) >= 2 and partes[-1].isdigit() and len(partes[-1]) == 4:
                    anos.add(int(partes[-1]))
    except Exception:
        pass
    for a in range(2026, max(ano_atual + 2, 2031)):
        anos.add(a)
    return sorted(anos)


@st.cache_resource(show_spinner=False)
def abrir_planilha_ano(ano_str):
    client = conectar_gspread()
    nome_planilha = f"Compras {ano_str}"
    try:
        return executar_com_retry(client.open, nome_planilha)
    except gspread.SpreadsheetNotFound:
        pasta_id = obter_pasta_mercado_id(client)
        if pasta_id:
            return executar_com_retry(client.create, nome_planilha, folder_id=pasta_id)
        return executar_com_retry(client.create, nome_planilha)


def abrir_planilha_se_existir(ano_str):
    client = conectar_gspread()
    try:
        return executar_com_retry(client.open, f"Compras {ano_str}")
    except gspread.SpreadsheetNotFound:
        return None


def limpar_cache_dados():
    carregar_df_catalogo.clear()
    carregar_df_mes.clear()
    carregar_resumo_mensal.clear()
    obter_mes_ano_ativo.clear()
    _otimizar_logo_base64.clear()
    for chave_draft in (
        "conf_draft_mes",
        "conf_draft_df",
        "conf_draft_fech",
        "conf_dirty",
        "conf_setor_aberto",
    ):
        st.session_state.pop(chave_draft, None)
    st.session_state["conf_nonce"] = st.session_state.get("conf_nonce", 0) + 1

# ==============================================================================
# CADEIA CONTÍNUA DE PREÇOS ENTRE MESES E VIRADA DE ANO
# ==============================================================================
def ler_precos_aba_mes(mes_ano_ref_str):
    if not mes_ano_ref_str:
        return {}
    ano_ref = mes_ano_ref_str.split(" ")[-1]
    sh_ref = abrir_planilha_se_existir(ano_ref)
    if sh_ref is None:
        return {}
    try:
        ws_ref = executar_com_retry(sh_ref.worksheet, f"{mes_ano_ref_str} Compras")
        vals = executar_com_retry(ws_ref.get_all_values)
    except Exception:
        return {}

    mapa = {}
    for r in vals[1:]:
        if len(r) < 10:
            continue
        cod = str(r[1]).strip()
        if not cod:
            continue
        p_plan = safe_float(r[9], 0.0)
        p_real = safe_float(r[13], 0.0) if len(r) > 13 else 0.0
        pr_melhor = p_real if p_real > 0 else p_plan
        if pr_melhor > 0:
            mapa[cod] = pr_melhor
    return mapa


def propagar_precos_para_mes_seguinte(mes_ano_origem, mapa_precos_atualizados):
    if not mapa_precos_atualizados:
        return
    mes_seg = obter_mes_ano_seguinte(mes_ano_origem)
    if not mes_seg:
        return
    ano_seg = mes_seg.split(" ")[-1]
    sh_seg = abrir_planilha_se_existir(ano_seg)
    if sh_seg is None:
        return

    if mes_seg.startswith("01 "):
        try:
            ws_cat_seg = executar_com_retry(sh_seg.worksheet, "Catalogo")
            vals_cat = executar_com_retry(ws_cat_seg.get_all_values)
            alt_cat = False
            for i in range(1, len(vals_cat)):
                if len(vals_cat[i]) > 8:
                    c = str(vals_cat[i][1]).strip()
                    if c in mapa_precos_atualizados and mapa_precos_atualizados[c] > 0:
                        novo_txt = formatar_num_planilha(mapa_precos_atualizados[c], 2)
                        if vals_cat[i][8] != novo_txt:
                            vals_cat[i][8] = novo_txt
                            alt_cat = True
            if alt_cat:
                executar_com_retry(ws_cat_seg.clear)
                executar_com_retry(ws_cat_seg.append_rows, vals_cat, value_input_option="USER_ENTERED")
        except Exception:
            pass

    try:
        ws_seg = executar_com_retry(sh_seg.worksheet, f"{mes_seg} Compras")
        vals_seg = executar_com_retry(ws_seg.get_all_values)
        if len(vals_seg) <= 1:
            return
        alterou_seg = False
        for i in range(1, len(vals_seg)):
            row = vals_seg[i]
            if len(row) < 15:
                continue
            cod = str(row[1]).strip()
            comp_b = safe_bool(row[11])
            if not comp_b and cod in mapa_precos_atualizados and mapa_precos_atualizados[cod] > 0:
                novo_p = mapa_precos_atualizados[cod]
                novo_p_txt = formatar_num_planilha(novo_p, 2)
                if row[9] != novo_p_txt or row[13] != novo_p_txt:
                    row[9] = novo_p_txt
                    row[13] = novo_p_txt
                    plan_b = safe_bool(row[7])
                    q_p = safe_float(row[8], 1.0)
                    row[10] = formatar_num_planilha(arredondar_moeda(q_p * novo_p, 2), 2) if plan_b else "0,00"
                    vals_seg[i] = row
                    alterou_seg = True
        if alterou_seg:
            executar_com_retry(ws_seg.clear)
            executar_com_retry(ws_seg.append_rows, vals_seg, value_input_option="USER_ENTERED")
    except Exception:
        pass


# ==============================================================================
# GESTÃO DE ABAS (CONFIGURAÇÕES, CATÁLOGO, MÊS, RESUMO MENSAL)
# ==============================================================================
def garantir_aba_configuracoes(sh):
    try:
        return executar_com_retry(sh.worksheet, "Configuracoes")
    except gspread.WorksheetNotFound:
        ws = executar_com_retry(sh.add_worksheet, title="Configuracoes", rows=30, cols=5)
        padrao = agora_br().strftime("%m %Y")
        executar_com_retry(
            ws.append_rows,
            [["Chave", "Valor"], ["mes_ano_ativo", padrao]],
            value_input_option="USER_ENTERED",
        )
        return ws


@st.cache_data(ttl=120, show_spinner=False)
def obter_mes_ano_ativo(ano_ref_str):
    sh = abrir_planilha_ano(ano_ref_str)
    ws = garantir_aba_configuracoes(sh)
    vals = executar_com_retry(ws.get_all_values)
    for r in vals[1:]:
        if len(r) >= 2 and str(r[0]).strip() == "mes_ano_ativo":
            v = str(r[1]).strip()
            if re.match(r"^\d{2}\s\d{4}$", v):
                return v
    return agora_br().strftime("%m %Y")


def salvar_mes_ano_ativo(mes_ano_str):
    ano_str = mes_ano_str.split(" ")[-1]
    sh = abrir_planilha_ano(ano_str)
    ws = garantir_aba_configuracoes(sh)
    vals = executar_com_retry(ws.get_all_values)
    linhas = [["Chave", "Valor"]]
    achou = False
    for r in vals[1:]:
        if len(r) >= 1 and str(r[0]).strip():
            k = str(r[0]).strip()
            v = str(r[1]).strip() if len(r) >= 2 else ""
            if k == "mes_ano_ativo":
                linhas.append([k, mes_ano_str])
                achou = True
            else:
                linhas.append([k, v])
    if not achou:
        linhas.append(["mes_ano_ativo", mes_ano_str])
    executar_com_retry(ws.clear)
    executar_com_retry(ws.append_rows, linhas, value_input_option="USER_ENTERED")
    obter_mes_ano_ativo.clear()


MAPA_AV_FIXO = {
    "#AV27505": "F4",
    "#AV88033": "#79",
    "#AV78312": "#80",
}


def gerar_codigo_limpo(setor, codigos_existentes, cod_antigo=""):
    codigos_set = {str(c).strip() for c in codigos_existentes if str(c).strip()}
    c_ant = str(cod_antigo).strip()
    if c_ant in MAPA_AV_FIXO and MAPA_AV_FIXO[c_ant] not in codigos_set:
        return MAPA_AV_FIXO[c_ant]

    if str(setor).strip() == SETOR_FARMACIA:
        max_f = 3
        for c in codigos_set:
            m = re.match(r"^F(\d+)$", c, re.IGNORECASE)
            if m:
                max_f = max(max_f, int(m.group(1)))
        return f"F{max_f + 1}"

    max_num = 81
    for c in codigos_set:
        m = re.match(r"^#(\d+)$", c)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"#{max_num + 1}"


def garantir_aba_catalogo(sh):
    """Migração cirúrgica na v.1.23: preserva 100% das edições manuais de rótulos/unidades/marcas feitas pelo usuário."""
    try:
        sheet = executar_com_retry(sh.worksheet, "Catalogo")
        vals = executar_com_retry(sheet.get_all_values)
        if len(vals) <= 1:
            raise gspread.WorksheetNotFound("Catálogo vazio")

        codigos_atuais = {str(r[1]).strip() for r in vals[1:] if len(r) > 1}
        tem_setor_l_antigo = any(len(r) > 2 and str(r[2]).strip() == SETOR_L_ANTIGO for r in vals[1:])
        tem_e1_ou_e2 = "#E1" in codigos_atuais or "#E2" in codigos_atuais
        falta_refri = "#81" not in codigos_atuais and not any(
            len(r) > 3 and "refrigerante" in str(r[3]).strip().lower() for r in vals[1:]
        )
        tem_erro_formula = any(
            (len(r) > 4 and "ERROR" in str(r[4]).upper())
            or (len(r) > 5 and "ERROR" in str(r[5]).upper())
            for r in vals[1:]
        )

        if tem_setor_l_antigo or tem_e1_ou_e2 or falta_refri or tem_erro_formula:
            linhas_novas = [COLUNAS_CATALOGO]
            max_ord = 0
            for r in vals[1:]:
                if len(r) < 2 or not any(str(x).strip() for x in r):
                    continue
                r_pad = list(r[: len(COLUNAS_CATALOGO)]) + [""] * max(0, len(COLUNAS_CATALOGO) - len(r))
                cod_r = str(r_pad[1]).strip()
                # Remove #E1 (Soja PTS) e #E2 (Refil Filtro Cozinha) conforme solicitado
                if cod_r in ("#E1", "#E2"):
                    continue
                r_pad[2] = normalizar_nome_setor(r_pad[2])
                r_pad[4] = escapar_texto_sheets(limpar_marca_lida(r_pad[4], cod_r))
                r_pad[5] = escapar_texto_sheets(limpar_marca_lida(r_pad[5], cod_r))
                ord_val = int(safe_float(r_pad[0], 0))
                if ord_val > max_ord:
                    max_ord = ord_val
                linhas_novas.append(r_pad)

            if falta_refri:
                linhas_novas.append([
                    str(max_ord + 1 if max_ord >= 90 else 90),
                    "#81",
                    SETOR_L_NOVO,
                    "Refrigerante",
                    "Kuat Zero / Guaraná / Coca",
                    "Pet 2L",
                    "1",
                    "Garrafa (2L)",
                    "0,01",
                    "TRUE",
                ])

            executar_com_retry(sheet.clear)
            executar_com_retry(sheet.append_rows, linhas_novas, value_input_option="USER_ENTERED")

        return sheet
    except gspread.WorksheetNotFound:
        try:
            sheet = executar_com_retry(sh.worksheet, "Catalogo")
            executar_com_retry(sheet.clear)
        except gspread.WorksheetNotFound:
            sheet = executar_com_retry(sh.add_worksheet, title="Catalogo", rows=250, cols=len(COLUNAS_CATALOGO))

        ano_novo_int = int(str(sh.title).strip().split(" ")[-1])
        sh_ant = abrir_planilha_se_existir(str(ano_novo_int - 1))
        precos_dez_ant = ler_precos_aba_mes(f"12 {ano_novo_int - 1}") if sh_ant else {}
        linhas = [COLUNAS_CATALOGO]

        if sh_ant is not None:
            try:
                ws_cat_ant = executar_com_retry(sh_ant.worksheet, "Catalogo")
                vals_cat_ant = executar_com_retry(ws_cat_ant.get_all_values)
                if len(vals_cat_ant) > 1:
                    for r in vals_cat_ant[1:]:
                        if len(r) < 4:
                            continue
                        r_pad = list(r[: len(COLUNAS_CATALOGO)]) + [""] * max(0, len(COLUNAS_CATALOGO) - len(r))
                        c_ant = str(r_pad[1]).strip()
                        if c_ant in ("#E1", "#E2"):
                            continue
                        r_pad[2] = normalizar_nome_setor(r_pad[2])
                        p_herdado = precos_dez_ant.get(c_ant, safe_float(r_pad[8], 0.0))
                        r_pad[8] = formatar_num_planilha(p_herdado, 2)
                        linhas.append(r_pad)
            except Exception:
                pass

        if len(linhas) == 1:
            for ordem, cod, setor, prod, m1, m2, qtd_p, unid in CATALOGO_INICIAL:
                p_herdado = precos_dez_ant.get(cod, 0.01 if cod == "#81" else 0.0)
                linhas.append([
                    str(ordem),
                    cod,
                    setor,
                    prod,
                    escapar_texto_sheets(m1),
                    escapar_texto_sheets(m2),
                    formatar_num_planilha(qtd_p, 3),
                    unid,
                    formatar_num_planilha(p_herdado, 2),
                    "TRUE",
                ])

        executar_com_retry(sheet.append_rows, linhas, value_input_option="USER_ENTERED")
        return sheet


@st.cache_data(ttl=120, show_spinner=False)
def carregar_df_catalogo(ano_str):
    sh = abrir_planilha_ano(ano_str)
    sheet = garantir_aba_catalogo(sh)
    vals = executar_com_retry(sheet.get_all_values)
    if len(vals) <= 1:
        return pd.DataFrame(columns=COLUNAS_CATALOGO)
    linhas = []
    for r in vals[1:]:
        if not any(str(x).strip() for x in r):
            continue
        r_pad = list(r[: len(COLUNAS_CATALOGO)]) + [""] * max(0, len(COLUNAS_CATALOGO) - len(r))
        r_pad[2] = normalizar_nome_setor(r_pad[2])
        r_pad[4] = limpar_marca_lida(r_pad[4], r_pad[1])
        r_pad[5] = limpar_marca_lida(r_pad[5], r_pad[1])
        linhas.append(r_pad)
    df = pd.DataFrame(linhas, columns=COLUNAS_CATALOGO)
    df["Ordem_num"] = df["Ordem"].apply(lambda x: int(safe_float(x, 999)))
    df["QtdPadrao_num"] = df["QtdPadrao"].apply(lambda x: safe_float(x, 1.0))
    df["PrecoRef_num"] = df["PrecoRef"].apply(lambda x: safe_float(x, 0.0))
    df["Ativo_bool"] = df["Ativo"].apply(safe_bool)
    df = df.sort_values(by=["Ordem_num", "Produto"]).reset_index(drop=True)
    return df


def salvar_df_catalogo(ano_str, df_cat):
    sh = abrir_planilha_ano(ano_str)
    sheet = garantir_aba_catalogo(sh)
    linhas = [COLUNAS_CATALOGO]
    df_ord = df_cat.sort_values(by=["Ordem_num", "Produto"]).reset_index(drop=True)
    for _, r in df_ord.iterrows():
        linhas.append([
            str(int(safe_float(r.get("Ordem_num", r.get("Ordem", 999)), 999))),
            str(r.get("Codigo", "")).strip(),
            normalizar_nome_setor(r.get("Setor", SETOR_L_NOVO)),
            str(r.get("Produto", "")).strip(),
            escapar_texto_sheets(r.get("Marca1", "--")),
            escapar_texto_sheets(r.get("Marca2", "-")),
            formatar_num_planilha(safe_float(r.get("QtdPadrao_num", r.get("QtdPadrao", 1.0)), 1.0), 3),
            str(r.get("Unidade", "Unidade")).strip(),
            formatar_num_planilha(safe_float(r.get("PrecoRef_num", r.get("PrecoRef", 0.0)), 0.0), 2),
            "TRUE" if safe_bool(r.get("Ativo_bool", r.get("Ativo", True))) else "FALSE",
        ])
    executar_com_retry(sheet.clear)
    executar_com_retry(sheet.append_rows, linhas, value_input_option="USER_ENTERED")
    carregar_df_catalogo.clear()


def salvar_df_mes(mes_ano_str, df_mes):
    ano_str = mes_ano_str.split(" ")[-1]
    nome_aba = f"{mes_ano_str} Compras"
    sh = abrir_planilha_ano(ano_str)
    try:
        sheet = executar_com_retry(sh.worksheet, nome_aba)
    except gspread.WorksheetNotFound:
        sheet = executar_com_retry(sh.add_worksheet, title=nome_aba, rows=250, cols=len(COLUNAS_MES))

    linhas = [COLUNAS_MES]
    df_ord = df_mes.sort_values(by=["Ordem_num", "Produto"]).reset_index(drop=True)
    for _, r in df_ord.iterrows():
        plan_b = bool(r.get("Planejado_bool", safe_bool(r.get("Planejado", False))))
        comp_b = bool(r.get("Comprado_bool", safe_bool(r.get("Comprado", False))))
        q_p = safe_float(r.get("QtdPlanejada_num", r.get("QtdPlanejada", 1.0)), 1.0)
        p_p = safe_float(r.get("PrecoUnit_num", r.get("PrecoUnit", 0.0)), 0.0)
        sub_p = arredondar_moeda(q_p * p_p, 2) if plan_b else 0.0
        q_c = safe_float(r.get("QtdComprada_num", r.get("QtdComprada", q_p)), q_p)
        p_c = safe_float(r.get("PrecoRealUnit_num", r.get("PrecoRealUnit", p_p)), p_p)
        sub_c = arredondar_moeda(q_c * p_c, 2) if comp_b else 0.0
        linhas.append([
            str(int(safe_float(r.get("Ordem_num", r.get("Ordem", 999)), 999))),
            str(r.get("Codigo", "")).strip(),
            normalizar_nome_setor(r.get("Setor", SETOR_L_NOVO)),
            str(r.get("Produto", "")).strip(),
            escapar_texto_sheets(r.get("Marca1", "--")),
            escapar_texto_sheets(r.get("Marca2", "-")),
            str(r.get("Unidade", "Unidade")).strip(),
            "TRUE" if plan_b else "FALSE",
            formatar_num_planilha(q_p, 3),
            formatar_num_planilha(p_p, 2),
            formatar_num_planilha(sub_p, 2),
            "TRUE" if comp_b else "FALSE",
            formatar_num_planilha(q_c, 3),
            formatar_num_planilha(p_c, 2),
            formatar_num_planilha(sub_c, 2),
            escapar_texto_sheets(r.get("ObsMes", "")),
        ])

    executar_com_retry(sheet.clear)
    executar_com_retry(sheet.append_rows, linhas, value_input_option="USER_ENTERED")
    carregar_df_mes.clear()


@st.cache_data(ttl=120, show_spinner=False)
def carregar_df_mes(mes_ano_str):
    ano_str = mes_ano_str.split(" ")[-1]
    nome_aba = f"{mes_ano_str} Compras"
    sh = abrir_planilha_ano(ano_str)
    df_cat = carregar_df_catalogo(ano_str)

    mes_anterior_str = obter_mes_ano_anterior(mes_ano_str)
    precos_mes_anterior = ler_precos_aba_mes(mes_anterior_str)
    mapa_precos_cat = {
        str(rc["Codigo"]).strip(): safe_float(rc["PrecoRef_num"], 0.0)
        for _, rc in df_cat.iterrows()
        if safe_float(rc["PrecoRef_num"], 0.0) > 0
    }

    def obter_preco_herdado(cod_item):
        if cod_item in precos_mes_anterior and precos_mes_anterior[cod_item] > 0:
            return precos_mes_anterior[cod_item]
        return mapa_precos_cat.get(cod_item, 0.0)

    criou_aba = False
    try:
        sheet = executar_com_retry(sh.worksheet, nome_aba)
        vals = executar_com_retry(sheet.get_all_values)
        if len(vals) <= 1:
            criou_aba = True
    except gspread.WorksheetNotFound:
        sheet = executar_com_retry(sh.add_worksheet, title=nome_aba, rows=250, cols=len(COLUNAS_MES))
        criou_aba = True
        vals = []

    if criou_aba:
        linhas_init = [COLUNAS_MES]
        for _, rc in df_cat[df_cat["Ativo_bool"]].iterrows():
            cod_c = str(rc["Codigo"]).strip()
            q_p = safe_float(rc["QtdPadrao_num"], 1.0)
            p_p = obter_preco_herdado(cod_c)
            linhas_init.append([
                str(int(rc["Ordem_num"])),
                cod_c,
                normalizar_nome_setor(rc["Setor"]),
                str(rc["Produto"]).strip(),
                escapar_texto_sheets(rc["Marca1"]),
                escapar_texto_sheets(rc["Marca2"]),
                str(rc["Unidade"]).strip(),
                "FALSE",
                formatar_num_planilha(q_p, 3),
                formatar_num_planilha(p_p, 2),
                "0,00",
                "FALSE",
                formatar_num_planilha(q_p, 3),
                formatar_num_planilha(p_p, 2),
                "0,00",
                "",
            ])
        executar_com_retry(sheet.clear)
        executar_com_retry(sheet.append_rows, linhas_init, value_input_option="USER_ENTERED")
        vals = linhas_init

    linhas = []
    for r in vals[1:]:
        if not any(str(x).strip() for x in r):
            continue
        r_pad = list(r[: len(COLUNAS_MES)]) + [""] * max(0, len(COLUNAS_MES) - len(r))
        linhas.append(r_pad)
    df = pd.DataFrame(linhas, columns=COLUNAS_MES)

    cods_atuais_mes = set(df["Codigo"].astype(str).str.strip().tolist())
    precisa_salvar_migracao = False

    # Remove #E1 e #E2 caso ainda estejam na aba do mês e não tenham sido comprados
    for cod_rem in ("#E1", "#E2"):
        if cod_rem in cods_atuais_mes:
            mask_rem = (df["Codigo"].astype(str).str.strip() == cod_rem) & (~df["Comprado"].apply(safe_bool))
            if mask_rem.any():
                df = df[~mask_rem].copy()
                precisa_salvar_migracao = True

    mapa_cat_meta = {str(rc["Codigo"]).strip(): rc for _, rc in df_cat.iterrows()}

    for idx_m, rm in df.iterrows():
        c_m = str(rm["Codigo"]).strip()
        setor_norm = normalizar_nome_setor(rm["Setor"])
        if setor_norm != str(rm["Setor"]):
            df.at[idx_m, "Setor"] = setor_norm
            precisa_salvar_migracao = True

        m1_limpa = limpar_marca_lida(rm["Marca1"], c_m)
        m2_limpa = limpar_marca_lida(rm["Marca2"], c_m)
        if m1_limpa != str(rm["Marca1"]):
            df.at[idx_m, "Marca1"] = m1_limpa
            precisa_salvar_migracao = True
        if m2_limpa != str(rm["Marca2"]):
            df.at[idx_m, "Marca2"] = m2_limpa
            precisa_salvar_migracao = True

        p_plan_atual = safe_float(rm["PrecoUnit"], 0.0)
        p_real_atual = safe_float(rm["PrecoRealUnit"], 0.0)
        p_herdado_item = obter_preco_herdado(c_m)
        if p_plan_atual <= 0 and p_herdado_item > 0:
            df.at[idx_m, "PrecoUnit"] = formatar_num_planilha(p_herdado_item, 2)
            if p_real_atual <= 0:
                df.at[idx_m, "PrecoRealUnit"] = formatar_num_planilha(p_herdado_item, 2)
            precisa_salvar_migracao = True

        # Sincroniza rótulos/unidades a partir do Catálogo (respeitando o que o usuário editou na Guia 6!)
        if c_m in mapa_cat_meta:
            rc_ref = mapa_cat_meta[c_m]
            if (
                str(rm["Produto"]) != str(rc_ref["Produto"])
                or str(rm["Unidade"]) != str(rc_ref["Unidade"])
                or str(df.at[idx_m, "Marca1"]) != str(rc_ref["Marca1"])
                or str(df.at[idx_m, "Marca2"]) != str(rc_ref["Marca2"])
                or str(df.at[idx_m, "Setor"]) != str(rc_ref["Setor"])
                or str(rm["Ordem"]) != str(int(rc_ref["Ordem_num"]))
            ):
                df.at[idx_m, "Ordem"] = str(int(rc_ref["Ordem_num"]))
                df.at[idx_m, "Setor"] = str(rc_ref["Setor"])
                df.at[idx_m, "Produto"] = str(rc_ref["Produto"])
                df.at[idx_m, "Marca1"] = str(rc_ref["Marca1"])
                df.at[idx_m, "Marca2"] = str(rc_ref["Marca2"])
                df.at[idx_m, "Unidade"] = str(rc_ref["Unidade"])
                precisa_salvar_migracao = True

    codigos_mes = set(df["Codigo"].astype(str).str.strip().tolist())
    novas_linhas = []
    for _, rc in df_cat[df_cat["Ativo_bool"]].iterrows():
        cod_c = str(rc["Codigo"]).strip()
        if cod_c and cod_c not in codigos_mes:
            qtd_p = safe_float(rc["QtdPadrao_num"], 1.0)
            pr_p = obter_preco_herdado(cod_c)
            novas_linhas.append({
                "Ordem": str(int(rc["Ordem_num"])),
                "Codigo": cod_c,
                "Setor": normalizar_nome_setor(rc["Setor"]),
                "Produto": str(rc["Produto"]),
                "Marca1": str(rc["Marca1"]),
                "Marca2": str(rc["Marca2"]),
                "Unidade": str(rc["Unidade"]),
                "Planejado": "FALSE",
                "QtdPlanejada": formatar_num_planilha(qtd_p, 3),
                "PrecoUnit": formatar_num_planilha(pr_p, 2),
                "SubtotalPlanejado": "0,00",
                "Comprado": "FALSE",
                "QtdComprada": formatar_num_planilha(qtd_p, 3),
                "PrecoRealUnit": formatar_num_planilha(pr_p, 2),
                "SubtotalReal": "0,00",
                "ObsMes": "",
            })
            precisa_salvar_migracao = True

    if novas_linhas:
        df = pd.concat([df, pd.DataFrame(novas_linhas)], ignore_index=True)

    df = enriquecer_colunas_numericas_mes(df)
    if precisa_salvar_migracao:
        salvar_df_mes(mes_ano_str, df)
    return df


def enriquecer_colunas_numericas_mes(df):
    df = df.copy()
    df["Ordem_num"] = df["Ordem"].apply(lambda x: int(safe_float(x, 999)))
    df["Planejado_bool"] = df["Planejado"].apply(safe_bool)
    df["Comprado_bool"] = df["Comprado"].apply(safe_bool)
    df["QtdPlanejada_num"] = df["QtdPlanejada"].apply(lambda x: safe_float(x, 1.0))
    df["PrecoUnit_num"] = df["PrecoUnit"].apply(lambda x: safe_float(x, 0.0))
    df["QtdComprada_num"] = df["QtdComprada"].apply(lambda x: safe_float(x, 1.0))
    df["PrecoRealUnit_num"] = df["PrecoRealUnit"].apply(lambda x: safe_float(x, 0.0))
    df["SubtotalPlanejado_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    df["SubtotalReal_num"] = df.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    df = df.sort_values(by=["Ordem_num", "Produto"]).reset_index(drop=True)
    return df


def garantir_aba_resumo(sh):
    try:
        sheet = executar_com_retry(sh.worksheet, "Resumo_Mensal")
        vals = executar_com_retry(sheet.get_all_values)
        if len(vals) == 0:
            executar_com_retry(sheet.append_rows, [COLUNAS_RESUMO], value_input_option="USER_ENTERED")
        return sheet
    except gspread.WorksheetNotFound:
        sheet = executar_com_retry(sh.add_worksheet, title="Resumo_Mensal", rows=50, cols=len(COLUNAS_RESUMO))
        executar_com_retry(sheet.append_rows, [COLUNAS_RESUMO], value_input_option="USER_ENTERED")
        return sheet


@st.cache_data(ttl=120, show_spinner=False)
def carregar_resumo_mensal(ano_str):
    sh = abrir_planilha_ano(ano_str)
    sheet = garantir_aba_resumo(sh)
    vals = executar_com_retry(sheet.get_all_values)
    if len(vals) <= 1:
        return pd.DataFrame(columns=COLUNAS_RESUMO)
    cab = [str(c).strip() for c in vals[0]]
    registros = []
    for r in vals[1:]:
        if not any(str(x).strip() for x in r):
            continue
        reg_raw = {cab[i]: (r[i] if i < len(r) else "") for i in range(len(cab))}
        reg = {}
        for col in COLUNAS_RESUMO:
            reg[col] = reg_raw.get(col, "")
        registros.append(reg)
    return pd.DataFrame(registros, columns=COLUNAS_RESUMO)


def obter_fechamento_mes(mes_ano_str):
    ano_str = mes_ano_str.split(" ")[-1]
    df_res = carregar_resumo_mensal(ano_str)
    padrao = {
        "data_compra": agora_br().strftime("%d/%m/%Y"),
        "desconto_clube": 0.0,
        "dinheiro": 0.0,
        "bradesco_deb": 0.0,
        "bradesco_cred": 0.0,
        "mp_deb": 0.0,
        "mp_cred": 0.0,
        "nubank_deb": 0.0,
        "nubank_cred": 0.0,
        "pag_farmacia": "Dinheiro",
        "transp_ida_pag": "Bradesco - Débito",
        "transp_ida_val": 0.0,
        "transp_volta_pag": "Bradesco - Débito",
        "transp_volta_val": 0.0,
        "obs_fechamento": "",
    }
    if df_res.empty:
        return padrao
    lin = df_res[df_res["MesAno"].astype(str).str.strip() == mes_ano_str]
    if lin.empty:
        return padrao
    r = lin.iloc[0]
    return {
        "data_compra": str(r.get("DataCompra") or padrao["data_compra"]).strip(),
        "desconto_clube": safe_float(r.get("DescontoClube"), 0.0),
        "dinheiro": safe_float(r.get("Dinheiro"), 0.0),
        "bradesco_deb": safe_float(r.get("BradescoDeb"), 0.0),
        "bradesco_cred": safe_float(r.get("BradescoCred"), 0.0),
        "mp_deb": safe_float(r.get("MPDeb"), 0.0),
        "mp_cred": safe_float(r.get("MPCred"), 0.0),
        "nubank_deb": safe_float(r.get("NubankDeb"), 0.0),
        "nubank_cred": safe_float(r.get("NubankCred"), 0.0),
        "pag_farmacia": str(r.get("PagFarmacia") or "Dinheiro").strip(),
        "transp_ida_pag": str(r.get("TranspIdaPag") or "Bradesco - Débito").strip(),
        "transp_ida_val": safe_float(r.get("TranspIdaVal"), 0.0),
        "transp_volta_pag": str(r.get("TranspVoltaPag") or "Bradesco - Débito").strip(),
        "transp_volta_val": safe_float(r.get("TranspVoltaVal"), 0.0),
        "obs_fechamento": str(r.get("ObsFechamento") or "").strip(),
    }


def salvar_resumo_mes(mes_ano_str, df_mes, fech):
    ano_str = mes_ano_str.split(" ")[-1]
    sh = abrir_planilha_ano(ano_str)
    sheet = garantir_aba_resumo(sh)
    df_res = carregar_resumo_mensal(ano_str)

    tot = calcular_totais_mes(df_mes, fech)
    novo_reg = {
        "MesAno": mes_ano_str,
        "DataCompra": str(fech.get("data_compra", agora_br().strftime("%d/%m/%Y"))),
        "TotalMercadoPlan": formatar_num_planilha(tot["mercado_plan"], 2),
        "TotalMercadoRealBruto": formatar_num_planilha(tot["mercado_real_bruto"], 2),
        "DescontoClube": formatar_num_planilha(tot["desconto_clube"], 2),
        "TotalMercadoRealLiq": formatar_num_planilha(tot["mercado_real_liq"], 2),
        "TotalFarmaciaPlan": formatar_num_planilha(tot["farmacia_plan"], 2),
        "TotalFarmaciaReal": formatar_num_planilha(tot["farmacia_real"], 2),
        "PagFarmacia": str(fech.get("pag_farmacia", "Dinheiro")),
        "Dinheiro": formatar_num_planilha(safe_float(fech.get("dinheiro", 0.0)), 2),
        "BradescoDeb": formatar_num_planilha(safe_float(fech.get("bradesco_deb", 0.0)), 2),
        "BradescoCred": formatar_num_planilha(safe_float(fech.get("bradesco_cred", 0.0)), 2),
        "MPDeb": formatar_num_planilha(safe_float(fech.get("mp_deb", 0.0)), 2),
        "MPCred": formatar_num_planilha(safe_float(fech.get("mp_cred", 0.0)), 2),
        "NubankDeb": formatar_num_planilha(safe_float(fech.get("nubank_deb", 0.0)), 2),
        "NubankCred": formatar_num_planilha(safe_float(fech.get("nubank_cred", 0.0)), 2),
        "TranspIdaPag": str(fech.get("transp_ida_pag", "Bradesco - Débito")),
        "TranspIdaVal": formatar_num_planilha(safe_float(fech.get("transp_ida_val", 0.0)), 2),
        "TranspVoltaPag": str(fech.get("transp_volta_pag", "Bradesco - Débito")),
        "TranspVoltaVal": formatar_num_planilha(safe_float(fech.get("transp_volta_val", 0.0)), 2),
        "TotalGeralReal": formatar_num_planilha(tot["geral_real"], 2),
        "ObsFechamento": escapar_texto_sheets(fech.get("obs_fechamento", "")),
    }

    if df_res.empty:
        df_res = pd.DataFrame([novo_reg], columns=COLUNAS_RESUMO)
    else:
        mask = df_res["MesAno"].astype(str).str.strip() == mes_ano_str
        if mask.any():
            idx = df_res[mask].index[0]
            for k, v in novo_reg.items():
                df_res.at[idx, k] = v
        else:
            df_res = pd.concat([df_res, pd.DataFrame([novo_reg], columns=COLUNAS_RESUMO)], ignore_index=True)

    linhas = [COLUNAS_RESUMO]
    for _, r in df_res.iterrows():
        linhas.append([str(r.get(c, "")) for c in COLUNAS_RESUMO])
    executar_com_retry(sheet.clear)
    executar_com_retry(sheet.append_rows, linhas, value_input_option="USER_ENTERED")
    carregar_resumo_mensal.clear()


# ==============================================================================
# REGRAS DE NEGÓCIO, EQUIVALÊNCIA INTELIGENTE E TOTAIS
# ==============================================================================
def codigos_visiveis_conferencia(df_mes):
    planejados_ou_comprados = set(
        df_mes[df_mes["Planejado_bool"] | df_mes["Comprado_bool"]]["Codigo"]
        .astype(str)
        .str.strip()
        .tolist()
    )
    visiveis = set(planejados_ou_comprados)
    for grp in GRUPOS_SHAMPOO_EQUIV:
        if visiveis.intersection(grp["todos"]):
            visiveis.update(grp["todos"])
    for alt in GRUPOS_ALTERNATIVAS:
        conjunto_alt = set(alt["codigos"])
        if visiveis.intersection(conjunto_alt):
            visiveis.update(conjunto_alt)
    return visiveis


def identificar_proximo_setor_da_vez(df_mes, cods_visiveis):
    """Retorna o primeiro setor na ordem do circuito que ainda tem itens planejados não comprados."""
    for setor in SETORES_ORDEM:
        sub_df = df_mes[
            (df_mes["Setor"] == setor)
            & (df_mes["Codigo"].astype(str).str.strip().isin(cods_visiveis))
        ]
        if sub_df.empty:
            continue
        pendentes = sub_df[sub_df["Planejado_bool"] & (~sub_df["Comprado_bool"])]
        if not pendentes.empty:
            return setor
    return None


def aplicar_equivalencia_kits_shampoo(df_mes):
    df_mes = df_mes.copy()
    idx_por_cod = {str(r["Codigo"]).strip(): idx for idx, r in df_mes.iterrows()}

    for grp in GRUPOS_SHAMPOO_EQUIV:
        cod_kit = grp["kit"]
        cods_av = grp["avulsos"]
        if cod_kit not in idx_por_cod:
            continue
        i_kit = idx_por_cod[cod_kit]
        kit_comp = bool(df_mes.at[i_kit, "Comprado_bool"])
        kit_plan = bool(df_mes.at[i_kit, "Planejado_bool"])

        av_comprados = [c for c in cods_av if c in idx_por_cod and bool(df_mes.at[idx_por_cod[c], "Comprado_bool"])]
        av_planejados = [c for c in cods_av if c in idx_por_cod and bool(df_mes.at[idx_por_cod[c], "Planejado_bool"])]

        if kit_comp and av_planejados:
            df_mes.at[i_kit, "Planejado_bool"] = True
            for c_av in cods_av:
                if c_av in idx_por_cod and not bool(df_mes.at[idx_por_cod[c_av], "Comprado_bool"]):
                    df_mes.at[idx_por_cod[c_av], "Planejado_bool"] = False
        elif av_comprados and kit_plan and not kit_comp:
            df_mes.at[i_kit, "Planejado_bool"] = False
            for c_av in av_comprados:
                df_mes.at[idx_por_cod[c_av], "Planejado_bool"] = True

    for alt in GRUPOS_ALTERNATIVAS:
        cods_alt = [c for c in alt["codigos"] if c in idx_por_cod]
        comprados_alt = [c for c in cods_alt if bool(df_mes.at[idx_por_cod[c], "Comprado_bool"])]
        if comprados_alt:
            for c in cods_alt:
                df_mes.at[idx_por_cod[c], "Planejado_bool"] = c in comprados_alt

    return df_mes


def calcular_totais_mes(df_mes, fech=None):
    fech = fech or {}
    df_calc = df_mes.copy()
    mask_farm = df_calc["Setor"].astype(str).str.strip() == SETOR_FARMACIA
    mask_merc = ~mask_farm

    farm_plan = arredondar_moeda(df_calc[mask_farm]["SubtotalPlanejado_num"].sum(), 2)
    farm_real = arredondar_moeda(df_calc[mask_farm]["SubtotalReal_num"].sum(), 2)
    merc_plan = arredondar_moeda(df_calc[mask_merc]["SubtotalPlanejado_num"].sum(), 2)
    merc_real_bruto = arredondar_moeda(df_calc[mask_merc]["SubtotalReal_num"].sum(), 2)

    desc_clube = arredondar_moeda(safe_float(fech.get("desconto_clube", 0.0)), 2)
    merc_real_liq = arredondar_moeda(max(0.0, merc_real_bruto - desc_clube), 2)

    t_ida = arredondar_moeda(safe_float(fech.get("transp_ida_val", 0.0)), 2)
    t_volta = arredondar_moeda(safe_float(fech.get("transp_volta_val", 0.0)), 2)
    transp_total = arredondar_moeda(t_ida + t_volta, 2)

    geral_real = arredondar_moeda(merc_real_liq + farm_real + transp_total, 2)
    pago_mercado = arredondar_moeda(
        safe_float(fech.get("dinheiro", 0.0))
        + safe_float(fech.get("bradesco_deb", 0.0))
        + safe_float(fech.get("bradesco_cred", 0.0))
        + safe_float(fech.get("mp_deb", 0.0))
        + safe_float(fech.get("mp_cred", 0.0))
        + safe_float(fech.get("nubank_deb", 0.0))
        + safe_float(fech.get("nubank_cred", 0.0)),
        2,
    )

    return {
        "farmacia_plan": farm_plan,
        "farmacia_real": farm_real,
        "mercado_plan": merc_plan,
        "mercado_real_bruto": merc_real_bruto,
        "desconto_clube": desc_clube,
        "mercado_real_liq": merc_real_liq,
        "transporte_total": transp_total,
        "geral_real": geral_real,
        "pago_mercado": pago_mercado,
        "qtd_plan": int(df_calc["Planejado_bool"].sum()),
        "qtd_comp": int(df_calc["Comprado_bool"].sum()),
    }


def atualizar_precos_catalogo_de_mes(mes_ano_str, df_mes):
    ano_str = mes_ano_str.split(" ")[-1]
    df_cat = carregar_df_catalogo(ano_str)
    mapa_novos = {}
    for _, r in df_mes.iterrows():
        cod = str(r["Codigo"]).strip()
        p_real = safe_float(r.get("PrecoRealUnit_num", 0.0))
        p_plan = safe_float(r.get("PrecoUnit_num", 0.0))
        if p_real > 0:
            mapa_novos[cod] = p_real
        elif p_plan > 0:
            mapa_novos[cod] = p_plan

    alterou = False
    for idx, rc in df_cat.iterrows():
        cod = str(rc["Codigo"]).strip()
        if cod in mapa_novos and abs(safe_float(rc["PrecoRef_num"]) - mapa_novos[cod]) > 1e-4:
            df_cat.at[idx, "PrecoRef_num"] = mapa_novos[cod]
            df_cat.at[idx, "PrecoRef"] = formatar_num_planilha(mapa_novos[cod], 2)
            alterou = True
    if alterou:
        salvar_df_catalogo(ano_str, df_cat)

    propagar_precos_para_mes_seguinte(mes_ano_str, mapa_novos)


def adicionar_item_extra(mes_ano_str, df_mes, setor, produto, marca1, unidade, qtd, preco, salvar_no_catalogo=False, ja_comprado=True):
    ano_str = mes_ano_str.split(" ")[-1]
    df_cat = carregar_df_catalogo(ano_str)
    cods_exist = set(df_cat["Codigo"].astype(str).str.strip().tolist()).union(
        set(df_mes["Codigo"].astype(str).str.strip().tolist())
    )
    cod_novo = (
        gerar_codigo_limpo(setor, cods_exist)
        if salvar_no_catalogo
        else f"#AV{uuid.uuid4().hex[:5].upper()}"
    )
    ordem_nova = int(df_mes["Ordem_num"].max()) + 1 if not df_mes.empty else 900
    sub = arredondar_moeda(qtd * preco, 2)
    novo = {
        "Ordem": str(ordem_nova),
        "Codigo": cod_novo,
        "Setor": normalizar_nome_setor(setor),
        "Produto": produto.strip(),
        "Marca1": marca1.strip() if marca1.strip() else "--",
        "Marca2": "-" if salvar_no_catalogo else "Extra",
        "Unidade": unidade,
        "Planejado": "TRUE",
        "QtdPlanejada": formatar_num_planilha(qtd, 3),
        "PrecoUnit": formatar_num_planilha(preco, 2),
        "SubtotalPlanejado": formatar_num_planilha(sub, 2),
        "Comprado": "TRUE" if ja_comprado else "FALSE",
        "QtdComprada": formatar_num_planilha(qtd, 3),
        "PrecoRealUnit": formatar_num_planilha(preco, 2),
        "SubtotalReal": formatar_num_planilha(sub if ja_comprado else 0.0, 2),
        "ObsMes": "Adicionado no mercado",
        "Ordem_num": ordem_nova,
        "Planejado_bool": True,
        "Comprado_bool": ja_comprado,
        "QtdPlanejada_num": qtd,
        "PrecoUnit_num": preco,
        "SubtotalPlanejado_num": sub,
        "QtdComprada_num": qtd,
        "PrecoRealUnit_num": preco,
        "SubtotalReal_num": sub if ja_comprado else 0.0,
    }
    df_mes_novo = pd.concat([df_mes, pd.DataFrame([novo])], ignore_index=True)
    salvar_df_mes(mes_ano_str, df_mes_novo)

    if salvar_no_catalogo:
        nova_ord_cat = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 100
        novo_cat = {
            "Ordem": str(nova_ord_cat),
            "Codigo": cod_novo,
            "Setor": normalizar_nome_setor(setor),
            "Produto": produto.strip(),
            "Marca1": marca1.strip() if marca1.strip() else "--",
            "Marca2": "-",
            "QtdPadrao": formatar_num_planilha(qtd, 3),
            "Unidade": unidade,
            "PrecoRef": formatar_num_planilha(preco, 2),
            "Ativo": "TRUE",
            "Ordem_num": nova_ord_cat,
            "QtdPadrao_num": qtd,
            "PrecoRef_num": preco,
            "Ativo_bool": True,
        }
        df_cat = pd.concat([df_cat, pd.DataFrame([novo_cat])], ignore_index=True)
        salvar_df_catalogo(ano_str, df_cat)

    return df_mes_novo


# ==============================================================================
# GERADOR DE APLICATIVO 100% OFFLINE (.HTML) COM FOCO NEON AZUL E AUTO-FECHAR
# ==============================================================================
def gerar_html_offline(mes_ano_str, df_mes, fech):
    itens_json = []
    for _, r in df_mes.sort_values(by=["Ordem_num", "Produto"]).iterrows():
        itens_json.append({
            "ordem": int(r["Ordem_num"]),
            "codigo": str(r["Codigo"]).strip(),
            "setor": normalizar_nome_setor(r["Setor"]),
            "produto": str(r["Produto"]).strip(),
            "marca1": str(r["Marca1"]).strip(),
            "marca2": str(r["Marca2"]).strip(),
            "unidade": str(r["Unidade"]).strip(),
            "fracionado": eh_fracionado(r["Unidade"]),
            "planejado": bool(r["Planejado_bool"]),
            "qtd_plan": float(r["QtdPlanejada_num"]),
            "preco_plan": float(r["PrecoUnit_num"]),
            "comprado": bool(r["Comprado_bool"]),
            "qtd_comp": float(r["QtdComprada_num"]),
            "preco_comp": float(r["PrecoRealUnit_num"]),
            "obs": str(r.get("ObsMes", "") or "").strip(),
        })

    payload_inicial = {
        "versao": VERSAO_APP,
        "mes_ano": mes_ano_str,
        "setores": SETORES_ORDEM,
        "itens": itens_json,
        "fechamento": fech,
    }
    json_embutido = json.dumps(payload_inicial, ensure_ascii=False).replace("</", "<\\/")
    chave_storage = f"compras_offline_v1232_{mes_ano_str.replace(' ', '_')}"
    nome_arq_retorno = f"{mes_ano_str} Compras Retorno.json"
    opcoes_pag_html = "".join(f'<option value="{fp}">{fp}</option>' for fp in FORMAS_PAGAMENTO)
    opcoes_setor_html = "".join(f'<option value="{st_n}">{st_n}</option>' for st_n in SETORES_ORDEM)
    opcoes_unid_html = "".join(f'<option value="{u}">{u}</option>' for u in UNIDADES_DISPONIVEIS)

    logo_b64 = carregar_logo_base64()
    bloco_logo_html = (
        f'<div class="logo-offline-wrap"><img src="data:image/png;base64,{logo_b64}" width="76" height="76" alt="By Tiko" /></div>'
        if logo_b64
        else ""
    )

    template_html = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0" />
<title>__MES_ANO__ Compras (Offline __VERSAO__)</title>
<style>
  :root {
    --bg: #000000;
    --card: #000000;
    --card2: #080808;
    --borda: #262626;
    --txt: #f1f5f9;
    --muted: #94a3b8;
    --azul: #3b82f6;
    --neon-azul: #00c8ff;
    --verde: #22c55e;
    --laranja: #f59e0b;
    --vermelho: #ef4444;
  }
  * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { margin: 0; background: #000000; color: var(--txt); padding-bottom: 40px; }
  .logo-offline-wrap {
    display: flex; justify-content: center; padding: 10px 0 4px;
    background: #000000;
  }
  .logo-offline-wrap img {
    border-radius: 50%; object-fit: cover;
    filter: drop-shadow(0 0 12px rgba(0, 180, 255, 0.60));
  }
  .topbar {
    position: sticky; top: 0; z-index: 90;
    background: rgba(0, 0, 0, 0.97);
    border-bottom: 1px solid var(--borda);
    padding: 10px 12px;
    backdrop-filter: blur(8px);
  }
  .top-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .titulo { font-size: 1rem; font-weight: 800; color: #93c5fd; }
  .badge-ver { font-size: 0.72rem; background: #0c1d3d; color: #7dd3fc; border: 1px solid #1e3a8a; padding: 2px 8px; border-radius: 999px; }
  .kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 8px; }
  .kpi { background: var(--card2); border: 1px solid var(--borda); border-radius: 8px; padding: 6px 8px; text-align: center; }
  .kpi small { display: block; font-size: 0.68rem; color: var(--muted); }
  .kpi strong { font-size: 0.92rem; color: #fff; }
  .kpi.verde strong { color: #86efac; }
  .kpi.azul strong { color: #93c5fd; }
  .filtros { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
  .btn-tab {
    border: 1px solid var(--borda); background: var(--card2); color: var(--txt);
    padding: 9px 8px; border-radius: 9px; font-weight: 700; font-size: 0.82rem; cursor: pointer;
  }
  .btn-tab.ativo { background: #1d4ed8; border-color: #60a5fa; color: #fff; }
  .wrap { max-width: 720px; margin: 0 auto; padding: 10px 10px 24px; }
  details.box-extra, details.setor-box, details.fech-box {
    background: #000000; border: 1px solid var(--borda); border-radius: 12px;
    margin-bottom: 10px; overflow: hidden; transition: box-shadow 0.25s ease, border-color 0.25s ease;
  }
  /* FOCO BRILHANTE NEON AZUL (BY TIKO) NO PRÓXIMO SETOR DA VEZ */
  details.setor-box.setor-foco-ativo {
    border: 2px solid var(--neon-azul) !important;
    box-shadow:
      0 0 18px rgba(0, 168, 255, 0.90),
      0 0 6px rgba(0, 229, 255, 1.0),
      inset 0 0 10px rgba(0, 180, 255, 0.22) !important;
  }
  details.setor-box.setor-foco-ativo > summary {
    background: linear-gradient(90deg, rgba(0, 102, 255, 0.30), rgba(0, 200, 255, 0.14)) !important;
    color: #ffffff;
  }
  details.setor-box.setor-concluido {
    border-color: rgba(34, 197, 94, 0.45);
    opacity: 0.78;
  }
  details.setor-box.setor-concluido > summary .setor-meta {
    color: #86efac;
  }
  .pill-vez {
    display: inline-block; font-size: 0.66rem; font-weight: 800; letter-spacing: 0.02em;
    background: rgba(0, 200, 255, 0.22); color: #7dd3fc;
    border: 1px solid #00c8ff; border-radius: 999px;
    padding: 1px 7px; margin-left: 6px; vertical-align: middle;
  }
  details summary {
    list-style: none; cursor: pointer; padding: 12px; font-weight: 700;
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    background: var(--card2);
  }
  details summary::-webkit-details-marker { display: none; }
  .setor-meta { font-size: 0.78rem; color: #93c5fd; font-weight: 700; white-space: nowrap; }
  .setor-body { padding: 8px; background: #000000; }
  .farm-pag-box {
    background: #040d1f; border: 1px solid rgba(0, 200, 255, 0.50);
    border-radius: 10px; padding: 8px 10px; margin-bottom: 10px;
  }
  .item-card {
    background: #000000; border: 1px solid var(--borda); border-radius: 10px;
    padding: 10px; margin-bottom: 8px;
  }
  .item-card.comprado { border-color: #22c55e; background: #031208; }
  .item-card.nao-plan { border-color: #2563eb; background: #040b1a; }
  .item-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
  .item-nome { font-weight: 700; font-size: 0.95rem; }
  .item-marca { font-size: 0.78rem; color: var(--muted); margin-top: 2px; }
  .tag-np {
    display: inline-block; font-size: 0.68rem; font-weight: 700;
    background: rgba(59, 130, 246, 0.25); color: #93c5fd;
    border: 1px solid #3b82f6; border-radius: 6px; padding: 1px 6px; margin-left: 4px;
  }
  .item-subtot { font-weight: 800; font-size: 0.9rem; color: #86efac; white-space: nowrap; }
  .item-acoes { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
  .btn-check {
    flex: 1; padding: 9px 10px; border-radius: 8px; border: 1px solid var(--borda);
    background: var(--card2); color: var(--txt); font-weight: 700; font-size: 0.86rem; cursor: pointer;
  }
  .btn-check.ok { background: #16a34a; border-color: #4ade80; color: #fff; }
  .btn-cancel {
    padding: 9px 10px; border-radius: 8px; border: 1px solid #7f1d1d;
    background: rgba(127, 29, 29, 0.35); color: #fca5a5; font-weight: 700; font-size: 0.78rem; cursor: pointer;
  }
  .grid-inputs { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
  .lbl-mini { display: block; font-size: 0.72rem; color: var(--muted); margin-bottom: 3px; }
  input[type="number"], input[type="text"], select, textarea {
    width: 100%; padding: 9px 10px; border-radius: 8px; border: 1px solid var(--borda);
    background: #000000; color: #fff; font-size: 0.95rem;
  }
  input:focus, select:focus, textarea:focus { outline: 2px solid var(--neon-azul); border-color: var(--neon-azul); }
  .obs-input { margin-top: 7px; font-size: 0.84rem !important; padding: 7px 9px !important; }
  .form-pad { padding: 10px; display: grid; gap: 8px; }
  .btn-primary {
    width: 100%; padding: 12px; border-radius: 10px; border: none;
    background: #2563eb; color: #fff; font-weight: 800; font-size: 0.95rem; cursor: pointer;
  }
  .btn-verde-grande {
    width: 100%; padding: 14px; border-radius: 12px; border: none;
    background: #16a34a; color: #fff; font-weight: 800; font-size: 1rem; cursor: pointer; margin-top: 10px;
  }
  .btn-laranja-grande {
    width: 100%; padding: 14px; border-radius: 12px; border: none;
    background: #d97706; color: #fff; font-weight: 800; font-size: 1rem; cursor: pointer; margin-top: 8px;
  }
  .btn-reset {
    width: 100%; padding: 10px; border-radius: 10px; border: 1px solid var(--borda);
    background: transparent; color: var(--muted); font-weight: 600; font-size: 0.82rem; cursor: pointer; margin-top: 14px;
  }
  .btn-reset.confirmando {
    border-color: var(--vermelho); color: #fca5a5; background: rgba(127, 29, 29, 0.35);
  }
  .caixa-destaque {
    background: rgba(20, 83, 45, 0.35); border: 1px solid #22c55e; border-radius: 10px;
    padding: 10px; margin: 6px 0; font-size: 0.86rem;
  }
  .toast {
    position: fixed; bottom: 16px; left: 50%; transform: translateX(-50%);
    background: #0284c7; color: #fff; padding: 10px 16px; border-radius: 999px;
    font-weight: 700; font-size: 0.86rem; box-shadow: 0 8px 24px rgba(0,0,0,0.55);
    border: 1px solid #38bdf8; z-index: 200; display: none; text-align: center;
  }
</style>
</head>
<body>

__BLOCO_LOGO__

<div class="topbar">
  <div class="top-row">
    <div class="titulo">🛒 __MES_ANO__ Compras (Offline)</div>
    <span class="badge-ver">__VERSAO__ • Salvo no Celular</span>
  </div>
  <div class="kpis">
    <div class="kpi verde"><small>Mercado Líq.</small><strong id="kpiMercLiq">R$ 0,00</strong></div>
    <div class="kpi azul"><small>Farmácia</small><strong id="kpiFarm">R$ 0,00</strong></div>
    <div class="kpi"><small>No Carrinho</small><strong id="kpiQtd">0 / 0</strong></div>
  </div>
  <div class="filtros">
    <button id="btnModoPlan" class="btn-tab ativo" onclick="mudarModo('planejados')">🎯 Só Planejados</button>
    <button id="btnModoTodos" class="btn-tab" onclick="mudarModo('todos')">📋 Todos (Cadastrar Preços)</button>
  </div>
  <div class="filtros" style="margin-top:6px;">
    <button class="btn-tab" style="padding:6px 8px;font-size:0.76rem;" onclick="alternarTodosSetores(true)">📂 Abrir Todos os Setores</button>
    <button class="btn-tab" style="padding:6px 8px;font-size:0.76rem;" onclick="alternarTodosSetores(false)">📁 Fechar Todos os Setores</button>
  </div>
</div>

<div class="wrap">
  <details class="box-extra" id="boxExtra">
    <summary><span>➕ Adicionar Item Extra de Última Hora</span><span class="setor-meta">Toque aqui</span></summary>
    <div class="form-pad">
      <div>
        <span class="lbl-mini">Setor</span>
        <select id="exSetor">__OPCOES_SETOR__</select>
      </div>
      <div>
        <span class="lbl-mini">Nome do Produto</span>
        <input type="text" id="exProd" placeholder="Ex: Refrigerante, Lasanha, Remédio..." />
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">Marca (Opcional)</span>
          <input type="text" id="exMarca" placeholder="Ex: Sadia" />
        </div>
        <div>
          <span class="lbl-mini">Unidade</span>
          <select id="exUnid">__OPCOES_UNID__</select>
        </div>
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">Quantidade</span>
          <input type="number" id="exQtd" inputmode="decimal" step="0.05" value="1"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}" />
        </div>
        <div>
          <span class="lbl-mini">Preço Unit. (R$)</span>
          <input type="number" id="exPreco" inputmode="decimal" step="0.01" value="0.00"
            onfocus="if(this.value=='0'||this.value=='0.00'||this.value=='0,00'){this.value='';}else{this.select();}" />
        </div>
      </div>
      <button class="btn-primary" onclick="adicionarExtraOffline()">➕ Adicionar ao Carrinho</button>
    </div>
  </details>

  <div id="listaSetores"></div>

  <details class="fech-box" id="boxFechamento">
    <summary><span>🧾 Fechamento do Caixa, Clube e Pagamentos</span><span class="setor-meta" id="resumoCaixaHead">R$ 0,00</span></summary>
    <div class="form-pad">
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">Data da Compra</span>
          <input type="text" id="fData" onchange="atualizarFech('data_compra', this.value)" />
        </div>
        <div>
          <span class="lbl-mini">Desconto Clube (R$)</span>
          <input type="number" id="fClube" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('desconto_clube', this.value)" />
        </div>
      </div>

      <div class="caixa-destaque">
        <strong>💵 1º Pagamento: Dinheiro em Espécie</strong><br />
        <span id="txtSaldoRestante">Saldo restante para cartões: R$ 0,00</span>
      </div>

      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">💵 Dinheiro (R$)</span>
          <input type="number" id="fDinheiro" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('dinheiro', this.value)" />
        </div>
        <div>
          <span class="lbl-mini">💳 Bradesco - Débito</span>
          <input type="number" id="fBradDeb" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('bradesco_deb', this.value)" />
        </div>
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">💳 Bradesco - Crédito</span>
          <input type="number" id="fBradCred" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('bradesco_cred', this.value)" />
        </div>
        <div>
          <span class="lbl-mini">💳 Mercado Pago - Débito</span>
          <input type="number" id="fMpDeb" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('mp_deb', this.value)" />
        </div>
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">💳 Mercado Pago - Crédito</span>
          <input type="number" id="fMpCred" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('mp_cred', this.value)" />
        </div>
        <div>
          <span class="lbl-mini">💳 Nubank - Débito</span>
          <input type="number" id="fNuDeb" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('nubank_deb', this.value)" />
        </div>
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">💳 Nubank - Crédito</span>
          <input type="number" id="fNuCred" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('nubank_cred', this.value)" />
        </div>
        <div>
          <span class="lbl-mini">💊 Pagamento Farmácia</span>
          <select id="fPagFarm" onchange="atualizarFech('pag_farmacia', this.value)">__OPCOES_PAG__</select>
        </div>
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">🚕 Transporte Ida (Pag.)</span>
          <select id="fTIdaPag" onchange="atualizarFech('transp_ida_pag', this.value)">__OPCOES_PAG__</select>
        </div>
        <div>
          <span class="lbl-mini">🚕 Transporte Ida (R$)</span>
          <input type="number" id="fTIdaVal" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('transp_ida_val', this.value)" />
        </div>
      </div>
      <div class="grid-inputs">
        <div>
          <span class="lbl-mini">🚕 Transporte Volta (Pag.)</span>
          <select id="fTVoltaPag" onchange="atualizarFech('transp_volta_pag', this.value)">__OPCOES_PAG__</select>
        </div>
        <div>
          <span class="lbl-mini">🚕 Transporte Volta (R$)</span>
          <input type="number" id="fTVoltaVal" inputmode="decimal" step="0.01"
            onfocus="if(this.value=='0'||this.value=='0.00'){this.value='';}else{this.select();}"
            onchange="atualizarFech('transp_volta_val', this.value)" />
        </div>
      </div>
      <div>
        <span class="lbl-mini">Observações do Fechamento</span>
        <textarea id="fObs" rows="2" onchange="atualizarFech('obs_fechamento', this.value)"></textarea>
      </div>
    </div>
  </details>

  <button class="btn-verde-grande" onclick="baixarRetornoJson()">💾 Baixar Retorno (__NOME_ARQ_RETORNO__)</button>
  <button class="btn-laranja-grande" onclick="copiarCodigoRetorno()">📋 Copiar Código de Retorno (Para Colar no Wi-Fi)</button>
  <button id="btnResetMem" class="btn-reset" onclick="resetarMemoriaOffline()">🔄 Restaurar lista original deste arquivo</button>
</div>

<div id="toast" class="toast"></div>

<script>
const PAYLOAD_INICIAL = __PAYLOAD_JSON__;
const CHAVE_STORAGE = "__CHAVE_STORAGE__";
const NOME_ARQ_RETORNO = "__NOME_ARQ_RETORNO__";
const SETOR_FARMACIA = "💊 Antes do Mercado: Farmácia";
const OPCOES_PAG_HTML = `__OPCOES_PAG__`;

const GRUPOS_SHAMPOO = [
  { avulsos: ["#29A", "#30A"], kit: "#29K", todos: ["#29A", "#30A", "#29K"] },
  { avulsos: ["#29B", "#30B"], kit: "#30K", todos: ["#29B", "#30B", "#30K"] }
];

const GRUPOS_ALTERNATIVAS = [
  ["#31P", "#31U"],
  ["#26A", "#26B", "#26C"]
];

let estado = null;
let modoFiltro = "planejados";
let setoresAbertos = {}; // Todos iniciam FECHADOS ao abrir!
let confirmarResetPendente = false;

function numSeguro(v) {
  if (v === null || v === undefined || v === "") return 0;
  let n = parseFloat(String(v).replace(",", "."));
  return isNaN(n) ? 0 : n;
}

function fmtReais(v) {
  return "R$ " + numSeguro(v).toFixed(2).replace(".", ",");
}

function mostrarToast(msg) {
  let el = document.getElementById("toast");
  el.textContent = msg;
  el.style.display = "block";
  clearTimeout(window._tToast);
  window._tToast = setTimeout(() => { el.style.display = "none"; }, 2800);
}

function carregarEstado() {
  try {
    let salvo = localStorage.getItem(CHAVE_STORAGE);
    if (salvo) {
      estado = JSON.parse(salvo);
      if (estado && Array.isArray(estado.itens)) return;
    }
  } catch (e) {}
  estado = JSON.parse(JSON.stringify(PAYLOAD_INICIAL));
  salvarEstado();
}

function salvarEstado() {
  try {
    localStorage.setItem(CHAVE_STORAGE, JSON.stringify(estado));
  } catch (e) {}
}

function aplicarEquivalenciaKits() {
  GRUPOS_SHAMPOO.forEach(grp => {
    let itemKit = estado.itens.find(i => i.codigo === grp.kit);
    let itensAv = estado.itens.filter(i => grp.avulsos.includes(i.codigo));
    if (!itemKit) return;
    let algumAvPlan = itensAv.some(i => i.planejado);
    let algumAvComp = itensAv.some(i => i.comprado);
    if (itemKit.comprado && algumAvPlan) {
      itemKit.planejado = true;
      itensAv.forEach(i => { if (!i.comprado) i.planejado = false; });
    } else if (algumAvComp && itemKit.planejado && !itemKit.comprado) {
      itemKit.planejado = false;
      itensAv.forEach(i => { if (i.comprado) i.planejado = true; });
    }
  });
  GRUPOS_ALTERNATIVAS.forEach(cods => {
    let itensAlt = estado.itens.filter(i => cods.includes(i.codigo));
    let algumComp = itensAlt.some(i => i.comprado);
    if (algumComp) {
      itensAlt.forEach(i => { i.planejado = Boolean(i.comprado); });
    }
  });
}

function codigosVisiveisModoPlanejado() {
  let vis = new Set();
  estado.itens.forEach(i => {
    if (i.planejado || i.comprado) vis.add(i.codigo);
  });
  GRUPOS_SHAMPOO.forEach(grp => {
    if (grp.todos.some(c => vis.has(c))) {
      grp.todos.forEach(c => vis.add(c));
    }
  });
  GRUPOS_ALTERNATIVAS.forEach(cods => {
    if (cods.some(c => vis.has(c))) {
      cods.forEach(c => vis.add(c));
    }
  });
  return vis;
}

function contarPendentesSetor(setor) {
  return estado.itens.filter(it => it.setor === setor && it.planejado && !it.comprado).length;
}

function obterProximoSetorDaVez() {
  let visPlan = codigosVisiveisModoPlanejado();
  for (let s of estado.setores) {
    let temVis = estado.itens.some(it => it.setor === s && (modoFiltro === "todos" || visPlan.has(it.codigo)));
    if (!temVis) continue;
    if (contarPendentesSetor(s) > 0) return s;
  }
  return null;
}

function mudarModo(modo) {
  modoFiltro = modo;
  document.getElementById("btnModoPlan").classList.toggle("ativo", modo === "planejados");
  document.getElementById("btnModoTodos").classList.toggle("ativo", modo === "todos");
  renderizarLista();
}

function alternarTodosSetores(abrir) {
  estado.setores.forEach(s => { setoresAbertos[s] = abrir; });
  renderizarLista();
}

function toggleComprado(codigo) {
  let it = estado.itens.find(x => x.codigo === codigo);
  if (!it) return;
  let setorItem = it.setor;
  let pendentesAntes = contarPendentesSetor(setorItem);

  it.comprado = !it.comprado;
  if (it.comprado) {
    it.planejado = true;
    if (numSeguro(it.preco_comp) <= 0 && numSeguro(it.preco_plan) > 0) {
      it.preco_comp = numSeguro(it.preco_plan);
    }
  }
  aplicarEquivalenciaKits();

  let pendentesDepois = contarPendentesSetor(setorItem);
  let setorAcabouDeConcluir = (pendentesAntes > 0 && pendentesDepois === 0);
  if (setorAcabouDeConcluir) {
    setoresAbertos[setorItem] = false;
  }

  salvarEstado();
  renderizarLista();

  if (setorAcabouDeConcluir) {
    let prox = obterProximoSetorDaVez();
    if (prox) {
      mostrarToast("✅ Setor concluído! Próximo: " + prox.replace(/^.+?:\s*/, ""));
      let elProx = document.querySelector(".setor-foco-ativo");
      if (elProx) {
        setTimeout(() => elProx.scrollIntoView({ behavior: "smooth", block: "center" }), 120);
      }
    } else {
      mostrarToast("🎉 Todos os setores planejados concluídos!");
    }
  }
}

function toggleCancelarPlan(codigo) {
  let it = estado.itens.find(x => x.codigo === codigo);
  if (!it) return;
  let setorItem = it.setor;
  let pendentesAntes = contarPendentesSetor(setorItem);

  it.planejado = !it.planejado;
  if (!it.planejado) it.comprado = false;

  let pendentesDepois = contarPendentesSetor(setorItem);
  let setorAcabouDeConcluir = (pendentesAntes > 0 && pendentesDepois === 0);
  if (setorAcabouDeConcluir) {
    setoresAbertos[setorItem] = false;
  }

  salvarEstado();
  renderizarLista();

  if (setorAcabouDeConcluir) {
    let elProx = document.querySelector(".setor-foco-ativo");
    if (elProx) {
      setTimeout(() => elProx.scrollIntoView({ behavior: "smooth", block: "center" }), 120);
    }
  }
}

function atualizarItem(codigo, campo, valor) {
  let it = estado.itens.find(x => x.codigo === codigo);
  if (!it) return;
  if (campo === "qtd_comp") {
    it.qtd_comp = Math.max(0, numSeguro(valor));
  } else if (campo === "preco_comp") {
    let p = Math.max(0, Math.round(numSeguro(valor) * 100) / 100);
    it.preco_comp = p;
    if (p > 0 && numSeguro(it.preco_plan) <= 0) it.preco_plan = p;
  } else if (campo === "obs") {
    it.obs = valor;
  }
  salvarEstado();
  atualizarKPIs();
  let subEl = document.getElementById("sub_" + codigo.replace(/[^a-zA-Z0-9]/g, "_"));
  if (subEl) {
    let s = it.comprado ? numSeguro(it.qtd_comp) * numSeguro(it.preco_comp) : 0;
    subEl.textContent = it.comprado ? fmtReais(s) : "Prev: " + fmtReais(numSeguro(it.qtd_comp) * numSeguro(it.preco_comp));
  }
}

function atualizarFech(campo, valor) {
  if (!estado.fechamento) estado.fechamento = {};
  if (campo === "data_compra" || campo === "pag_farmacia" || campo === "transp_ida_pag" || campo === "transp_volta_pag" || campo === "obs_fechamento") {
    estado.fechamento[campo] = valor;
  } else {
    estado.fechamento[campo] = Math.max(0, Math.round(numSeguro(valor) * 100) / 100);
  }
  if (campo === "pag_farmacia") {
    let selBaixo = document.getElementById("fPagFarm");
    if (selBaixo && selBaixo.value !== valor) selBaixo.value = valor;
    let selTopo = document.getElementById("fPagFarmSetor");
    if (selTopo && selTopo.value !== valor) selTopo.value = valor;
  }
  salvarEstado();
  atualizarKPIs();
}

function preencherFechamentoInputs() {
  let f = estado.fechamento || {};
  document.getElementById("fData").value = f.data_compra || "";
  document.getElementById("fClube").value = numSeguro(f.desconto_clube).toFixed(2);
  document.getElementById("fDinheiro").value = numSeguro(f.dinheiro).toFixed(2);
  document.getElementById("fBradDeb").value = numSeguro(f.bradesco_deb).toFixed(2);
  document.getElementById("fBradCred").value = numSeguro(f.bradesco_cred).toFixed(2);
  document.getElementById("fMpDeb").value = numSeguro(f.mp_deb).toFixed(2);
  document.getElementById("fMpCred").value = numSeguro(f.mp_cred).toFixed(2);
  document.getElementById("fNuDeb").value = numSeguro(f.nubank_deb).toFixed(2);
  document.getElementById("fNuCred").value = numSeguro(f.nubank_cred).toFixed(2);
  document.getElementById("fPagFarm").value = f.pag_farmacia || "Dinheiro";
  document.getElementById("fTIdaPag").value = f.transp_ida_pag || "Bradesco - Débito";
  document.getElementById("fTIdaVal").value = numSeguro(f.transp_ida_val).toFixed(2);
  document.getElementById("fTVoltaPag").value = f.transp_volta_pag || "Bradesco - Débito";
  document.getElementById("fTVoltaVal").value = numSeguro(f.transp_volta_val).toFixed(2);
  document.getElementById("fObs").value = f.obs_fechamento || "";
}

function atualizarKPIs() {
  let mercBruto = 0;
  let farmTotal = 0;
  let qtdPlan = 0;
  let qtdComp = 0;

  estado.itens.forEach(it => {
    if (it.planejado) qtdPlan++;
    if (it.comprado) {
      qtdComp++;
      let sub = numSeguro(it.qtd_comp) * numSeguro(it.preco_comp);
      if (it.setor === SETOR_FARMACIA) {
        farmTotal += sub;
      } else {
        mercBruto += sub;
      }
    }
  });

  let f = estado.fechamento || {};
  let clube = numSeguro(f.desconto_clube);
  let mercLiq = Math.max(0, mercBruto - clube);
  let din = numSeguro(f.dinheiro);
  let saldoCartao = Math.max(0, mercLiq - din);
  let totalInformado = din + numSeguro(f.bradesco_deb) + numSeguro(f.bradesco_cred) +
    numSeguro(f.mp_deb) + numSeguro(f.mp_cred) + numSeguro(f.nubank_deb) + numSeguro(f.nubank_cred);

  document.getElementById("kpiMercLiq").textContent = fmtReais(mercLiq);
  document.getElementById("kpiFarm").textContent = fmtReais(farmTotal);
  document.getElementById("kpiQtd").textContent = qtdComp + " / " + qtdPlan;
  document.getElementById("resumoCaixaHead").textContent = fmtReais(mercLiq);
  document.getElementById("txtSaldoRestante").textContent =
    "Saldo restante para cartões: " + fmtReais(saldoCartao) + " • Informado no caixa: " + fmtReais(totalInformado);
}

function adicionarExtraOffline() {
  let setor = document.getElementById("exSetor").value;
  let prod = document.getElementById("exProd").value.trim();
  let marca = document.getElementById("exMarca").value.trim();
  let unid = document.getElementById("exUnid").value;
  let qtd = numSeguro(document.getElementById("exQtd").value);
  let preco = Math.round(numSeguro(document.getElementById("exPreco").value) * 100) / 100;
  if (!prod) {
    mostrarToast("Digite o nome do produto extra!");
    return;
  }
  if (qtd <= 0) qtd = 1;
  let cod = "#AV" + String(Math.floor(10000 + Math.random() * 89999));
  let maxOrd = estado.itens.reduce((acc, x) => Math.max(acc, x.ordem || 0), 900);
  estado.itens.push({
    ordem: maxOrd + 1,
    codigo: cod,
    setor: setor,
    produto: prod,
    marca1: marca || "--",
    marca2: "Extra Offline",
    unidade: unid,
    fracionado: unid.toLowerCase() === "kg",
    planejado: true,
    qtd_plan: qtd,
    preco_plan: preco,
    comprado: true,
    qtd_comp: qtd,
    preco_comp: preco,
    obs: "Adicionado no mercado (Offline)"
  });
  document.getElementById("exProd").value = "";
  document.getElementById("exMarca").value = "";
  document.getElementById("exQtd").value = "1";
  document.getElementById("exPreco").value = "0.00";
  setoresAbertos[setor] = true;
  salvarEstado();
  renderizarLista();
  mostrarToast("✅ Extra adicionado: " + prod);
}

function escHtml(s) {
  return String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderizarLista() {
  atualizarKPIs();
  let container = document.getElementById("listaSetores");
  let visPlan = codigosVisiveisModoPlanejado();
  let proxSetor = obterProximoSetorDaVez();
  let html = "";

  estado.setores.forEach(setor => {
    let itensSetor = estado.itens.filter(it => {
      if (it.setor !== setor) return false;
      if (modoFiltro === "planejados") return visPlan.has(it.codigo);
      return true;
    });
    if (itensSetor.length === 0) return;

    let subSetor = 0;
    let compSetor = 0;
    let planSetor = 0;
    itensSetor.forEach(it => {
      if (it.planejado) planSetor++;
      if (it.comprado) {
        compSetor++;
        subSetor += numSeguro(it.qtd_comp) * numSeguro(it.preco_comp);
      }
    });

    let pendentesSetor = contarPendentesSetor(setor);
    let ehFoco = (setor === proxSetor);
    let ehConcluido = (planSetor > 0 && pendentesSetor === 0);
    let clsSetor = ehFoco ? "setor-foco-ativo" : (ehConcluido ? "setor-concluido" : "");
    let badgeVez = ehFoco ? '<span class="pill-vez">PRÓXIMO</span>' : (ehConcluido ? ' ✅' : '');
    let estaAberto = setoresAbertos[setor] === true; // Padrão FECHADO!

    html += `<details class="setor-box ${clsSetor}" ${estaAberto ? "open" : ""} ontoggle="setoresAbertos['${escHtml(setor)}']=this.open">`;
    html += `<summary><span>${escHtml(setor)}${badgeVez}</span><span class="setor-meta">${compSetor}/${itensSetor.length} • ${fmtReais(subSetor)}</span></summary>`;
    html += `<div class="setor-body">`;

    if (setor === SETOR_FARMACIA) {
      html += `<div class="farm-pag-box">`;
      html += `<span class="lbl-mini" style="color:#93c5fd;font-weight:700;">💳 Forma de Pagamento da Farmácia:</span>`;
      html += `<select id="fPagFarmSetor" onchange="atualizarFech('pag_farmacia', this.value)">${OPCOES_PAG_HTML}</select>`;
      html += `</div>`;
    }

    itensSetor.forEach(it => {
      let stepQtd = it.fracionado ? "0.05" : "1";
      let prExib = numSeguro(it.preco_comp) > 0 ? numSeguro(it.preco_comp) : numSeguro(it.preco_plan);
      let subItem = numSeguro(it.qtd_comp) * prExib;
      let clsCard = it.comprado ? "comprado" : (!it.planejado ? "nao-plan" : "");
      let idSafe = it.codigo.replace(/[^a-zA-Z0-9]/g, "_");
      let marcas = [it.marca1, it.marca2].filter(m => m && m !== "-" && m !== "--" && m !== "Sem marca específica").join(" • ");
      if (!marcas) marcas = "Sem marca específica";

      html += `<div class="item-card ${clsCard}">`;
      html += `<div class="item-head">`;
      html += `<div><div class="item-nome">${escHtml(it.produto)} ${!it.planejado ? '<span class="tag-np">Não planejado</span>' : ''}</div>`;
      html += `<div class="item-marca">${escHtml(it.codigo)} • ${escHtml(marcas)}</div></div>`;
      html += `<div class="item-subtot" id="sub_${idSafe}">${it.comprado ? fmtReais(subItem) : 'Prev: ' + fmtReais(subItem)}</div>`;
      html += `</div>`;

      html += `<div class="item-acoes">`;
      html += `<button class="btn-check ${it.comprado ? 'ok' : ''}" onclick="toggleComprado('${escHtml(it.codigo)}')">${it.comprado ? '✅ Comprado' : '⬜ Marcar Comprado'}</button>`;
      if (it.planejado && !it.comprado) {
        html += `<button class="btn-cancel" onclick="toggleCancelarPlan('${escHtml(it.codigo)}')">🚫 Cancelar Plan.</button>`;
      }
      html += `</div>`;

      html += `<div class="grid-inputs">`;
      html += `<div><span class="lbl-mini">${escHtml(it.unidade)}</span>`;
      html += `<input type="number" inputmode="decimal" step="${stepQtd}" value="${it.qtd_comp}" onfocus="if(this.value=='0'||this.value=='0.00'||this.value=='0,00'){this.value='';}else{this.select();}" onchange="atualizarItem('${escHtml(it.codigo)}', 'qtd_comp', this.value)" /></div>`;
      html += `<div><span class="lbl-mini">Preço Unit. (R$)</span>`;
      html += `<input type="number" inputmode="decimal" step="0.01" value="${prExib.toFixed(2)}" onfocus="if(this.value=='0'||this.value=='0.00'||this.value=='0,00'){this.value='';}else{this.select();}" onchange="atualizarItem('${escHtml(it.codigo)}', 'preco_comp', this.value)" /></div>`;
      html += `</div>`;

      html += `<input type="text" class="obs-input" placeholder="Obs. (opcional)" value="${escHtml(it.obs)}" onchange="atualizarItem('${escHtml(it.codigo)}', 'obs', this.value)" />`;
      html += `</div>`;
    });

    html += `</div></details>`;
  });

  if (!html) {
    html = `<div class="item-card" style="text-align:center;color:#94a3b8;">Nenhum item planejado para exibir. Toque em <strong>📋 Todos (Cadastrar Preços)</strong> acima para ver toda a lista!</div>`;
  }
  container.innerHTML = html;

  let selFarmSetor = document.getElementById("fPagFarmSetor");
  if (selFarmSetor) {
    selFarmSetor.value = (estado.fechamento && estado.fechamento.pag_farmacia) || "Dinheiro";
  }
}

async function baixarRetornoJson() {
  aplicarEquivalenciaKits();
  salvarEstado();
  let conteudo = JSON.stringify(estado, null, 2);
  if (window.showSaveFilePicker) {
    try {
      const handle = await window.showSaveFilePicker({
        suggestedName: NOME_ARQ_RETORNO,
        types: [{ description: "Arquivo JSON de Retorno", accept: { "application/json": [".json"] } }]
      });
      const writable = await handle.createWritable();
      await writable.write(conteudo);
      await writable.close();
      mostrarToast("✅ Retorno salvo com sucesso!");
      return;
    } catch (e) {
      if (e && e.name === "AbortError") return;
    }
  }
  let blob = new Blob([conteudo], { type: "application/json;charset=utf-8" });
  let url = URL.createObjectURL(blob);
  let a = document.createElement("a");
  a.href = url;
  a.download = NOME_ARQ_RETORNO;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  mostrarToast("✅ Download do arquivo de retorno iniciado!");
}

async function copiarCodigoRetorno() {
  aplicarEquivalenciaKits();
  salvarEstado();
  let conteudo = JSON.stringify(estado);
  try {
    await navigator.clipboard.writeText(conteudo);
    mostrarToast("📋 Código copiado! Agora cole no app no Wi-Fi.");
  } catch (e) {
    let ta = document.createElement("textarea");
    ta.value = conteudo;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
    mostrarToast("📋 Código copiado para a área de transferência!");
  }
}

function resetarMemoriaOffline() {
  let btn = document.getElementById("btnResetMem");
  if (!confirmarResetPendente) {
    confirmarResetPendente = true;
    btn.classList.add("confirmando");
    btn.textContent = "⚠️ Toque novamente para confirmar a restauração";
    setTimeout(() => {
      confirmarResetPendente = false;
      btn.classList.remove("confirmando");
      btn.textContent = "🔄 Restaurar lista original deste arquivo";
    }, 4500);
    return;
  }
  confirmarResetPendente = false;
  btn.classList.remove("confirmando");
  btn.textContent = "🔄 Restaurar lista original deste arquivo";
  localStorage.removeItem(CHAVE_STORAGE);
  setoresAbertos = {};
  carregarEstado();
  preencherFechamentoInputs();
  renderizarLista();
  mostrarToast("🔄 Lista restaurada!");
}

carregarEstado();
preencherFechamentoInputs();
renderizarLista();
</script>
</body>
</html>
"""

    html_final = (
        template_html.replace("__MES_ANO__", mes_ano_str)
        .replace("__VERSAO__", VERSAO_APP)
        .replace("__PAYLOAD_JSON__", json_embutido)
        .replace("__CHAVE_STORAGE__", chave_storage)
        .replace("__NOME_ARQ_RETORNO__", nome_arq_retorno)
        .replace("__OPCOES_PAG__", opcoes_pag_html)
        .replace("__OPCOES_SETOR__", opcoes_setor_html)
        .replace("__OPCOES_UNID__", opcoes_unid_html)
        .replace("__BLOCO_LOGO__", bloco_logo_html)
    )
    return html_final


def sincronizar_retorno_offline(mes_ano_ativo_str, dados_json, salvar_extras_no_cat=True):
    mes_destino = str(dados_json.get("mes_ano") or mes_ano_ativo_str).strip()
    ano_destino = mes_destino.split(" ")[-1]
    df_mes = carregar_df_mes(mes_destino)
    df_cat_atual = carregar_df_catalogo(ano_destino)
    cods_usados_sync = set(df_cat_atual["Codigo"].astype(str).str.strip().tolist()).union(
        set(df_mes["Codigo"].astype(str).str.strip().tolist())
    )
    idx_por_cod = {str(r["Codigo"]).strip(): idx for idx, r in df_mes.iterrows()}

    novos_extras = []
    novos_cat = []
    for it in dados_json.get("itens", []):
        cod = str(it.get("codigo", "")).strip()
        if not cod:
            continue
        plan_b = bool(it.get("planejado", False))
        comp_b = bool(it.get("comprado", False))
        q_c = safe_float(it.get("qtd_comp", 1.0), 1.0)
        p_c = arredondar_moeda(safe_float(it.get("preco_comp", 0.0), 0.0), 2)
        obs = str(it.get("obs", "") or "").strip()

        if cod in idx_por_cod:
            idx = idx_por_cod[cod]
            df_mes.at[idx, "Planejado_bool"] = True if comp_b else plan_b
            df_mes.at[idx, "Comprado_bool"] = comp_b
            df_mes.at[idx, "QtdComprada_num"] = q_c
            df_mes.at[idx, "PrecoRealUnit_num"] = p_c
            if p_c > 0 and safe_float(df_mes.at[idx, "PrecoUnit_num"], 0.0) <= 0:
                df_mes.at[idx, "PrecoUnit_num"] = p_c
            df_mes.at[idx, "ObsMes"] = obs
        else:
            setor_it = normalizar_nome_setor(it.get("setor", SETOR_L_NOVO))
            cod_final = (
                gerar_codigo_limpo(setor_it, cods_usados_sync, cod)
                if (salvar_extras_no_cat and cod.startswith("#AV"))
                else cod
            )
            cods_usados_sync.add(cod_final)
            ord_n = int(safe_float(it.get("ordem", 990), 990))
            sub_p = arredondar_moeda(q_c * p_c, 2) if (plan_b or comp_b) else 0.0
            sub_c = arredondar_moeda(q_c * p_c, 2) if comp_b else 0.0
            novos_extras.append({
                "Ordem": str(ord_n),
                "Codigo": cod_final,
                "Setor": setor_it,
                "Produto": str(it.get("produto", "Extra")),
                "Marca1": str(it.get("marca1", "--")),
                "Marca2": "-" if salvar_extras_no_cat else str(it.get("marca2", "Extra Offline")),
                "Unidade": str(it.get("unidade", "Unidade")),
                "Planejado": "TRUE" if (plan_b or comp_b) else "FALSE",
                "QtdPlanejada": formatar_num_planilha(q_c, 3),
                "PrecoUnit": formatar_num_planilha(p_c, 2),
                "SubtotalPlanejado": formatar_num_planilha(sub_p, 2),
                "Comprado": "TRUE" if comp_b else "FALSE",
                "QtdComprada": formatar_num_planilha(q_c, 3),
                "PrecoRealUnit": formatar_num_planilha(p_c, 2),
                "SubtotalReal": formatar_num_planilha(sub_c, 2),
                "ObsMes": obs,
                "Ordem_num": ord_n,
                "Planejado_bool": True if comp_b else plan_b,
                "Comprado_bool": comp_b,
                "QtdPlanejada_num": q_c,
                "PrecoUnit_num": p_c,
                "SubtotalPlanejado_num": sub_p,
                "QtdComprada_num": q_c,
                "PrecoRealUnit_num": p_c,
                "SubtotalReal_num": sub_c,
            })
            if salvar_extras_no_cat:
                novos_cat.append({
                    "Codigo": cod_final,
                    "Setor": setor_it,
                    "Produto": str(it.get("produto", "Extra")),
                    "Marca1": str(it.get("marca1", "--")),
                    "Marca2": "-",
                    "QtdPadrao_num": q_c,
                    "Unidade": str(it.get("unidade", "Unidade")),
                    "PrecoRef_num": p_c,
                })

    if novos_extras:
        df_mes = pd.concat([df_mes, pd.DataFrame(novos_extras)], ignore_index=True)

    df_mes = aplicar_equivalencia_kits_shampoo(df_mes)
    df_mes["SubtotalPlanejado_num"] = df_mes.apply(
        lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
        axis=1,
    )
    df_mes["SubtotalReal_num"] = df_mes.apply(
        lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
        axis=1,
    )
    salvar_df_mes(mes_destino, df_mes)

    if salvar_extras_no_cat and novos_cat:
        df_cat = carregar_df_catalogo(ano_destino)
        cods_cat = set(df_cat["Codigo"].astype(str).str.strip().tolist())
        max_ord = int(df_cat["Ordem_num"].max()) if not df_cat.empty else 100
        linhas_add = []
        for nc in novos_cat:
            if nc["Codigo"] not in cods_cat:
                max_ord += 1
                linhas_add.append({
                    "Ordem": str(max_ord),
                    "Codigo": nc["Codigo"],
                    "Setor": nc["Setor"],
                    "Produto": nc["Produto"],
                    "Marca1": nc["Marca1"],
                    "Marca2": nc["Marca2"],
                    "QtdPadrao": formatar_num_planilha(nc["QtdPadrao_num"], 3),
                    "Unidade": nc["Unidade"],
                    "PrecoRef": formatar_num_planilha(nc["PrecoRef_num"], 2),
                    "Ativo": "TRUE",
                    "Ordem_num": max_ord,
                    "QtdPadrao_num": nc["QtdPadrao_num"],
                    "PrecoRef_num": nc["PrecoRef_num"],
                    "Ativo_bool": True,
                })
        if linhas_add:
            df_cat = pd.concat([df_cat, pd.DataFrame(linhas_add)], ignore_index=True)
            salvar_df_catalogo(ano_destino, df_cat)

    atualizar_precos_catalogo_de_mes(mes_destino, df_mes)
    fech = dados_json.get("fechamento") or obter_fechamento_mes(mes_destino)
    salvar_resumo_mes(mes_destino, df_mes, fech)
    limpar_cache_dados()
    return mes_destino


def renderizar_gaveta_offline(mes_ano_str, df_mes, fech, chave_ctx):
    with st.expander("📴 Modo Offline (Usar no Mercado sem Internet e Sincronizar no Wi-Fi)", expanded=False):
        aba1, aba2 = st.tabs(["📲 1. Antes de Sair (Baixar HTML)", "📤 2. Na Volta no Wi-Fi (Sincronizar)"])
        with aba1:
            st.caption(
                "Baixe este arquivo no Wi-Fi de casa e salve em **Download/Compras** no celular. "
                "No mercado, abra-o com o **Google Chrome** sem precisar de internet."
            )
            html_offline = gerar_html_offline(mes_ano_str, df_mes, fech)
            st.download_button(
                label=f"📲 Baixar Aplicativo Offline ({mes_ano_str} Compras.html)",
                data=html_offline.encode("utf-8"),
                file_name=f"{mes_ano_str} Compras.html",
                mime="text/html",
                use_container_width=True,
                key=f"dl_html_{chave_ctx}",
            )
        with aba2:
            st.caption(
                "Ao voltar para o Wi-Fi, envie o arquivo **Retorno.json** salvo no celular "
                "OU cole abaixo o código copiado pelo botão laranja."
            )
            salvar_extras_cat = st.checkbox(
                "Salvar eventuais itens extras adicionados no mercado também no Catálogo fixo",
                value=True,
                key=f"chk_ext_cat_{chave_ctx}",
            )
            arq_up = st.file_uploader(
                f"Enviar arquivo ({mes_ano_str} Compras Retorno.json)",
                type=["json"],
                key=f"up_json_{chave_ctx}",
            )
            txt_json = st.text_area(
                "Ou cole aqui o Código de Retorno copiado no celular:",
                height=90,
                key=f"txt_json_{chave_ctx}",
            )
            if st.button("🚀 Sincronizar Compra Offline com a Planilha", type="primary", use_container_width=True, key=f"btn_sync_{chave_ctx}"):
                conteudo_raw = None
                if arq_up is not None:
                    conteudo_raw = arq_up.read().decode("utf-8")
                elif txt_json.strip():
                    conteudo_raw = txt_json.strip()

                if not conteudo_raw:
                    st.warning("Envie o arquivo .json ou cole o código de retorno primeiro.")
                else:
                    try:
                        dados = json.loads(conteudo_raw)
                        with st.spinner("Sincronizando compras, preços e caixa com o Google Drive..."):
                            mes_sinc = sincronizar_retorno_offline(mes_ano_str, dados, salvar_extras_no_cat=salvar_extras_cat)
                        st.session_state["msg_global"] = (
                            f"✅ Compra offline de **{mes_sinc}** sincronizada com sucesso no Google Drive!"
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Não foi possível ler os dados de retorno: {e}")


# ==============================================================================
# GUIA 2: CONFERÊNCIA (MERCADO) — INTERATIVA COM AUTO-FECHAR E FOCO NEON AZUL
# ==============================================================================
elif pagina == "2. ✅ Conferência (Mercado)":
    st.markdown(f"### ✅ Conferência no Mercado — `{mes_ano_str}`")

    # Rascunho vivo em memória: permite fechar setor e mover foco neon instantaneamente sem travar no Google Sheets
    if st.session_state.get("conf_draft_mes") != mes_ano_str or "conf_draft_df" not in st.session_state:
        st.session_state["conf_draft_mes"] = mes_ano_str
        st.session_state["conf_draft_df"] = df_mes.copy()
        st.session_state["conf_draft_fech"] = dict(fech_mes)
        st.session_state["conf_dirty"] = False
        st.session_state["conf_setor_aberto"] = None
        st.session_state["conf_nonce"] = st.session_state.get("conf_nonce", 0) + 1

    if "conf_toast" in st.session_state:
        st.toast(st.session_state.pop("conf_toast"))

    df_work = st.session_state["conf_draft_df"]
    fech_work = st.session_state["conf_draft_fech"]
    conf_nonce = st.session_state.get("conf_nonce", 1)
    totais_conf = calcular_totais_mes(df_work, fech_work)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("🛒 Mercado Líq.", formatar_reais(totais_conf["mercado_real_liq"]), f"Clube -{formatar_reais(totais_conf['desconto_clube'])}")
    k2.metric("💊 Farmácia", formatar_reais(totais_conf["farmacia_real"]))
    k3.metric("🚕 Transporte", formatar_reais(totais_conf["transporte_total"]))
    k4.metric("💰 Total Geral", formatar_reais(totais_conf["geral_real"]))

    def salvar_conferencia_no_drive():
        df_s = st.session_state["conf_draft_df"].copy()
        fech_s = dict(st.session_state["conf_draft_fech"])
        df_s = aplicar_equivalencia_kits_shampoo(df_s)
        df_s["SubtotalPlanejado_num"] = df_s.apply(
            lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
            axis=1,
        )
        df_s["SubtotalReal_num"] = df_s.apply(
            lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
            axis=1,
        )
        with st.spinner("Salvando conferência e atualizando resumo no Google Drive..."):
            salvar_df_mes(mes_ano_str, df_s)
            atualizar_precos_catalogo_de_mes(mes_ano_str, df_s)
            salvar_resumo_mes(mes_ano_str, df_s, fech_s)
            limpar_cache_dados()
        st.session_state["msg_global"] = f"✅ Conferência e fechamento de **{mes_ano_str}** salvos com sucesso!"
        st.rerun()

    if st.session_state.get("conf_dirty", False):
        c_warn, c_save_top = st.columns([2.2, 1.3])
        c_warn.warning("📝 Você tem marcações/alterações ainda não gravadas no Google Drive.")
        if c_save_top.button("💾 Salvar Agora", type="primary", use_container_width=True, key="btn_salvar_conf_topo"):
            salvar_conferencia_no_drive()

    renderizar_gaveta_offline(mes_ano_str, df_work, fech_work, "conf")

    with st.expander("➕ Adicionar Item Extra de Última Hora", expanded=False):
        with st.form("form_extra_online", clear_on_submit=True):
            ex_setor = st.selectbox("Setor:", SETORES_ORDEM, index=len(SETORES_ORDEM) - 1)
            c_ep, c_em = st.columns(2)
            ex_prod = c_ep.text_input("Nome do Produto:")
            ex_marca = c_em.text_input("Marca (Opcional):")
            c_eu, c_eq, c_epr = st.columns(3)
            ex_unid = c_eu.selectbox("Unidade:", UNIDADES_DISPONIVEIS)
            ex_qtd = c_eq.number_input("Qtd:", min_value=0.05, step=0.05, value=1.0)
            ex_preco = c_epr.number_input("Preço Unit. (R$):", min_value=0.0, step=0.01, value=0.0, format="%.2f")
            ex_cat = st.checkbox("Salvar também no Catálogo fixo para os próximos meses", value=True)
            if st.form_submit_button("➕ Inserir Extra no Carrinho", use_container_width=True):
                if not ex_prod.strip():
                    st.warning("Informe o nome do produto extra.")
                else:
                    with st.spinner("Inserindo item extra..."):
                        adicionar_item_extra(
                            mes_ano_str, df_work, ex_setor, ex_prod, ex_marca,
                            ex_unid, ex_qtd, arredondar_moeda(ex_preco, 2),
                            salvar_no_catalogo=ex_cat, ja_comprado=True
                        )
                        limpar_cache_dados()
                    st.session_state["msg_global"] = f"✅ Item extra **{ex_prod.strip()}** adicionado!"
                    st.rerun()

    so_planejados = st.toggle("🎯 Mostrar só itens planejados (+ opções equivalentes de Kit/Pack/Papel Hig.)", value=True)
    cods_visiveis = codigos_visiveis_conferencia(df_work) if so_planejados else set(df_work["Codigo"].astype(str).str.strip().tolist())
    setor_da_vez = identificar_proximo_setor_da_vez(df_work, cods_visiveis)

    c_ab1, c_ab2 = st.columns(2)
    if c_ab1.button("📂 Abrir Todos os Setores", use_container_width=True, key="btn_abrir_todos_conf"):
        st.session_state["conf_setor_aberto"] = "__TODOS__"
        st.rerun()
    if c_ab2.button("📁 Fechar Todos os Setores", use_container_width=True, key="btn_fechar_todos_conf"):
        st.session_state["conf_setor_aberto"] = None
        st.rerun()

    def ao_alterar_item_conf(idx_r, cod, setor_item, campo_alterado):
        df_d = st.session_state["conf_draft_df"]
        pendentes_antes = int(
            (
                (df_d["Setor"] == setor_item)
                & df_d["Planejado_bool"]
                & (~df_d["Comprado_bool"])
            ).sum()
        )

        k_ok = f"cf_ok_{conf_nonce}_{idx_r}_{cod}"
        k_pl = f"cf_pl_{conf_nonce}_{idx_r}_{cod}"
        k_q = f"cf_q_{conf_nonce}_{idx_r}_{cod}"
        k_p = f"cf_p_{conf_nonce}_{idx_r}_{cod}"
        k_ob = f"cf_ob_{conf_nonce}_{idx_r}_{cod}"

        chk_v = bool(st.session_state.get(k_ok, df_d.at[idx_r, "Comprado_bool"]))
        m_plan = bool(st.session_state.get(k_pl, df_d.at[idx_r, "Planejado_bool"]))
        q_r = safe_float(st.session_state.get(k_q, df_d.at[idx_r, "QtdComprada_num"]), 1.0)
        p_r = arredondar_moeda(safe_float(st.session_state.get(k_p, df_d.at[idx_r, "PrecoRealUnit_num"]), 0.0), 2)
        ob_r = str(st.session_state.get(k_ob, df_d.at[idx_r, "ObsMes"]) or "")

        if campo_alterado == "ok" and chk_v:
            m_plan = True
            st.session_state[k_pl] = True
        elif campo_alterado == "pl" and not m_plan:
            chk_v = False
            st.session_state[k_ok] = False

        df_d.at[idx_r, "Comprado_bool"] = chk_v
        df_d.at[idx_r, "Planejado_bool"] = m_plan
        df_d.at[idx_r, "QtdComprada_num"] = float(q_r)
        df_d.at[idx_r, "PrecoRealUnit_num"] = float(p_r)
        if p_r > 0 and safe_float(df_d.at[idx_r, "PrecoUnit_num"], 0.0) <= 0:
            df_d.at[idx_r, "PrecoUnit_num"] = float(p_r)
        df_d.at[idx_r, "ObsMes"] = ob_r

        df_d = aplicar_equivalencia_kits_shampoo(df_d)
        df_d["SubtotalPlanejado_num"] = df_d.apply(
            lambda r: arredondar_moeda(r["QtdPlanejada_num"] * r["PrecoUnit_num"], 2) if r["Planejado_bool"] else 0.0,
            axis=1,
        )
        df_d["SubtotalReal_num"] = df_d.apply(
            lambda r: arredondar_moeda(r["QtdComprada_num"] * r["PrecoRealUnit_num"], 2) if r["Comprado_bool"] else 0.0,
            axis=1,
        )
        st.session_state["conf_draft_df"] = df_d
        st.session_state["conf_dirty"] = True

        # Sincroniza eventual alteração automática de Kits/Packs na tela
        for i_eq, r_eq in df_d.iterrows():
            c_eq = str(r_eq["Codigo"]).strip()
            k_pl_eq = f"cf_pl_{conf_nonce}_{i_eq}_{c_eq}"
            if k_pl_eq in st.session_state and st.session_state[k_pl_eq] != bool(r_eq["Planejado_bool"]):
                st.session_state[k_pl_eq] = bool(r_eq["Planejado_bool"])

        pendentes_depois = int(
            (
                (df_d["Setor"] == setor_item)
                & df_d["Planejado_bool"]
                & (~df_d["Comprado_bool"])
            ).sum()
        )

        # Auto-fecha o setor e joga o foco neon azul para o próximo assim que o último item pendente for concluído!
        if pendentes_antes > 0 and pendentes_depois == 0:
            st.session_state["conf_setor_aberto"] = None
            cods_v_novo = codigos_visiveis_conferencia(df_d) if so_planejados else set(df_d["Codigo"].astype(str).str.strip().tolist())
            prox_s = identificar_proximo_setor_da_vez(df_d, cods_v_novo)
            if prox_s:
                st.session_state["conf_toast"] = f"✅ Setor concluído! Próximo da vez: {prox_s}"
            else:
                st.session_state["conf_toast"] = "🎉 Todos os setores planejados foram concluídos!"
        else:
            if st.session_state.get("conf_setor_aberto") != "__TODOS__":
                st.session_state["conf_setor_aberto"] = setor_item

    def ao_alterar_fech_conf(campo, key_widget, manter_setor=None, eh_moeda=False):
        val = st.session_state.get(key_widget)
        if eh_moeda:
            st.session_state["conf_draft_fech"][campo] = arredondar_moeda(safe_float(val, 0.0), 2)
        else:
            st.session_state["conf_draft_fech"][campo] = str(val or "")
        st.session_state["conf_dirty"] = True
        if manter_setor and st.session_state.get("conf_setor_aberto") != "__TODOS__":
            st.session_state["conf_setor_aberto"] = manter_setor

    setor_aberto_atual = st.session_state.get("conf_setor_aberto", None)
    farmacia_renderizada = False
    idx_pf_atual = FORMAS_PAGAMENTO.index(fech_work["pag_farmacia"]) if fech_work["pag_farmacia"] in FORMAS_PAGAMENTO else 0

    for setor in SETORES_ORDEM:
        sub_df = df_work[(df_work["Setor"] == setor) & (df_work["Codigo"].astype(str).str.strip().isin(cods_visiveis))]
        if sub_df.empty:
            continue
        qtd_comp_s = int(sub_df["Comprado_bool"].sum())
        qtd_plan_s = int(sub_df["Planejado_bool"].sum())
        pendentes_s = int((sub_df["Planejado_bool"] & (~sub_df["Comprado_bool"])).sum())
        val_real_s = arredondar_moeda(sub_df["SubtotalReal_num"].sum(), 2)

        eh_foco = (setor == setor_da_vez)
        eh_concluido = (qtd_plan_s > 0 and pendentes_s == 0)
        esta_expandido = (setor_aberto_atual == "__TODOS__") or (setor_aberto_atual == setor)

        if eh_foco:
            st.markdown('<div class="marcador-foco-fora"></div>', unsafe_allow_html=True)
        elif eh_concluido:
            st.markdown('<div class="marcador-ok-fora"></div>', unsafe_allow_html=True)

        sufixo_status = " • ⚡ PRÓXIMO" if eh_foco else (" • ✅" if eh_concluido else "")
        with st.expander(
            f"{setor} — ({qtd_comp_s}/{len(sub_df)} comprados • {formatar_reais(val_real_s)}){sufixo_status}",
            expanded=esta_expandido,
        ):
            if eh_foco:
                st.markdown('<div class="marcador-foco-dentro"></div>', unsafe_allow_html=True)
            elif eh_concluido:
                st.markdown('<div class="marcador-ok-dentro"></div>', unsafe_allow_html=True)

            if setor == SETOR_FARMACIA:
                farmacia_renderizada = True
                k_pf_s = f"cf_fech_pfarm_setor_{conf_nonce}"
                with st.container(border=True):
                    st.selectbox(
                        "💳 Forma de Pagamento da Farmácia:",
                        FORMAS_PAGAMENTO,
                        index=idx_pf_atual,
                        key=k_pf_s,
                        on_change=ao_alterar_fech_conf,
                        args=("pag_farmacia", k_pf_s, SETOR_FARMACIA, False),
                    )

            for idx_r, r in sub_df.iterrows():
                cod = str(r["Codigo"]).strip()
                frac = eh_fracionado(r["Unidade"])
                sub_txt = formatar_subtitulo_marcas(r["Marca1"], r["Marca2"])
                tag_np = " <span class='badge-azul'>Não planejado</span>" if not bool(r["Planejado_bool"]) else ""
                st.markdown(
                    f"<div class='item-titulo'>{r['Produto']}{tag_np}</div>"
                    f"<div class='item-sub'>{cod} • {sub_txt} ({r['Unidade']})</div>",
                    unsafe_allow_html=True,
                )
                c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.3, 1.5])
                c1.checkbox(
                    "✅ Comprado",
                    value=bool(r["Comprado_bool"]),
                    key=f"cf_ok_{conf_nonce}_{idx_r}_{cod}",
                    on_change=ao_alterar_item_conf,
                    args=(idx_r, cod, setor, "ok"),
                )
                c2.checkbox(
                    "🔵 Plan.",
                    value=bool(r["Planejado_bool"]),
                    key=f"cf_pl_{conf_nonce}_{idx_r}_{cod}",
                    on_change=ao_alterar_item_conf,
                    args=(idx_r, cod, setor, "pl"),
                )
                if frac:
                    c3.number_input(
                        "Peso/Qtd",
                        min_value=0.0,
                        step=0.05,
                        value=float(r["QtdComprada_num"]),
                        format="%.3f",
                        key=f"cf_q_{conf_nonce}_{idx_r}_{cod}",
                        on_change=ao_alterar_item_conf,
                        args=(idx_r, cod, setor, "q"),
                    )
                else:
                    c3.number_input(
                        "Qtd",
                        min_value=0,
                        step=1,
                        value=int(round(r["QtdComprada_num"])),
                        key=f"cf_q_{conf_nonce}_{idx_r}_{cod}",
                        on_change=ao_alterar_item_conf,
                        args=(idx_r, cod, setor, "q"),
                    )
                pr_ini = arredondar_moeda(
                    float(r["PrecoRealUnit_num"]) if float(r["PrecoRealUnit_num"]) > 0 else float(r["PrecoUnit_num"]),
                    2,
                )
                c4.number_input(
                    "Preço (R$)",
                    min_value=0.0,
                    step=0.01,
                    value=pr_ini,
                    format="%.2f",
                    key=f"cf_p_{conf_nonce}_{idx_r}_{cod}",
                    on_change=ao_alterar_item_conf,
                    args=(idx_r, cod, setor, "p"),
                )
                st.text_input(
                    "Obs.",
                    value=str(r.get("ObsMes", "") or ""),
                    placeholder="Observação opcional...",
                    key=f"cf_ob_{conf_nonce}_{idx_r}_{cod}",
                    label_visibility="collapsed",
                    on_change=ao_alterar_item_conf,
                    args=(idx_r, cod, setor, "ob"),
                )
                st.divider()

    st.markdown("#### 🧾 Fechamento do Caixa, Clube de Descontos & Pagamentos")
    cf1, cf2 = st.columns(2)
    k_fdata = f"cf_fech_data_{conf_nonce}"
    k_fclube = f"cf_fech_clube_{conf_nonce}"
    cf1.text_input(
        "Data da Compra:",
        value=fech_work["data_compra"],
        key=k_fdata,
        on_change=ao_alterar_fech_conf,
        args=("data_compra", k_fdata, None, False),
    )
    cf2.number_input(
        "Desconto Clube de Descontos (R$):",
        min_value=0.0,
        step=0.01,
        value=arredondar_moeda(float(fech_work["desconto_clube"]), 2),
        format="%.2f",
        key=k_fclube,
        on_change=ao_alterar_fech_conf,
        args=("desconto_clube", k_fclube, None, True),
    )

    st.markdown(
        f"<div class='card-dinheiro'><strong>💵 1º Pagamento: Dinheiro em Espécie</strong><br>"
        f"Mercado Líquido Atual: <strong>{formatar_reais(totais_conf['mercado_real_liq'])}</strong> • "
        f"Informado no Caixa: <strong>{formatar_reais(totais_conf['pago_mercado'])}</strong></div>",
        unsafe_allow_html=True,
    )

    cp1, cp2 = st.columns(2)
    k_din = f"cf_fech_din_{conf_nonce}"
    k_bdeb = f"cf_fech_bdeb_{conf_nonce}"
    cp1.number_input("💵 Dinheiro (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["dinheiro"]), 2), format="%.2f", key=k_din, on_change=ao_alterar_fech_conf, args=("dinheiro", k_din, None, True))
    cp2.number_input("💳 Bradesco - Débito (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["bradesco_deb"]), 2), format="%.2f", key=k_bdeb, on_change=ao_alterar_fech_conf, args=("bradesco_deb", k_bdeb, None, True))

    cp3, cp4 = st.columns(2)
    k_bcred = f"cf_fech_bcred_{conf_nonce}"
    k_mpdeb = f"cf_fech_mpdeb_{conf_nonce}"
    cp3.number_input("💳 Bradesco - Crédito (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["bradesco_cred"]), 2), format="%.2f", key=k_bcred, on_change=ao_alterar_fech_conf, args=("bradesco_cred", k_bcred, None, True))
    cp4.number_input("💳 Mercado Pago - Débito (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["mp_deb"]), 2), format="%.2f", key=k_mpdeb, on_change=ao_alterar_fech_conf, args=("mp_deb", k_mpdeb, None, True))

    cp5, cp6 = st.columns(2)
    k_mpcred = f"cf_fech_mpcred_{conf_nonce}"
    k_nudeb = f"cf_fech_nudeb_{conf_nonce}"
    cp5.number_input("💳 Mercado Pago - Crédito (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["mp_cred"]), 2), format="%.2f", key=k_mpcred, on_change=ao_alterar_fech_conf, args=("mp_cred", k_mpcred, None, True))
    cp6.number_input("💳 Nubank - Débito (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["nubank_deb"]), 2), format="%.2f", key=k_nudeb, on_change=ao_alterar_fech_conf, args=("nubank_deb", k_nudeb, None, True))

    cp7, cp8 = st.columns(2)
    k_nucred = f"cf_fech_nucred_{conf_nonce}"
    cp7.number_input("💳 Nubank - Crédito (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["nubank_cred"]), 2), format="%.2f", key=k_nucred, on_change=ao_alterar_fech_conf, args=("nubank_cred", k_nucred, None, True))
    if not farmacia_renderizada:
        k_pf_b = f"cf_fech_pfarm_baixo_{conf_nonce}"
        cp8.selectbox("💊 Pagamento da Farmácia:", FORMAS_PAGAMENTO, index=idx_pf_atual, key=k_pf_b, on_change=ao_alterar_fech_conf, args=("pag_farmacia", k_pf_b, None, False))
    else:
        cp8.info(f"💊 Pagamento da Farmácia: **{fech_work['pag_farmacia']}** (ajustável no setor Farmácia acima).")

    ct1, ct2 = st.columns(2)
    idx_ti = FORMAS_PAGAMENTO.index(fech_work["transp_ida_pag"]) if fech_work["transp_ida_pag"] in FORMAS_PAGAMENTO else 1
    k_tipag = f"cf_fech_tipag_{conf_nonce}"
    k_tival = f"cf_fech_tival_{conf_nonce}"
    ct1.selectbox("🚕 Transporte Ida (Pag.):", FORMAS_PAGAMENTO, index=idx_ti, key=k_tipag, on_change=ao_alterar_fech_conf, args=("transp_ida_pag", k_tipag, None, False))
    ct2.number_input("🚕 Transporte Ida (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["transp_ida_val"]), 2), format="%.2f", key=k_tival, on_change=ao_alterar_fech_conf, args=("transp_ida_val", k_tival, None, True))

    ct3, ct4 = st.columns(2)
    idx_tv = FORMAS_PAGAMENTO.index(fech_work["transp_volta_pag"]) if fech_work["transp_volta_pag"] in FORMAS_PAGAMENTO else 1
    k_tvpag = f"cf_fech_tvpag_{conf_nonce}"
    k_tvval = f"cf_fech_tvval_{conf_nonce}"
    ct3.selectbox("🚕 Transporte Volta (Pag.):", FORMAS_PAGAMENTO, index=idx_tv, key=k_tvpag, on_change=ao_alterar_fech_conf, args=("transp_volta_pag", k_tvpag, None, False))
    ct4.number_input("🚕 Transporte Volta (R$):", min_value=0.0, step=0.01, value=arredondar_moeda(float(fech_work["transp_volta_val"]), 2), format="%.2f", key=k_tvval, on_change=ao_alterar_fech_conf, args=("transp_volta_val", k_tvval, None, True))

    k_fobs = f"cf_fech_obs_{conf_nonce}"
    st.text_area("Observações do Fechamento:", value=fech_work["obs_fechamento"], height=70, key=k_fobs, on_change=ao_alterar_fech_conf, args=("obs_fechamento", k_fobs, None, False))

    if st.button("💾 Salvar Conferência e Fechamento no Google Drive", type="primary", use_container_width=True, key="btn_salvar_conf_fim"):
        salvar_conferencia_no_drive()


# ==============================================================================
# GUIA 3: O QUE FALTOU COMPRAR
# ==============================================================================
elif pagina == "3. ⚠️ O que Faltou Comprar":
    st.markdown(f"### ⚠️ O que Faltou Comprar — `{mes_ano_str}`")

    faltantes = []
    for _, r in df_mes.iterrows():
        if not bool(r["Planejado_bool"]):
            continue
        q_p = float(r["QtdPlanejada_num"])
        q_c = float(r["QtdComprada_num"]) if bool(r["Comprado_bool"]) else 0.0
        if (not bool(r["Comprado_bool"])) or (q_c + 1e-4 < q_p):
            q_falta = arredondar_moeda(q_p - q_c, 3) if bool(r["Comprado_bool"]) else q_p
            p_ref = float(r["PrecoRealUnit_num"]) if float(r["PrecoRealUnit_num"]) > 0 else float(r["PrecoUnit_num"])
            custo_est = arredondar_moeda(q_falta * p_ref, 2)
            faltantes.append({
                "Setor": r["Setor"],
                "Codigo": r["Codigo"],
                "Produto": r["Produto"],
                "Marca": formatar_subtitulo_marcas(r["Marca1"], r["Marca2"]),
                "Unidade": r["Unidade"],
                "Planejado": q_p,
                "Comprado": q_c,
                "Falta": q_falta,
                "PrecoRef": p_ref,
                "CustoEstimado": custo_est,
                "Obs": r["ObsMes"],
            })

    if not faltantes:
        st.success("🎉 Tudo o que foi planejado neste mês já foi comprado!")
    else:
        df_falta = pd.DataFrame(faltantes)
        total_est = arredondar_moeda(df_falta["CustoEstimado"].sum(), 2)
        c1, c2 = st.columns(2)
        c1.metric("⚠️ Itens Pendentes", f"{len(df_falta)} itens")
        c2.metric("💰 Custo Estimado Restante", formatar_reais(total_est))

        st.dataframe(
            df_falta[["Setor", "Produto", "Marca", "Falta", "Unidade", "CustoEstimado", "Obs"]],
            use_container_width=True,
            hide_index=True,
        )

        linhas_zap = [f"🛒 *O que faltou comprar ({mes_ano_str}):*"]
        for setor in SETORES_ORDEM:
            sub_f = df_falta[df_falta["Setor"] == setor]
            if sub_f.empty:
                continue
            linhas_zap.append(f"\n*{setor}*")
            for _, rf in sub_f.iterrows():
                q_txt = formatar_num_planilha(rf["Falta"], 3)
                pr_txt = f" (~{formatar_reais(rf['CustoEstimado'])})" if rf["CustoEstimado"] > 0 else ""
                linhas_zap.append(f"- [ ] {rf['Produto']} ({q_txt} {rf['Unidade']}){pr_txt}")
        linhas_zap.append(f"\n*Total estimado restante:* {formatar_reais(total_est)}")

        with st.expander("📋 Copiar Lista para WhatsApp", expanded=False):
            st.code("\n".join(linhas_zap), language="text")


# ==============================================================================
# GUIA 4: TABELA DE PREÇOS DO MÊS
# ==============================================================================
elif pagina == "4. 💲 Tabela de Preços do Mês":
    st.markdown(f"### 💲 Tabela de Preços — `{mes_ano_str}`")
    st.caption("Atualize rapidamente os preços unitários (com centavos exatos) e sincronize com o catálogo e os próximos meses.")

    f1, f2 = st.columns(2)
    filtro_zero = f1.checkbox("Mostrar apenas itens sem preço (R$ 0,00)", value=False)
    filtro_setor = f2.selectbox("Filtrar por Setor:", ["Todos os Setores"] + SETORES_ORDEM)

    df_view = df_mes.copy()
    if filtro_setor != "Todos os Setores":
        df_view = df_view[df_view["Setor"] == filtro_setor]
    if filtro_zero:
        df_view = df_view[(df_view["PrecoUnit_num"] <= 0) & (df_view["PrecoRealUnit_num"] <= 0)]

    df_edit_in = df_view[["Codigo", "Setor", "Produto", "Marca1", "Unidade", "PrecoUnit_num", "PrecoRealUnit_num"]].copy()
    df_edit_in.columns = ["Código", "Setor", "Produto", "Marca", "Unidade", "Preço Plan. (R$)", "Preço Real (R$)"]

    df_editado = st.data_editor(
        df_edit_in,
        use_container_width=True,
        hide_index=True,
        disabled=["Código", "Setor", "Produto", "Marca", "Unidade"],
        column_config={
            "Preço Plan. (R$)": st.column_config.NumberColumn(format="R$ %.2f", min_value=0.0, step=0.01),
            "Preço Real (R$)": st.column_config.NumberColumn(format="R$ %.2f", min_value=0.0, step=0.01),
        },
        key="editor_precos_mes",
    )

    if st.button("💾 Salvar Tabela de Preços e Atualizar Catálogo", type="primary", use_container_width=True):
        mapa_idx = {str(r["Codigo"]).strip(): idx for idx, r in df_mes.iterrows()}
        for _, re_row in df_editado.iterrows():
            cod = str(re_row["Código"]).strip()
            if cod in mapa_idx:
                idx = mapa_idx[cod]
                p_pl = arredondar_moeda(safe_float(re_row["Preço Plan. (R$)"], 0.0), 2)
                p_rl = arredondar_moeda(safe_float(re_row["Preço Real (R$)"], 0.0), 2)
                df_mes.at[idx, "PrecoUnit_num"] = p_pl
                df_mes.at[idx, "PrecoRealUnit_num"] = p_rl if p_rl > 0 else p_pl
                df_mes.at[idx, "SubtotalPlanejado_num"] = (
                    arredondar_moeda(df_mes.at[idx, "QtdPlanejada_num"] * p_pl, 2)
                    if df_mes.at[idx, "Planejado_bool"]
                    else 0.0
                )
                df_mes.at[idx, "SubtotalReal_num"] = (
                    arredondar_moeda(df_mes.at[idx, "QtdComprada_num"] * df_mes.at[idx, "PrecoRealUnit_num"], 2)
                    if df_mes.at[idx, "Comprado_bool"]
                    else 0.0
                )
        with st.spinner("Gravando novos preços..."):
            salvar_df_mes(mes_ano_str, df_mes)
            atualizar_precos_catalogo_de_mes(mes_ano_str, df_mes)
            salvar_resumo_mes(mes_ano_str, df_mes, fech_mes)
            limpar_cache_dados()
        st.session_state["msg_global"] = "✅ Tabela de preços atualizada no mês, no Catálogo e no mês seguinte!"
        st.rerun()


# ==============================================================================
# GUIA 5: RELATÓRIO / HISTÓRICO
# ==============================================================================
elif pagina == "5. 📊 Relatório / Histórico":
    st.markdown(f"### 📊 Relatório Financeiro e Histórico — `{ano_str}`")
    df_res = carregar_resumo_mensal(ano_str)

    if df_res.empty:
        st.info("Ainda não há fechamentos mensais salvos neste ano.")
    else:
        df_num = df_res.copy()
        for col in (
            "TotalMercadoPlan", "TotalMercadoRealBruto", "DescontoClube", "TotalMercadoRealLiq",
            "TotalFarmaciaPlan", "TotalFarmaciaReal", "Dinheiro",
            "BradescoDeb", "BradescoCred", "MPDeb", "MPCred", "NubankDeb", "NubankCred",
            "TranspIdaVal", "TranspVoltaVal", "TotalGeralReal",
        ):
            df_num[col] = df_num[col].apply(safe_float)

        df_num["Transporte"] = (df_num["TranspIdaVal"] + df_num["TranspVoltaVal"]).apply(arredondar_moeda)

        tot_ano_merc = arredondar_moeda(df_num["TotalMercadoRealLiq"].sum(), 2)
        tot_ano_farm = arredondar_moeda(df_num["TotalFarmaciaReal"].sum(), 2)
        tot_ano_clube = arredondar_moeda(df_num["DescontoClube"].sum(), 2)
        tot_ano_geral = arredondar_moeda(df_num["TotalGeralReal"].sum(), 2)

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("🛒 Mercado (Ano)", formatar_reais(tot_ano_merc))
        r2.metric("💊 Farmácia (Ano)", formatar_reais(tot_ano_farm))
        r3.metric("🏷️ Economia Clube", formatar_reais(tot_ano_clube))
        r4.metric("💰 Total Geral (Ano)", formatar_reais(tot_ano_geral))

        st.markdown("#### 📅 Comparativo Mensal")
        st.dataframe(
            df_num[[
                "MesAno", "DataCompra", "TotalMercadoPlan", "TotalMercadoRealLiq",
                "DescontoClube", "TotalFarmaciaReal", "Transporte", "TotalGeralReal"
            ]].rename(columns={
                "MesAno": "Mês/Ano",
                "DataCompra": "Data",
                "TotalMercadoPlan": "Merc. Plan.",
                "TotalMercadoRealLiq": "Merc. Real Líq.",
                "DescontoClube": "Clube",
                "TotalFarmaciaReal": "Farmácia",
                "TotalGeralReal": "Total Geral",
            }),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("#### 💳 Detalhamento por Forma de Pagamento (Mês Ativo)")
        linha_atual = df_num[df_num["MesAno"].astype(str).str.strip() == mes_ano_str]
        if not linha_atual.empty:
            ra = linha_atual.iloc[0]
            por_forma = {fp: 0.0 for fp in FORMAS_PAGAMENTO}
            por_forma["Dinheiro"] += ra["Dinheiro"]
            por_forma["Bradesco - Débito"] += ra["BradescoDeb"]
            por_forma["Bradesco - Crédito"] += ra["BradescoCred"]
            por_forma["Mercado Pago - Débito"] += ra["MPDeb"]
            por_forma["Mercado Pago - Crédito"] += ra["MPCred"]
            por_forma["Nubank - Débito"] += ra["NubankDeb"]
            por_forma["Nubank - Crédito"] += ra["NubankCred"]

            pf = str(ra["PagFarmacia"]).strip()
            if pf in por_forma:
                por_forma[pf] += ra["TotalFarmaciaReal"]
            ti = str(ra["TranspIdaPag"]).strip()
            if ti in por_forma:
                por_forma[ti] += ra["TranspIdaVal"]
            tv = str(ra["TranspVoltaPag"]).strip()
            if tv in por_forma:
                por_forma[tv] += ra["TranspVoltaVal"]

            df_pag = pd.DataFrame(
                [{"Forma de Pagamento": k, "Total (R$)": arredondar_moeda(v, 2)} for k, v in por_forma.items() if v > 0]
            )
            if not df_pag.empty:
                st.dataframe(df_pag, use_container_width=True, hide_index=True)
            else:
                st.caption("Nenhum valor de pagamento registrado para o mês ativo ainda.")

        if len(df_num) >= 1:
            st.markdown("#### 📈 Evolução de Gastos no Ano")
            st.bar_chart(df_num.set_index("MesAno")[["TotalMercadoRealLiq", "TotalFarmaciaReal", "Transporte"]])


# ==============================================================================
# GUIA 6: CADASTRO DE PRODUTOS (CATÁLOGO FIXO)
# ==============================================================================
elif pagina == "6. 🗂️ Cadastro de Produtos":
    st.markdown(f"### 🗂️ Cadastro de Produtos (Catálogo `{ano_str}`)")
    if "msg_cat" in st.session_state:
        st.success(st.session_state.pop("msg_cat"))

    df_cat = carregar_df_catalogo(ano_str)

    with st.expander("➕ Cadastrar Novo Produto Fixo no Catálogo", expanded=False):
        with st.form("form_novo_prod", clear_on_submit=True):
            np_setor = st.selectbox("Setor no Circuito:", SETORES_ORDEM)
            c1, c2 = st.columns([2, 1])
            np_nome = c1.text_input("Nome do Produto:")
            np_cod = c2.text_input("Código (opcional):", placeholder="Ex: #82")
            c3, c4 = st.columns(2)
            np_m1 = c3.text_input("Marca 1 / Detalhe:", value="--")
            np_m2 = c4.text_input("Marca 2 / Obs.:", value="-")
            c5, c6, c7 = st.columns(3)
            np_qtd = c5.number_input("Qtd Padrão:", min_value=0.05, step=0.05, value=1.0)
            np_unid = c6.selectbox("Unidade / Métrica:", UNIDADES_DISPONIVEIS)
            np_preco = c7.number_input("Preço Ref. (R$):", min_value=0.0, step=0.01, value=0.0, format="%.2f")
            if st.form_submit_button("💾 Cadastrar Produto", type="primary", use_container_width=True):
                if not np_nome.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    prox_ord = int(df_cat["Ordem_num"].max()) + 1 if not df_cat.empty else 1
                    cods_cat_set = set(df_cat["Codigo"].astype(str).str.strip().tolist())
                    cod_final = np_cod.strip() if np_cod.strip() else gerar_codigo_limpo(np_setor, cods_cat_set)
                    novo_item = {
                        "Ordem": str(prox_ord),
                        "Codigo": cod_final,
                        "Setor": np_setor,
                        "Produto": np_nome.strip(),
                        "Marca1": np_m1.strip() or "--",
                        "Marca2": np_m2.strip() or "-",
                        "QtdPadrao": formatar_num_planilha(np_qtd, 3),
                        "Unidade": np_unid,
                        "PrecoRef": formatar_num_planilha(arredondar_moeda(np_preco, 2), 2),
                        "Ativo": "TRUE",
                        "Ordem_num": prox_ord,
                        "QtdPadrao_num": np_qtd,
                        "PrecoRef_num": arredondar_moeda(np_preco, 2),
                        "Ativo_bool": True,
                    }
                    df_cat = pd.concat([df_cat, pd.DataFrame([novo_item])], ignore_index=True)
                    with st.spinner("Cadastrando produto e sincronizando com o mês ativo..."):
                        salvar_df_catalogo(ano_str, df_cat)
                        limpar_cache_dados()
                        carregar_df_mes(mes_ano_str)
                    st.session_state["msg_cat"] = f"✅ Produto **{np_nome.strip()}** ({cod_final}) cadastrado!"
                    st.rerun()

    st.caption("Edite diretamente na tabela abaixo (centavos liberados!) e clique em **Salvar Alterações do Catálogo**.")
    df_cat_edit = df_cat[[
        "Ordem_num", "Codigo", "Setor", "Produto", "Marca1", "Marca2",
        "QtdPadrao_num", "Unidade", "PrecoRef_num", "Ativo_bool"
    ]].copy()

    editado_cat = st.data_editor(
        df_cat_edit,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Ordem_num": st.column_config.NumberColumn("Ordem", min_value=1, step=1),
            "Codigo": st.column_config.TextColumn("Código"),
            "Setor": st.column_config.SelectboxColumn("Setor", options=SETORES_ORDEM),
            "Produto": st.column_config.TextColumn("Produto"),
            "Marca1": st.column_config.TextColumn("Marca 1"),
            "Marca2": st.column_config.TextColumn("Marca 2"),
            "QtdPadrao_num": st.column_config.NumberColumn("Qtd Padrão", min_value=0.05, step=0.05, format="%.2f"),
            "Unidade": st.column_config.SelectboxColumn("Unidade", options=UNIDADES_DISPONIVEIS),
            "PrecoRef_num": st.column_config.NumberColumn("Preço Ref.", min_value=0.0, step=0.01, format="R$ %.2f"),
            "Ativo_bool": st.column_config.CheckboxColumn("Ativo"),
        },
        key="editor_catalogo_geral",
    )

    if st.button("💾 Salvar Alterações do Catálogo", type="primary", use_container_width=True):
        with st.spinner("Salvando catálogo e sincronizando mês ativo..."):
            salvar_df_catalogo(ano_str, editado_cat)
            limpar_cache_dados()
            carregar_df_mes(mes_ano_str)
        st.session_state["msg_cat"] = "✅ Catálogo de produtos atualizado e sincronizado com o mês ativo!"
        st.rerun()
# === FIM DO CÓDIGO - VERSÃO v.1.23.2 ===
