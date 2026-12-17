# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.24.6 ===
# Arquivo único completo e autônomo (Streamlit + Google Sheets + HTML Offline AMOLED)

import base64
import calendar
import io
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import gspread
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from google.oauth2.service_account import Credentials

try:
    from PIL import Image
except ImportError:
    Image = None

# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.24.7"
TZ_BRT = timezone(timedelta(hours=-3))
NOME_PASTA_DRIVE = "mercado"
NOME_ARQUIVO_LOGO = "Logo By Tiko.png"
TAMANHO_LOGO_PX = 120
TAMANHO_LOGO_OFFLINE_PX = 76

st.set_page_config(
    page_title="Compras By Tiko",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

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

COLUNAS_CATALOGO = [
    "Codigo",
    "Setor",
    "Produto",
    "Marca1",
    "Marca2",
    "Unidade",
    "QtdPadrao",
    "UltimoPreco",
    "Obs",
]

COLUNAS_MENSAL = [
    "Codigo",
    "Setor",
    "Produto",
    "Marca1",
    "Marca2",
    "Unidade",
    "QtdPadrao",
    "Planejar",
    "QtdPrev",
    "PrecoPrevUnit",
    "SubtotalPrev",
    "Comprado",
    "QtdReal",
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
    "TrocoMercado",
    "BradescoDeb",
    "BradescoCred",
    "MPDeb",
    "MPCred",
    "NubankDeb",
    "NubankCred",
    "TranspIda",
    "PagTranspIda",
    "TranspVolta",
    "PagTranspVolta",
    "TotalGeral",
    "Obs",
]

# Códigos removidos definitivamente do circuito (não serão recriados)
CODIGOS_OBSOLETOS = {"#E1", "#E2", "#77"}

# Grupos de troca automática (exclusão mútua no Planejamento)
GRUPOS_EXCLUSAO_MUTUA = [
    # Seda "Roxo": Kit (#29K) exclui Shampoo (#29A) e Condicionador (#30A), e vice-versa
    ({"#29K"}, {"#29A", "#30A"}),
    # Pantene Liso Extremo: Kit (#30K) exclui Shampoo (#29B) e Condicionador (#30B)
    ({"#30K"}, {"#29B", "#30B"}),
    # Sabonete: Pack c/ 6 (#31 / #31P) exclui Unidade avulsa (#31B / #31U)
    ({"#31", "#31P"}, {"#31B", "#31U"}),
    # Papel Higiênico: Pacote 16 rolos (#26 / #26A), Pacote 12 rolos (#26B), Pacote 4 rolos (#26C)
    ({"#26", "#26A"}, {"#26B", "#26C"}),
    ({"#26B"}, {"#26", "#26A", "#26C"}),
    ({"#26C"}, {"#26", "#26A", "#26B"}),
]

CATALOGO_INICIAL_PADRAO: List[Dict[str, Any]] = [
    # Farmácia
    {"Codigo": "F1", "Setor": SETORES_ORDEM[0], "Produto": "Neosoro", "Marca1": "Sem marca específica", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 9, "UltimoPreco": 5.00, "Obs": ""},
    {"Codigo": "F2", "Setor": SETORES_ORDEM[0], "Produto": "Alprazolam 0,5mg", "Marca1": "Caixa 30 Comprimidos", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 8.00, "Obs": ""},
    {"Codigo": "F3", "Setor": SETORES_ORDEM[0], "Produto": "Bupropiona 150mg - 12H", "Marca1": "Caixa 30 Comprimidos", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 35.00, "Obs": ""},
    {"Codigo": "F4", "Setor": SETORES_ORDEM[0], "Produto": "Budesonida 64mcg", "Marca1": "MS", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 30.92, "Obs": ""},
    # Setor A: Açougue/Salgados/Congelados
    {"Codigo": "#62", "Setor": SETORES_ORDEM[1], "Produto": "Peito de Frango sem osso", "Marca1": "Sadia", "Marca2": "Seara", "Unidade": "Kg", "QtdPadrao": 4.0, "UltimoPreco": 15.98, "Obs": ""},
    {"Codigo": "#64", "Setor": SETORES_ORDEM[1], "Produto": "Patinho ou Chã MOÍDO", "Marca1": "Magro", "Marca2": "No máximo 2,5Kg", "Unidade": "Kg", "QtdPadrao": 2.5, "UltimoPreco": 49.98, "Obs": ""},
    {"Codigo": "#65", "Setor": SETORES_ORDEM[1], "Produto": "Costela Magra", "Marca1": "Ref. 1,5Kg", "Marca2": "", "Unidade": "Kg", "QtdPadrao": 1.5, "UltimoPreco": 29.98, "Obs": ""},
    {"Codigo": "#63", "Setor": SETORES_ORDEM[1], "Produto": "Bifes", "Marca1": "4 Bifes", "Marca2": "Peso da balança", "Unidade": "Kg", "QtdPadrao": 1.0, "UltimoPreco": 49.98, "Obs": ""},
    {"Codigo": "#61", "Setor": SETORES_ORDEM[1], "Produto": "Sal fino", "Marca1": "Lebre", "Marca2": "Ita", "Unidade": "Pacote (1Kg)", "QtdPadrao": 1, "UltimoPreco": 3.49, "Obs": ""},
    {"Codigo": "#70", "Setor": SETORES_ORDEM[1], "Produto": "Batata Pré Frita", "Marca1": "Pacote fechado (1Kg ou 2Kg)", "Marca2": "", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#79", "Setor": SETORES_ORDEM[1], "Produto": "Lasanha", "Marca1": "Sadia", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 2, "UltimoPreco": 17.98, "Obs": ""},
    # Setor B: Laticínios/Frios
    {"Codigo": "#41", "Setor": SETORES_ORDEM[2], "Produto": "Leite Integral", "Marca1": "Elegê", "Marca2": "Italac", "Unidade": "Litro", "QtdPadrao": 4, "UltimoPreco": 4.47, "Obs": ""},
    {"Codigo": "#42", "Setor": SETORES_ORDEM[2], "Produto": "Leite Desnatado", "Marca1": "Elegê", "Marca2": "Italac", "Unidade": "Litro", "QtdPadrao": 6, "UltimoPreco": 4.47, "Obs": ""},
    {"Codigo": "#43", "Setor": SETORES_ORDEM[2], "Produto": "Leite Zero Lactose", "Marca1": "Piracanjuba", "Marca2": "Elegê", "Unidade": "Litro", "QtdPadrao": 2, "UltimoPreco": 4.47, "Obs": ""},
    {"Codigo": "#44", "Setor": SETORES_ORDEM[2], "Produto": "Ades Original", "Marca1": "1 Litro", "Marca2": "", "Unidade": "Litro", "QtdPadrao": 9, "UltimoPreco": 8.99, "Obs": ""},
    {"Codigo": "#45", "Setor": SETORES_ORDEM[2], "Produto": "Iogurte Natural", "Marca1": "Nestlé", "Marca2": "170g", "Unidade": "Unidade", "QtdPadrao": 2, "UltimoPreco": 5.49, "Obs": ""},
    {"Codigo": "#99", "Setor": SETORES_ORDEM[2], "Produto": "Manteiga Zero Lactose", "Marca1": "Itambé", "Marca2": "200g", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 14.99, "Obs": ""},
    {"Codigo": "#46", "Setor": SETORES_ORDEM[2], "Produto": "Queijo Parmesão Ralado", "Marca1": "50g", "Marca2": "", "Unidade": "Pacote", "QtdPadrao": 2, "UltimoPreco": 7.99, "Obs": ""},
    # Setor C: Padaria
    {"Codigo": "#36", "Setor": SETORES_ORDEM[3], "Produto": "Pão de Forma Tradicional", "Marca1": "Panco", "Marca2": "Plusvita", "Unidade": "Pacote", "QtdPadrao": 2, "UltimoPreco": 8.99, "Obs": ""},
    {"Codigo": "#37", "Setor": SETORES_ORDEM[3], "Produto": "Pão de Forma Integral", "Marca1": "Wickbold", "Marca2": "Nutrella", "Unidade": "Pacote", "QtdPadrao": 2, "UltimoPreco": 13.99, "Obs": ""},
    # Setor D: Farelos, Café
    {"Codigo": "#50", "Setor": SETORES_ORDEM[4], "Produto": "Café em Pó (500g)", "Marca1": "Pilão", "Marca2": "Melitta", "Unidade": "Pacote", "QtdPadrao": 2, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#101", "Setor": SETORES_ORDEM[4], "Produto": "Café Gourmet (250g)", "Marca1": "Melitta", "Marca2": "Caixa 250g", "Unidade": "Caixa", "QtdPadrao": 8, "UltimoPreco": 12.99, "Obs": ""},
    {"Codigo": "#51", "Setor": SETORES_ORDEM[4], "Produto": "Chá Mate Leão", "Marca1": "Caixa 250g", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 11.98, "Obs": ""},
    {"Codigo": "#52", "Setor": SETORES_ORDEM[4], "Produto": "Açúcar Refinado", "Marca1": "União", "Marca2": "Caravelas", "Unidade": "Pacote (1Kg)", "QtdPadrao": 5, "UltimoPreco": 3.99, "Obs": ""},
    # Setor E: Hortifruti
    {"Codigo": "#69", "Setor": SETORES_ORDEM[5], "Produto": "Alho", "Marca1": "Ref. 4 Cabeças", "Marca2": "Peso da balança", "Unidade": "Kg", "QtdPadrao": 0.25, "UltimoPreco": 0.0, "Obs": ""},
    # Setor F: Doces, Complementos e Biscoitos
    {"Codigo": "#71", "Setor": SETORES_ORDEM[6], "Produto": "Leite Condensado", "Marca1": "Itambé", "Marca2": "Moça", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 4.99, "Obs": ""},
    {"Codigo": "#72", "Setor": SETORES_ORDEM[6], "Produto": "Creme de Leite", "Marca1": "Elegê", "Marca2": "Nestlé", "Unidade": "Caixa", "QtdPadrao": 3, "UltimoPreco": 2.99, "Obs": ""},
    {"Codigo": "#73", "Setor": SETORES_ORDEM[6], "Produto": "Goiabada", "Marca1": "Predilecta", "Marca2": "300g", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 5.99, "Obs": ""},
    {"Codigo": "#74", "Setor": SETORES_ORDEM[6], "Produto": "Geleia de Uva", "Marca1": "Queensberry", "Marca2": "230g", "Unidade": "Vidro", "QtdPadrao": 1, "UltimoPreco": 13.48, "Obs": ""},
    {"Codigo": "#75", "Setor": SETORES_ORDEM[6], "Produto": "Coco Ralado", "Marca1": "Menina", "Marca2": "50g", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 3.99, "Obs": ""},
    {"Codigo": "#80", "Setor": SETORES_ORDEM[6], "Produto": "Gelatina", "Marca1": "Dr. Oetker", "Marca2": "Royal", "Unidade": "Caixa", "QtdPadrao": 4, "UltimoPreco": 2.49, "Obs": ""},
    # Setor G: Higiene Pessoal e Perfumaria
    {"Codigo": "#29A", "Setor": SETORES_ORDEM[7], "Produto": "Shampoo", "Marca1": "Seda \"Roxo\"", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#30A", "Setor": SETORES_ORDEM[7], "Produto": "Condicionador", "Marca1": "Seda \"Roxo\"", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#29K", "Setor": SETORES_ORDEM[7], "Produto": "Kit Shampoo + Condicionador", "Marca1": "Seda \"Roxo\"", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#29B", "Setor": SETORES_ORDEM[7], "Produto": "Shampoo", "Marca1": "Pantene Liso Extremo", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#30B", "Setor": SETORES_ORDEM[7], "Produto": "Condicionador", "Marca1": "Pantene Liso Extremo", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#30K", "Setor": SETORES_ORDEM[7], "Produto": "Kit Shampoo + Condicionador", "Marca1": "Pantene Liso Extremo", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#31", "Setor": SETORES_ORDEM[7], "Produto": "Sabonete (Pack c/ 6)", "Marca1": "Dove", "Marca2": "Lux", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#31B", "Setor": SETORES_ORDEM[7], "Produto": "Sabonete (Unidade)", "Marca1": "Dove", "Marca2": "Lux", "Unidade": "Unidade", "QtdPadrao": 6, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#32", "Setor": SETORES_ORDEM[7], "Produto": "Cotonetes", "Marca1": "Johnson's", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#33", "Setor": SETORES_ORDEM[7], "Produto": "Creme Dental", "Marca1": "Sensodyne", "Marca2": "90g", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 17.99, "Obs": ""},
    {"Codigo": "#76", "Setor": SETORES_ORDEM[7], "Produto": "Desodorante Sem perfume", "Marca1": "", "Marca2": "", "Unidade": "Lata", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    # Setor H: Sacos, Papéis e Descartáveis
    {"Codigo": "#26", "Setor": SETORES_ORDEM[8], "Produto": "Papel Higiênico (16 Rolos)", "Marca1": "Neve", "Marca2": "Personal", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 21.98, "Obs": ""},
    {"Codigo": "#26B", "Setor": SETORES_ORDEM[8], "Produto": "Papel Higiênico (12 Rolos)", "Marca1": "Neve", "Marca2": "Personal", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#26C", "Setor": SETORES_ORDEM[8], "Produto": "Papel Higiênico (4 Rolos)", "Marca1": "Neve", "Marca2": "Personal", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#24", "Setor": SETORES_ORDEM[8], "Produto": "Saco de Lixo 50 Lts.", "Marca1": "+Forte Reforçado", "Marca2": "", "Unidade": "Rolo", "QtdPadrao": 1, "UltimoPreco": 8.98, "Obs": ""},
    {"Codigo": "#25", "Setor": SETORES_ORDEM[8], "Produto": "Saco de Lixo 100 Lts.", "Marca1": "+Forte Reforçado", "Marca2": "", "Unidade": "Rolo", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#23", "Setor": SETORES_ORDEM[8], "Produto": "Rolo de Sacos", "Marca1": "29cm", "Marca2": "", "Unidade": "Rolo", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#78", "Setor": SETORES_ORDEM[8], "Produto": "Pastilhas Pato Purific", "Marca1": "Limão", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    # Setor I: Limpeza
    {"Codigo": "#11", "Setor": SETORES_ORDEM[9], "Produto": "Sabão em Pó", "Marca1": "Omo", "Marca2": "Tixan", "Unidade": "Caixa", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#12", "Setor": SETORES_ORDEM[9], "Produto": "Amaciante Concentrado", "Marca1": "Comfort", "Marca2": "900ml/4,5L", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 19.98, "Obs": ""},
    {"Codigo": "#13", "Setor": SETORES_ORDEM[9], "Produto": "Cloro (Garrafa 2L)", "Marca1": "Pro Water", "Marca2": "Qboa", "Unidade": "Garrafa (2L)", "QtdPadrao": 1, "UltimoPreco": 8.99, "Obs": ""},
    {"Codigo": "#14", "Setor": SETORES_ORDEM[9], "Produto": "Detergente Líquido", "Marca1": "Ypê", "Marca2": "500ml", "Unidade": "Unidade", "QtdPadrao": 3, "UltimoPreco": 2.59, "Obs": ""},
    {"Codigo": "#15", "Setor": SETORES_ORDEM[9], "Produto": "Esponja de Louça", "Marca1": "Scotch-Brite", "Marca2": "", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 6.98, "Obs": ""},
    {"Codigo": "#17", "Setor": SETORES_ORDEM[9], "Produto": "Desengordurante", "Marca1": "Veja", "Marca2": "450ml", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 11.98, "Obs": ""},
    {"Codigo": "#18", "Setor": SETORES_ORDEM[9], "Produto": "Lustra Móveis", "Marca1": "Poliflor", "Marca2": "200ml", "Unidade": "Unidade", "QtdPadrao": 1, "UltimoPreco": 14.98, "Obs": ""},
    {"Codigo": "#19", "Setor": SETORES_ORDEM[9], "Produto": "Pano de Pia", "Marca1": "Scotch-Brite", "Marca2": "c/ 2", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 29.99, "Obs": ""},
    # Setor J: Mercearia (Latas e Condimentos)
    {"Codigo": "#48", "Setor": SETORES_ORDEM[10], "Produto": "Vinagre", "Marca1": "Castelo", "Marca2": "500ml", "Unidade": "Garrafa (500ml)", "QtdPadrao": 1, "UltimoPreco": 0.0, "Obs": ""},
    {"Codigo": "#49", "Setor": SETORES_ORDEM[10], "Produto": "Óleo de Soja", "Marca1": "Soya", "Marca2": "900ml", "Unidade": "Garrafa", "QtdPadrao": 2, "UltimoPreco": 7.99, "Obs": ""},
    {"Codigo": "#53", "Setor": SETORES_ORDEM[10], "Produto": "Maionese", "Marca1": "Hellmann's", "Marca2": "500g", "Unidade": "Pote", "QtdPadrao": 1, "UltimoPreco": 9.99, "Obs": ""},
    {"Codigo": "#54", "Setor": SETORES_ORDEM[10], "Produto": "Molho Shoyu", "Marca1": "Sakura", "Marca2": "150ml", "Unidade": "Frasco", "QtdPadrao": 2, "UltimoPreco": 5.99, "Obs": ""},
    {"Codigo": "#55", "Setor": SETORES_ORDEM[10], "Produto": "Atum em Lata", "Marca1": "Gomes da Costa", "Marca2": "170g", "Unidade": "Lata", "QtdPadrao": 2, "UltimoPreco": 13.98, "Obs": ""},
    {"Codigo": "#57", "Setor": SETORES_ORDEM[10], "Produto": "Milho Verde em Lata", "Marca1": "Quero", "Marca2": "170g", "Unidade": "Lata", "QtdPadrao": 2, "UltimoPreco": 3.89, "Obs": ""},
    {"Codigo": "#58", "Setor": SETORES_ORDEM[10], "Produto": "Ketchup", "Marca1": "Heinz", "Marca2": "400g", "Unidade": "Frasco", "QtdPadrao": 1, "UltimoPreco": 5.98, "Obs": ""},
    {"Codigo": "#59", "Setor": SETORES_ORDEM[10], "Produto": "Fermento em Pó", "Marca1": "Royal", "Marca2": "100g", "Unidade": "Lata", "QtdPadrao": 1, "UltimoPreco": 5.99, "Obs": ""},
    # Setor K: Mercearia (Grãos)
    {"Codigo": "#56", "Setor": SETORES_ORDEM[11], "Produto": "Macarrão de Arroz", "Marca1": "Urbano", "Marca2": "500g", "Unidade": "Pacote (500g)", "QtdPadrao": 1, "UltimoPreco": 7.98, "Obs": ""},
    {"Codigo": "#60", "Setor": SETORES_ORDEM[11], "Produto": "Farinha de Trigo", "Marca1": "Dona Benta", "Marca2": "1Kg", "Unidade": "Pacote (1Kg)", "QtdPadrao": 1, "UltimoPreco": 3.45, "Obs": ""},
    {"Codigo": "#66", "Setor": SETORES_ORDEM[11], "Produto": "Feijão Branco", "Marca1": "500g", "Marca2": "", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 8.99, "Obs": ""},
    {"Codigo": "#67", "Setor": SETORES_ORDEM[11], "Produto": "Feijão Fradinho", "Marca1": "500g", "Marca2": "", "Unidade": "Pacote", "QtdPadrao": 1, "UltimoPreco": 4.98, "Obs": ""},
    # Setor L: Bebidas e Afins
    {"Codigo": "#81", "Setor": SETORES_ORDEM[12], "Produto": "Refrigerante", "Marca1": "Kuat Zero 2L", "Marca2": "", "Unidade": "Garrafa (2L)", "QtdPadrao": 1, "UltimoPreco": 5.49, "Obs": ""},
]


# ==============================================================================
# 2. ESTADO PERSISTENTE DE SESSÃO (SOBREVIVE AO REFRESH DO NAVEGADOR)
# ==============================================================================
@st.cache_resource
def obter_memoria_periodo_global() -> Dict[str, Any]:
    """Guarda o último Mês/Ano aplicado na sessão do servidor."""
    agora = datetime.now(TZ_BRT)
    return {"mes": agora.month, "ano": agora.year, "definido": False}


def carregar_logo_base64() -> str:
    """
    Carrega 'Logo By Tiko.png' da raiz do projeto, redimensiona em memória para
    256x256 PNG (~30 KB) se Pillow estiver disponível, sem cache negativo.
    """
    cache_key = "_logo_b64_ok"
    if st.session_state.get(cache_key):
        return st.session_state[cache_key]

    caminhos = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), NOME_ARQUIVO_LOGO),
        NOME_ARQUIVO_LOGO,
    ]
    caminho_encontrado = next((p for p in caminhos if os.path.isfile(p)), None)
    if not caminho_encontrado:
        return ""

    try:
        if Image is not None:
            with Image.open(caminho_encontrado) as img:
                img = img.convert("RGBA")
                img.thumbnail((256, 256), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="PNG", optimize=True)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        else:
            with open(caminho_encontrado, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
        st.session_state[cache_key] = b64
        return b64
    except Exception:
        return ""


def injetar_css_amoled():
    """Aplica tema preto puro AMOLED (#000000) com margem segura no topo."""
    st.markdown(
        """
        <style>
        /* Preto puro AMOLED em toda a aplicação */
        html, body, .stApp, [data-testid="stAppViewContainer"],
        [data-testid="stMain"], [data-testid="stHeader"],
        .main, .block-container {
            background-color: #000000 !important;
            color: #F1F5F9 !important;
        }
        [data-testid="stSidebar"], [data-testid="stSidebarContent"] {
            background-color: #050505 !important;
            border-right: 1px solid #1E293B !important;
        }
        /* Espaço extra no topo para a barra do Streamlit não cortar o logo/título */
        .block-container {
            max-width: 820px !important;
            padding-top: 3.2rem !important;
            padding-bottom: 4rem !important;
        }
        /* Cartões e gavetas em contraste limpo sobre AMOLED */
        [data-testid="stExpander"] {
            background-color: #080808 !important;
            border: 1px solid #262626 !important;
            border-radius: 12px !important;
            margin-bottom: 0.55rem !important;
        }
        [data-testid="stExpander"] summary {
            background-color: #0A0A0A !important;
            border-radius: 12px !important;
        }
        input, textarea, select, [data-baseweb="input"] > div,
        [data-baseweb="select"] > div {
            background-color: #0E0E0E !important;
            color: #F8FAFC !important;
            border-color: #2B2B2B !important;
        }
        .logo-topo-wrap {
            display: flex;
            justify-content: center;
            align-items: center;
            margin-top: 0.2rem;
            margin-bottom: 0.6rem;
        }
        .logo-topo-img {
            width: __LOGO_PX__px;
            height: auto;
            display: block;
            filter: drop-shadow(0 0 12px rgba(0, 200, 255, 0.35));
        }
        .caixa-verde-box {
            background: rgba(16, 185, 129, 0.10);
            border: 1px solid #10B981;
            border-radius: 12px;
            padding: 14px 16px;
            margin: 12px 0;
            color: #ECFDF5;
            line-height: 1.6;
        }
        .caixa-azul-box {
            background: rgba(0, 200, 255, 0.08);
            border: 1px solid #00C8FF;
            border-radius: 12px;
            padding: 12px 16px;
            margin: 10px 0;
            color: #E0F2FE;
            line-height: 1.55;
        }
        .item-titulo {
            font-weight: 700;
            font-size: 0.96rem;
            color: #FFFFFF;
            line-height: 1.25;
        }
        .item-sub {
            font-size: 0.78rem;
            color: #94A3B8;
            line-height: 1.25;
        }
        </style>
        """.replace("__LOGO_PX__", str(TAMANHO_LOGO_PX)),
        unsafe_allow_html=True,
    )


def renderizar_logo_topo():
    """Exibe o logo By Tiko centralizado no topo sem recuo indevido de Markdown."""
    b64 = carregar_logo_base64()
    if b64:
        st.markdown(
            f'<div class="logo-topo-wrap"><img class="logo-topo-img" src="data:image/png;base64,{b64}" alt="By Tiko" /></div>',
            unsafe_allow_html=True,
        )


def disparar_recolher_sidebar_mobile():
    """
    Solicita recolhimento automático do menu lateral no celular (telas <= 900px).
    Alvo restrito aos botões de FECHAR internos da sidebar (nunca clica no botão de abrir).
    """
    nonce = st.session_state.get("_recolher_sidebar_nonce", 0)
    if not nonce:
        return
    st.session_state["_recolher_sidebar_nonce"] = 0
    components.html(
        f"""
        <script>
        (function() {{
            const nonce = {int(nonce)};
            let jaClicou = false;
            function fecharSeMobile() {{
                if (jaClicou) return;
                try {{
                    const w = window.parent;
                    if (!w || w.innerWidth > 900) return;
                    const doc = w.document;
                    const sidebar = doc.querySelector('[data-testid="stSidebar"]');
                    if (!sidebar) return;
                    if (sidebar.getAttribute('aria-expanded') === 'false') {{
                        jaClicou = true;
                        return;
                    }}
                    const seletores = [
                        '[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button',
                        '[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button',
                        '[data-testid="stSidebar"] button[data-testid="stBaseButton-headerNoPadding"]',
                        '[data-testid="stSidebar"] button[kind="headerNoPadding"]',
                        '[data-testid="stSidebar"] button[aria-label*="Close"]',
                        '[data-testid="stSidebar"] button[aria-label*="Collapse"]',
                        '[data-testid="stSidebar"] button[aria-label*="Fechar"]'
                    ];
                    for (const sel of seletores) {{
                        const btn = doc.querySelector(sel);
                        if (btn && btn.offsetParent !== null) {{
                            jaClicou = true;
                            btn.click();
                            return;
                        }}
                    }}
                }} catch (e) {{}}
            }}
            setTimeout(fecharSeMobile, 60);
            setTimeout(fecharSeMobile, 220);
            setTimeout(fecharSeMobile, 450);
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


def sincronizar_periodo_localstorage(mes: int, ano: int, salvar: bool = True, tentar_restaurar: bool = False):
    """
    Salva Mês/Ano no localStorage quando confirmado pelo usuário, ou restaura
    automaticamente do localStorage caso o app abra na URL raiz após reinício do servidor.
    """
    components.html(
        f"""
        <script>
        (function() {{
            try {{
                const w = window.parent;
                if (!w) return;
                const salvar = {'true' if salvar else 'false'};
                const tentarRestaurar = {'true' if tentar_restaurar else 'false'};
                const curMes = {int(mes)};
                const curAno = {int(ano)};

                if (tentarRestaurar) {{
                    const lsM = parseInt(w.localStorage.getItem('compras_by_tiko_mes') || '0', 10);
                    const lsA = parseInt(w.localStorage.getItem('compras_by_tiko_ano') || '0', 10);
                    if (lsM >= 1 && lsM <= 12 && lsA >= 2024 && lsA <= 2035 && (lsM !== curMes || lsA !== curAno)) {{
                        const url = new URL(w.location.href);
                        url.searchParams.set('mes', String(lsM));
                        url.searchParams.set('ano', String(lsA));
                        w.location.replace(url.toString());
                        return;
                    }}
                }}
                if (salvar) {{
                    w.localStorage.setItem('compras_by_tiko_mes', String(curMes));
                    w.localStorage.setItem('compras_by_tiko_ano', String(curAno));
                }}
            }} catch (e) {{}}
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


# ==============================================================================
# 3. UTILITÁRIOS DE CONVERSÃO, FORMATAÇÃO E GOOGLE SHEETS (COM RETRY E BLINDAGEM)
# ==============================================================================
def agora_brt() -> datetime:
    return datetime.now(TZ_BRT)


def parse_float(valor: Any, padrao: float = 0.0) -> float:
    """Converte string/número (inclusive formato BR '1.234,56') em float seguro."""
    if valor is None:
        return padrao
    if isinstance(valor, pd.Series):
        valor = valor.iloc[0] if len(valor) > 0 else padrao
    if isinstance(valor, bool):
        return float(padrao)
    if isinstance(valor, (int, float)):
        if pd.isna(valor):
            return padrao
        return float(valor)
    txt = str(valor).strip()
    if not txt or txt.lower() in {"nan", "none", "null", "#error!", "#value!", "-"}:
        return padrao
    txt = txt.replace("R$", "").replace(" ", "")
    if "," in txt and "." in txt:
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    elif "," in txt:
        txt = txt.replace(",", ".")
    txt = re.sub(r"[^0-9.\-]", "", txt)
    try:
        return float(txt)
    except Exception:
        return padrao


def parse_bool(valor: Any) -> bool:
    if isinstance(valor, pd.Series):
        valor = valor.iloc[0] if len(valor) > 0 else False
    if isinstance(valor, bool):
        return valor
    txt = str(valor).strip().lower()
    return txt in {"true", "sim", "1", "yes", "x", "verdadeiro", "ok"}


def fmt_brl(valor: Any) -> str:
    v = parse_float(valor, 0.0)
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def eh_farmacia(setor: Any) -> bool:
    return "farmácia" in str(setor).lower() or "farmacia" in str(setor).lower()


def eh_unidade_pesavel(unidade: Any) -> bool:
    u = str(unidade).strip().lower()
    return u in {"kg", "quilo", "quilos", "g", "gramas", "l", "litro", "litros"} or u.startswith("kg")


def ordem_setor(setor: Any) -> Tuple[int, str]:
    s = str(setor).strip()
    for idx, padrao in enumerate(SETORES_ORDEM):
        if s == padrao:
            return (idx, s)
    # Correspondência parcial por prefixo ("Setor A", "Farmácia", etc.)
    sl = s.lower()
    if "farm" in sl:
        return (0, s)
    m = re.search(r"setor\s+([a-l])\b", sl)
    if m:
        return (ord(m.group(1)) - ord("a") + 1, s)
    return (99, s)


def normalizar_nome_setor(setor: Any) -> str:
    s = str(setor).strip()
    if not s:
        return SETORES_ORDEM[-1]
    if s in SETORES_ORDEM:
        return s
    sl = s.lower()
    if "farm" in sl:
        return SETORES_ORDEM[0]
    m = re.search(r"setor\s+([a-l])\b", sl)
    if m:
        idx = ord(m.group(1)) - ord("a") + 1
        if 0 <= idx < len(SETORES_ORDEM):
            return SETORES_ORDEM[idx]
    return s


def mes_anterior(mes: int, ano: int) -> Tuple[int, int]:
    if mes == 1:
        return (12, ano - 1)
    return (mes - 1, ano)


def mes_seguinte(mes: int, ano: int) -> Tuple[int, int]:
    if mes == 12:
        return (1, ano + 1)
    return (mes + 1, ano)


def nome_aba_mes(mes: int, ano: int) -> str:
    return f"{int(mes):02d} {int(ano)} Compras"


def chave_mes_ano(mes: int, ano: int) -> str:
    return f"{int(mes):02d} {int(ano)}"


def gerar_proximo_codigo_limpo(codigos_existentes: List[str], setor: str) -> str:
    """Gera código limpo (#82, #83... ou F5, F6...) sem prefixos #AV."""
    if eh_farmacia(setor):
        nums = [int(m.group(1)) for c in codigos_existentes if (m := re.match(r"^F(\d+)$", str(c).strip()))]
        prox = max(nums, default=0) + 1
        return f"F{prox}"
    nums = [int(m.group(1)) for c in codigos_existentes if (m := re.match(r"^#(\d+)$", str(c).strip()))]
    prox = max(nums, default=80) + 1
    return f"#{prox}"


def executar_com_retry(fn, *args, tentativas: int = 4, **kwargs):
    """Executa operações da API do Google Sheets com retry exponencial contra erro 429/rede."""
    ultima_exc = None
    for i in range(tentativas):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            ultima_exc = exc
            if i < tentativas - 1:
                time.sleep(1.2 * (2 ** i))
    raise ultima_exc


@st.cache_resource
def obter_cliente_gspread() -> gspread.Client:
    """Autentica Service Account do st.secrets com escopos de Sheets e Drive."""
    creds_dict = dict(st.secrets["gcp_service_account"])
    if "private_key" in creds_dict and isinstance(creds_dict["private_key"], str):
        creds_dict["private_key"] = creds_dict["private_key"].replace("\\n", "\n")
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)


def abrir_planilha_ano(ano: int, criar_se_nao_existir: bool = True) -> Optional[gspread.Spreadsheet]:
    """Abre a planilha 'Compras AAAA' no Google Drive (cria se solicitado e não existir)."""
    gc = obter_cliente_gspread()
    nome_arquivo = f"Compras {int(ano)}"
    try:
        return executar_com_retry(gc.open, nome_arquivo)
    except gspread.SpreadsheetNotFound:
        if not criar_se_nao_existir:
            return None
        return executar_com_retry(gc.create, nome_arquivo)


def listar_titulos_abas(sh: gspread.Spreadsheet) -> List[str]:
    return [ws.title for ws in executar_com_retry(sh.worksheets)]


def garantir_aba(sh: gspread.Spreadsheet, titulo: str, colunas: List[str], linhas: int = 250) -> gspread.Worksheet:
    titulos = listar_titulos_abas(sh)
    if titulo in titulos:
        return executar_com_retry(sh.worksheet, titulo)
    ws = executar_com_retry(sh.add_worksheet, title=titulo, rows=linhas, cols=max(len(colunas) + 4, 26))
    atualizar_range_sheets(ws, [colunas])
    return ws


def ler_aba_valores(ws: gspread.Worksheet) -> List[List[Any]]:
    return executar_com_retry(ws.get_all_values)


def atualizar_range_sheets(ws: gspread.Worksheet, matriz: List[List[Any]]):
    """Compatível com gspread v5 e v6 usando value_input_option='RAW' (evita #ERROR! em '+Forte')."""
    try:
        executar_com_retry(ws.update, values=matriz, range_name="A1", value_input_option="RAW")
    except TypeError:
        executar_com_retry(ws.update, "A1", matriz, value_input_option="RAW")


def escrever_aba_seguro(ws: gspread.Worksheet, df: pd.DataFrame, colunas: List[str]):
    """
    Grava o DataFrame atomicamente a partir de A1 (sem ws.clear() prévio) e limpa
    linhas excedentes abaixo e colunas residuais à direita para impedir cabeçalhos duplicados.
    """
    df_out = df.loc[:, ~df.columns.duplicated(keep="first")].copy()
    for c in colunas:
        if c not in df_out.columns:
            df_out[c] = ""
    df_out = df_out[colunas]

    matriz: List[List[Any]] = [list(colunas)]
    for _, row in df_out.iterrows():
        linha = []
        for c in colunas:
            val = row[c]
            if isinstance(val, pd.Series):
                val = val.iloc[0] if len(val) > 0 else ""
            if isinstance(val, bool):
                linha.append("TRUE" if val else "FALSE")
            elif isinstance(val, (int, float)):
                linha.append("" if pd.isna(val) else val)
            else:
                linha.append("" if val is None or (isinstance(val, float) and pd.isna(val)) else str(val))
        matriz.append(linha)

    num_linhas = len(matriz)
    num_cols = len(colunas)

    if ws.row_count < num_linhas + 10 or ws.col_count < num_cols:
        try:
            executar_com_retry(ws.resize, rows=max(ws.row_count, num_linhas + 20), cols=max(ws.col_count, num_cols))
        except Exception:
            pass

    atualizar_range_sheets(ws, matriz)

    # Limpa linhas excedentes abaixo E colunas residuais à direita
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
    Constrói DataFrame a partir de ws.get_all_values() descartando colunas vazias
    e cabeçalhos duplicados (mantendo sempre a primeira ocorrência da esquerda).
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
    return pd.DataFrame(linhas_filtradas, columns=nomes_unicos, dtype=object)


# ==============================================================================
# 4. NORMALIZAÇÃO DE DATAFRAMES, CATÁLOGO, MENSAL E RESUMO
# ==============================================================================
def normalizar_df_catalogo(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Garante estrutura limpa, tipos corretos e remoção de códigos obsoletos no Catálogo."""
    if df_raw is None or df_raw.empty:
        df = pd.DataFrame(CATALOGO_INICIAL_PADRAO)
    else:
        df = df_raw.loc[:, ~df_raw.columns.duplicated(keep="first")].copy()

    # Suporte a possíveis nomes antigos de colunas no catálogo
    renomear = {}
    for c in df.columns:
        cl = c.lower().strip()
        if cl in {"marca 1", "marca_1"} and "Marca1" not in df.columns:
            renomear[c] = "Marca1"
        elif cl in {"marca 2", "marca_2"} and "Marca2" not in df.columns:
            renomear[c] = "Marca2"
        elif cl in {"qtd_padrao", "qtd padrao", "quantidade"} and "QtdPadrao" not in df.columns:
            renomear[c] = "QtdPadrao"
        elif cl in {"ultimo_preco", "preco", "preço"} and "UltimoPreco" not in df.columns:
            renomear[c] = "UltimoPreco"
    if renomear:
        df = df.rename(columns=renomear)

    for col in COLUNAS_CATALOGO:
        if col not in df.columns:
            df[col] = ""

    df["Codigo"] = df["Codigo"].astype(str).str.strip()
    df = df[df["Codigo"] != ""].copy()
    df = df[~df["Codigo"].isin(CODIGOS_OBSOLETOS)].copy()
    df = df.drop_duplicates(subset=["Codigo"], keep="first").copy()

    df["Setor"] = df["Setor"].apply(normalizar_nome_setor)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip().replace("", "Unidade")
    df["QtdPadrao"] = df["QtdPadrao"].apply(lambda x: max(parse_float(x, 1.0), 0.001))
    df["UltimoPreco"] = df["UltimoPreco"].apply(lambda x: round(max(parse_float(x, 0.0), 0.0), 2))
    df["Obs"] = df["Obs"].astype(str).str.strip()

    # Garante existência do #81 Refrigerante no Setor L se o Setor L estiver vazio
    if "#81" not in set(df["Codigo"]) and not any("Setor L" in s for s in df["Setor"]):
        novo_refri = pd.DataFrame([c for c in CATALOGO_INICIAL_PADRAO if c["Codigo"] == "#81"])
        df = pd.concat([df, novo_refri], ignore_index=True)

    df["_ord"] = df["Setor"].apply(ordem_setor)
    df = df.sort_values(by=["_ord", "Codigo"], kind="stable").drop(columns=["_ord"]).reset_index(drop=True)
    return df[COLUNAS_CATALOGO]


def recalcular_subtotais_mes(df: pd.DataFrame) -> pd.DataFrame:
    """Recalcula SubtotalPrev e SubtotalReal garantindo precisão de 2 casas decimais."""
    out = df.loc[:, ~df.columns.duplicated(keep="first")].copy()
    for col in COLUNAS_MENSAL:
        if col not in out.columns:
            out[col] = ""

    out["Codigo"] = out["Codigo"].astype(str).str.strip()
    out["Setor"] = out["Setor"].apply(normalizar_nome_setor)
    out["Produto"] = out["Produto"].astype(str).str.strip()
    out["Marca1"] = out["Marca1"].astype(str).str.strip()
    out["Marca2"] = out["Marca2"].astype(str).str.strip()
    out["Unidade"] = out["Unidade"].astype(str).str.strip().replace("", "Unidade")
    out["QtdPadrao"] = out["QtdPadrao"].apply(lambda x: max(parse_float(x, 1.0), 0.001))
    out["Planejar"] = out["Planejar"].apply(parse_bool)
    out["QtdPrev"] = out["QtdPrev"].apply(lambda x: round(max(parse_float(x, 0.0), 0.0), 3))
    out["PrecoPrevUnit"] = out["PrecoPrevUnit"].apply(lambda x: round(max(parse_float(x, 0.0), 0.0), 2))
    out["Comprado"] = out["Comprado"].apply(parse_bool)
    out["QtdReal"] = out["QtdReal"].apply(lambda x: round(max(parse_float(x, 0.0), 0.0), 3))
    out["PrecoRealUnit"] = out["PrecoRealUnit"].apply(lambda x: round(max(parse_float(x, 0.0), 0.0), 2))
    out["Obs"] = out["Obs"].astype(str).str.strip()

    sub_prev = []
    sub_real = []
    for _, r in out.iterrows():
        sp = round(r["QtdPrev"] * r["PrecoPrevUnit"], 2) if r["Planejar"] else 0.0
        sr = round(r["QtdReal"] * r["PrecoRealUnit"], 2) if r["Comprado"] else 0.0
        sub_prev.append(sp)
        sub_real.append(sr)
    out["SubtotalPrev"] = sub_prev
    out["SubtotalReal"] = sub_real

    out["_ord"] = out["Setor"].apply(ordem_setor)
    out = out.sort_values(by=["_ord", "Codigo"], kind="stable").drop(columns=["_ord"]).reset_index(drop=True)
    return out[COLUNAS_MENSAL]


def extrair_precos_de_aba_mes(sh: gspread.Spreadsheet, mes: int, ano: int) -> Dict[str, float]:
    """Extrai o mapa {Codigo: preco} de um mês específico priorizando PrecoRealUnit > 0."""
    precos: Dict[str, float] = {}
    aba = nome_aba_mes(mes, ano)
    try:
        titulos = listar_titulos_abas(sh)
        if aba not in titulos:
            return precos
        ws = executar_com_retry(sh.worksheet, aba)
        vals = ler_aba_valores(ws)
        df = construir_df_da_aba(vals)
        if df.empty or "Codigo" not in df.columns:
            return precos
        for _, r in df.iterrows():
            cod = str(r.get("Codigo", "")).strip()
            if not cod:
                continue
            comp = parse_bool(r.get("Comprado", False))
            p_real = round(parse_float(r.get("PrecoRealUnit", 0.0), 0.0), 2)
            p_prev = round(parse_float(r.get("PrecoPrevUnit", 0.0), 0.0), 2)
            if comp and p_real > 0:
                precos[cod] = p_real
            elif p_real > 0:
                precos[cod] = p_real
            elif p_prev > 0:
                precos[cod] = p_prev
    except Exception:
        pass
    return precos


def buscar_precos_mes_anterior(sh_atual: gspread.Spreadsheet, mes: int, ano: int) -> Dict[str, float]:
    """Busca preços do mês imediatamente anterior (suportando virada de ano 12/AAAA-1 -> 01/AAAA)."""
    m_ant, a_ant = mes_anterior(mes, ano)
    if a_ant == ano:
        return extrair_precos_de_aba_mes(sh_atual, m_ant, a_ant)
    try:
        sh_ant = abrir_planilha_ano(a_ant, criar_se_nao_existir=False)
        if sh_ant is not None:
            return extrair_precos_de_aba_mes(sh_ant, m_ant, a_ant)
    except Exception:
        pass
    return {}


def carregar_catalogo(sh: gspread.Spreadsheet, ano: int) -> Tuple[pd.DataFrame, bool]:
    """
    Carrega o Catálogo do ano. Em um ano novo sem Catálogo, clona integralmente
    o Catálogo revisado do ano anterior (preservando edições manuais de nomes/marcas/unidades).
    """
    titulos = listar_titulos_abas(sh)
    precisa_salvar = False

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
                        precos_dez = extrair_precos_de_aba_mes(sh_ant, 12, ano - 1)
                        if precos_dez:
                            for idx, r in df_cat.iterrows():
                                cod = r["Codigo"]
                                if parse_float(r["UltimoPreco"], 0.0) <= 0 and cod in precos_dez:
                                    df_cat.at[idx, "UltimoPreco"] = precos_dez[cod]
        except Exception:
            df_cat = None

    if df_cat is None:
        df_cat = normalizar_df_catalogo(pd.DataFrame(CATALOGO_INICIAL_PADRAO))

    ws_cat = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=250)
    escrever_aba_seguro(ws_cat, df_cat, COLUNAS_CATALOGO)
    return df_cat, False


def criar_df_mes_de_catalogo(df_cat: pd.DataFrame, precos_ant: Dict[str, float]) -> pd.DataFrame:
    """Cria a planilha mensal inicial a partir do Catálogo + preços do mês anterior."""
    linhas = []
    for _, r in df_cat.iterrows():
        cod = str(r["Codigo"]).strip()
        p_cat = round(parse_float(r["UltimoPreco"], 0.0), 2)
        p_ant = round(parse_float(precos_ant.get(cod, 0.0), 0.0), 2)
        preco_ref = p_ant if p_ant > 0 else p_cat
        qtd_pad = round(max(parse_float(r["QtdPadrao"], 1.0), 0.001), 3)
        linhas.append(
            {
                "Codigo": cod,
                "Setor": r["Setor"],
                "Produto": r["Produto"],
                "Marca1": r["Marca1"],
                "Marca2": r["Marca2"],
                "Unidade": r["Unidade"],
                "QtdPadrao": qtd_pad,
                "Planejar": False,
                "QtdPrev": qtd_pad,
                "PrecoPrevUnit": preco_ref,
                "SubtotalPrev": 0.0,
                "Comprado": False,
                "QtdReal": qtd_pad,
                "PrecoRealUnit": preco_ref,
                "SubtotalReal": 0.0,
                "Obs": r["Obs"],
            }
        )
    return recalcular_subtotais_mes(pd.DataFrame(linhas))


def salvar_catalogo(sh: gspread.Spreadsheet, df_cat: pd.DataFrame):
    ws = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=250)
    escrever_aba_seguro(ws, normalizar_df_catalogo(df_cat), COLUNAS_CATALOGO)


def salvar_mes(sh: gspread.Spreadsheet, df_mes: pd.DataFrame, mes: int, ano: int):
    aba = nome_aba_mes(mes, ano)
    ws = garantir_aba(sh, aba, COLUNAS_MENSAL, linhas=250)
    escrever_aba_seguro(ws, recalcular_subtotais_mes(df_mes), COLUNAS_MENSAL)


def carregar_dados_mes(sh: gspread.Spreadsheet, mes: int, ano: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Carrega Catálogo e aba mensal do período.
    Sincroniza itens novos, metadados do Catálogo, remove obsoletos e higieniza
    automaticamente colunas duplicadas remanescentes no Google Sheets.
    """
    df_cat, salvar_cat_flag = carregar_catalogo(sh, ano)
    if salvar_cat_flag:
        salvar_catalogo(sh, df_cat)

    precos_ant = buscar_precos_mes_anterior(sh, mes, ano)
    titulos = listar_titulos_abas(sh)
    nome_aba = nome_aba_mes(mes, ano)

    if nome_aba not in titulos:
        df_mes = criar_df_mes_de_catalogo(df_cat, precos_ant)
        salvar_mes(sh, df_mes, mes, ano)
        return df_cat, df_mes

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
    antes_obs = len(df_raw)
    mask_keep = ~df_raw.apply(
        lambda r: (str(r["Codigo"]).strip() in CODIGOS_OBSOLETOS) and (not parse_bool(r.get("Comprado", False))),
        axis=1,
    )
    df_raw = df_raw[mask_keep].copy()
    if len(df_raw) != antes_obs:
        alterou_mes = True

    df_mes = recalcular_subtotais_mes(df_raw)

    # Sincroniza metadados do Catálogo + preenche preços zerados em itens não comprados
    mapa_cat = {str(r["Codigo"]).strip(): r for _, r in df_cat.iterrows()}
    cods_mes = set(df_mes["Codigo"])

    for idx, r in df_mes.iterrows():
        cod = str(r["Codigo"]).strip()
        if cod in mapa_cat:
            rc = mapa_cat[cod]
            for campo in ["Setor", "Produto", "Marca1", "Marca2", "Unidade"]:
                novo_v = str(rc[campo]).strip()
                if novo_v and str(r[campo]).strip() != novo_v:
                    df_mes.at[idx, campo] = novo_v
                    alterou_mes = True
            qtd_pad_cat = round(max(parse_float(rc["QtdPadrao"], 1.0), 0.001), 3)
            if abs(parse_float(r["QtdPadrao"], 1.0) - qtd_pad_cat) > 1e-6:
                df_mes.at[idx, "QtdPadrao"] = qtd_pad_cat
                alterou_mes = True

        # Recupera preço zerado via mês anterior ou Catálogo
        p_prev = parse_float(r["PrecoPrevUnit"], 0.0)
        p_real = parse_float(r["PrecoRealUnit"], 0.0)
        p_ref = precos_ant.get(cod, 0.0)
        if p_ref <= 0 and cod in mapa_cat:
            p_ref = parse_float(mapa_cat[cod]["UltimoPreco"], 0.0)
        if p_ref > 0:
            if p_prev <= 0:
                df_mes.at[idx, "PrecoPrevUnit"] = round(p_ref, 2)
                alterou_mes = True
            if (not parse_bool(r["Comprado"])) and p_real <= 0:
                df_mes.at[idx, "PrecoRealUnit"] = round(p_ref, 2)
                alterou_mes = True

        # Restaura a quantidade padrão do catálogo se QtdPrev/QtdReal estiverem zeradas
        qtd_pad_item = round(max(parse_float(df_mes.at[idx, "QtdPadrao"], 1.0), 0.001), 3)
        if parse_float(df_mes.at[idx, "QtdPrev"], 0.0) <= 0:
            df_mes.at[idx, "QtdPrev"] = qtd_pad_item
            alterou_mes = True
        if (not parse_bool(df_mes.at[idx, "Comprado"])) and parse_float(df_mes.at[idx, "QtdReal"], 0.0) <= 0:
            df_mes.at[idx, "QtdReal"] = parse_float(df_mes.at[idx, "QtdPrev"], qtd_pad_item)
            alterou_mes = True

    # Adiciona novos itens presentes no Catálogo que ainda não existem no mês
    novos_itens = []
    for cod, rc in mapa_cat.items():
        if cod not in cods_mes:
            p_ref = precos_ant.get(cod, 0.0)
            if p_ref <= 0:
                p_ref = parse_float(rc["UltimoPreco"], 0.0)
            qtd_pad = round(max(parse_float(rc["QtdPadrao"], 1.0), 0.001), 3)
            novos_itens.append(
                {
                    "Codigo": cod,
                    "Setor": rc["Setor"],
                    "Produto": rc["Produto"],
                    "Marca1": rc["Marca1"],
                    "Marca2": rc["Marca2"],
                    "Unidade": rc["Unidade"],
                    "QtdPadrao": qtd_pad,
                    "Planejar": False,
                    "QtdPrev": qtd_pad,
                    "PrecoPrevUnit": round(p_ref, 2),
                    "SubtotalPrev": 0.0,
                    "Comprado": False,
                    "QtdReal": qtd_pad,
                    "PrecoRealUnit": round(p_ref, 2),
                    "SubtotalReal": 0.0,
                    "Obs": rc["Obs"],
                }
            )
    if novos_itens:
        df_mes = pd.concat([df_mes, pd.DataFrame(novos_itens)], ignore_index=True)
        alterou_mes = True

    df_mes = recalcular_subtotais_mes(df_mes)
    if alterou_mes:
        salvar_mes(sh, df_mes, mes, ano)
    return df_cat, df_mes


def atualizar_catalogo_e_proximo_mes(
    sh: gspread.Spreadsheet,
    df_cat: pd.DataFrame,
    precos_novos: Dict[str, float],
    mes: int,
    ano: int,
) -> pd.DataFrame:
    """Atualiza UltimoPreco no Catálogo e propaga preços para o mês seguinte (se existir)."""
    if not precos_novos:
        return df_cat

    df_c = df_cat.copy()
    mudou_cat = False
    for idx, r in df_c.iterrows():
        cod = str(r["Codigo"]).strip()
        if cod in precos_novos and precos_novos[cod] > 0:
            novo_p = round(float(precos_novos[cod]), 2)
            if abs(parse_float(r["UltimoPreco"], 0.0) - novo_p) > 0.001:
                df_c.at[idx, "UltimoPreco"] = novo_p
                mudou_cat = True
    if mudou_cat:
        salvar_catalogo(sh, df_c)

    # Propaga para o mês seguinte caso a aba já exista (apenas itens ainda não comprados)
    m_seg, a_seg = mes_seguinte(mes, ano)
    try:
        sh_seg = sh if a_seg == ano else abrir_planilha_ano(a_seg, criar_se_nao_existir=False)
        if sh_seg is not None:
            aba_seg = nome_aba_mes(m_seg, a_seg)
            if aba_seg in listar_titulos_abas(sh_seg):
                ws_seg = executar_com_retry(sh_seg.worksheet, aba_seg)
                vals = ler_aba_valores(ws_seg)
                if len(vals) >= 2:
                    df_seg = recalcular_subtotais_mes(construir_df_da_aba(vals))
                    mudou_seg = False
                    for idx, r in df_seg.iterrows():
                        cod = str(r["Codigo"]).strip()
                        if cod in precos_novos and precos_novos[cod] > 0 and not parse_bool(r["Comprado"]):
                            novo_p = round(float(precos_novos[cod]), 2)
                            if abs(parse_float(r["PrecoPrevUnit"], 0.0) - novo_p) > 0.001:
                                df_seg.at[idx, "PrecoPrevUnit"] = novo_p
                                df_seg.at[idx, "PrecoRealUnit"] = novo_p
                                mudou_seg = True
                    if mudou_seg:
                        salvar_mes(sh_seg, df_seg, m_seg, a_seg)
    except Exception:
        pass

    return df_c


# ==============================================================================
# 5. FECHAMENTO E RESUMO MENSAL (COMPATÍVEL COM COLUNAS ANTIGAS E NOVAS)
# ==============================================================================
ALIASES_RESUMO = {
    "MesAno": ["MesAno", "Mes_Ano", "Mês/Ano", "Mes"],
    "DataCompra": ["DataCompra", "Data_Compra", "Data"],
    "TotalMercadoPrev": ["TotalMercadoPrev", "MercadoPrev", "Total_Mercado_Prev"],
    "TotalFarmaciaPrev": ["TotalFarmaciaPrev", "FarmaciaPrev", "Total_Farmacia_Prev"],
    "TotalMercadoRealBruto": ["TotalMercadoRealBruto", "TotalMercadoBruto", "MercadoRealBruto", "Total_Mercado_Bruto"],
    "DescontoClube": ["DescontoClube", "Desconto_Clube", "Clube"],
    "TotalMercadoRealLiq": ["TotalMercadoRealLiq", "TotalMercadoLiq", "MercadoRealLiq", "Total_Mercado_Liq"],
    "TotalFarmaciaReal": ["TotalFarmaciaReal", "FarmaciaReal", "Total_Farmacia_Real"],
    "PagFarmacia": ["PagFarmacia", "Pag_Farmacia", "PagamentoFarmacia"],
    "DinheiroMercado": ["DinheiroMercado", "Dinheiro", "Dinheiro_Mercado"],
    "TrocoMercado": ["TrocoMercado", "Troco", "Troco_Mercado"],
    "BradescoDeb": ["BradescoDeb", "Bradesco_Debito", "Bradesco - Débito"],
    "BradescoCred": ["BradescoCred", "Bradesco_Credito", "Bradesco - Crédito"],
    "MPDeb": ["MPDeb", "MP_Debito", "Mercado Pago - Débito", "MercadoPagoDeb"],
    "MPCred": ["MPCred", "MP_Credito", "Mercado Pago - Crédito", "MercadoPagoCred"],
    "NubankDeb": ["NubankDeb", "Nubank_Debito", "Nubank - Débito"],
    "NubankCred": ["NubankCred", "Nubank_Credito", "Nubank - Crédito"],
    "TranspIda": ["TranspIda", "Transp_Ida", "UberIda", "TransporteIda"],
    "PagTranspIda": ["PagTranspIda", "Pag_Transp_Ida", "PagUberIda"],
    "TranspVolta": ["TranspVolta", "Transp_Volta", "UberVolta", "TransporteVolta"],
    "PagTranspVolta": ["PagTranspVolta", "Pag_Transp_Volta", "PagUberVolta"],
    "TotalGeral": ["TotalGeral", "Total_Geral"],
    "Obs": ["Obs", "Observacoes"],
}


def fechamento_padrao(mes: int, ano: int) -> Dict[str, Any]:
    return {
        "MesAno": chave_mes_ano(mes, ano),
        "DataCompra": agora_brt().strftime("%d/%m/%Y"),
        "TotalMercadoPrev": 0.0,
        "TotalFarmaciaPrev": 0.0,
        "TotalMercadoRealBruto": 0.0,
        "DescontoClube": 0.0,
        "TotalMercadoRealLiq": 0.0,
        "TotalFarmaciaReal": 0.0,
        "PagFarmacia": "Dinheiro",
        "DinheiroMercado": 0.0,
        "TrocoMercado": 0.0,
        "BradescoDeb": 0.0,
        "BradescoCred": 0.0,
        "MPDeb": 0.0,
        "MPCred": 0.0,
        "NubankDeb": 0.0,
        "NubankCred": 0.0,
        "TranspIda": 0.0,
        "PagTranspIda": "Bradesco - Débito",
        "TranspVolta": 0.0,
        "PagTranspVolta": "Bradesco - Débito",
        "TotalGeral": 0.0,
        "Obs": "",
    }


def _obter_valor_alias(row: pd.Series, chave: str, padrao: Any) -> Any:
    for alias in ALIASES_RESUMO.get(chave, [chave]):
        if alias in row.index:
            val = row[alias]
            if isinstance(val, pd.Series):
                val = val.iloc[0] if len(val) > 0 else ""
            if str(val).strip() != "":
                return val
    return padrao


def carregar_resumo_mensal(sh: gspread.Spreadsheet) -> Tuple[pd.DataFrame, List[str]]:
    """Lê a aba Resumo_Mensal preservando cabeçalhos originais (com dtype=object p/ Pandas 3)."""
    titulos = listar_titulos_abas(sh)
    if "Resumo_Mensal" not in titulos:
        return pd.DataFrame(columns=COLUNAS_RESUMO, dtype=object), list(COLUNAS_RESUMO)
    ws = executar_com_retry(sh.worksheet, "Resumo_Mensal")
    vals = ler_aba_valores(ws)
    if len(vals) < 1:
        return pd.DataFrame(columns=COLUNAS_RESUMO, dtype=object), list(COLUNAS_RESUMO)
    cab_orig = [str(c).strip() for c in vals[0] if str(c).strip()]
    # Remove duplicatas mantendo ordem
    cab_limpo = list(dict.fromkeys(cab_orig))
    if len(vals) < 2:
        return pd.DataFrame(columns=cab_limpo or COLUNAS_RESUMO, dtype=object), cab_limpo or list(COLUNAS_RESUMO)
    df = construir_df_da_aba(vals).astype(object)
    return df, list(df.columns)


def carregar_fechamento_mes(sh: gspread.Spreadsheet, mes: int, ano: int) -> Dict[str, Any]:
    fech = fechamento_padrao(mes, ano)
    df_res, _ = carregar_resumo_mensal(sh)
    if df_res.empty:
        return fech

    alvo_esp = chave_mes_ano(mes, ano)        # "12 2026"
    alvo_bar = f"{int(mes):02d}/{int(ano)}"   # "12/2026"
    alvo_trc = f"{int(mes):02d}-{int(ano)}"   # "12-2026"

    for _, r in df_res.iterrows():
        ma = str(_obter_valor_alias(r, "MesAno", "")).strip()
        if ma in {alvo_esp, alvo_bar, alvo_trc}:
            for k in fech.keys():
                if k == "MesAno":
                    continue
                val_raw = _obter_valor_alias(r, k, fech[k])
                if isinstance(fech[k], float):
                    fech[k] = round(parse_float(val_raw, fech[k]), 2)
                else:
                    txt = str(val_raw).strip()
                    if txt:
                        fech[k] = txt
            break
    return fech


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

    desc = round(max(parse_float(f.get("DescontoClube", 0.0), 0.0), 0.0), 2)
    merc_liq = round(max(merc_bruto - desc, 0.0), 2)

    din_merc = round(max(parse_float(f.get("DinheiroMercado", 0.0), 0.0), 0.0), 2)
    troco = round(max(din_merc - merc_liq, 0.0), 2)

    t_ida = round(max(parse_float(f.get("TranspIda", 0.0), 0.0), 0.0), 2)
    t_volta = round(max(parse_float(f.get("TranspVolta", 0.0), 0.0), 0.0), 2)

    total_geral = round(merc_liq + farm_real + t_ida + t_volta, 2)

    f["TotalMercadoPrev"] = merc_prev
    f["TotalFarmaciaPrev"] = farm_prev
    f["TotalMercadoRealBruto"] = merc_bruto
    f["DescontoClube"] = desc
    f["TotalMercadoRealLiq"] = merc_liq
    f["TotalFarmaciaReal"] = farm_real
    f["DinheiroMercado"] = din_merc
    f["TrocoMercado"] = troco
    f["TranspIda"] = t_ida
    f["TranspVolta"] = t_volta
    f["TotalGeral"] = total_geral
    return f


def salvar_fechamento_mes(sh: gspread.Spreadsheet, df_mes: pd.DataFrame, fech: Dict[str, Any], mes: int, ano: int) -> Dict[str, Any]:
    """Salva/atualiza a linha do mês em Resumo_Mensal preservando todos os demais meses e cabeçalhos."""
    f = calcular_totais_fechamento(df_mes, fech)
    f["MesAno"] = chave_mes_ano(mes, ano)

    df_res, cols_orig = carregar_resumo_mensal(sh)
    cols_final = list(cols_orig) if cols_orig else list(COLUNAS_RESUMO)

    # Mapeia cada chave canônica para a coluna correspondente já existente na planilha (ou cria)
    mapa_col_dest: Dict[str, str] = {}
    for chave in COLUNAS_RESUMO:
        encontrada = None
        for alias in ALIASES_RESUMO.get(chave, [chave]):
            if alias in cols_final:
                encontrada = alias
                break
        if encontrada is None:
            encontrada = chave
            cols_final.append(chave)
        mapa_col_dest[chave] = encontrada

    for c in cols_final:
        if c not in df_res.columns:
            df_res[c] = ""
    df_res = df_res.astype(object)

    col_ma = mapa_col_dest["MesAno"]
    alvo_esp = chave_mes_ano(mes, ano)
    alvo_bar = f"{int(mes):02d}/{int(ano)}"
    alvo_trc = f"{int(mes):02d}-{int(ano)}"

    idx_alvo = None
    for idx, r in df_res.iterrows():
        if str(r.get(col_ma, "")).strip() in {alvo_esp, alvo_bar, alvo_trc}:
            idx_alvo = idx
            break

    nova_linha = {c: "" for c in cols_final}
    for chave, valor in f.items():
        nova_linha[mapa_col_dest[chave]] = valor

    if idx_alvo is not None:
        for c, v in nova_linha.items():
            df_res.at[idx_alvo, c] = v
    else:
        df_res = pd.concat([df_res, pd.DataFrame([nova_linha], dtype=object)], ignore_index=True)

    ws = garantir_aba(sh, "Resumo_Mensal", cols_final, linhas=100)
    escrever_aba_seguro(ws, df_res, cols_final)
    return f


# ==============================================================================
# 6. GERADOR DE HTML OFFLINE (AMOLED #000000 + LOGO + AUTO-FECHAR + FOCO NEON)
# ==============================================================================
def gerar_html_offline(df_mes: pd.DataFrame, fech: Dict[str, Any], mes: int, ano: int) -> str:
    """
    Gera um aplicativo HTML 100% autônomo para usar dentro do mercado sem internet,
    com salvamento contínuo no localStorage e exportação em .json ou texto copiável.
    """
    periodo_txt = chave_mes_ano(mes, ano)
    logo_b64 = carregar_logo_base64()
    logo_html = (
        f'<div class="logo-wrap"><img src="data:image/png;base64,{logo_b64}" alt="By Tiko" style="width:{TAMANHO_LOGO_OFFLINE_PX}px;height:auto;filter:drop-shadow(0 0 10px rgba(0,200,255,0.45));"></div>'
        if logo_b64
        else ""
    )

    itens_payload = []
    for _, r in df_mes.iterrows():
        itens_payload.append(
            {
                "Codigo": str(r["Codigo"]),
                "Setor": str(r["Setor"]),
                "Produto": str(r["Produto"]),
                "Marca1": str(r["Marca1"]),
                "Marca2": str(r["Marca2"]),
                "Unidade": str(r["Unidade"]),
                "QtdPadrao": round(parse_float(r["QtdPadrao"], 1.0), 3),
                "Planejar": bool(parse_bool(r["Planejar"])),
                "QtdPrev": round(parse_float(r["QtdPrev"], 1.0), 3),
                "PrecoPrevUnit": round(parse_float(r["PrecoPrevUnit"], 0.0), 2),
                "Comprado": bool(parse_bool(r["Comprado"])),
                "QtdReal": round(parse_float(r["QtdReal"], parse_float(r["QtdPrev"], 1.0)), 3),
                "PrecoRealUnit": round(parse_float(r["PrecoRealUnit"], parse_float(r["PrecoPrevUnit"], 0.0)), 2),
                "Obs": str(r["Obs"]),
            }
        )

    fech_payload = calcular_totais_fechamento(df_mes, fech)
    dados_iniciais_json = json.dumps(
        {
            "versao": VERSAO_APP,
            "mes": int(mes),
            "ano": int(ano),
            "periodo": periodo_txt,
            "setoresOrdem": SETORES_ORDEM,
            "formasPagamento": FORMAS_PAGAMENTO,
            "itens": itens_payload,
            "fechamento": fech_payload,
        },
        ensure_ascii=False,
    )

    template = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>__PERIODO__ Compras — Offline By Tiko</title>
<style>
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  body {
    margin: 0; padding: 12px 10px 60px 10px;
    background: #000000; color: #f1f5f9;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  .wrap { max-width: 720px; margin: 0 auto; }
  .logo-wrap { display: flex; justify-content: center; margin: 4px 0 8px 0; }
  h1 { text-align: center; font-size: 1.25rem; margin: 4px 0 2px 0; color: #fff; }
  .sub { text-align: center; font-size: 0.78rem; color: #94a3b8; margin-bottom: 12px; }
  .kpis {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;
    position: sticky; top: 0; z-index: 30;
    background: #000000; padding: 8px 0; border-bottom: 1px solid #1e293b;
  }
  .kpi {
    background: #090909; border: 1px solid #262626; border-radius: 10px;
    padding: 8px 6px; text-align: center;
  }
  .kpi .lbl { font-size: 0.68rem; color: #94a3b8; display: block; }
  .kpi .val { font-size: 0.96rem; font-weight: 800; color: #fff; margin-top: 2px; display: block; }
  .kpi.verde .val { color: #34d399; }
  .kpi.azul .val { color: #38bdf8; }
  .toolbar { display: flex; gap: 6px; flex-wrap: wrap; margin: 10px 0; }
  .btn {
    flex: 1 1 auto; padding: 10px 10px; border-radius: 10px; border: 1px solid #334155;
    background: #0f172a; color: #f8fafc; font-weight: 700; font-size: 0.82rem; cursor: pointer;
    text-align: center;
  }
  .btn.ativo { background: #0284c7; border-color: #38bdf8; color: #fff; }
  .btn.verde { background: #059669; border-color: #10b981; color: #fff; }
  .btn.laranja { background: #d97706; border-color: #f59e0b; color: #fff; }
  .btn.vermelho { background: #991b1b; border-color: #ef4444; color: #fff; }
  .btn.neutro { background: #111111; border-color: #2e2e2e; color: #e2e8f0; }

  details.setor {
    background: #070707; border: 1px solid #262626; border-radius: 12px;
    margin-bottom: 10px; overflow: hidden; transition: border-color 0.2s, box-shadow 0.2s;
  }
  details.setor.proximo {
    border: 2px solid #00c8ff !important;
    box-shadow: 0 0 14px rgba(0, 200, 255, 0.55), inset 0 0 8px rgba(0, 200, 255, 0.15) !important;
  }
  details.setor.concluido {
    border-color: #14532d;
  }
  details.setor > summary {
    list-style: none; padding: 13px 12px; cursor: pointer;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    font-weight: 700; font-size: 0.92rem; background: #0b0b0b;
  }
  details.setor > summary::-webkit-details-marker { display: none; }
  .badge-prox {
    background: #00c8ff; color: #00131f; font-size: 0.68rem; font-weight: 900;
    padding: 3px 7px; border-radius: 999px; white-space: nowrap;
  }
  .badge-ok {
    background: #064e3b; color: #6ee7b7; font-size: 0.68rem; font-weight: 800;
    padding: 3px 7px; border-radius: 999px; white-space: nowrap;
  }
  .badge-skip {
    background: #27272a; color: #a1a1aa; font-size: 0.68rem; font-weight: 700;
    padding: 3px 7px; border-radius: 999px; white-space: nowrap;
  }
  .setor-body { padding: 8px 10px 12px 10px; border-top: 1px solid #1f1f1f; }
  .farm-pag-box {
    background: #0a1420; border: 1px solid #1d4ed8; border-radius: 10px;
    padding: 10px; margin-bottom: 10px;
  }
  .farm-pag-box label { display: block; font-size: 0.78rem; color: #93c5fd; margin-bottom: 5px; font-weight: 700; }
  .item-card {
    background: #0d0d0d; border: 1px solid #222; border-radius: 10px;
    padding: 10px; margin-bottom: 8px;
  }
  .item-card.comprado {
    background: #051b11; border-color: #059669;
  }
  .item-top { display: flex; align-items: flex-start; gap: 10px; }
  .chk-btn {
    width: 30px; height: 30px; min-width: 30px; border-radius: 8px;
    border: 2px solid #475569; background: #000; color: #fff;
    font-size: 1rem; font-weight: 900; display: flex; align-items: center; justify-content: center;
    cursor: pointer; margin-top: 2px;
  }
  .item-card.comprado .chk-btn { background: #10b981; border-color: #34d399; color: #001b10; }
  .item-info { flex: 1; }
  .item-nome { font-weight: 700; font-size: 0.94rem; color: #fff; }
  .item-meta { font-size: 0.74rem; color: #94a3b8; margin-top: 2px; }
  .item-inputs { display: grid; grid-template-columns: 1fr 1fr auto; gap: 8px; margin-top: 8px; align-items: end; }
  .campo label { display: block; font-size: 0.68rem; color: #94a3b8; margin-bottom: 3px; }
  input[type="number"], input[type="text"], select {
    width: 100%; padding: 9px 8px; border-radius: 8px; border: 1px solid #333;
    background: #000; color: #fff; font-size: 0.92rem; font-weight: 600;
  }
  .item-subtot { font-weight: 800; font-size: 0.88rem; color: #34d399; text-align: right; padding-bottom: 9px; min-width: 72px; }
  .item-actions { display: flex; justify-content: flex-end; margin-top: 6px; }
  .btn-mini {
    background: #18181b; border: 1px solid #3f3f46; color: #d4d4d8;
    font-size: 0.7rem; padding: 4px 8px; border-radius: 6px; cursor: pointer;
  }
  .box-fech {
    background: #080808; border: 1px solid #262626; border-radius: 12px;
    padding: 12px; margin-top: 14px;
  }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
  .resumo-caixa {
    background: rgba(16, 185, 129, 0.12); border: 1px solid #10b981;
    border-radius: 10px; padding: 10px 12px; margin: 10px 0; font-size: 0.86rem; line-height: 1.55;
  }
  .status-msg {
    text-align: center; font-size: 0.8rem; color: #38bdf8; min-height: 20px; margin: 8px 0;
  }
</style>
</head>
<body>
<div class="wrap">
  __LOGO_HTML__
  <h1>🛒 Compras — __PERIODO__ (Offline)</h1>
  <div class="sub">Versão __VERSAO__ • Salvo automaticamente na memória do celular</div>

  <div class="kpis">
    <div class="kpi verde"><span class="lbl">Mercado Líq.</span><span class="val" id="kpiMerc">R$ 0,00</span></div>
    <div class="kpi azul"><span class="lbl">Farmácia</span><span class="val" id="kpiFarm">R$ 0,00</span></div>
    <div class="kpi"><span class="lbl">Progresso</span><span class="val" id="kpiProg">0/0</span></div>
  </div>

  <div class="toolbar">
    <button class="btn ativo" id="btnFiltroPlan" onclick="definirFiltro('plan')">🎯 Só Planejados</button>
    <button class="btn neutro" id="btnFiltroTodos" onclick="definirFiltro('todos')">📋 Todos (Preços)</button>
  </div>
  <div class="toolbar">
    <button class="btn neutro" onclick="toggleTodosSetores(true)">📂 Abrir Todos</button>
    <button class="btn neutro" onclick="toggleTodosSetores(false)">📁 Fechar Todos</button>
  </div>

  <details class="setor" id="boxExtra">
    <summary><span>➕ Adicionar Item Extra na Hora</span></summary>
    <div class="setor-body">
      <div class="grid2">
        <div class="campo"><label>Produto</label><input type="text" id="extNome" placeholder="Ex: Panetone" /></div>
        <div class="campo"><label>Marca / Detalhe</label><input type="text" id="extMarca" placeholder="Ex: Bauducco" /></div>
      </div>
      <div class="grid2">
        <div class="campo"><label>Setor</label><select id="extSetor"></select></div>
        <div class="campo"><label>Unidade</label><input type="text" id="extUnid" value="Unidade" /></div>
      </div>
      <div class="grid2">
        <div class="campo"><label>Quantidade</label><input type="number" step="any" id="extQtd" value="1" onfocus="limparZero(this)" /></div>
        <div class="campo"><label>Preço Unit. (R$)</label><input type="number" step="any" id="extPreco" value="0" onfocus="limparZero(this)" /></div>
      </div>
      <button class="btn verde" style="width:100%;" onclick="adicionarExtra()">➕ Adicionar e Marcar como Comprado</button>
    </div>
  </details>

  <div id="listaSetores"></div>

  <details class="setor" id="boxFechamento">
    <summary><span>🧾 Fechamento do Caixa & Transporte</span></summary>
    <div class="setor-body">
      <div class="grid2">
        <div class="campo"><label>📅 Data da Compra</label><input type="text" id="fData" onchange="atualizarFech()" /></div>
        <div class="campo"><label>🏷️ Desconto Clube (R$)</label><input type="number" step="any" id="fClube" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      </div>
      <div class="campo" style="margin-bottom:8px;">
        <label>💵 1º Pagamento — Dinheiro no Mercado (R$)</label>
        <input type="number" step="any" id="fDinMerc" onfocus="limparZero(this)" oninput="atualizarFech()" />
      </div>
      <div class="resumo-caixa" id="resumoCaixa"></div>
      <div class="grid2">
        <div class="campo"><label>Bradesco - Débito</label><input type="number" step="any" id="fBradDeb" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
        <div class="campo"><label>Bradesco - Crédito</label><input type="number" step="any" id="fBradCred" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      </div>
      <div class="grid2">
        <div class="campo"><label>Mercado Pago - Débito</label><input type="number" step="any" id="fMpDeb" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
        <div class="campo"><label>Mercado Pago - Crédito</label><input type="number" step="any" id="fMpCred" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      </div>
      <div class="grid2">
        <div class="campo"><label>Nubank - Débito</label><input type="number" step="any" id="fNubDeb" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
        <div class="campo"><label>Nubank - Crédito</label><input type="number" step="any" id="fNubCred" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      </div>
      <div class="grid2">
        <div class="campo"><label>🚕 Transporte Ida (Pag.)</label><select id="fPagIda" onchange="atualizarFech()"></select></div>
        <div class="campo"><label>🚕 Transporte Ida (R$)</label><input type="number" step="any" id="fTranspIda" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      </div>
      <div class="grid2">
        <div class="campo"><label>🚕 Transporte Volta (Pag.)</label><select id="fPagVolta" onchange="atualizarFech()"></select></div>
        <div class="campo"><label>🚕 Transporte Volta (R$)</label><input type="number" step="any" id="fTranspVolta" onfocus="limparZero(this)" oninput="atualizarFech()" /></div>
      </div>
    </div>
  </details>

  <div class="box-fech">
    <div style="font-weight:800; margin-bottom:8px;">📤 Volta para Casa (Sincronizar no Wi-Fi)</div>
    <div class="toolbar">
      <button class="btn verde" onclick="baixarRetornoJSON()">💾 Baixar Retorno (.json)</button>
      <button class="btn laranja" onclick="copiarRetornoTexto()">📋 Copiar Código de Retorno</button>
    </div>
    <div class="status-msg" id="statusMsg"></div>
    <div style="margin-top:8px;">
      <button class="btn vermelho" id="btnReset" style="width:100%;" onclick="resetarMemoriaLocal()">🔄 Restaurar Dados Originais do Arquivo</button>
    </div>
  </div>
</div>

<script>
const DADOS_BASE = __DADOS_JSON__;
const STORAGE_KEY = "compras_offline_v124_" + DADOS_BASE.periodo.replace(/\s+/g, "_");

let estado = null;
let filtroAtual = "plan";
let setoresPulados = {};
let setoresAbertos = {};
let confirmResetArmado = false;

function clonar(obj) { return JSON.parse(JSON.stringify(obj)); }

function fmtBRL(v) {
  const n = Number(v) || 0;
  return "R$ " + n.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function numVal(v) {
  if (v === null || v === undefined || v === "") return 0;
  const n = parseFloat(String(v).replace(",", "."));
  return isNaN(n) ? 0 : n;
}

function ehFarmacia(s) {
  const t = String(s || "").toLowerCase();
  return t.includes("farmácia") || t.includes("farmacia");
}

function limparZero(el) {
  const v = numVal(el.value);
  if (v === 0) el.value = "";
  else el.select();
}

function carregarEstado() {
  try {
    const salvo = localStorage.getItem(STORAGE_KEY);
    if (salvo) {
      const parsed = JSON.parse(salvo);
      if (parsed && Array.isArray(parsed.itens)) {
        estado = parsed;
        setoresPulados = parsed._pulados || {};
        return;
      }
    }
  } catch (e) {}
  estado = clonar(DADOS_BASE);
  setoresPulados = {};
}

function salvarLocal() {
  try {
    estado._pulados = setoresPulados;
    localStorage.setItem(STORAGE_KEY, JSON.stringify(estado));
  } catch (e) {}
}

function popularSelectsFixos() {
  const selSetor = document.getElementById("extSetor");
  selSetor.innerHTML = estado.setoresOrdem.map(s => `<option value="${s}">${s}</option>`).join("");
  const optsPag = estado.formasPagamento.map(p => `<option value="${p}">${p}</option>`).join("");
  document.getElementById("fPagIda").innerHTML = optsPag;
  document.getElementById("fPagVolta").innerHTML = optsPag;
}

function preencherFechamentoInputs() {
  const f = estado.fechamento;
  document.getElementById("fData").value = f.DataCompra || "";
  document.getElementById("fClube").value = f.DescontoClube || 0;
  document.getElementById("fDinMerc").value = f.DinheiroMercado || 0;
  document.getElementById("fBradDeb").value = f.BradescoDeb || 0;
  document.getElementById("fBradCred").value = f.BradescoCred || 0;
  document.getElementById("fMpDeb").value = f.MPDeb || 0;
  document.getElementById("fMpCred").value = f.MPCred || 0;
  document.getElementById("fNubDeb").value = f.NubankDeb || 0;
  document.getElementById("fNubCred").value = f.NubankCred || 0;
  document.getElementById("fPagIda").value = f.PagTranspIda || "Bradesco - Débito";
  document.getElementById("fTranspIda").value = f.TranspIda || 0;
  document.getElementById("fPagVolta").value = f.PagTranspVolta || "Bradesco - Débito";
  document.getElementById("fTranspVolta").value = f.TranspVolta || 0;
}

function atualizarFech() {
  const f = estado.fechamento;
  f.DataCompra = document.getElementById("fData").value;
  f.DescontoClube = Math.max(0, numVal(document.getElementById("fClube").value));
  f.DinheiroMercado = Math.max(0, numVal(document.getElementById("fDinMerc").value));
  f.BradescoDeb = Math.max(0, numVal(document.getElementById("fBradDeb").value));
  f.BradescoCred = Math.max(0, numVal(document.getElementById("fBradCred").value));
  f.MPDeb = Math.max(0, numVal(document.getElementById("fMpDeb").value));
  f.MPCred = Math.max(0, numVal(document.getElementById("fMpCred").value));
  f.NubankDeb = Math.max(0, numVal(document.getElementById("fNubDeb").value));
  f.NubankCred = Math.max(0, numVal(document.getElementById("fNubCred").value));
  f.PagTranspIda = document.getElementById("fPagIda").value;
  f.TranspIda = Math.max(0, numVal(document.getElementById("fTranspIda").value));
  f.PagTranspVolta = document.getElementById("fPagVolta").value;
  f.TranspVolta = Math.max(0, numVal(document.getElementById("fTranspVolta").value));
  atualizarKPIs();
  salvarLocal();
}

function atualizarPagFarmacia(val) {
  estado.fechamento.PagFarmacia = val;
  atualizarKPIs();
  salvarLocal();
}

function atualizarKPIs() {
  let mercBruto = 0, farmReal = 0, totalPlan = 0, totalComp = 0;
  for (const it of estado.itens) {
    if (it.Planejar) totalPlan++;
    if (it.Comprado) {
      totalComp++;
      const sub = Math.round(numVal(it.QtdReal) * numVal(it.PrecoRealUnit) * 100) / 100;
      if (ehFarmacia(it.Setor)) farmReal += sub;
      else mercBruto += sub;
    }
  }
  mercBruto = Math.round(mercBruto * 100) / 100;
  farmReal = Math.round(farmReal * 100) / 100;
  const f = estado.fechamento;
  const desc = Math.max(0, numVal(f.DescontoClube));
  const mercLiq = Math.max(0, Math.round((mercBruto - desc) * 100) / 100);
  const din = Math.max(0, numVal(f.DinheiroMercado));
  const troco = Math.max(0, Math.round((din - mercLiq) * 100) / 100);
  const faltaCartao = Math.max(0, Math.round((mercLiq - din) * 100) / 100);
  const transp = Math.round((numVal(f.TranspIda) + numVal(f.TranspVolta)) * 100) / 100;
  const totalGeral = Math.round((mercLiq + farmReal + transp) * 100) / 100;

  f.TotalMercadoRealBruto = mercBruto;
  f.TotalMercadoRealLiq = mercLiq;
  f.TotalFarmaciaReal = farmReal;
  f.TrocoMercado = troco;
  f.TotalGeral = totalGeral;

  document.getElementById("kpiMerc").textContent = fmtBRL(mercLiq);
  document.getElementById("kpiFarm").textContent = fmtBRL(farmReal);
  document.getElementById("kpiProg").textContent = `${totalComp}/${totalPlan}`;

  const elResumo = document.getElementById("resumoCaixa");
  if (elResumo) {
    let linhaTroco = din >= mercLiq
      ? `🪙 <b>Troco previsto (Mercado):</b> ${fmtBRL(troco)}`
      : `💳 <b>Saldo p/ Cartões (Mercado):</b> ${fmtBRL(faltaCartao)}`;
    elResumo.innerHTML =
      `🛒 <b>Caixa do Supermercado:</b> ${fmtBRL(mercBruto)} − Clube ${fmtBRL(desc)} = <b>${fmtBRL(mercLiq)}</b><br>` +
      `${linhaTroco}<br>` +
      `💊 <b>Farmácia (${f.PagFarmacia || "Dinheiro"}):</b> ${fmtBRL(farmReal)} &nbsp;|&nbsp; 🚕 <b>Transporte:</b> ${fmtBRL(transp)}<br>` +
      `🧾 <b>Total Geral do Dia:</b> <b>${fmtBRL(totalGeral)}</b>`;
  }
}

function obterGruposVisiveis() {
  const mapa = {};
  for (const s of estado.setoresOrdem) mapa[s] = [];
  for (let i = 0; i < estado.itens.length; i++) {
    const it = estado.itens[i];
    if (filtroAtual === "plan" && !it.Planejar && !it.Comprado) continue;
    if (!mapa[it.Setor]) mapa[it.Setor] = [];
    mapa[it.Setor].push({ idx: i, item: it });
  }
  const grupos = [];
  for (const s of Object.keys(mapa)) {
    if (mapa[s].length > 0) grupos.push({ setor: s, lista: mapa[s] });
  }
  return grupos;
}

function descobrirProximoSetor(grupos) {
  for (const g of grupos) {
    const planItens = g.lista.filter(x => x.item.Planejar || x.item.Comprado);
    const compItens = g.lista.filter(x => x.item.Comprado);
    const concluido = planItens.length > 0 && compItens.length >= planItens.length;
    if (!concluido && !setoresPulados[g.setor]) {
      return g.setor;
    }
  }
  return null;
}

function renderizarSetores() {
  const container = document.getElementById("listaSetores");
  const grupos = obterGruposVisiveis();
  const setorProximo = descobrirProximoSetor(grupos);

  let html = "";
  for (let gi = 0; gi < grupos.length; gi++) {
    const g = grupos[gi];
    const planCount = g.lista.filter(x => x.item.Planejar || x.item.Comprado).length;
    const compCount = g.lista.filter(x => x.item.Comprado).length;
    const subSetor = g.lista.reduce((acc, x) => acc + (x.item.Comprado ? numVal(x.item.QtdReal) * numVal(x.item.PrecoRealUnit) : 0), 0);
    const concluido = planCount > 0 && compCount >= planCount;
    const pulado = !!setoresPulados[g.setor] && !concluido;
    const ehProx = g.setor === setorProximo;

    let cls = "setor";
    if (ehProx) cls += " proximo";
    else if (concluido) cls += " concluido";

    let badge = "";
    if (concluido) badge = `<span class="badge-ok">✅ ${compCount}/${planCount}</span>`;
    else if (ehProx) badge = `<span class="badge-prox">⚡ PRÓXIMO</span>`;
    else if (pulado) badge = `<span class="badge-skip">⏭️ FECHADO</span>`;

    const abertoAttr = setoresAbertos[g.setor] ? "open" : "";
    const setorEsc = encodeURIComponent(g.setor);

    let farmPagHtml = "";
    if (ehFarmacia(g.setor)) {
      const opts = estado.formasPagamento.map(p =>
        `<option value="${p}" ${(estado.fechamento.PagFarmacia || "Dinheiro") === p ? "selected" : ""}>${p}</option>`
      ).join("");
      farmPagHtml = `
        <div class="farm-pag-box">
          <label>💊 Forma de Pagamento da Farmácia:</label>
          <select onchange="atualizarPagFarmacia(this.value)">${opts}</select>
        </div>
      `;
    }

    let itensHtml = "";
    for (const entry of g.lista) {
      const i = entry.idx;
      const it = entry.item;
      const sub = it.Comprado ? numVal(it.QtdReal) * numVal(it.PrecoRealUnit) : 0;
      const marcas = [it.Marca1, it.Marca2].filter(Boolean).join(" • ");
      itensHtml += `
        <div class="item-card ${it.Comprado ? "comprado" : ""}">
          <div class="item-top">
            <button class="chk-btn" onclick="toggleComprado(${i}, '${setorEsc}')">${it.Comprado ? "✓" : ""}</button>
            <div class="item-info">
              <div class="item-nome">${it.Produto}</div>
              <div class="item-meta">${it.Codigo}${marcas ? " • " + marcas : ""} (${it.Unidade})</div>
            </div>
          </div>
          <div class="item-inputs">
            <div class="campo">
              <label>Qtd (${it.Unidade})</label>
              <input type="number" step="any" value="${it.QtdReal}" onfocus="limparZero(this)" onchange="editarItem(${i}, 'QtdReal', this.value)" />
            </div>
            <div class="campo">
              <label>Preço Unit. (R$)</label>
              <input type="number" step="any" value="${it.PrecoRealUnit}" onfocus="limparZero(this)" onchange="editarItem(${i}, 'PrecoRealUnit', this.value)" />
            </div>
            <div class="item-subtot" id="subItem_${i}">${fmtBRL(sub)}</div>
          </div>
          ${it.Planejar && !it.Comprado ? `<div class="item-actions"><button class="btn-mini" onclick="cancelarPlan(${i})">🚫 Cancelar Plan.</button></div>` : ""}
        </div>
      `;
    }

    html += `
      <details class="${cls}" data-setor="${setorEsc}" ${abertoAttr} ontoggle="onToggleSetor(this, '${setorEsc}')">
        <summary>
          <span>${g.setor} — (${compCount}/${planCount} • ${fmtBRL(subSetor)})</span>
          ${badge}
        </summary>
        <div class="setor-body">
          ${farmPagHtml}
          ${itensHtml}
          <button class="btn neutro" style="width:100%; margin-top:4px;" onclick="pularSetor('${setorEsc}')">⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte</button>
        </div>
      </details>
    `;
  }
  container.innerHTML = html;
  atualizarKPIs();
}

function onToggleSetor(el, setorEsc) {
  const setor = decodeURIComponent(setorEsc);
  const abriu = el.open;
  const estavaAberto = !!setoresAbertos[setor];
  setoresAbertos[setor] = abriu;

  if (abriu && !estavaAberto) {
    // Se abriu um setor mais à frente, marca anteriores incompletos como pulados
    const grupos = obterGruposVisiveis();
    const idxAtual = grupos.findIndex(g => g.setor === setor);
    let mudou = false;
    for (let k = 0; k < idxAtual; k++) {
      const sAnt = grupos[k].setor;
      if (!setoresPulados[sAnt]) {
        setoresPulados[sAnt] = true;
        setoresAbertos[sAnt] = false;
        mudou = true;
      }
    }
    if (setoresPulados[setor]) {
      delete setoresPulados[setor];
      mudou = true;
    }
    if (mudou) {
      salvarLocal();
      renderizarSetores();
    }
  } else if (!abriu && estavaAberto) {
    // Fechou manualmente o setor: passa ⚡ PRÓXIMO para o seguinte
    setoresPulados[setor] = true;
    salvarLocal();
    renderizarSetores();
  }
}

function pularSetor(setorEsc) {
  const setor = decodeURIComponent(setorEsc);
  setoresAbertos[setor] = false;
  setoresPulados[setor] = true;
  salvarLocal();
  renderizarSetores();
}

function toggleComprado(idx, setorEsc) {
  const it = estado.itens[idx];
  it.Comprado = !it.Comprado;
  const setor = decodeURIComponent(setorEsc);
  if (it.Comprado) {
    // Verifica se o setor ficou 100% concluído -> auto-fecha e avança foco!
    const doSetor = estado.itens.filter(x => x.Setor === setor && (x.Planejar || x.Comprado));
    const todosComp = doSetor.length > 0 && doSetor.every(x => x.Comprado);
    if (todosComp) {
      setoresAbertos[setor] = false;
      delete setoresPulados[setor];
    }
  }
  salvarLocal();
  renderizarSetores();
}

function editarItem(idx, campo, valor) {
  const it = estado.itens[idx];
  it[campo] = Math.max(0, numVal(valor));
  const sub = it.Comprado ? numVal(it.QtdReal) * numVal(it.PrecoRealUnit) : 0;
  const elSub = document.getElementById("subItem_" + idx);
  if (elSub) elSub.textContent = fmtBRL(sub);
  atualizarKPIs();
  salvarLocal();
}

function cancelarPlan(idx) {
  estado.itens[idx].Planejar = false;
  estado.itens[idx].Comprado = false;
  salvarLocal();
  renderizarSetores();
}

function adicionarExtra() {
  const nome = document.getElementById("extNome").value.trim();
  if (!nome) return;
  const setor = document.getElementById("extSetor").value;
  const marca = document.getElementById("extMarca").value.trim();
  const unid = document.getElementById("extUnid").value.trim() || "Unidade";
  const qtd = Math.max(0.001, numVal(document.getElementById("extQtd").value) || 1);
  const preco = Math.max(0, numVal(document.getElementById("extPreco").value));
  const cod = "EXTRA_" + Date.now();
  estado.itens.push({
    Codigo: cod, Setor: setor, Produto: nome, Marca1: marca, Marca2: "",
    Unidade: unid, QtdPadrao: qtd, Planejar: true, QtdPrev: qtd,
    PrecoPrevUnit: preco, Comprado: true, QtdReal: qtd, PrecoRealUnit: preco, Obs: "Extra Offline"
  });
  document.getElementById("extNome").value = "";
  document.getElementById("extMarca").value = "";
  document.getElementById("extQtd").value = "1";
  document.getElementById("extPreco").value = "0";
  document.getElementById("boxExtra").open = false;
  salvarLocal();
  renderizarSetores();
}

function definirFiltro(f) {
  filtroAtual = f;
  document.getElementById("btnFiltroPlan").className = "btn " + (f === "plan" ? "ativo" : "neutro");
  document.getElementById("btnFiltroTodos").className = "btn " + (f === "todos" ? "ativo" : "neutro");
  renderizarSetores();
}

function toggleTodosSetores(abrir) {
  const grupos = obterGruposVisiveis();
  for (const g of grupos) setoresAbertos[g.setor] = abrir;
  renderizarSetores();
}

function montarPayloadRetorno() {
  atualizarKPIs();
  return JSON.stringify({
    versao: estado.versao,
    mes: estado.mes,
    ano: estado.ano,
    periodo: estado.periodo,
    itens: estado.itens,
    fechamento: estado.fechamento
  }, null, 2);
}

function baixarRetornoJSON() {
  const conteudo = montarPayloadRetorno();
  const blob = new Blob([conteudo], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${estado.periodo} Compras Retorno.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  document.getElementById("statusMsg").textContent = "✅ Arquivo .json baixado com sucesso!";
}

function copiarRetornoTexto() {
  const conteudo = montarPayloadRetorno();
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(conteudo).then(() => {
      document.getElementById("statusMsg").textContent = "✅ Código de retorno copiado! Agora cole no app no Wi-Fi.";
    }).catch(() => fallbackCopiar(conteudo));
  } else {
    fallbackCopiar(conteudo);
  }
}

function fallbackCopiar(txt) {
  const ta = document.createElement("textarea");
  ta.value = txt;
  document.body.appendChild(ta);
  ta.select();
  document.execCommand("copy");
  document.body.removeChild(ta);
  document.getElementById("statusMsg").textContent = "✅ Código copiado para a área de transferência!";
}

function resetarMemoriaLocal() {
  const btn = document.getElementById("btnReset");
  if (!confirmResetArmado) {
    confirmResetArmado = true;
    btn.textContent = "⚠️ Toque novamente para confirmar a restauração";
    setTimeout(() => {
      confirmResetArmado = false;
      btn.textContent = "🔄 Restaurar Dados Originais do Arquivo";
    }, 5000);
    return;
  }
  confirmResetArmado = false;
  localStorage.removeItem(STORAGE_KEY);
  estado = clonar(DADOS_BASE);
  setoresPulados = {};
  setoresAbertos = {};
  preencherFechamentoInputs();
  renderizarSetores();
  btn.textContent = "🔄 Restaurar Dados Originais do Arquivo";
  document.getElementById("statusMsg").textContent = "🔄 Memória restaurada aos dados originais do arquivo.";
}

carregarEstado();
popularSelectsFixos();
preencherFechamentoInputs();
renderizarSetores();
</script>
</body>
</html>
"""
    return (
        template.replace("__PERIODO__", periodo_txt)
        .replace("__VERSAO__", VERSAO_APP)
        .replace("__LOGO_HTML__", logo_html)
        .replace("__DADOS_JSON__", dados_iniciais_json)
    )


def processar_retorno_offline(
    sh: gspread.Spreadsheet,
    df_cat: pd.DataFrame,
    df_mes: pd.DataFrame,
    payload: Dict[str, Any],
    mes: int,
    ano: int,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Aplica retorno offline (.json ou texto) preservando PrecoPrevUnit e convertendo extras em códigos limpos."""
    df_m = df_mes.copy()
    df_c = df_cat.copy()
    itens_ret = payload.get("itens", [])
    fech_ret = payload.get("fechamento", {})

    mapa_idx = {str(r["Codigo"]).strip(): idx for idx, r in df_m.iterrows()}
    cods_todos = list(df_c["Codigo"].astype(str)) + list(df_m["Codigo"].astype(str))
    precos_atualizados: Dict[str, float] = {}
    novos_cat = []
    novos_mes = []

    for it in itens_ret:
        cod = str(it.get("Codigo", "")).strip()
        comp = bool(it.get("Comprado", False))
        plan = bool(it.get("Planejar", False))
        qtd_real = round(max(parse_float(it.get("QtdReal", 0.0), 0.0), 0.0), 3)
        preco_real = round(max(parse_float(it.get("PrecoRealUnit", 0.0), 0.0), 0.0), 2)

        if cod in mapa_idx:
            idx = mapa_idx[cod]
            df_m.at[idx, "Planejar"] = plan
            df_m.at[idx, "Comprado"] = comp
            df_m.at[idx, "QtdReal"] = qtd_real
            if preco_real > 0:
                df_m.at[idx, "PrecoRealUnit"] = preco_real
                precos_atualizados[cod] = preco_real
        elif cod.startswith("EXTRA_") or cod.startswith("#AV"):
            setor_it = normalizar_nome_setor(it.get("Setor", SETORES_ORDEM[-1]))
            novo_cod = gerar_proximo_codigo_limpo(cods_todos, setor_it)
            cods_todos.append(novo_cod)
            prod = str(it.get("Produto", "Item Extra")).strip()
            m1 = str(it.get("Marca1", "")).strip()
            m2 = str(it.get("Marca2", "")).strip()
            unid = str(it.get("Unidade", "Unidade")).strip() or "Unidade"
            novos_cat.append(
                {
                    "Codigo": novo_cod,
                    "Setor": setor_it,
                    "Produto": prod,
                    "Marca1": m1,
                    "Marca2": m2,
                    "Unidade": unid,
                    "QtdPadrao": max(qtd_real, 1.0),
                    "UltimoPreco": preco_real,
                    "Obs": "",
                }
            )
            novos_mes.append(
                {
                    "Codigo": novo_cod,
                    "Setor": setor_it,
                    "Produto": prod,
                    "Marca1": m1,
                    "Marca2": m2,
                    "Unidade": unid,
                    "QtdPadrao": max(qtd_real, 1.0),
                    "Planejar": True,
                    "QtdPrev": qtd_real,
                    "PrecoPrevUnit": preco_real,
                    "SubtotalPrev": round(qtd_real * preco_real, 2),
                    "Comprado": comp,
                    "QtdReal": qtd_real,
                    "PrecoRealUnit": preco_real,
                    "SubtotalReal": round(qtd_real * preco_real, 2) if comp else 0.0,
                    "Obs": "Extra Offline",
                }
            )
            if preco_real > 0:
                precos_atualizados[novo_cod] = preco_real

    if novos_cat:
        df_c = normalizar_df_catalogo(pd.concat([df_c, pd.DataFrame(novos_cat)], ignore_index=True))
        salvar_catalogo(sh, df_c)
    if novos_mes:
        df_m = pd.concat([df_m, pd.DataFrame(novos_mes)], ignore_index=True)

    df_m = recalcular_subtotais_mes(df_m)
    salvar_mes(sh, df_m, mes, ano)
    df_c = atualizar_catalogo_e_proximo_mes(sh, df_c, precos_atualizados, mes, ano)

    fech_base = fechamento_padrao(mes, ano)
    for k in fech_base.keys():
        if k in fech_ret:
            if isinstance(fech_base[k], float):
                fech_base[k] = round(parse_float(fech_ret[k], fech_base[k]), 2)
            else:
                fech_base[k] = str(fech_ret[k]).strip() or fech_base[k]
    fech_salvo = salvar_fechamento_mes(sh, df_m, fech_base, mes, ano)
    return df_c, df_m, fech_salvo


# ==============================================================================
# 7. INICIALIZAÇÃO DO PERÍODO ATIVO E BARRA LATERAL
# ==============================================================================
injetar_css_amoled()

mem_global = obter_memoria_periodo_global()

# Resolve Mês/Ano inicial: query_params > session_state > memória global do servidor
veio_da_url = False
if "mes_ativo" not in st.session_state or "ano_ativo" not in st.session_state:
    qp_mes = None
    qp_ano = None
    try:
        if "mes" in st.query_params:
            qp_mes = int(st.query_params["mes"])
        if "ano" in st.query_params:
            qp_ano = int(st.query_params["ano"])
    except Exception:
        pass
    if qp_mes and 1 <= qp_mes <= 12 and qp_ano and 2024 <= qp_ano <= 2035:
        st.session_state["mes_ativo"] = qp_mes
        st.session_state["ano_ativo"] = qp_ano
        mem_global["mes"] = qp_mes
        mem_global["ano"] = qp_ano
        mem_global["definido"] = True
        veio_da_url = True
    else:
        st.session_state["mes_ativo"] = mem_global["mes"]
        st.session_state["ano_ativo"] = mem_global["ano"]
else:
    veio_da_url = ("mes" in st.query_params and "ano" in st.query_params)

mes_int = int(st.session_state["mes_ativo"])
ano_int = int(st.session_state["ano_ativo"])
periodo_confirmado = bool(veio_da_url or mem_global.get("definido", False) or st.session_state.get("_periodo_confirmado", False))

# Só grava na URL depois que o período estiver confirmado (evita travar em 12/2026 antes de ler o localStorage)
if periodo_confirmado:
    try:
        if str(st.query_params.get("mes", "")) != str(mes_int) or str(st.query_params.get("ano", "")) != str(ano_int):
            st.query_params["mes"] = str(mes_int)
            st.query_params["ano"] = str(ano_int)
    except Exception:
        pass

PAGINAS = [
    "1. 📝 Planejamento (Casa)",
    "2. ✅ Compras (Mercado)",
    "3. ⚠️ O que Faltou Comprar",
    "4. 💲 Tabela de Preços do Mês",
    "5. 📊 Relatório / Histórico",
    "6. 🗂️ Cadastro de Produtos",
]


def _ao_mudar_pagina():
    st.session_state["_recolher_sidebar_nonce"] = time.time_ns()


with st.sidebar:
    st.markdown("## 🛒 Compras")
    st.caption(f"Versão {VERSAO_APP} • Horário BRT (UTC-3)")
    st.divider()

    st.markdown("### 📅 Mês/Ano Ativo")
    st.caption(f"Período aberto: **{mes_int:02d}/{ano_int}**")

    data_ref_cal = date(ano_int, mes_int, 1)
    data_escolhida = st.date_input(
        "Selecione no calendário:",
        value=data_ref_cal,
        min_value=date(2025, 1, 1),
        max_value=date(2030, 12, 31),
        format="DD/MM/YYYY",
        key="cal_periodo_sidebar",
    )
    if st.button("✅ Aplicar Mês/Ano", type="primary", use_container_width=True):
        novo_m = int(data_escolhida.month)
        novo_a = int(data_escolhida.year)
        st.session_state["mes_ativo"] = novo_m
        st.session_state["ano_ativo"] = novo_a
        st.session_state["_periodo_confirmado"] = True
        mem_global["mes"] = novo_m
        mem_global["ano"] = novo_a
        mem_global["definido"] = True
        try:
            st.query_params["mes"] = str(novo_m)
            st.query_params["ano"] = str(novo_a)
        except Exception:
            pass
        st.session_state.pop("dados_mes_cache", None)
        st.session_state["_recolher_sidebar_nonce"] = time.time_ns()
        st.rerun()

    st.divider()
    pagina = st.radio(
        "Navegação:",
        PAGINAS,
        key="nav_pagina_ativa",
        on_change=_ao_mudar_pagina,
    )

    st.divider()
    if st.button("🔄 Recarregar Planilha", use_container_width=True):
        st.session_state.pop("dados_mes_cache", None)
        st.session_state.pop("_logo_b64_ok", None)
        for k_w in list(st.session_state.keys()):
            if k_w.startswith(("pl_", "cp_", "fc_")):
                st.session_state.pop(k_w, None)
        st.session_state["_recolher_sidebar_nonce"] = time.time_ns()
        st.rerun()

# Executa scripts auxiliares invisíveis (recolher sidebar mobile + salvar/restaurar período no localStorage)
disparar_recolher_sidebar_mobile()
sincronizar_periodo_localstorage(
    mes_int,
    ano_int,
    salvar=periodo_confirmado,
    tentar_restaurar=(not periodo_confirmado),
)

# Renderiza o Logo By Tiko centralizado no topo de todas as páginas
renderizar_logo_topo()

# Exibe mensagem global de confirmação se houver
if st.session_state.get("msg_global"):
    tipo_msg, texto_msg = st.session_state.pop("msg_global")
    if tipo_msg == "success":
        st.success(texto_msg)
    elif tipo_msg == "warning":
        st.warning(texto_msg)
    else:
        st.info(texto_msg)

# ==============================================================================
# 8. CARREGAMENTO DOS DADOS DO PERÍODO ATIVO (COM CACHE DE SESSÃO)
# ==============================================================================
chave_cache = f"{ano_int}_{mes_int:02d}"
cache_atual = st.session_state.get("dados_mes_cache")

if not cache_atual or cache_atual.get("chave") != chave_cache:
    with st.spinner(f"Conectando ao Google Drive ({mes_int:02d}/{ano_int})..."):
        try:
            sh_ativo = abrir_planilha_ano(ano_int, criar_se_nao_existir=True)
            df_cat_car, df_mes_car = carregar_dados_mes(sh_ativo, mes_int, ano_int)
            fech_car = calcular_totais_fechamento(df_mes_car, carregar_fechamento_mes(sh_ativo, mes_int, ano_int))
            st.session_state["dados_mes_cache"] = {
                "chave": chave_cache,
                "sh": sh_ativo,
                "df_cat": df_cat_car,
                "df_mes": df_mes_car,
                "fech": fech_car,
            }
        except Exception as err:
            st.error(f"Erro ao conectar ao Google Drive / Sheets para {mes_int:02d} {ano_int}: {err}")
            st.stop()

dados_sessao = st.session_state["dados_mes_cache"]
sh: gspread.Spreadsheet = dados_sessao["sh"]
df_cat: pd.DataFrame = dados_sessao["df_cat"]
df_mes: pd.DataFrame = dados_sessao["df_mes"]
fech_atual: Dict[str, Any] = dados_sessao["fech"]
periodo_label = chave_mes_ano(mes_int, ano_int)


def renderizar_gaveta_offline(chave_prefixo: str):
    """Renderiza a gaveta unificada do Modo Offline (baixar HTML + sincronizar retorno)."""
    with st.expander("📴 Modo Offline (Usar no Mercado sem Internet e Sincronizar no Wi-Fi)", expanded=False):
        aba_baixar, aba_subir = st.tabs(["📲 1. Antes de Sair (Baixar HTML)", "📤 2. Na Volta no Wi-Fi (Sincronizar)"])
        with aba_baixar:
            st.caption("Baixe o arquivo abaixo no celular e abra com o **Google Chrome** dentro do mercado.")
            html_bytes = gerar_html_offline(df_mes, fech_atual, mes_int, ano_int).encode("utf-8")
            st.download_button(
                label=f"📲 Baixar Aplicativo Offline ({periodo_label} Compras.html)",
                data=html_bytes,
                file_name=f"{periodo_label} Compras.html",
                mime="text/html",
                type="primary",
                use_container_width=True,
                key=f"{chave_prefixo}_dl_html",
            )
        with aba_subir:
            st.caption("Envie o arquivo `.json` baixado do celular **OU** cole o código copiado pelo botão laranja.")
            arq_json = st.file_uploader(
                "Enviar arquivo .json de retorno:",
                type=["json"],
                key=f"{chave_prefixo}_up_json",
            )
            txt_json = st.text_area(
                "Ou cole aqui o código de retorno copiado:",
                height=110,
                key=f"{chave_prefixo}_txt_json",
            )
            if st.button("🚀 Sincronizar Compra Offline com a Planilha", type="primary", use_container_width=True, key=f"{chave_prefixo}_sync_btn"):
                raw_txt = ""
                if arq_json is not None:
                    raw_txt = arq_json.read().decode("utf-8")
                elif txt_json.strip():
                    raw_txt = txt_json.strip()
                if not raw_txt:
                    st.warning("Envie o arquivo `.json` ou cole o código de retorno primeiro.")
                else:
                    try:
                        payload = json.loads(raw_txt)
                        with st.spinner("Sincronizando compra offline no Google Drive..."):
                            novo_cat, novo_mes, novo_fech = processar_retorno_offline(
                                sh, df_cat, df_mes, payload, mes_int, ano_int
                            )
                            st.session_state["dados_mes_cache"]["df_cat"] = novo_cat
                            st.session_state["dados_mes_cache"]["df_mes"] = novo_mes
                            st.session_state["dados_mes_cache"]["fech"] = novo_fech
                            st.session_state["msg_global"] = ("success", f"✅ Compra offline de {periodo_label} sincronizada com sucesso!")
                            st.rerun()
                    except Exception as e_sync:
                        st.error(f"Erro ao sincronizar retorno offline: {e_sync}")


# ==============================================================================
# 9. GUIA 1 — PLANEJAMENTO (CASA)
# ==============================================================================
if pagina == PAGINAS[0]:
    st.markdown(f"## 📝 Planejamento em Casa — `{periodo_label}`")

    fech_calc = calcular_totais_fechamento(df_mes, fech_atual)
    qtd_marcados = int(df_mes["Planejar"].sum())
    c1, c2, c3 = st.columns(3)
    c1.metric("🛒 Mercado Previsto", fmt_brl(fech_calc["TotalMercadoPrev"]))
    c2.metric("💊 Farmácia Prevista", fmt_brl(fech_calc["TotalFarmaciaPrev"]))
    c3.metric("🔵 Itens Marcados", f"{qtd_marcados} itens")

    renderizar_gaveta_offline("plan")

    with st.expander("💵 Planejamento de Caixa (Opcional)", expanded=False):
        col_pc1, col_pc2 = st.columns(2)
        dt_prev = col_pc1.text_input("📅 Data Prevista da Compra:", value=fech_atual.get("DataCompra", ""), key=f"pl_dt_{chave_cache}")
        din_prev = col_pc2.number_input("💵 Dinheiro a levar (R$):", min_value=0.0, value=float(fech_atual.get("DinheiroMercado", 0.0)), step=10.0, format="%.2f", key=f"pl_din_{chave_cache}")
        pag_farm_prev = st.selectbox(
            "💊 Pagamento Previsto da Farmácia:",
            FORMAS_PAGAMENTO,
            index=FORMAS_PAGAMENTO.index(fech_atual.get("PagFarmacia", "Dinheiro")) if fech_atual.get("PagFarmacia") in FORMAS_PAGAMENTO else 0,
            key=f"pl_pfarm_{chave_cache}",
        )
        if st.button("💾 Salvar Planejamento de Caixa", use_container_width=True):
            fech_atual["DataCompra"] = dt_prev.strip() or fech_atual["DataCompra"]
            fech_atual["DinheiroMercado"] = round(float(din_prev), 2)
            fech_atual["PagFarmacia"] = pag_farm_prev
            try:
                fech_salvo = salvar_fechamento_mes(sh, df_mes, fech_atual, mes_int, ano_int)
                st.session_state["dados_mes_cache"]["fech"] = fech_salvo
                st.session_state["msg_global"] = ("success", "✅ Planejamento de caixa salvo!")
                st.rerun()
            except Exception as e:
                st.error(f"Erro ao salvar planejamento de caixa: {e}")

    st.caption("Marque em azul (🔵 Comprar) o que precisa repor na despensa e ajuste as quantidades.")

    exp_key_plan = f"plan_expandir_{chave_cache}"
    if exp_key_plan not in st.session_state:
        st.session_state[exp_key_plan] = False

    b_ab, b_fc = st.columns(2)
    if b_ab.button("📂 Abrir Todos os Setores", use_container_width=True, key="plan_btn_abrir"):
        st.session_state[exp_key_plan] = True
        st.rerun()
    if b_fc.button("📁 Fechar Todos os Setores", use_container_width=True, key="plan_btn_fechar"):
        st.session_state[exp_key_plan] = False
        st.rerun()

    # Callback de troca automática inteligente (Shampoo/Kit, Sabonete Pack/Unid, Papel Higiênico)
    def _ao_marcar_plan(cod_clicado: str):
        k_chk = f"pl_chk_{chave_cache}_{cod_clicado}"
        if not st.session_state.get(k_chk, False):
            return
        for grp_a, grp_b in GRUPOS_EXCLUSAO_MUTUA:
            if cod_clicado in grp_a:
                for outro in grp_b:
                    ko = f"pl_chk_{chave_cache}_{outro}"
                    if ko in st.session_state:
                        st.session_state[ko] = False
            elif cod_clicado in grp_b:
                for outro in grp_a:
                    ko = f"pl_chk_{chave_cache}_{outro}"
                    if ko in st.session_state:
                        st.session_state[ko] = False

    df_edit_plan = df_mes.copy()
    setores_presentes = sorted(df_edit_plan["Setor"].unique(), key=ordem_setor)

    for setor in setores_presentes:
        sub_df = df_edit_plan[df_edit_plan["Setor"] == setor]
        marc_s = int(sub_df["Planejar"].sum())
        tot_s = round(float(sub_df["SubtotalPrev"].sum()), 2)
        titulo_exp = f"{setor} — ({marc_s} marcados • {fmt_brl(tot_s)})"

        with st.expander(titulo_exp, expanded=bool(st.session_state[exp_key_plan])):
            for idx, r in sub_df.iterrows():
                cod = str(r["Codigo"])
                pesavel = eh_unidade_pesavel(r["Unidade"])
                col_chk, col_info, col_qtd, col_prc = st.columns([0.9, 3.6, 1.9, 1.9])

                with col_chk:
                    marcado = st.checkbox(
                        "🔵",
                        value=bool(r["Planejar"]),
                        key=f"pl_chk_{chave_cache}_{cod}",
                        on_change=_ao_marcar_plan,
                        args=(cod,),
                        label_visibility="visible",
                    )
                with col_info:
                    marcas_txt = " • ".join([m for m in [r["Marca1"], r["Marca2"]] if m])
                    st.markdown(
                        f'<div class="item-titulo">{r["Produto"]}</div>'
                        f'<div class="item-sub">{cod}{(" • " + marcas_txt) if marcas_txt else ""} ({r["Unidade"]})</div>',
                        unsafe_allow_html=True,
                    )
                with col_qtd:
                    if pesavel:
                        qtd_v = st.number_input(
                            "Qtd",
                            min_value=0.0,
                            value=float(r["QtdPrev"]),
                            step=0.05,
                            format="%.3f",
                            key=f"pl_qtd_{chave_cache}_{cod}",
                            label_visibility="collapsed",
                        )
                    else:
                        qtd_v = st.number_input(
                            "Qtd",
                            min_value=0,
                            value=int(round(float(r["QtdPrev"]))),
                            step=1,
                            key=f"pl_qtd_{chave_cache}_{cod}",
                            label_visibility="collapsed",
                        )
                with col_prc:
                    prc_v = st.number_input(
                        "Preço",
                        min_value=0.0,
                        value=float(r["PrecoPrevUnit"]),
                        step=0.01,
                        format="%.2f",
                        key=f"pl_prc_{chave_cache}_{cod}",
                        label_visibility="collapsed",
                    )

                df_edit_plan.at[idx, "Planejar"] = bool(marcado)
                df_edit_plan.at[idx, "QtdPrev"] = round(float(qtd_v), 3)
                df_edit_plan.at[idx, "PrecoPrevUnit"] = round(float(prc_v), 2)
                if not bool(r["Comprado"]):
                    df_edit_plan.at[idx, "QtdReal"] = round(float(qtd_v), 3)
                    df_edit_plan.at[idx, "PrecoRealUnit"] = round(float(prc_v), 2)

    st.divider()
    if st.button("💾 Salvar Planejamento do Mês", type="primary", use_container_width=True):
        try:
            with st.spinner("Salvando planejamento no Google Drive..."):
                df_final = recalcular_subtotais_mes(df_edit_plan)
                salvar_mes(sh, df_final, mes_int, ano_int)
                precos_novos = {
                    str(r["Codigo"]): float(r["PrecoPrevUnit"])
                    for _, r in df_final.iterrows()
                    if float(r["PrecoPrevUnit"]) > 0
                }
                novo_cat = atualizar_catalogo_e_proximo_mes(sh, df_cat, precos_novos, mes_int, ano_int)
                novo_fech = salvar_fechamento_mes(sh, df_final, fech_atual, mes_int, ano_int)
                st.session_state["dados_mes_cache"]["df_cat"] = novo_cat
                st.session_state["dados_mes_cache"]["df_mes"] = df_final
                st.session_state["dados_mes_cache"]["fech"] = novo_fech
                st.session_state["msg_global"] = ("success", f"✅ Planejamento de {periodo_label} salvo no Google Drive!")
                st.rerun()
        except Exception as e:
            st.error(f"Erro ao salvar planejamento: {e}")


# ==============================================================================
# 10. GUIA 2 — COMPRAS (MERCADO)
# ==============================================================================
elif pagina == PAGINAS[1]:
    st.markdown(f"## ✅ Compras (Mercado) — `{periodo_label}`")

    # Estado local de controle de setores abertos/pulados na sessão
    k_abertos = f"comp_abertos_{chave_cache}"
    k_pulados = f"comp_pulados_{chave_cache}"
    if k_abertos not in st.session_state:
        st.session_state[k_abertos] = {}
    if k_pulados not in st.session_state:
        st.session_state[k_pulados] = set()

    # Monta visualização viva aplicando valores atuais dos widgets da sessão
    df_vivo = df_mes.copy()
    for idx, r in df_vivo.iterrows():
        cod = str(r["Codigo"])
        kc = f"cp_chk_{chave_cache}_{cod}"
        kq = f"cp_qtd_{chave_cache}_{cod}"
        kp = f"cp_prc_{chave_cache}_{cod}"
        if kc in st.session_state:
            df_vivo.at[idx, "Comprado"] = bool(st.session_state[kc])
        if kq in st.session_state:
            df_vivo.at[idx, "QtdReal"] = round(float(st.session_state[kq]), 3)
        if kp in st.session_state:
            df_vivo.at[idx, "PrecoRealUnit"] = round(float(st.session_state[kp]), 2)
    df_vivo = recalcular_subtotais_mes(df_vivo)

    fech_vivo = dict(fech_atual)
    mapa_w_fech = {
        "DataCompra": f"fc_dt_{chave_cache}",
        "DescontoClube": f"fc_clube_{chave_cache}",
        "DinheiroMercado": f"fc_din_{chave_cache}",
        "PagFarmacia": f"fc_pfarm_{chave_cache}",
        "BradescoDeb": f"fc_bdeb_{chave_cache}",
        "BradescoCred": f"fc_bcred_{chave_cache}",
        "MPDeb": f"fc_mpdeb_{chave_cache}",
        "MPCred": f"fc_mpcred_{chave_cache}",
        "NubankDeb": f"fc_ndeb_{chave_cache}",
        "NubankCred": f"fc_ncred_{chave_cache}",
        "PagTranspIda": f"fc_pida_{chave_cache}",
        "TranspIda": f"fc_tida_{chave_cache}",
        "PagTranspVolta": f"fc_pvolta_{chave_cache}",
        "TranspVolta": f"fc_tvolta_{chave_cache}",
    }
    for campo_f, kw in mapa_w_fech.items():
        if kw in st.session_state:
            fech_vivo[campo_f] = st.session_state[kw]
    fech_vivo = calcular_totais_fechamento(df_vivo, fech_vivo)

    tot_plan_m = int((df_vivo["Planejar"] | df_vivo["Comprado"]).sum())
    tot_comp_m = int(df_vivo["Comprado"].sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("🛒 Mercado Líquido", fmt_brl(fech_vivo["TotalMercadoRealLiq"]))
    m2.metric("💊 Farmácia Real", fmt_brl(fech_vivo["TotalFarmaciaReal"]))
    m3.metric("✅ Comprados", f"{tot_comp_m}/{tot_plan_m}")

    def persistir_compras():
        try:
            with st.spinner("Salvando compras e fechamento no Google Drive..."):
                salvar_mes(sh, df_vivo, mes_int, ano_int)
                precos_novos = {
                    str(r["Codigo"]): float(r["PrecoRealUnit"])
                    for _, r in df_vivo.iterrows()
                    if float(r["PrecoRealUnit"]) > 0
                }
                novo_cat = atualizar_catalogo_e_proximo_mes(sh, df_cat, precos_novos, mes_int, ano_int)
                novo_fech = salvar_fechamento_mes(sh, df_vivo, fech_vivo, mes_int, ano_int)
                st.session_state["dados_mes_cache"]["df_cat"] = novo_cat
                st.session_state["dados_mes_cache"]["df_mes"] = df_vivo
                st.session_state["dados_mes_cache"]["fech"] = novo_fech
                st.session_state["msg_global"] = ("success", f"✅ Compras e fechamento de {periodo_label} salvos no Google Drive!")
                st.rerun()
        except Exception as e_save:
            st.error(f"Erro ao salvar no Google Drive: {e_save}")

    if st.button("💾 Salvar Agora no Google Drive", type="primary", use_container_width=True, key="btn_salvar_topo_comp"):
        persistir_compras()

    renderizar_gaveta_offline("comp")

    filtro_comp = st.radio(
        "Visualizar:",
        ["🎯 Só Planejados", "📋 Todos os Itens"],
        horizontal=True,
        key=f"comp_filtro_{chave_cache}",
    )

    df_vis = df_vivo[df_vivo["Planejar"] | df_vivo["Comprado"]].copy() if filtro_comp == "🎯 Só Planejados" else df_vivo.copy()
    setores_vis = sorted(df_vis["Setor"].unique(), key=ordem_setor)

    c_ab2, c_fc2 = st.columns(2)
    if c_ab2.button("📂 Abrir Todos os Setores", use_container_width=True, key="comp_btn_abrir"):
        st.session_state[k_abertos] = {s: True for s in setores_vis}
        st.rerun()
    if c_fc2.button("📁 Fechar Todos os Setores", use_container_width=True, key="comp_btn_fechar"):
        st.session_state[k_abertos] = {s: False for s in setores_vis}
        st.rerun()

    # Descobre o próximo setor da vez (primeiro não concluído e não pulado)
    setor_proximo = None
    for s in setores_vis:
        sub_s = df_vis[df_vis["Setor"] == s]
        qtd_p = int((sub_s["Planejar"] | sub_s["Comprado"]).sum())
        qtd_c = int(sub_s["Comprado"].sum())
        concluido_s = qtd_p > 0 and qtd_c >= qtd_p
        if not concluido_s and s not in st.session_state[k_pulados]:
            setor_proximo = s
            break

    def _ao_interagir_item_setor(setor_atual: str):
        # Ao interagir em um setor, marca setores anteriores como pulados e verifica auto-fechamento
        if setor_atual in setores_vis:
            idx_s = setores_vis.index(setor_atual)
            for s_ant in setores_vis[:idx_s]:
                st.session_state[k_pulados].add(s_ant)
                st.session_state[k_abertos][s_ant] = False
        st.session_state[k_pulados].discard(setor_atual)

        # Verifica se todos os itens planejados deste setor já estão marcados como comprados
        sub_atual = df_vis[df_vis["Setor"] == setor_atual]
        planejados_cods = [
            str(r["Codigo"]) for _, r in sub_atual.iterrows() if bool(r["Planejar"]) or bool(st.session_state.get(f"cp_chk_{chave_cache}_{r['Codigo']}", r["Comprado"]))
        ]
        if planejados_cods and all(bool(st.session_state.get(f"cp_chk_{chave_cache}_{c}", False)) for c in planejados_cods):
            st.session_state[k_abertos][setor_atual] = False
        else:
            st.session_state[k_abertos][setor_atual] = True

    def _pular_setor_click(setor_atual: str):
        st.session_state[k_pulados].add(setor_atual)
        st.session_state[k_abertos][setor_atual] = False

    # Renderização dos setores da compra
    for setor in setores_vis:
        sub_df = df_vis[df_vis["Setor"] == setor]
        qtd_p = int((sub_df["Planejar"] | sub_df["Comprado"]).sum())
        qtd_c = int(sub_df["Comprado"].sum())
        tot_s = round(float(sub_df["SubtotalReal"].sum()), 2)
        concluido = qtd_p > 0 and qtd_c >= qtd_p

        if concluido:
            tag = " ✅"
        elif setor == setor_proximo:
            tag = "  ⚡ PRÓXIMO"
        elif setor in st.session_state[k_pulados]:
            tag = " ⏭️"
        else:
            tag = ""

        titulo_s = f"{setor} — ({qtd_c}/{qtd_p} comprados • {fmt_brl(tot_s)}){tag}"
        aberto_agora = bool(st.session_state[k_abertos].get(setor, False))

        with st.expander(titulo_s, expanded=aberto_agora):
            if eh_farmacia(setor):
                pag_atual_f = fech_vivo.get("PagFarmacia", "Dinheiro")
                idx_pf = FORMAS_PAGAMENTO.index(pag_atual_f) if pag_atual_f in FORMAS_PAGAMENTO else 0
                st.selectbox(
                    "💊 Forma de Pagamento da Farmácia:",
                    FORMAS_PAGAMENTO,
                    index=idx_pf,
                    key=f"fc_pfarm_{chave_cache}",
                )

            st.button(
                "⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte",
                key=f"btn_skip_top_{chave_cache}_{setor}",
                use_container_width=True,
                on_click=_pular_setor_click,
                args=(setor,),
            )

            for idx, r in sub_df.iterrows():
                cod = str(r["Codigo"])
                pesavel = eh_unidade_pesavel(r["Unidade"])
                col_c, col_i, col_q, col_p = st.columns([0.9, 3.6, 1.9, 1.9])

                with col_c:
                    st.checkbox(
                        "✅",
                        value=bool(r["Comprado"]),
                        key=f"cp_chk_{chave_cache}_{cod}",
                        on_change=_ao_interagir_item_setor,
                        args=(setor,),
                    )
                with col_i:
                    marcas_txt = " • ".join([m for m in [r["Marca1"], r["Marca2"]] if m])
                    sub_txt = f" • {fmt_brl(r['SubtotalReal'])}" if bool(r["Comprado"]) else ""
                    st.markdown(
                        f'<div class="item-titulo">{r["Produto"]}</div>'
                        f'<div class="item-sub">{cod}{(" • " + marcas_txt) if marcas_txt else ""} ({r["Unidade"]}){sub_txt}</div>',
                        unsafe_allow_html=True,
                    )
                with col_q:
                    if pesavel:
                        st.number_input(
                            "Qtd Real",
                            min_value=0.0,
                            value=float(r["QtdReal"]),
                            step=0.001,
                            format="%.3f",
                            key=f"cp_qtd_{chave_cache}_{cod}",
                            on_change=_ao_interagir_item_setor,
                            args=(setor,),
                            label_visibility="collapsed",
                        )
                    else:
                        st.number_input(
                            "Qtd Real",
                            min_value=0,
                            value=int(round(float(r["QtdReal"]))),
                            step=1,
                            key=f"cp_qtd_{chave_cache}_{cod}",
                            on_change=_ao_interagir_item_setor,
                            args=(setor,),
                            label_visibility="collapsed",
                        )
                with col_p:
                    st.number_input(
                        "Preço Real",
                        min_value=0.0,
                        value=float(r["PrecoRealUnit"]),
                        step=0.01,
                        format="%.2f",
                        key=f"cp_prc_{chave_cache}_{cod}",
                        on_change=_ao_interagir_item_setor,
                        args=(setor,),
                        label_visibility="collapsed",
                    )

            st.button(
                "⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte",
                key=f"btn_skip_bot_{chave_cache}_{setor}",
                use_container_width=True,
                on_click=_pular_setor_click,
                args=(setor,),
            )

    # Adicionar item extra na hora
    with st.expander("➕ Adicionar Item Extra na Hora", expanded=False):
        ce1, ce2 = st.columns(2)
        ex_nome = ce1.text_input("Nome do Produto:", key=f"ex_nome_{chave_cache}")
        ex_marca = ce2.text_input("Marca / Detalhe:", key=f"ex_marca_{chave_cache}")
        ce3, ce4 = st.columns(2)
        ex_setor = ce3.selectbox("Setor:", SETORES_ORDEM, index=len(SETORES_ORDEM) - 1, key=f"ex_setor_{chave_cache}")
        ex_unid = ce4.text_input("Unidade:", value="Unidade", key=f"ex_unid_{chave_cache}")
        ce5, ce6 = st.columns(2)
        ex_qtd = ce5.number_input("Quantidade:", min_value=0.001, value=1.0, step=0.001, format="%.3f", key=f"ex_qtd_{chave_cache}")
        ex_prc = ce6.number_input("Preço Unitário (R$):", min_value=0.0, value=0.0, step=0.01, format="%.2f", key=f"ex_prc_{chave_cache}")
        if st.button("➕ Adicionar Item Extra e Salvar", use_container_width=True):
            if not ex_nome.strip():
                st.warning("Informe o nome do produto.")
            else:
                try:
                    cods_all = list(df_cat["Codigo"].astype(str)) + list(df_vivo["Codigo"].astype(str))
                    novo_cod = gerar_proximo_codigo_limpo(cods_all, ex_setor)
                    nova_linha_cat = pd.DataFrame([{
                        "Codigo": novo_cod, "Setor": ex_setor, "Produto": ex_nome.strip(),
                        "Marca1": ex_marca.strip(), "Marca2": "", "Unidade": ex_unid.strip() or "Unidade",
                        "QtdPadrao": round(float(ex_qtd), 3), "UltimoPreco": round(float(ex_prc), 2), "Obs": "",
                    }])
                    nova_linha_mes = pd.DataFrame([{
                        "Codigo": novo_cod, "Setor": ex_setor, "Produto": ex_nome.strip(),
                        "Marca1": ex_marca.strip(), "Marca2": "", "Unidade": ex_unid.strip() or "Unidade",
                        "QtdPadrao": round(float(ex_qtd), 3), "Planejar": True,
                        "QtdPrev": round(float(ex_qtd), 3), "PrecoPrevUnit": round(float(ex_prc), 2),
                        "SubtotalPrev": round(float(ex_qtd) * float(ex_prc), 2),
                        "Comprado": True, "QtdReal": round(float(ex_qtd), 3),
                        "PrecoRealUnit": round(float(ex_prc), 2),
                        "SubtotalReal": round(float(ex_qtd) * float(ex_prc), 2), "Obs": "Extra",
                    }])
                    novo_cat = normalizar_df_catalogo(pd.concat([df_cat, nova_linha_cat], ignore_index=True))
                    novo_mes = recalcular_subtotais_mes(pd.concat([df_vivo, nova_linha_mes], ignore_index=True))
                    salvar_catalogo(sh, novo_cat)
                    salvar_mes(sh, novo_mes, mes_int, ano_int)
                    st.session_state["dados_mes_cache"]["df_cat"] = novo_cat
                    st.session_state["dados_mes_cache"]["df_mes"] = novo_mes
                    st.session_state["msg_global"] = ("success", f"✅ Item {novo_cod} ({ex_nome.strip()}) adicionado!")
                    st.rerun()
                except Exception as e_ext:
                    st.error(f"Erro ao adicionar extra: {e_ext}")

    # Fechamento do Caixa & Transporte
    st.divider()
    st.markdown("### 🧾 Fechamento do Caixa & Transporte")

    f1, f2 = st.columns(2)
    f1.text_input("📅 Data da Compra:", value=fech_vivo["DataCompra"], key=f"fc_dt_{chave_cache}")
    f2.number_input("🏷️ Desconto Clube (R$):", min_value=0.0, value=float(fech_vivo["DescontoClube"]), step=0.01, format="%.2f", key=f"fc_clube_{chave_cache}")

    st.number_input("💵 1º Pagamento — Dinheiro no Mercado (R$):", min_value=0.0, value=float(fech_vivo["DinheiroMercado"]), step=0.01, format="%.2f", key=f"fc_din_{chave_cache}")

    # Quadro verde transparente (Caixa do Supermercado vs Farmácia + Transporte)
    merc_b = fech_vivo["TotalMercadoRealBruto"]
    clube_v = fech_vivo["DescontoClube"]
    merc_l = fech_vivo["TotalMercadoRealLiq"]
    din_m = fech_vivo["DinheiroMercado"]
    troco_m = fech_vivo["TrocoMercado"]
    saldo_cart = round(max(merc_l - din_m, 0.0), 2)
    farm_r = fech_vivo["TotalFarmaciaReal"]
    pag_f = fech_vivo.get("PagFarmacia", "Dinheiro")
    transp_tot = round(fech_vivo["TranspIda"] + fech_vivo["TranspVolta"], 2)
    din_total_dia = round(
        min(din_m, merc_l)
        + (farm_r if pag_f == "Dinheiro" else 0.0)
        + (fech_vivo["TranspIda"] if fech_vivo.get("PagTranspIda") == "Dinheiro" else 0.0)
        + (fech_vivo["TranspVolta"] if fech_vivo.get("PagTranspVolta") == "Dinheiro" else 0.0),
        2,
    )

    linha_troco_html = (
        f"🪙 <b>Troco previsto no caixa do Mercado:</b> {fmt_brl(troco_m)}"
        if din_m >= merc_l
        else f"💳 <b>Saldo restante p/ Cartões (Mercado):</b> {fmt_brl(saldo_cart)}"
    )
    st.markdown(
        f"""
        <div class="caixa-verde-box">
            🛒 <b>Caixa do Supermercado (sem Farmácia):</b> {fmt_brl(merc_b)} − Clube {fmt_brl(clube_v)} = <b>Líquido {fmt_brl(merc_l)}</b><br/>
            {linha_troco_html}<br/>
            💊 <b>Farmácia (separada • {pag_f}):</b> {fmt_brl(farm_r)} &nbsp;|&nbsp; 🚕 <b>Transporte:</b> {fmt_brl(transp_tot)}<br/>
            💵 <b>Total gasto em Dinheiro no dia:</b> {fmt_brl(din_total_dia)} &nbsp;|&nbsp; 🧾 <b>Total Geral do Dia:</b> <b>{fmt_brl(fech_vivo['TotalGeral'])}</b>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_b1, c_b2 = st.columns(2)
    c_b1.number_input("Bradesco - Débito (R$):", min_value=0.0, value=float(fech_vivo["BradescoDeb"]), step=0.01, format="%.2f", key=f"fc_bdeb_{chave_cache}")
    c_b2.number_input("Bradesco - Crédito (R$):", min_value=0.0, value=float(fech_vivo["BradescoCred"]), step=0.01, format="%.2f", key=f"fc_bcred_{chave_cache}")

    c_m1, c_m2 = st.columns(2)
    c_m1.number_input("Mercado Pago - Débito (R$):", min_value=0.0, value=float(fech_vivo["MPDeb"]), step=0.01, format="%.2f", key=f"fc_mpdeb_{chave_cache}")
    c_m2.number_input("Mercado Pago - Crédito (R$):", min_value=0.0, value=float(fech_vivo["MPCred"]), step=0.01, format="%.2f", key=f"fc_mpcred_{chave_cache}")

    c_n1, c_n2 = st.columns(2)
    c_n1.number_input("Nubank - Débito (R$):", min_value=0.0, value=float(fech_vivo["NubankDeb"]), step=0.01, format="%.2f", key=f"fc_ndeb_{chave_cache}")
    c_n2.number_input("Nubank - Crédito (R$):", min_value=0.0, value=float(fech_vivo["NubankCred"]), step=0.01, format="%.2f", key=f"fc_ncred_{chave_cache}")

    ct1, ct2 = st.columns(2)
    idx_ida = FORMAS_PAGAMENTO.index(fech_vivo["PagTranspIda"]) if fech_vivo["PagTranspIda"] in FORMAS_PAGAMENTO else 1
    ct1.selectbox("🚕 Transporte Ida (Pag.):", FORMAS_PAGAMENTO, index=idx_ida, key=f"fc_pida_{chave_cache}")
    ct2.number_input("🚕 Transporte Ida (R$):", min_value=0.0, value=float(fech_vivo["TranspIda"]), step=0.01, format="%.2f", key=f"fc_tida_{chave_cache}")

    ct3, ct4 = st.columns(2)
    idx_vol = FORMAS_PAGAMENTO.index(fech_vivo["PagTranspVolta"]) if fech_vivo["PagTranspVolta"] in FORMAS_PAGAMENTO else 1
    ct3.selectbox("🚕 Transporte Volta (Pag.):", FORMAS_PAGAMENTO, index=idx_vol, key=f"fc_pvolta_{chave_cache}")
    ct4.number_input("🚕 Transporte Volta (R$):", min_value=0.0, value=float(fech_vivo["TranspVolta"]), step=0.01, format="%.2f", key=f"fc_tvolta_{chave_cache}")

    st.divider()
    if st.button("💾 Salvar Compras e Fechamento no Google Drive", type="primary", use_container_width=True, key="btn_salvar_fim_comp"):
        persistir_compras()


# ==============================================================================
# 11. GUIA 3 — O QUE FALTOU COMPRAR
# ==============================================================================
elif pagina == PAGINAS[2]:
    st.markdown(f"## ⚠️ O que Faltou Comprar — `{periodo_label}`")

    pendencias = []
    for _, r in df_mes.iterrows():
        if not bool(r["Planejar"]):
            continue
        q_prev = float(r["QtdPrev"])
        q_real = float(r["QtdReal"]) if bool(r["Comprado"]) else 0.0
        falta = round(q_prev - q_real, 3)
        if (not bool(r["Comprado"])) or (falta > 0.001):
            qtd_f = q_prev if not bool(r["Comprado"]) else falta
            prc = float(r["PrecoPrevUnit"]) if float(r["PrecoPrevUnit"]) > 0 else float(r["PrecoRealUnit"])
            pendencias.append(
                {
                    "Setor": r["Setor"],
                    "Codigo": r["Codigo"],
                    "Produto": r["Produto"],
                    "Marca": " • ".join([m for m in [r["Marca1"], r["Marca2"]] if m]),
                    "Falta": qtd_f,
                    "Unidade": r["Unidade"],
                    "Estimado (R$)": round(qtd_f * prc, 2),
                }
            )

    if not pendencias:
        st.success("🎉 Tudo o que foi planejado para este mês já foi comprado!")
    else:
        df_pend = pd.DataFrame(pendencias)
        total_est = round(float(df_pend["Estimado (R$)"].sum()), 2)
        c1, c2 = st.columns(2)
        c1.metric("⚠️ Itens Pendentes", len(df_pend))
        c2.metric("💰 Custo Estimado", fmt_brl(total_est))

        st.dataframe(df_pend, use_container_width=True, hide_index=True)

        linhas_wpp = [f"⚠️ *O que faltou comprar — {periodo_label}*", ""]
        for setor_g in sorted(df_pend["Setor"].unique(), key=ordem_setor):
            linhas_wpp.append(f"*{setor_g}*")
            for _, rp in df_pend[df_pend["Setor"] == setor_g].iterrows():
                q_fmt = f"{rp['Falta']:.3f}".rstrip("0").rstrip(".")
                marca_s = f" ({rp['Marca']})" if rp["Marca"] else ""
                linhas_wpp.append(f"- {rp['Produto']}{marca_s}: {q_fmt} {rp['Unidade']} (~{fmt_brl(rp['Estimado (R$)'])})")
            linhas_wpp.append("")
        linhas_wpp.append(f"💰 *Total estimado:* {fmt_brl(total_est)}")

        st.markdown("### 📱 Lista pronta para copiar (WhatsApp)")
        st.code("\n".join(linhas_wpp), language=None)


# ==============================================================================
# 12. GUIA 4 — TABELA DE PREÇOS DO MÊS (step=0.01 LIBERADO)
# ==============================================================================
elif pagina == PAGINAS[3]:
    st.markdown(f"## 💲 Tabela de Preços — `{periodo_label}`")
    st.caption("Atualize rapidamente os preços unitários do mês (centavos liberados!) e sincronize com o catálogo e os próximos meses.")

    f_col1, f_col2 = st.columns(2)
    so_zerados = f_col1.checkbox("Mostrar apenas itens sem preço (R$ 0,00)", value=False)
    setor_filtro = f_col2.selectbox("Filtrar por Setor:", ["Todos os Setores"] + SETORES_ORDEM)

    df_tab = df_mes[["Codigo", "Setor", "Produto", "Marca1", "Unidade", "PrecoPrevUnit"]].copy()
    if so_zerados:
        df_tab = df_tab[df_tab["PrecoPrevUnit"] <= 0.001].copy()
    if setor_filtro != "Todos os Setores":
        df_tab = df_tab[df_tab["Setor"] == setor_filtro].copy()

    df_edit_tab = st.data_editor(
        df_tab,
        use_container_width=True,
        hide_index=True,
        disabled=["Codigo", "Setor", "Produto", "Marca1", "Unidade"],
        column_config={
            "Codigo": st.column_config.TextColumn("Código", width="small"),
            "Setor": st.column_config.TextColumn("Setor", width="medium"),
            "Produto": st.column_config.TextColumn("Produto", width="medium"),
            "Marca1": st.column_config.TextColumn("Marca", width="small"),
            "Unidade": st.column_config.TextColumn("Unidade", width="small"),
            "PrecoPrevUnit": st.column_config.NumberColumn(
                "Preço Unit. (R$)",
                min_value=0.0,
                step=0.01,
                format="%.2f",
            ),
        },
        key=f"editor_precos_{chave_cache}",
    )

    if st.button("💾 Salvar Tabela de Preços e Atualizar Catálogo", type="primary", use_container_width=True):
        try:
            with st.spinner("Salvando tabela de preços..."):
                df_m_novo = df_mes.copy()
                precos_novos: Dict[str, float] = {}
                mapa_ed = {str(r["Codigo"]): round(max(parse_float(r["PrecoPrevUnit"], 0.0), 0.0), 2) for _, r in df_edit_tab.iterrows()}
                for idx, r in df_m_novo.iterrows():
                    cod = str(r["Codigo"])
                    if cod in mapa_ed:
                        novo_p = mapa_ed[cod]
                        df_m_novo.at[idx, "PrecoPrevUnit"] = novo_p
                        if not bool(r["Comprado"]):
                            df_m_novo.at[idx, "PrecoRealUnit"] = novo_p
                        if novo_p > 0:
                            precos_novos[cod] = novo_p
                df_m_novo = recalcular_subtotais_mes(df_m_novo)
                salvar_mes(sh, df_m_novo, mes_int, ano_int)
                novo_cat = atualizar_catalogo_e_proximo_mes(sh, df_cat, precos_novos, mes_int, ano_int)
                novo_fech = salvar_fechamento_mes(sh, df_m_novo, fech_atual, mes_int, ano_int)
                st.session_state["dados_mes_cache"]["df_cat"] = novo_cat
                st.session_state["dados_mes_cache"]["df_mes"] = df_m_novo
                st.session_state["dados_mes_cache"]["fech"] = novo_fech
                st.session_state["msg_global"] = ("success", f"✅ Preços de {periodo_label} salvos e sincronizados!")
                st.rerun()
        except Exception as e_tp:
            st.error(f"Erro ao salvar tabela de preços: {e_tp}")


# ==============================================================================
# 13. GUIA 5 — RELATÓRIO / HISTÓRICO ANUAL
# ==============================================================================
elif pagina == PAGINAS[4]:
    st.markdown(f"## 📊 Relatório / Histórico — `{ano_int}`")

    df_res_raw, _ = carregar_resumo_mensal(sh)
    if df_res_raw.empty:
        st.info("Ainda não há fechamentos mensais salvos neste ano.")
    else:
        linhas_rel = []
        for _, r in df_res_raw.iterrows():
            ma = str(_obter_valor_alias(r, "MesAno", "")).strip()
            if not ma:
                continue
            linhas_rel.append(
                {
                    "Mês/Ano": ma,
                    "Data": str(_obter_valor_alias(r, "DataCompra", "")),
                    "Mercado Prev.": parse_float(_obter_valor_alias(r, "TotalMercadoPrev", 0.0)),
                    "Mercado Líq.": parse_float(_obter_valor_alias(r, "TotalMercadoRealLiq", 0.0)),
                    "Desconto Clube": parse_float(_obter_valor_alias(r, "DescontoClube", 0.0)),
                    "Farmácia": parse_float(_obter_valor_alias(r, "TotalFarmaciaReal", 0.0)),
                    "Transporte": parse_float(_obter_valor_alias(r, "TranspIda", 0.0)) + parse_float(_obter_valor_alias(r, "TranspVolta", 0.0)),
                    "Total Geral": parse_float(_obter_valor_alias(r, "TotalGeral", 0.0)),
                    "Dinheiro Merc.": parse_float(_obter_valor_alias(r, "DinheiroMercado", 0.0)),
                    "Bradesco Déb.": parse_float(_obter_valor_alias(r, "BradescoDeb", 0.0)),
                    "Bradesco Créd.": parse_float(_obter_valor_alias(r, "BradescoCred", 0.0)),
                    "MP Déb.": parse_float(_obter_valor_alias(r, "MPDeb", 0.0)),
                    "MP Créd.": parse_float(_obter_valor_alias(r, "MPCred", 0.0)),
                    "Nubank Déb.": parse_float(_obter_valor_alias(r, "NubankDeb", 0.0)),
                    "Nubank Créd.": parse_float(_obter_valor_alias(r, "NubankCred", 0.0)),
                }
            )

        if not linhas_rel:
            st.info("Nenhum registro mensal encontrado.")
        else:
            df_rel = pd.DataFrame(linhas_rel)
            k1, k2, k3 = st.columns(3)
            k1.metric("🛒 Acumulado Mercado", fmt_brl(df_rel["Mercado Líq."].sum()))
            k2.metric("💊 Acumulado Farmácia", fmt_brl(df_rel["Farmácia"].sum()))
            k3.metric("🏷️ Economia Clube", fmt_brl(df_rel["Desconto Clube"].sum()))

            st.dataframe(
                df_rel[["Mês/Ano", "Data", "Mercado Prev.", "Mercado Líq.", "Desconto Clube", "Farmácia", "Transporte", "Total Geral"]],
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("### 📈 Evolução Mensal (Previsto vs. Realizado)")
            st.bar_chart(df_rel.set_index("Mês/Ano")[["Mercado Prev.", "Mercado Líq.", "Farmácia", "Total Geral"]])

            st.markdown("### 💳 Abertura por Cartões e Dinheiro (Mercado)")
            st.dataframe(
                df_rel[["Mês/Ano", "Dinheiro Merc.", "Bradesco Déb.", "Bradesco Créd.", "MP Déb.", "MP Créd.", "Nubank Déb.", "Nubank Créd."]],
                use_container_width=True,
                hide_index=True,
            )


# ==============================================================================
# 14. GUIA 6 — CADASTRO DE PRODUTOS (CATÁLOGO MESTRE COM SYNC AUTOMÁTICO)
# ==============================================================================
elif pagina == PAGINAS[5]:
    st.markdown(f"## 🗂️ Cadastro de Produtos — `{ano_int}`")
    st.caption(
        "Edite nomes, marcas, unidades, quantidades padrão ou preços. "
        "Para excluir um item, selecione a linha à esquerda e clique no ícone da lixeira. "
        "Ao salvar, as mudanças também atualizam os itens ainda não comprados do mês ativo."
    )

    df_cat_edit = st.data_editor(
        df_cat,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "Codigo": st.column_config.TextColumn("Código", width="small", help="Deixe vazio para gerar código automático."),
            "Setor": st.column_config.SelectboxColumn("Setor", options=SETORES_ORDEM, required=True, width="medium"),
            "Produto": st.column_config.TextColumn("Produto", required=True, width="medium"),
            "Marca1": st.column_config.TextColumn("Marca 1", width="small"),
            "Marca2": st.column_config.TextColumn("Marca 2", width="small"),
            "Unidade": st.column_config.TextColumn("Unidade", width="small"),
            "QtdPadrao": st.column_config.NumberColumn("Qtd Padrão", min_value=0.001, step=0.001, format="%.3f"),
            "UltimoPreco": st.column_config.NumberColumn("Preço Base (R$)", min_value=0.0, step=0.01, format="%.2f"),
            "Obs": st.column_config.TextColumn("Obs", width="small"),
        },
        key=f"editor_catalogo_{chave_cache}",
    )

    if st.button("💾 Salvar Alterações do Catálogo", type="primary", use_container_width=True):
        try:
            with st.spinner("Salvando catálogo e sincronizando com o mês ativo..."):
                df_novo_c = df_cat_edit.copy()
                cods_exist = [str(x).strip() for x in df_novo_c["Codigo"].tolist() if str(x).strip()]
                for idx, r in df_novo_c.iterrows():
                    if not str(r.get("Produto", "")).strip():
                        continue
                    if not str(r.get("Codigo", "")).strip():
                        novo_cod = gerar_proximo_codigo_limpo(cods_exist, str(r.get("Setor", SETORES_ORDEM[-1])))
                        df_novo_c.at[idx, "Codigo"] = novo_cod
                        cods_exist.append(novo_cod)

                df_novo_c = normalizar_df_catalogo(df_novo_c)
                salvar_catalogo(sh, df_novo_c)

                # Sincroniza o mês ativo (itens ainda não comprados recebem novos dados/preços; excluídos não comprados são removidos)
                mapa_cat_n = {str(r["Codigo"]): r for _, r in df_novo_c.iterrows()}
                df_m_sync = df_mes.copy()
                # Remove do mês ativo itens excluídos do catálogo (apenas se não comprados)
                df_m_sync = df_m_sync[
                    df_m_sync.apply(lambda r: (str(r["Codigo"]) in mapa_cat_n) or bool(r["Comprado"]), axis=1)
                ].copy()

                cods_m_atual = set(df_m_sync["Codigo"])
                for idx, r in df_m_sync.iterrows():
                    cod = str(r["Codigo"])
                    if cod in mapa_cat_n:
                        rc = mapa_cat_n[cod]
                        df_m_sync.at[idx, "Setor"] = rc["Setor"]
                        df_m_sync.at[idx, "Produto"] = rc["Produto"]
                        df_m_sync.at[idx, "Marca1"] = rc["Marca1"]
                        df_m_sync.at[idx, "Marca2"] = rc["Marca2"]
                        df_m_sync.at[idx, "Unidade"] = rc["Unidade"]
                        df_m_sync.at[idx, "QtdPadrao"] = rc["QtdPadrao"]
                        if not bool(r["Comprado"]):
                            p_cat = float(rc["UltimoPreco"])
                            df_m_sync.at[idx, "PrecoPrevUnit"] = p_cat
                            df_m_sync.at[idx, "PrecoRealUnit"] = p_cat

                # Inclui novos produtos no mês ativo
                novos_no_mes = []
                for cod, rc in mapa_cat_n.items():
                    if cod not in cods_m_atual:
                        qtd_p = float(rc["QtdPadrao"])
                        prc_p = float(rc["UltimoPreco"])
                        novos_no_mes.append({
                            "Codigo": cod, "Setor": rc["Setor"], "Produto": rc["Produto"],
                            "Marca1": rc["Marca1"], "Marca2": rc["Marca2"], "Unidade": rc["Unidade"],
                            "QtdPadrao": qtd_p, "Planejar": False, "QtdPrev": qtd_p,
                            "PrecoPrevUnit": prc_p, "SubtotalPrev": 0.0, "Comprado": False,
                            "QtdReal": qtd_p, "PrecoRealUnit": prc_p, "SubtotalReal": 0.0, "Obs": rc["Obs"],
                        })
                if novos_no_mes:
                    df_m_sync = pd.concat([df_m_sync, pd.DataFrame(novos_no_mes)], ignore_index=True)

                df_m_sync = recalcular_subtotais_mes(df_m_sync)
                salvar_mes(sh, df_m_sync, mes_int, ano_int)
                novo_fech = salvar_fechamento_mes(sh, df_m_sync, fech_atual, mes_int, ano_int)

                st.session_state["dados_mes_cache"]["df_cat"] = df_novo_c
                st.session_state["dados_mes_cache"]["df_mes"] = df_m_sync
                st.session_state["dados_mes_cache"]["fech"] = novo_fech
                st.session_state["msg_global"] = ("success", f"✅ Catálogo salvo e sincronizado com {periodo_label}!")
                st.rerun()
        except Exception as e_cat:
            st.error(f"Erro ao salvar catálogo: {e_cat}")

    with st.expander(f"🔄 Sincronização Manual: Espelhar Preços do Catálogo em {periodo_label}", expanded=False):
        st.caption(
            "Use esta opção se você editou preços no Catálogo e deseja aplicá-los também nos itens "
            "já marcados como **Comprados** neste mês (mantendo intactas todas as quantidades compradas)."
        )
        if st.button(f"🔄 Espelhar Preços do Catálogo em {periodo_label}", use_container_width=True):
            try:
                with st.spinner("Espelhando preços do Catálogo no mês ativo..."):
                    mapa_p = {str(r["Codigo"]): float(r["UltimoPreco"]) for _, r in df_cat.iterrows() if float(r["UltimoPreco"]) > 0}
                    df_m_esp = df_mes.copy()
                    for idx, r in df_m_esp.iterrows():
                        cod = str(r["Codigo"])
                        if cod in mapa_p:
                            df_m_esp.at[idx, "PrecoPrevUnit"] = mapa_p[cod]
                            df_m_esp.at[idx, "PrecoRealUnit"] = mapa_p[cod]
                    df_m_esp = recalcular_subtotais_mes(df_m_esp)
                    salvar_mes(sh, df_m_esp, mes_int, ano_int)
                    novo_fech = salvar_fechamento_mes(sh, df_m_esp, fech_atual, mes_int, ano_int)
                    st.session_state["dados_mes_cache"]["df_mes"] = df_m_esp
                    st.session_state["dados_mes_cache"]["fech"] = novo_fech
                    st.session_state["msg_global"] = ("success", f"✅ Preços do Catálogo espelhados em {periodo_label}!")
                    st.rerun()
            except Exception as e_esp:
                st.error(f"Erro ao espelhar preços: {e_esp}")

# === FIM DO CÓDIGO - VERSÃO v.1.24.6 ===
