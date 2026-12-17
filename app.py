# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.24.4 ===
# Arquivo único completo e autônomo (Streamlit + Google Sheets + HTML Offline AMOLED)

import base64
import io
import json
import os
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials
from gspread.exceptions import APIError, SpreadsheetNotFound, WorksheetNotFound

try:
    from PIL import Image
except Exception:
    Image = None

# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.24.4"
TZ_BRT = timezone(timedelta(hours=-3))
PASTA_DRIVE = "mercado"
ARQUIVO_LOGO = "Logo By Tiko.png"
TAMANHO_LOGO_PX = 120
TAMANHO_LOGO_OFFLINE_PX = 76

st.set_page_config(
    page_title="Compras By Tiko",
    page_icon="🛒",
    layout="centered",
    initial_sidebar_state="collapsed",
)

SETOR_FARMACIA = "💊 Antes do Mercado: Farmácia"
SETOR_BEBIDAS = "🥤 Setor L: Bebidas e Afins"

ORDEM_SETORES: List[str] = [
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

FORMAS_PAGAMENTO: List[str] = [
    "Dinheiro",
    "Bradesco - Débito",
    "Bradesco - Crédito",
    "Mercado Pago - Débito",
    "Mercado Pago - Crédito",
    "Nubank - Débito",
    "Nubank - Crédito",
]

COLUNAS_CATALOGO: List[str] = [
    "Codigo",
    "Setor",
    "Produto",
    "Marca1",
    "Marca2",
    "Unidade",
    "QtdPadrao",
    "UltimoPreco",
]

COLUNAS_MENSAL: List[str] = [
    "Codigo",
    "Setor",
    "Produto",
    "Marca1",
    "Marca2",
    "Unidade",
    "QtdPadrao",
    "Comprar",
    "QtdPlanejada",
    "PrecoUnit",
    "SubtotalPrev",
    "Comprado",
    "QtdReal",
    "PrecoRealUnit",
    "SubtotalReal",
]

COLUNAS_RESUMO: List[str] = [
    "MesAno",
    "DataCompra",
    "TotalMercadoPrev",
    "TotalFarmaciaPrev",
    "TotalMercadoRealBruto",
    "DescontoClube",
    "TotalMercadoRealLiquido",
    "TotalFarmaciaReal",
    "PagFarmacia",
    "DinheiroMercado",
    "TrocoMercado",
    "BradescoDebito",
    "BradescoCredito",
    "MercadoPagoDebito",
    "MercadoPagoCredito",
    "NubankDebito",
    "NubankCredito",
    "TranspIdaPag",
    "TranspIdaValor",
    "TranspVoltaPag",
    "TranspVoltaValor",
    "TotalTransporte",
    "TotalGeral",
]

# Mapeamento flexível para compatibilidade com cabeçalhos legados na aba Resumo_Mensal
ALIASES_RESUMO: Dict[str, List[str]] = {
    "MesAno": ["MesAno", "Mes_Ano", "Mês/Ano", "Mes", "Referencia"],
    "DataCompra": ["DataCompra", "Data_Compra", "Data"],
    "TotalMercadoPrev": ["TotalMercadoPrev", "MercadoPrev", "MercadoPrevisto", "Total_Mercado_Prev"],
    "TotalFarmaciaPrev": ["TotalFarmaciaPrev", "FarmaciaPrev", "FarmaciaPrevista", "Total_Farmacia_Prev"],
    "TotalMercadoRealBruto": ["TotalMercadoRealBruto", "MercadoBruto", "TotalBruto", "Total_Mercado_Bruto"],
    "DescontoClube": ["DescontoClube", "Desconto", "Clube", "Desconto_Clube"],
    "TotalMercadoRealLiquido": ["TotalMercadoRealLiquido", "MercadoLiquido", "TotalLiquido", "TotalMercadoReal"],
    "TotalFarmaciaReal": ["TotalFarmaciaReal", "FarmaciaReal", "Total_Farmacia_Real"],
    "PagFarmacia": ["PagFarmacia", "PagamentoFarmacia", "FormaPagFarmacia", "FarmaciaPag"],
    "DinheiroMercado": ["DinheiroMercado", "Dinheiro", "PagDinheiro", "Dinheiro_Mercado"],
    "TrocoMercado": ["TrocoMercado", "Troco", "Troco_Mercado"],
    "BradescoDebito": ["BradescoDebito", "BradescoDeb", "Bradesco_Debito"],
    "BradescoCredito": ["BradescoCredito", "BradescoCred", "Bradesco_Credito"],
    "MercadoPagoDebito": ["MercadoPagoDebito", "MPDebito", "MercadoPago_Debito"],
    "MercadoPagoCredito": ["MercadoPagoCredito", "MPCredito", "MercadoPago_Credito"],
    "NubankDebito": ["NubankDebito", "NubankDeb", "Nubank_Debito"],
    "NubankCredito": ["NubankCredito", "NubankCred", "Nubank_Credito"],
    "TranspIdaPag": ["TranspIdaPag", "PagTranspIda", "UberIdaPag", "TransporteIdaPag"],
    "TranspIdaValor": ["TranspIdaValor", "TranspIda", "UberIda", "TransporteIda", "ValorTranspIda"],
    "TranspVoltaPag": ["TranspVoltaPag", "PagTranspVolta", "UberVoltaPag", "TransporteVoltaPag"],
    "TranspVoltaValor": ["TranspVoltaValor", "TranspVolta", "UberVolta", "TransporteVolta", "ValorTranspVolta"],
    "TotalTransporte": ["TotalTransporte", "TransporteTotal", "Total_Transporte"],
    "TotalGeral": ["TotalGeral", "Total_Geral", "GastoTotal"],
}

# Códigos obsoletos removidos automaticamente do catálogo
CODIGOS_OBSOLETOS = {"#E1", "#E2", "#77"}

# Regras de troca automática mútua (Avulsos <-> Kit / Packs alternativos)
GRUPOS_TROCA_MUTUA: List[Tuple[List[str], List[str]]] = [
    (["#29A", "#30A"], ["#29K"]),  # Seda "Roxo" avulsos <-> Kit
    (["#29B", "#30B"], ["#30K"]),  # Pantene Liso Extremo avulsos <-> Kit
    (["#31A"], ["#31B"]),          # Sabonete Pack c/ 6 <-> Unidade avulsa
    (["#26A"], ["#26B", "#26C"]),  # Papel Higiênico 16 <-> 12 / 4 rolos
    (["#26B"], ["#26A", "#26C"]),
    (["#26C"], ["#26A", "#26B"]),
]

# Catálogo inicial padrão (usado somente caso a planilha de um ano seja criada do zero sem ano anterior)
CATALOGO_INICIAL_PADRAO: List[Dict[str, Any]] = [
    # Farmácia
    {"Codigo": "F1", "Setor": SETOR_FARMACIA, "Produto": "Neosoro", "Marca1": "Sem marca específica", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 9.0, "UltimoPreco": 5.00},
    {"Codigo": "F2", "Setor": SETOR_FARMACIA, "Produto": "Alprazolam 0,5mg", "Marca1": "Caixa 30 Comprimidos", "Marca2": "", "Unidade": "Caixa (30 Comprimidos)", "QtdPadrao": 1.0, "UltimoPreco": 8.00},
    {"Codigo": "F3", "Setor": SETOR_FARMACIA, "Produto": "Bupropiona 150mg - 12H", "Marca1": "Caixa 30 Comprimidos", "Marca2": "", "Unidade": "Caixa (30 Comprimidos)", "QtdPadrao": 1.0, "UltimoPreco": 35.00},
    {"Codigo": "F4", "Setor": SETOR_FARMACIA, "Produto": "Budesonida 64mcg", "Marca1": "EMS", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 30.92},
    # Setor A: Açougue/Salgados/Congelados
    {"Codigo": "#62", "Setor": ORDEM_SETORES[1], "Produto": "Peito de Frango sem osso", "Marca1": "Sadia", "Marca2": "Seara", "Unidade": "Kg", "QtdPadrao": 4.0, "UltimoPreco": 15.98},
    {"Codigo": "#64", "Setor": ORDEM_SETORES[1], "Produto": "Patinho ou Chã MOÍDO", "Marca1": "Magro", "Marca2": "No máximo 2,5Kg", "Unidade": "Kg", "QtdPadrao": 2.5, "UltimoPreco": 49.98},
    {"Codigo": "#65", "Setor": ORDEM_SETORES[1], "Produto": "Costela Magra", "Marca1": "Ref. 1,5Kg", "Marca2": "", "Unidade": "Kg", "QtdPadrao": 1.5, "UltimoPreco": 29.98},
    {"Codigo": "#63", "Setor": ORDEM_SETORES[1], "Produto": "Bifes", "Marca1": "4 Bifes", "Marca2": "Peso da balança", "Unidade": "Kg", "QtdPadrao": 1.0, "UltimoPreco": 49.98},
    {"Codigo": "#61", "Setor": ORDEM_SETORES[1], "Produto": "Sal fino", "Marca1": "Lebre", "Marca2": "Ita", "Unidade": "Kg", "QtdPadrao": 1.0, "UltimoPreco": 3.49},
    {"Codigo": "#70", "Setor": ORDEM_SETORES[1], "Produto": "Batata Pré Frita", "Marca1": "Pacote fechado (1Kg ou 2Kg)", "Marca2": "", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 24.98},
    {"Codigo": "#79", "Setor": ORDEM_SETORES[1], "Produto": "Lasanha", "Marca1": "Sadia", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 2.0, "UltimoPreco": 17.98},
    # Setor B: Laticínios/Frios
    {"Codigo": "#36", "Setor": ORDEM_SETORES[2], "Produto": "Leite Integral", "Marca1": "Elegê", "Marca2": "Italac", "Unidade": "Litro", "QtdPadrao": 4.0, "UltimoPreco": 4.47},
    {"Codigo": "#37", "Setor": ORDEM_SETORES[2], "Produto": "Leite Desnatado", "Marca1": "Elegê", "Marca2": "Italac", "Unidade": "Litro", "QtdPadrao": 6.0, "UltimoPreco": 4.47},
    {"Codigo": "#38", "Setor": ORDEM_SETORES[2], "Produto": "Leite Semidesnatado / Zero Lactose", "Marca1": "Elegê", "Marca2": "Piracanjuba", "Unidade": "Litro", "QtdPadrao": 2.0, "UltimoPreco": 4.47},
    {"Codigo": "#39", "Setor": ORDEM_SETORES[2], "Produto": "Bebida de Soja Ades Original", "Marca1": "Ades", "Marca2": "1 Litro", "Unidade": "Unidade", "QtdPadrao": 9.0, "UltimoPreco": 8.99},
    {"Codigo": "#40", "Setor": ORDEM_SETORES[2], "Produto": "Manteiga", "Marca1": "Itambé", "Marca2": "Sem sal / Zero Lactose", "Unidade": "Pote (200g)", "QtdPadrao": 1.0, "UltimoPreco": 14.99},
    {"Codigo": "#41", "Setor": ORDEM_SETORES[2], "Produto": "Iogurte Natural", "Marca1": "Nestlé", "Marca2": "170g", "Unidade": "Unidade", "QtdPadrao": 2.0, "UltimoPreco": 5.49},
    {"Codigo": "#42", "Setor": ORDEM_SETORES[2], "Produto": "Queijo Parmesão Ralado", "Marca1": "Presidente", "Marca2": "50g", "Unidade": "Pacote", "QtdPadrao": 2.0, "UltimoPreco": 7.99},
    # Setor C: Padaria
    {"Codigo": "#43", "Setor": ORDEM_SETORES[3], "Produto": "Pão de Forma Tradicional", "Marca1": "Panco", "Marca2": "Plusvita", "Unidade": "Pacote", "QtdPadrao": 2.0, "UltimoPreco": 8.99},
    {"Codigo": "#44", "Setor": ORDEM_SETORES[3], "Produto": "Pão de Forma Integral / Zero", "Marca1": "Nutrella", "Marca2": "Wickbold", "Unidade": "Pacote", "QtdPadrao": 2.0, "UltimoPreco": 13.99},
    # Setor D: Farelos, Café
    {"Codigo": "#45", "Setor": ORDEM_SETORES[4], "Produto": "Café em Pó", "Marca1": "Melitta", "Marca2": "3 Corações", "Unidade": "Caixa", "QtdPadrao": 4.0, "UltimoPreco": 12.99},
    {"Codigo": "#46", "Setor": ORDEM_SETORES[4], "Produto": "Chá Mate Leão", "Marca1": "Leão", "Marca2": "250g", "Unidade": "Caixa", "QtdPadrao": 1.0, "UltimoPreco": 11.98},
    # Setor E: Hortifruti
    {"Codigo": "#69", "Setor": ORDEM_SETORES[5], "Produto": "Alho", "Marca1": "Ref. 4 Cabeças", "Marca2": "Peso da balança", "Unidade": "Kg", "QtdPadrao": 0.25, "UltimoPreco": 34.90},
    # Setor F: Doces, Complementos e Biscoitos
    {"Codigo": "#50", "Setor": ORDEM_SETORES[6], "Produto": "Leite Condensado", "Marca1": "Itambé", "Marca2": "Moça", "Unidade": "Caixa", "QtdPadrao": 1.0, "UltimoPreco": 4.99},
    {"Codigo": "#51", "Setor": ORDEM_SETORES[6], "Produto": "Creme de Leite", "Marca1": "Elegê", "Marca2": "Nestlé", "Unidade": "Caixa", "QtdPadrao": 3.0, "UltimoPreco": 2.99},
    {"Codigo": "#52", "Setor": ORDEM_SETORES[6], "Produto": "Geleia de Uva", "Marca1": "Queensberry", "Marca2": "Predilecta", "Unidade": "Pote", "QtdPadrao": 1.0, "UltimoPreco": 13.48},
    {"Codigo": "#53", "Setor": ORDEM_SETORES[6], "Produto": "Goiabada", "Marca1": "Predilecta", "Marca2": "300g", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 5.99},
    {"Codigo": "#54", "Setor": ORDEM_SETORES[6], "Produto": "Coco Ralado", "Marca1": "Menina", "Marca2": "50g", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 3.99},
    {"Codigo": "#55", "Setor": ORDEM_SETORES[6], "Produto": "Fermento em Pó", "Marca1": "Royal", "Marca2": "100g", "Unidade": "Pote", "QtdPadrao": 1.0, "UltimoPreco": 5.99},
    {"Codigo": "#80", "Setor": ORDEM_SETORES[6], "Produto": "Gelatina", "Marca1": "Royal", "Marca2": "Dr. Oetker", "Unidade": "Caixa", "QtdPadrao": 4.0, "UltimoPreco": 1.99},
    # Setor G: Higiene Pessoal e Perfumaria
    {"Codigo": "#29A", "Setor": ORDEM_SETORES[7], "Produto": "Shampoo", "Marca1": 'Seda "Roxo"', "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 15.98},
    {"Codigo": "#30A", "Setor": ORDEM_SETORES[7], "Produto": "Condicionador", "Marca1": 'Seda "Roxo"', "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#29K", "Setor": ORDEM_SETORES[7], "Produto": "Kit Shampoo + Condicionador", "Marca1": 'Seda "Roxo"', "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#29B", "Setor": ORDEM_SETORES[7], "Produto": "Shampoo", "Marca1": "Pantene Liso Extremo", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#30B", "Setor": ORDEM_SETORES[7], "Produto": "Condicionador", "Marca1": "Pantene Liso Extremo", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#30K", "Setor": ORDEM_SETORES[7], "Produto": "Kit Shampoo + Condicionador", "Marca1": "Pantene Liso Extremo", "Marca2": "", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#31A", "Setor": ORDEM_SETORES[7], "Produto": "Sabonete (Pack c/ 6)", "Marca1": "Dove", "Marca2": "Lux", "Unidade": "Pack (6 Unid.)", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#31B", "Setor": ORDEM_SETORES[7], "Produto": "Sabonete (Avulso)", "Marca1": "Dove", "Marca2": "Lux", "Unidade": "Unidade", "QtdPadrao": 6.0, "UltimoPreco": 0.00},
    {"Codigo": "#32", "Setor": ORDEM_SETORES[7], "Produto": "Cotonetes", "Marca1": "Johnson's", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#33", "Setor": ORDEM_SETORES[7], "Produto": "Creme Dental", "Marca1": "Sensodyne", "Marca2": "90g", "Unidade": "Unidade", "QtdPadrao": 1.0, "UltimoPreco": 17.99},
    {"Codigo": "#76", "Setor": ORDEM_SETORES[7], "Produto": "Desodorante Sem perfume", "Marca1": "--", "Marca2": "", "Unidade": "Lata", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    # Setor H: Sacos, Papéis e Descartáveis
    {"Codigo": "#26A", "Setor": ORDEM_SETORES[8], "Produto": "Papel Higiênico (16 Rolos)", "Marca1": "Neve", "Marca2": "Personal", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 21.98},
    {"Codigo": "#26B", "Setor": ORDEM_SETORES[8], "Produto": "Papel Higiênico (12 Rolos)", "Marca1": "Neve", "Marca2": "Personal", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#26C", "Setor": ORDEM_SETORES[8], "Produto": "Papel Higiênico (4 Rolos)", "Marca1": "Neve", "Marca2": "Personal", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#22", "Setor": ORDEM_SETORES[8], "Produto": "Saco de Lixo 50 Lts.", "Marca1": "+Forte Reforçado", "Marca2": "", "Unidade": "Rolo", "QtdPadrao": 1.0, "UltimoPreco": 8.98},
    {"Codigo": "#24", "Setor": ORDEM_SETORES[8], "Produto": "Saco de Lixo 100 Lts.", "Marca1": "+Forte Reforçado", "Marca2": "", "Unidade": "Rolo", "QtdPadrao": 1.0, "UltimoPreco": 8.98},
    {"Codigo": "#23", "Setor": ORDEM_SETORES[8], "Produto": "Rolo de Sacos", "Marca1": "29cm", "Marca2": "", "Unidade": "Rolo", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    {"Codigo": "#78", "Setor": ORDEM_SETORES[8], "Produto": "Pastilhas Pato Purific", "Marca1": "Limão", "Marca2": "", "Unidade": "Caixa", "QtdPadrao": 1.0, "UltimoPreco": 0.00},
    # Setor I: Limpeza
    {"Codigo": "#11", "Setor": ORDEM_SETORES[9], "Produto": "Sabão em Pó", "Marca1": "Omo", "Marca2": "Brilhante", "Unidade": "Caixa", "QtdPadrao": 1.0, "UltimoPreco": 24.98},
    {"Codigo": "#12", "Setor": ORDEM_SETORES[9], "Produto": "Amaciante Concentrado", "Marca1": "Comfort (900ml/4,5L)", "Marca2": "Downy", "Unidade": "Refil", "QtdPadrao": 1.0, "UltimoPreco": 19.98},
    {"Codigo": "#13", "Setor": ORDEM_SETORES[9], "Produto": "Cloro", "Marca1": "Pro Water", "Marca2": "2 Litros", "Unidade": "Garrafa (2L)", "QtdPadrao": 1.0, "UltimoPreco": 8.99},
    {"Codigo": "#14", "Setor": ORDEM_SETORES[9], "Produto": "Detergente Líquido", "Marca1": "Ypê", "Marca2": "500ml", "Unidade": "Frasco", "QtdPadrao": 3.0, "UltimoPreco": 2.59},
    {"Codigo": "#15", "Setor": ORDEM_SETORES[9], "Produto": "Esponja de Louça", "Marca1": "Scotch-Brite", "Marca2": "Pacote", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 6.98},
    {"Codigo": "#17", "Setor": ORDEM_SETORES[9], "Produto": "Limpador Desengordurante", "Marca1": "Veja", "Marca2": "450ml", "Unidade": "Frasco", "QtdPadrao": 1.0, "UltimoPreco": 11.98},
    {"Codigo": "#18", "Setor": ORDEM_SETORES[9], "Produto": "Lustra Móveis", "Marca1": "Poliflor", "Marca2": "200ml", "Unidade": "Frasco", "QtdPadrao": 1.0, "UltimoPreco": 14.98},
    {"Codigo": "#19", "Setor": ORDEM_SETORES[9], "Produto": "Pano de Pia", "Marca1": "Scotch-Brite", "Marca2": "c/ 2", "Unidade": "Pacote", "QtdPadrao": 1.0, "UltimoPreco": 29.99},
    # Setor J: Mercearia (Latas e Condimentos)
    {"Codigo": "#47", "Setor": ORDEM_SETORES[10], "Produto": "Óleo de Soja", "Marca1": "Soya", "Marca2": "900ml", "Unidade": "Garrafa", "QtdPadrao": 2.0, "UltimoPreco": 7.99},
    {"Codigo": "#48", "Setor": ORDEM_SETORES[10], "Produto": "Vinagre", "Marca1": "Castelo", "Marca2": "500ml", "Unidade": "Garrafa (500ml)", "QtdPadrao": 1.0, "UltimoPreco": 4.99},
    {"Codigo": "#49", "Setor": ORDEM_SETORES[10], "Produto": "Maionese", "Marca1": "Hellmann's", "Marca2": "500g", "Unidade": "Pote", "QtdPadrao": 1.0, "UltimoPreco": 9.99},
    {"Codigo": "#57", "Setor": ORDEM_SETORES[10], "Produto": "Molho Shoyu", "Marca1": "Sakura", "Marca2": "Ajinomoto 150ml", "Unidade": "Frasco", "QtdPadrao": 2.0, "UltimoPreco": 5.99},
    {"Codigo": "#58", "Setor": ORDEM_SETORES[10], "Produto": "Atum Sólido Natural", "Marca1": "Gomes da Costa", "Marca2": "170g", "Unidade": "Lata", "QtdPadrao": 2.0, "UltimoPreco": 13.98},
    {"Codigo": "#59", "Setor": ORDEM_SETORES[10], "Produto": "Milho Verde", "Marca1": "Quero", "Marca2": "Predilecta 170g", "Unidade": "Lata", "QtdPadrao": 2.0, "UltimoPreco": 3.89},
    {"Codigo": "#60", "Setor": ORDEM_SETORES[10], "Produto": "Ketchup", "Marca1": "Predilecta", "Marca2": "400g", "Unidade": "Frasco", "QtdPadrao": 1.0, "UltimoPreco": 5.98},
    # Setor K: Mercearia (Grãos)
    {"Codigo": "#01", "Setor": ORDEM_SETORES[11], "Produto": "Açúcar Refinado", "Marca1": "União", "Marca2": "1Kg", "Unidade": "Pacote (1Kg)", "QtdPadrao": 5.0, "UltimoPreco": 3.99},
    {"Codigo": "#02", "Setor": ORDEM_SETORES[11], "Produto": "Farinha de Trigo", "Marca1": "Dona Benta", "Marca2": "1Kg", "Unidade": "Pacote (1Kg)", "QtdPadrao": 1.0, "UltimoPreco": 3.45},
    {"Codigo": "#03", "Setor": ORDEM_SETORES[11], "Produto": "Feijão Branco", "Marca1": "Granfino", "Marca2": "500g", "Unidade": "Pacote (500g)", "QtdPadrao": 1.0, "UltimoPreco": 8.99},
    {"Codigo": "#04", "Setor": ORDEM_SETORES[11], "Produto": "Feijão Fradinho", "Marca1": "Combrasil", "Marca2": "500g", "Unidade": "Pacote (500g)", "QtdPadrao": 1.0, "UltimoPreco": 4.98},
    {"Codigo": "#56", "Setor": ORDEM_SETORES[11], "Produto": "Macarrão de Arroz", "Marca1": "Urbano", "Marca2": "500g", "Unidade": "Pacote (500g)", "QtdPadrao": 1.0, "UltimoPreco": 7.98},
    # Setor L: Bebidas e Afins
    {"Codigo": "#81", "Setor": SETOR_BEBIDAS, "Produto": "Refrigerante", "Marca1": "Kuat Zero / Coca", "Marca2": "2 Litros", "Unidade": "Garrafa", "QtdPadrao": 1.0, "UltimoPreco": 0.01},
]


# ==============================================================================
# 2. UTILITÁRIOS DE TEMPO, FORMATAÇÃO, CONVERSÃO E TEMA AMOLED
# ==============================================================================
def agora_brt() -> datetime:
    """Retorna a data e hora atuais no fuso oficial de Brasília (UTC-3)."""
    return datetime.now(TZ_BRT)


def parse_float(val: Any, padrao: float = 0.0) -> float:
    """Converte strings numéricas (vírgula ou ponto, com ou sem R$) para float seguro."""
    if val is None:
        return float(padrao)
    if isinstance(val, bool):
        return float(padrao)
    if isinstance(val, (int, float)):
        if pd.isna(val):
            return float(padrao)
        return float(val)
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "null", "#n/a", "#error!", "-"}:
        return float(padrao)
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
        return float(padrao)


def parse_bool(val: Any) -> bool:
    """Converte diversos formatos de booleano (planilha/JSON/Python) para bool."""
    if isinstance(val, bool):
        return val
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return False
    s = str(val).strip().upper()
    return s in {"TRUE", "VERDADEIRO", "SIM", "S", "1", "YES", "Y", "X", "OK"}


def fmt_brl(valor: float) -> str:
    """Formata float no padrão monetário brasileiro R$ 1.234,56."""
    v = parse_float(valor, 0.0)
    sinal = "-" if v < 0 else ""
    texto = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {texto}"


def unidade_e_fracionada(unidade: str) -> bool:
    """Identifica se a unidade aceita casas decimais (Kg, g, Litro, ml, etc.)."""
    u = str(unidade or "").strip().lower()
    if not u:
        return False
    if u in {"kg", "quilo", "quilos", "g", "gr", "grama", "gramas", "peso"}:
        return True
    if u.startswith("kg ") or u.startswith("kg(") or "peso" in u or "balan" in u:
        return True
    return False


def normalizar_texto(txt: str) -> str:
    """Remove acentos e normaliza para comparações seguras."""
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ASCII", "ignore").decode("ASCII")
    return re.sub(r"\s+", " ", s).strip().lower()


def eh_farmacia(setor: str) -> bool:
    """Retorna True se o setor pertencer à Farmácia."""
    return "farmac" in normalizar_texto(setor)


def ordem_setor_idx(setor: str) -> int:
    """Retorna o índice de ordenação do setor conforme o circuito do mercado."""
    if setor in ORDEM_SETORES:
        return ORDEM_SETORES.index(setor)
    sn = normalizar_texto(setor)
    for i, s_ref in enumerate(ORDEM_SETORES):
        if normalizar_texto(s_ref) == sn:
            return i
    if "farmac" in sn:
        return 0
    if "setor l" in sn or "bebida" in sn or "extra" in sn:
        return len(ORDEM_SETORES) - 1
    return len(ORDEM_SETORES) + 1


def mes_anterior(mes: int, ano: int) -> Tuple[int, int]:
    """Retorna (mes, ano) imediatamente anterior."""
    if mes == 1:
        return 12, ano - 1
    return mes - 1, ano


def mes_seguinte(mes: int, ano: int) -> Tuple[int, int]:
    """Retorna (mes, ano) imediatamente posterior."""
    if mes == 12:
        return 1, ano + 1
    return mes + 1, ano


def normalizar_setor_nome(setor: str) -> str:
    """Mapeia nomes antigos de setores (ex.: Setor L Extras) para os nomes oficiais atuais."""
    s = str(setor or "").strip()
    if not s:
        return SETOR_BEBIDAS
    if s in ORDEM_SETORES:
        return s
    sn = normalizar_texto(s)
    if "setor l" in sn or "extras" in sn or "bebidas" in sn:
        return SETOR_BEBIDAS
    for ref in ORDEM_SETORES:
        if normalizar_texto(ref) == sn:
            return ref
    return s


def aplicar_css_amoled():
    """Aplica o tema Preto Puro AMOLED (#000000), espaçamento seguro no topo e cartões refinados."""
    st.markdown(
        """
<style>
/* Fundo Preto Puro AMOLED para economizar bateria no celular */
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
section.main, .main, .block-container {
    background-color: #000000 !important;
    color: #f1f5f9 !important;
}
[data-testid="stHeader"] {
    background-color: rgba(0, 0, 0, 0.92) !important;
    border-bottom: 1px solid #111827 !important;
}
[data-testid="stSidebar"], [data-testid="stSidebarContent"] {
    background-color: #050505 !important;
    border-right: 1px solid #161b22 !important;
}
/* Espaço generoso no topo para a barra do Streamlit nunca cortar o logo nem o título */
.block-container {
    padding-top: 3.6rem !important;
    padding-bottom: 4rem !important;
    max-width: 820px !important;
}
/* Expanders e cartões sobre preto AMOLED */
[data-testid="stExpander"] {
    background-color: #09090b !important;
    border: 1px solid #1f2937 !important;
    border-radius: 12px !important;
    margin-bottom: 0.65rem !important;
}
[data-testid="stExpander"] details summary {
    background-color: #0c0d10 !important;
    border-radius: 11px !important;
    padding-top: 0.55rem !important;
    padding-bottom: 0.55rem !important;
}
/* Inputs e caixas numéricas */
div[data-baseweb="input"] > div,
div[data-baseweb="select"] > div,
div[data-baseweb="base-input"] > input,
textarea {
    background-color: #111318 !important;
    color: #f8fafc !important;
    border-color: #262c36 !important;
}
/* Logo centralizado no topo */
.logo-topo-wrap {
    display: flex;
    justify-content: center;
    align-items: center;
    width: 100%;
    margin: 0.15rem 0 0.9rem 0;
}
.logo-topo-wrap img {
    display: block;
    object-fit: contain;
    filter: drop-shadow(0 0 12px rgba(0, 200, 255, 0.28));
}
/* Cartões de resumo financeiro */
.box-caixa-verde {
    background: linear-gradient(135deg, #062816 0%, #09351e 100%);
    border: 1px solid #16a34a;
    border-radius: 12px;
    padding: 0.95rem 1.05rem;
    margin: 0.75rem 0;
    color: #ecfdf5;
    line-height: 1.55;
}
.box-caixa-alerta {
    background: linear-gradient(135deg, #2a1804 0%, #3a2206 100%);
    border: 1px solid #f59e0b;
    border-radius: 12px;
    padding: 0.95rem 1.05rem;
    margin: 0.75rem 0;
    color: #fef3c7;
    line-height: 1.55;
}
.box-total-geral {
    background: #0a0f18;
    border: 1px solid #1d4ed8;
    border-radius: 12px;
    padding: 1rem 1.1rem;
    margin: 0.85rem 0;
    color: #e2e8f0;
    line-height: 1.65;
}
.item-meta {
    font-size: 0.82rem;
    color: #94a3b8;
    margin-top: -0.25rem;
}
</style>
""",
        unsafe_allow_html=True,
    )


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
    """Redimensiona o logo para 256x256 PNG em memória (~30 KB) para carregar instantaneamente online e offline."""
    try:
        if Image is not None:
            with Image.open(caminho) as img:
                img = img.convert("RGBA")
                img.thumbnail((256, 256), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="PNG", optimize=True)
                return base64.b64encode(buf.getvalue()).decode("ascii")
        with open(caminho, "rb") as f:
            return base64.b64encode(f.read()).decode("ascii")
    except Exception:
        return ""


def obter_logo_b64() -> str:
    """Procura o arquivo de logo na raiz do app sem cache negativo caso seja subido depois."""
    candidatos = [
        ARQUIVO_LOGO,
        os.path.join(os.path.dirname(os.path.abspath(__file__)), ARQUIVO_LOGO),
    ]
    for path in candidatos:
        if os.path.isfile(path):
            try:
                mtime = os.path.getmtime(path)
                return _carregar_logo_b64_otimizado(path, mtime)
            except Exception:
                continue
    return ""


def renderizar_logo_topo():
    """Renderiza o logo By Tiko centralizado no topo de cada tela."""
    b64 = obter_logo_b64()
    if b64:
        st.markdown(
            f'<div class="logo-topo-wrap">'
            f'<img src="data:image/png;base64,{b64}" width="{TAMANHO_LOGO_PX}" alt="Logo By Tiko" />'
            f"</div>",
            unsafe_allow_html=True,
        )


# ==============================================================================
# 3. CONEXÃO GOOGLE SHEETS / DRIVE COM RETRY E ESCRITA SEGURA
# ==============================================================================
def executar_com_retry(func, *args, tentativas: int = 4, **kwargs):
    """Executa chamadas à API do Google Sheets com retry exponencial para evitar APIError transitórios."""
    atraso = 1.2
    ultimo_erro = None
    for tentativa in range(tentativas):
        try:
            return func(*args, **kwargs)
        except APIError as err:
            ultimo_erro = err
            if tentativa < tentativas - 1:
                time.sleep(atraso)
                atraso *= 2.0
            else:
                raise
        except Exception as err:
            ultimo_erro = err
            if tentativa < tentativas - 1 and any(
                k in str(err).lower() for k in ("429", "quota", "timeout", "temporarily", "connection", "503", "500")
            ):
                time.sleep(atraso)
                atraso *= 2.0
            else:
                raise
    if ultimo_erro:
        raise ultimo_erro


@st.cache_resource(show_spinner=False)
def conectar_gspread() -> gspread.Client:
    """Autentica na Service Account do Google usando st.secrets."""
    escopos = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    if "gcp_service_account" in st.secrets:
        info = dict(st.secrets["gcp_service_account"])
    elif "google_credentials" in st.secrets:
        info = dict(st.secrets["google_credentials"])
    else:
        raise RuntimeError(
            "Credenciais do Google não encontradas em st.secrets['gcp_service_account']."
        )
    creds = Credentials.from_service_account_info(info, scopes=escopos)
    return gspread.authorize(creds)


@st.cache_resource(show_spinner=False)
def _cache_planilhas_por_ano() -> Dict[int, gspread.Spreadsheet]:
    """Cache em memória das planilhas abertas por ano para reduzir chamadas à API do Drive."""
    return {}


def abrir_planilha_ano(ano: int, criar_se_nao_existir: bool = True) -> Optional[gspread.Spreadsheet]:
    """Abre a planilha 'Compras {ano}' no Google Drive (criando se permitido e ausente)."""
    cache = _cache_planilhas_por_ano()
    if ano in cache:
        return cache[ano]

    gc = conectar_gspread()
    titulo = f"Compras {ano}"
    try:
        sh = executar_com_retry(gc.open, titulo)
        cache[ano] = sh
        return sh
    except SpreadsheetNotFound:
        if not criar_se_nao_existir:
            return None
        # Tenta criar a planilha (preferencialmente na pasta 'mercado' se encontrada)
        folder_id = None
        try:
            res = executar_com_retry(
                gc.list_spreadsheet_files,
            )
            _ = res  # mantém compatibilidade sem erro caso Drive API restrinja listagem de pastas
        except Exception:
            pass
        sh = executar_com_retry(gc.create, titulo, folder_id=folder_id)
        cache[ano] = sh
        return sh


def listar_titulos_abas(sh: gspread.Spreadsheet) -> List[str]:
    """Retorna lista de nomes das abas existentes na planilha."""
    worksheets = executar_com_retry(sh.worksheets)
    return [w.title for w in worksheets]


def garantir_aba(
    sh: gspread.Spreadsheet,
    titulo: str,
    colunas: List[str],
    linhas: int = 250,
) -> gspread.Worksheet:
    """Retorna a aba se existir; caso contrário cria com o cabeçalho informado."""
    try:
        ws = executar_com_retry(sh.worksheet, titulo)
        return ws
    except WorksheetNotFound:
        ws = executar_com_retry(
            sh.add_worksheet,
            title=titulo,
            rows=max(linhas, 50),
            cols=max(len(colunas) + 2, 16),
        )
        executar_com_retry(ws.update, [colunas], range_name="A1", value_input_option="RAW")
        return ws


def ler_aba_valores(ws: gspread.Worksheet) -> List[List[Any]]:
    """Lê todos os valores da aba com retry."""
    return executar_com_retry(ws.get_all_values)


def escrever_aba_seguro(ws: gspread.Worksheet, linhas_dados: List[List[Any]]):
    """
    Grava toda a tabela de forma atômica usando value_input_option='RAW':
    - Nunca chama ws.clear() antes de gravar (proteção total contra perda de dados em caso de APIError).
    - Strings com '+' ou '=' (ex.: '+Forte Reforçado') são gravadas como texto puro (nunca geram #ERROR!).
    - Números Python int/float continuam numéricos no Google Sheets.
    """
    if not linhas_dados:
        return
    num_linhas = len(linhas_dados)
    num_cols = max(len(r) for r in linhas_dados)

    # Garante linhas/colunas suficientes na aba
    if ws.row_count < num_linhas + 5 or ws.col_count < num_cols:
        executar_com_retry(
            ws.resize,
            rows=max(ws.row_count, num_linhas + 25),
            cols=max(ws.col_count, num_cols),
        )

    # Normaliza cada linha para ter exatamente num_cols colunas
    matriz = []
    for row in linhas_dados:
        nova = list(row) + [""] * (num_cols - len(row))
        matriz.append(nova)

    executar_com_retry(ws.update, matriz, range_name="A1", value_input_option="RAW")

    # Limpa apenas linhas antigas excedentes abaixo dos novos dados (se houver)
    try:
        linhas_existentes = ws.row_count
        if linhas_existentes > num_linhas:
            # Limpa no máximo 150 linhas excedentes para não pesar
            limite_limpeza = min(linhas_existentes, num_linhas + 150)
            col_fim = gspread.utils.rowcol_to_a1(1, num_cols).rstrip("1")
            range_limpar = f"A{num_linhas + 1}:{col_fim}{limite_limpeza}"
            executar_com_retry(ws.batch_clear, [range_limpar])
    except Exception:
        pass


# ==============================================================================
# 4. NORMALIZAÇÃO DE DATAFRAMES, CATÁLOGO, MENSAL E RESUMO
# ==============================================================================
def normalizar_df_catalogo(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Garante estrutura limpa, tipos corretos e remoção de códigos obsoletos no Catálogo."""
    if df_raw is None or df_raw.empty:
        df = pd.DataFrame(CATALOGO_INICIAL_PADRAO)
    else:
        df = df_raw.copy()

    for col in COLUNAS_CATALOGO:
        if col not in df.columns:
            df[col] = ""

    df = df[COLUNAS_CATALOGO].copy()
    df["Codigo"] = df["Codigo"].astype(str).str.strip()
    df = df[df["Codigo"] != ""].copy()

    # Remove itens obsoletos (#E1, #E2, #77 Escova Dental)
    df = df[~df["Codigo"].str.upper().isin(CODIGOS_OBSOLETOS)].copy()

    df["Setor"] = df["Setor"].apply(normalizar_setor_nome)
    df["Produto"] = df["Produto"].astype(str).str.strip()
    df["Marca1"] = df["Marca1"].astype(str).str.strip()
    df["Marca2"] = df["Marca2"].astype(str).str.strip()
    df["Unidade"] = df["Unidade"].astype(str).str.strip()
    df.loc[df["Unidade"] == "", "Unidade"] = "Unidade"
    df["QtdPadrao"] = df["QtdPadrao"].apply(lambda x: max(0.001, parse_float(x, 1.0)))
    df["UltimoPreco"] = df["UltimoPreco"].apply(lambda x: max(0.0, round(parse_float(x, 0.0), 2)))

    # Garante a existência do item #81 Refrigerante no Setor L caso não exista nenhum item lá
    if not (df["Codigo"].str.upper() == "#81").any() and not (df["Setor"] == SETOR_BEBIDAS).any():
        linha_refri = pd.DataFrame(
            [
                {
                    "Codigo": "#81",
                    "Setor": SETOR_BEBIDAS,
                    "Produto": "Refrigerante",
                    "Marca1": "Kuat Zero / Coca",
                    "Marca2": "2 Litros",
                    "Unidade": "Garrafa",
                    "QtdPadrao": 1.0,
                    "UltimoPreco": 0.01,
                }
            ]
        )
        df = pd.concat([df, linha_refri], ignore_index=True)

    df = df.drop_duplicates(subset=["Codigo"], keep="first")
    df["_ord"] = df["Setor"].apply(ordem_setor_idx)
    df = df.sort_values(by=["_ord"], kind="stable").drop(columns=["_ord"]).reset_index(drop=True)
    return df


def recalcular_subtotais_mes(df: pd.DataFrame) -> pd.DataFrame:
    """Recalcula SubtotalPrev e SubtotalReal garantindo precisão de 2 casas decimais."""
    out = df.copy()
    for col in COLUNAS_MENSAL:
        if col not in out.columns:
            out[col] = ""
    out["Comprar"] = out["Comprar"].apply(parse_bool)
    out["Comprado"] = out["Comprado"].apply(parse_bool)
    out["QtdPadrao"] = out["QtdPadrao"].apply(lambda x: max(0.001, parse_float(x, 1.0)))
    out["QtdPlanejada"] = out["QtdPlanejada"].apply(lambda x: max(0.0, parse_float(x, 0.0)))
    out["PrecoUnit"] = out["PrecoUnit"].apply(lambda x: max(0.0, round(parse_float(x, 0.0), 2)))
    out["QtdReal"] = out["QtdReal"].apply(lambda x: max(0.0, parse_float(x, 0.0)))
    out["PrecoRealUnit"] = out["PrecoRealUnit"].apply(lambda x: max(0.0, round(parse_float(x, 0.0), 2)))

    out["SubtotalPrev"] = [
        round(qp * pu, 2) if comp else 0.0
        for comp, qp, pu in zip(out["Comprar"], out["QtdPlanejada"], out["PrecoUnit"])
    ]
    out["SubtotalReal"] = [
        round(qr * pr, 2) if cd else 0.0
        for cd, qr, pr in zip(out["Comprado"], out["QtdReal"], out["PrecoRealUnit"])
    ]

    out["_ord"] = out["Setor"].apply(ordem_setor_idx)
    out = out.sort_values(by=["_ord"], kind="stable").drop(columns=["_ord"]).reset_index(drop=True)
    return out[COLUNAS_MENSAL]


def gerar_proximo_codigo(codigos_existentes: List[str], setor: str) -> str:
    """Gera o próximo código limpo (#82, #83... ou F5, F6... para Farmácia)."""
    if eh_farmacia(setor):
        nums = []
        for c in codigos_existentes:
            m = re.match(r"^F(\d+)$", str(c).strip().upper())
            if m:
                nums.append(int(m.group(1)))
        return f"F{(max(nums) if nums else 0) + 1}"
    nums = []
    for c in codigos_existentes:
        m = re.match(r"^#(\d+)$", str(c).strip())
        if m:
            nums.append(int(m.group(1)))
    return f"#{(max(nums) if nums else 80) + 1}"


def ler_catalogo(sh: gspread.Spreadsheet, ano: int) -> Tuple[pd.DataFrame, bool]:
    """
    Lê a aba Catalogo da planilha do ano.
    Se o ano novo (ex.: 2027) ainda não tiver Catalogo, clona automaticamente o Catalogo do ano anterior (2026)
    preservando 100% dos rótulos, marcas, unidades e preços curados pelo usuário.
    """
    titulos = listar_titulos_abas(sh)
    precisa_salvar = False

    if "Catalogo" in titulos:
        ws = executar_com_retry(sh.worksheet, "Catalogo")
        valores = ler_aba_valores(ws)
        if len(valores) >= 2:
            cab = [str(c).strip() for c in valores[0]]
            linhas = [r + [""] * (len(cab) - len(r)) for r in valores[1:] if any(str(x).strip() for x in r)]
            df_raw = pd.DataFrame(linhas, columns=cab)
            qtd_antes = len(df_raw)
            df_cat = normalizar_df_catalogo(df_raw)
            if len(df_cat) != qtd_antes or set(df_raw.get("Codigo", [])) != set(df_cat["Codigo"]):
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
                        cab = [str(c).strip() for c in v_ant[0]]
                        linhas = [r + [""] * (len(cab) - len(r)) for r in v_ant[1:] if any(str(x).strip() for x in r)]
                        df_cat = normalizar_df_catalogo(pd.DataFrame(linhas, columns=cab))
                        # Preenche apenas preços zerados usando 12 {ano-1} Compras
                        aba_dez = f"12 {ano - 1} Compras"
                        if aba_dez in t_ant:
                            precos_dez = ler_mapa_precos_aba(sh_ant, aba_dez)
                            for idx, row in df_cat.iterrows():
                                if parse_float(row["UltimoPreco"]) <= 0.0:
                                    p_dez = precos_dez.get(str(row["Codigo"]), 0.0)
                                    if p_dez > 0.0:
                                        df_cat.at[idx, "UltimoPreco"] = round(p_dez, 2)
        except Exception:
            df_cat = None

    if df_cat is None or df_cat.empty:
        df_cat = normalizar_df_catalogo(pd.DataFrame(CATALOGO_INICIAL_PADRAO))

    salvar_catalogo(sh, df_cat)
    return df_cat, False


def salvar_catalogo(sh: gspread.Spreadsheet, df_cat: pd.DataFrame):
    """Persiste o DataFrame de Catálogo na aba 'Catalogo' de forma atômica."""
    df_limpo = normalizar_df_catalogo(df_cat)
    ws = garantir_aba(sh, "Catalogo", COLUNAS_CATALOGO, linhas=max(200, len(df_limpo) + 30))
    linhas = [COLUNAS_CATALOGO]
    for _, r in df_limpo.iterrows():
        linhas.append(
            [
                str(r["Codigo"]),
                str(r["Setor"]),
                str(r["Produto"]),
                str(r["Marca1"]),
                str(r["Marca2"]),
                str(r["Unidade"]),
                round(parse_float(r["QtdPadrao"], 1.0), 3),
                round(parse_float(r["UltimoPreco"], 0.0), 2),
            ]
        )
    escrever_aba_seguro(ws, linhas)


def ler_mapa_precos_aba(sh: gspread.Spreadsheet, nome_aba: str) -> Dict[str, float]:
    """Lê um mapa {Codigo: ultimo_preco_valido} de uma aba mensal priorizando PrecoRealUnit."""
    precos: Dict[str, float] = {}
    try:
        ws = executar_com_retry(sh.worksheet, nome_aba)
        valores = ler_aba_valores(ws)
        if len(valores) < 2:
            return precos
        cab = [str(c).strip() for c in valores[0]]
        idx_cod = cab.index("Codigo") if "Codigo" in cab else -1
        idx_real = cab.index("PrecoRealUnit") if "PrecoRealUnit" in cab else -1
        idx_unit = cab.index("PrecoUnit") if "PrecoUnit" in cab else -1
        idx_cd = cab.index("Comprado") if "Comprado" in cab else -1
        if idx_cod < 0:
            return precos
        for row in valores[1:]:
            if idx_cod >= len(row):
                continue
            cod = str(row[idx_cod]).strip()
            if not cod:
                continue
            cd = parse_bool(row[idx_cd]) if (0 <= idx_cd < len(row)) else False
            pr = parse_float(row[idx_real], 0.0) if (0 <= idx_real < len(row)) else 0.0
            pu = parse_float(row[idx_unit], 0.0) if (0 <= idx_unit < len(row)) else 0.0
            preco_final = pr if (cd and pr > 0) else (pr if pr > 0 else pu)
            if preco_final > 0:
                precos[cod] = round(preco_final, 2)
    except Exception:
        pass
    return precos


def obter_precos_mes_anterior(sh_atual: gspread.Spreadsheet, mes: int, ano: int) -> Dict[str, float]:
    """Busca o mapa de preços do mês imediatamente anterior (incluindo virada de ano 12/AAAA-1 -> 01/AAAA)."""
    m_ant, a_ant = mes_anterior(mes, ano)
    if a_ant < 2026:
        return {}
    aba_ant = f"{m_ant:02d} {a_ant} Compras"
    try:
        sh_ref = sh_atual if a_ant == ano else abrir_planilha_ano(a_ant, criar_se_nao_existir=False)
        if sh_ref is None:
            return {}
        if aba_ant in listar_titulos_abas(sh_ref):
            return ler_mapa_precos_aba(sh_ref, aba_ant)
    except Exception:
        pass
    return {}


def criar_df_mes_de_catalogo(df_cat: pd.DataFrame, precos_ant: Dict[str, float]) -> pd.DataFrame:
    """Constrói uma nova aba mensal a partir do Catálogo curado, preenchendo preços zerados pelo mês anterior."""
    linhas = []
    for _, r in df_cat.iterrows():
        cod = str(r["Codigo"])
        p_cat = round(parse_float(r["UltimoPreco"], 0.0), 2)
        p_ant = round(parse_float(precos_ant.get(cod, 0.0), 0.0), 2)
        # Prioriza o preço do catálogo curado; se zerado, herda do mês imediatamente anterior
        preco = p_cat if p_cat > 0 else p_ant
        qp = max(0.001, parse_float(r["QtdPadrao"], 1.0))
        linhas.append(
            {
                "Codigo": cod,
                "Setor": str(r["Setor"]),
                "Produto": str(r["Produto"]),
                "Marca1": str(r["Marca1"]),
                "Marca2": str(r["Marca2"]),
                "Unidade": str(r["Unidade"]),
                "QtdPadrao": qp,
                "Comprar": False,
                "QtdPlanejada": qp,
                "PrecoUnit": preco,
                "SubtotalPrev": 0.0,
                "Comprado": False,
                "QtdReal": qp,
                "PrecoRealUnit": preco,
                "SubtotalReal": 0.0,
            }
        )
    return recalcular_subtotais_mes(pd.DataFrame(linhas))


def carregar_ou_criar_mes(
    sh: gspread.Spreadsheet,
    df_cat: pd.DataFrame,
    mes: int,
    ano: int,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Carrega a aba 'MM AAAA Compras' se já existir (sincronizando novos itens/metadados do catálogo e
    preenchendo preços zerados com mês anterior/catálogo) ou cria a aba nova.
    """
    nome_aba = f"{mes:02d} {ano} Compras"
    titulos = listar_titulos_abas(sh)
    precos_ant = obter_precos_mes_anterior(sh, mes, ano)
    cat_map = {str(r["Codigo"]): r for _, r in df_cat.iterrows()}
    cat_alterado = False

    # Atualiza preços zerados no catálogo se o mês anterior já tiver preço
    for idx, r in df_cat.iterrows():
        cod = str(r["Codigo"])
        if parse_float(r["UltimoPreco"], 0.0) <= 0.0 and precos_ant.get(cod, 0.0) > 0.0:
            df_cat.at[idx, "UltimoPreco"] = round(precos_ant[cod], 2)
            cat_alterado = True

    if nome_aba not in titulos:
        df_mes = criar_df_mes_de_catalogo(df_cat, precos_ant)
        salvar_mes(sh, df_mes, mes, ano)
        if cat_alterado:
            salvar_catalogo(sh, df_cat)
        return df_cat, df_mes

    ws = executar_com_retry(sh.worksheet, nome_aba)
    valores = ler_aba_valores(ws)
    if len(valores) < 2:
        df_mes = criar_df_mes_de_catalogo(df_cat, precos_ant)
        salvar_mes(sh, df_mes, mes, ano)
        return df_cat, df_mes

    cab = [str(c).strip() for c in valores[0]]
    linhas_raw = [r + [""] * (len(cab) - len(r)) for r in valores[1:] if any(str(x).strip() for x in r)]
    df_raw = pd.DataFrame(linhas_raw, columns=cab)

    for col in COLUNAS_MENSAL:
        if col not in df_raw.columns:
            df_raw[col] = ""

    df_raw["Codigo"] = df_raw["Codigo"].astype(str).str.strip()
    df_raw = df_raw[df_raw["Codigo"] != ""].copy()

    alterou_mes = False
    # Remove códigos obsoletos (se não foram comprados)
    mask_obs = df_raw["Codigo"].str.upper().isin(CODIGOS_OBSOLETOS) & (~df_raw["Comprado"].apply(parse_bool))
    if mask_obs.any():
        df_raw = df_raw[~mask_obs].copy()
        alterou_mes = True

    df_mes = recalcular_subtotais_mes(df_raw)

    # Sincroniza metadados do Catálogo e preenche preços 0.00 sem tocar em preços já preenchidos
    existentes = set(df_mes["Codigo"].tolist())
    for idx, row in df_mes.iterrows():
        cod = str(row["Codigo"])
        setor_norm = normalizar_setor_nome(row["Setor"])
        if setor_norm != row["Setor"]:
            df_mes.at[idx, "Setor"] = setor_norm
            alterou_mes = True

        if cod in cat_map:
            cr = cat_map[cod]
            for campo in ("Setor", "Produto", "Marca1", "Marca2", "Unidade"):
                if str(df_mes.at[idx, campo]) != str(cr[campo]):
                    df_mes.at[idx, campo] = str(cr[campo])
                    alterou_mes = True
            qp_cat = max(0.001, parse_float(cr["QtdPadrao"], 1.0))
            if abs(parse_float(df_mes.at[idx, "QtdPadrao"], 1.0) - qp_cat) > 1e-6:
                df_mes.at[idx, "QtdPadrao"] = qp_cat
                alterou_mes = True

            # Herda preço se estiver zerado
            p_ref = round(parse_float(cr["UltimoPreco"], 0.0), 2)
            if p_ref <= 0.0:
                p_ref = round(parse_float(precos_ant.get(cod, 0.0), 0.0), 2)
            if p_ref > 0.0:
                if parse_float(df_mes.at[idx, "PrecoUnit"], 0.0) <= 0.0:
                    df_mes.at[idx, "PrecoUnit"] = p_ref
                    alterou_mes = True
                if parse_float(df_mes.at[idx, "PrecoRealUnit"], 0.0) <= 0.0 and not bool(df_mes.at[idx, "Comprado"]):
                    df_mes.at[idx, "PrecoRealUnit"] = p_ref
                    alterou_mes = True

    # Adiciona itens do Catálogo que ainda não existem na aba do mês
    novas_linhas = []
    for _, cr in df_cat.iterrows():
        cod = str(cr["Codigo"])
        if cod not in existentes:
            p_ref = round(parse_float(cr["UltimoPreco"], 0.0), 2)
            if p_ref <= 0.0:
                p_ref = round(parse_float(precos_ant.get(cod, 0.0), 0.0), 2)
            qp = max(0.001, parse_float(cr["QtdPadrao"], 1.0))
            novas_linhas.append(
                {
                    "Codigo": cod,
                    "Setor": str(cr["Setor"]),
                    "Produto": str(cr["Produto"]),
                    "Marca1": str(cr["Marca1"]),
                    "Marca2": str(cr["Marca2"]),
                    "Unidade": str(cr["Unidade"]),
                    "QtdPadrao": qp,
                    "Comprar": False,
                    "QtdPlanejada": qp,
                    "PrecoUnit": p_ref,
                    "SubtotalPrev": 0.0,
                    "Comprado": False,
                    "QtdReal": qp,
                    "PrecoRealUnit": p_ref,
                    "SubtotalReal": 0.0,
                }
            )
            alterou_mes = True

    if novas_linhas:
        df_mes = pd.concat([df_mes, pd.DataFrame(novas_linhas)], ignore_index=True)

    df_mes = recalcular_subtotais_mes(df_mes)
    if alterou_mes:
        salvar_mes(sh, df_mes, mes, ano)
    if cat_alterado:
        salvar_catalogo(sh, df_cat)

    return df_cat, df_mes


def salvar_mes(sh: gspread.Spreadsheet, df_mes: pd.DataFrame, mes: int, ano: int):
    """Salva o DataFrame mensal na aba 'MM AAAA Compras' de forma atômica."""
    nome_aba = f"{mes:02d} {ano} Compras"
    df_calc = recalcular_subtotais_mes(df_mes)
    ws = garantir_aba(sh, nome_aba, COLUNAS_MENSAL, linhas=max(250, len(df_calc) + 30))
    linhas = [COLUNAS_MENSAL]
    for _, r in df_calc.iterrows():
        linhas.append(
            [
                str(r["Codigo"]),
                str(r["Setor"]),
                str(r["Produto"]),
                str(r["Marca1"]),
                str(r["Marca2"]),
                str(r["Unidade"]),
                round(parse_float(r["QtdPadrao"], 1.0), 3),
                bool(r["Comprar"]),
                round(parse_float(r["QtdPlanejada"], 0.0), 3),
                round(parse_float(r["PrecoUnit"], 0.0), 2),
                round(parse_float(r["SubtotalPrev"], 0.0), 2),
                bool(r["Comprado"]),
                round(parse_float(r["QtdReal"], 0.0), 3),
                round(parse_float(r["PrecoRealUnit"], 0.0), 2),
                round(parse_float(r["SubtotalReal"], 0.0), 2),
            ]
        )
    escrever_aba_seguro(ws, linhas)


def propagar_precos_para_catalogo_e_proximo_mes(
    sh_atual: gspread.Spreadsheet,
    df_cat: pd.DataFrame,
    precos_atualizados: Dict[str, float],
    mes: int,
    ano: int,
) -> pd.DataFrame:
    """
    Atualiza UltimoPreco no Catálogo e propaga os novos preços para o mês seguinte (N+1),
    se a aba do mês seguinte já existir, alterando apenas itens ainda NÃO comprados.
    """
    if not precos_atualizados:
        return df_cat

    novo_cat = df_cat.copy()
    alterou_cat = False
    for idx, r in novo_cat.iterrows():
        cod = str(r["Codigo"])
        if cod in precos_atualizados and precos_atualizados[cod] > 0:
            novo_p = round(parse_float(precos_atualizados[cod], 0.0), 2)
            if abs(parse_float(r["UltimoPreco"], 0.0) - novo_p) > 0.001:
                novo_cat.at[idx, "UltimoPreco"] = novo_p
                alterou_cat = True

    if alterou_cat:
        salvar_catalogo(sh_atual, novo_cat)

    # Propaga para Mês N+1 caso a aba já exista (inclusive virada 12/AAAA -> 01/AAAA+1)
    try:
        m_seg, a_seg = mes_seguinte(mes, ano)
        sh_seg = sh_atual if a_seg == ano else abrir_planilha_ano(a_seg, criar_se_nao_existir=False)
        if sh_seg is not None:
            aba_seg = f"{m_seg:02d} {a_seg} Compras"
            if aba_seg in listar_titulos_abas(sh_seg):
                ws_seg = executar_com_retry(sh_seg.worksheet, aba_seg)
                vals = ler_aba_valores(ws_seg)
                if len(vals) >= 2:
                    cab = [str(c).strip() for c in vals[0]]
                    rows = [r + [""] * (len(cab) - len(r)) for r in vals[1:] if any(str(x).strip() for x in r)]
                    df_seg = recalcular_subtotais_mes(pd.DataFrame(rows, columns=cab))
                    mudou_seg = False
                    for idx, r in df_seg.iterrows():
                        cod = str(r["Codigo"])
                        if cod in precos_atualizados and precos_atualizados[cod] > 0 and not bool(r["Comprado"]):
                            np = round(parse_float(precos_atualizados[cod], 0.0), 2)
                            if abs(parse_float(r["PrecoUnit"], 0.0) - np) > 0.001:
                                df_seg.at[idx, "PrecoUnit"] = np
                                df_seg.at[idx, "PrecoRealUnit"] = np
                                mudou_seg = True
                    if mudou_seg:
                        salvar_mes(sh_seg, df_seg, m_seg, a_seg)
    except Exception:
        pass

    return novo_cat


# ==============================================================================
# 5. RESUMO MENSAL (LEITURA FLEXÍVEL LEGADA + GRAVAÇÃO PRESERVANDO HISTÓRICO)
# ==============================================================================
def fechamento_padrao(mes_ano_str: str) -> Dict[str, Any]:
    """Estrutura padrão de fechamento financeiro do mês."""
    return {
        "MesAno": mes_ano_str,
        "DataCompra": agora_brt().strftime("%d/%m/%Y"),
        "TotalMercadoPrev": 0.0,
        "TotalFarmaciaPrev": 0.0,
        "TotalMercadoRealBruto": 0.0,
        "DescontoClube": 0.0,
        "TotalMercadoRealLiquido": 0.0,
        "TotalFarmaciaReal": 0.0,
        "PagFarmacia": "Dinheiro",
        "DinheiroMercado": 0.0,
        "TrocoMercado": 0.0,
        "BradescoDebito": 0.0,
        "BradescoCredito": 0.0,
        "MercadoPagoDebito": 0.0,
        "MercadoPagoCredito": 0.0,
        "NubankDebito": 0.0,
        "NubankCredito": 0.0,
        "TranspIdaPag": "Bradesco - Débito",
        "TranspIdaValor": 0.0,
        "TranspVoltaPag": "Bradesco - Débito",
        "TranspVoltaValor": 0.0,
        "TotalTransporte": 0.0,
        "TotalGeral": 0.0,
    }


def _resolver_valor_alias(row_dict: Dict[str, Any], chave_oficial: str, padrao: Any) -> Any:
    """Procura o valor usando o nome oficial ou qualquer alias legado (case-insensitive)."""
    mapa_lower = {normalizar_texto(k).replace("_", "").replace(" ", ""): v for k, v in row_dict.items()}
    candidatos = ALIASES_RESUMO.get(chave_oficial, [chave_oficial])
    for cand in candidatos:
        chave_n = normalizar_texto(cand).replace("_", "").replace(" ", "")
        if chave_n in mapa_lower and str(mapa_lower[chave_n]).strip() != "":
            return mapa_lower[chave_n]
    return padrao


def ler_todos_resumos(sh: gspread.Spreadsheet) -> Tuple[List[str], List[Dict[str, Any]]]:
    """Lê todas as linhas da aba Resumo_Mensal preservando compatibilidade com cabeçalhos antigos."""
    titulos = listar_titulos_abas(sh)
    if "Resumo_Mensal" not in titulos:
        return list(COLUNAS_RESUMO), []
    ws = executar_com_retry(sh.worksheet, "Resumo_Mensal")
    valores = ler_aba_valores(ws)
    if len(valores) < 2:
        cab = [str(c).strip() for c in valores[0]] if valores else list(COLUNAS_RESUMO)
        return cab or list(COLUNAS_RESUMO), []
    cab = [str(c).strip() for c in valores[0]]
    registros = []
    for row in valores[1:]:
        if not any(str(x).strip() for x in row):
            continue
        padded = list(row) + [""] * (len(cab) - len(row))
        registros.append(dict(zip(cab, padded)))
    return cab, registros


def normalizar_registro_resumo(raw_dict: Dict[str, Any], mes_ano_fallback: str = "") -> Dict[str, Any]:
    """Converte um dicionário de linha do Resumo_Mensal (legado ou novo) para o esquema padrão."""
    mes_ano = str(_resolver_valor_alias(raw_dict, "MesAno", mes_ano_fallback)).strip()
    base = fechamento_padrao(mes_ano or mes_ano_fallback)
    campos_str = {"MesAno", "DataCompra", "PagFarmacia", "TranspIdaPag", "TranspVoltaPag"}
    for k in COLUNAS_RESUMO:
        val = _resolver_valor_alias(raw_dict, k, base[k])
        if k in campos_str:
            s = str(val).strip()
            base[k] = s if s else base[k]
        else:
            base[k] = round(parse_float(val, base[k]), 2)
    if base["PagFarmacia"] not in FORMAS_PAGAMENTO:
        base["PagFarmacia"] = "Dinheiro"
    if base["TranspIdaPag"] not in FORMAS_PAGAMENTO:
        base["TranspIdaPag"] = "Bradesco - Débito"
    if base["TranspVoltaPag"] not in FORMAS_PAGAMENTO:
        base["TranspVoltaPag"] = "Bradesco - Débito"
    return base


def carregar_fechamento_mes(sh: gspread.Spreadsheet, mes_ano_str: str) -> Dict[str, Any]:
    """Busca o registro de fechamento de um mês específico na aba Resumo_Mensal."""
    _, registros = ler_todos_resumos(sh)
    alvo = normalizar_texto(mes_ano_str).replace("/", " ").replace("-", " ")
    for reg in registros:
        ma = str(_resolver_valor_alias(reg, "MesAno", "")).strip()
        ma_norm = normalizar_texto(ma).replace("/", " ").replace("-", " ")
        if ma_norm == alvo:
            return normalizar_registro_resumo(reg, mes_ano_str)
    return fechamento_padrao(mes_ano_str)


def calcular_totais_fechamento(df_mes: pd.DataFrame, fech: Dict[str, Any]) -> Dict[str, Any]:
    """Recalcula todos os totais consolidados a partir do DataFrame mensal e dos campos de caixa."""
    f = dict(fech)
    mask_farm = df_mes["Setor"].apply(eh_farmacia)
    mask_merc = ~mask_farm

    merc_prev = round(float(df_mes.loc[mask_merc, "SubtotalPrev"].sum()), 2)
    farm_prev = round(float(df_mes.loc[mask_farm, "SubtotalPrev"].sum()), 2)
    merc_bruto = round(float(df_mes.loc[mask_merc, "SubtotalReal"].sum()), 2)
    farm_real = round(float(df_mes.loc[mask_farm, "SubtotalReal"].sum()), 2)

    desc = max(0.0, round(parse_float(f.get("DescontoClube", 0.0)), 2))
    merc_liq = round(max(0.0, merc_bruto - desc), 2)

    din_merc = max(0.0, round(parse_float(f.get("DinheiroMercado", 0.0)), 2))
    troco = round(max(0.0, din_merc - merc_liq), 2)

    t_ida = max(0.0, round(parse_float(f.get("TranspIdaValor", 0.0)), 2))
    t_volta = max(0.0, round(parse_float(f.get("TranspVoltaValor", 0.0)), 2))
    t_total = round(t_ida + t_volta, 2)

    total_geral = round(merc_liq + farm_real + t_total, 2)

    f["TotalMercadoPrev"] = merc_prev
    f["TotalFarmaciaPrev"] = farm_prev
    f["TotalMercadoRealBruto"] = merc_bruto
    f["DescontoClube"] = desc
    f["TotalMercadoRealLiquido"] = merc_liq
    f["TotalFarmaciaReal"] = farm_real
    f["DinheiroMercado"] = din_merc
    f["TrocoMercado"] = troco
    f["TranspIdaValor"] = t_ida
    f["TranspVoltaValor"] = t_volta
    f["TotalTransporte"] = t_total
    f["TotalGeral"] = total_geral
    return f


def salvar_fechamento_mes(sh: gspread.Spreadsheet, fech_atualizado: Dict[str, Any]):
    """Salva ou atualiza o mês em Resumo_Mensal preservando todos os outros meses já gravados."""
    _, registros = ler_todos_resumos(sh)
    mes_ano_alvo = str(fech_atualizado["MesAno"]).strip()
    alvo_norm = normalizar_texto(mes_ano_alvo).replace("/", " ").replace("-", " ")

    lista_normalizada: List[Dict[str, Any]] = []
    encontrou = False
    for reg in registros:
        norm = normalizar_registro_resumo(reg)
        ma_n = normalizar_texto(norm["MesAno"]).replace("/", " ").replace("-", " ")
        if ma_n == alvo_norm:
            lista_normalizada.append(normalizar_registro_resumo(fech_atualizado, mes_ano_alvo))
            encontrou = True
        elif norm["MesAno"]:
            lista_normalizada.append(norm)

    if not encontrou:
        lista_normalizada.append(normalizar_registro_resumo(fech_atualizado, mes_ano_alvo))

    # Ordena por Mês/Ano (MM AAAA)
    def _chave_mes(d: Dict[str, Any]) -> Tuple[int, int]:
        m = re.match(r"^(\d{1,2})\D+(\d{4})$", str(d.get("MesAno", "")).strip())
        if m:
            return int(m.group(2)), int(m.group(1))
        return (9999, 99)

    lista_normalizada.sort(key=_chave_mes)

    ws = garantir_aba(sh, "Resumo_Mensal", COLUNAS_RESUMO, linhas=50)
    matriz = [COLUNAS_RESUMO]
    for item in lista_normalizada:
        matriz.append([item.get(col, "") for col in COLUNAS_RESUMO])
    escrever_aba_seguro(ws, matriz)


def aplicar_troca_mutua(df: pd.DataFrame, codigo_ativado: str, campo_flag: str):
    """Se um item de grupo mutuamente exclusivo for marcado, desmarca automaticamente seus conflitantes."""
    cod = str(codigo_ativado).strip().upper()
    for grupo_a, grupo_b in GRUPOS_TROCA_MUTUA:
        ga = [x.upper() for x in grupo_a]
        gb = [x.upper() for x in grupo_b]
        desmarcar = []
        if cod in ga:
            desmarcar = gb
        elif cod in gb:
            desmarcar = ga
        if desmarcar:
            mask = df["Codigo"].astype(str).str.upper().isin(desmarcar)
            if mask.any():
                df.loc[mask, campo_flag] = False


# ==============================================================================
# 6. GERADOR DE APLICATIVO HTML OFFLINE (100% PARIDADE + PRETO AMOLED + NEON)
# ==============================================================================
def gerar_html_offline(
    df_mes: pd.DataFrame,
    fech: Dict[str, Any],
    mes_ano_str: str,
) -> str:
    """Gera o aplicativo HTML autônomo para usar no celular 100% sem internet dentro do mercado."""
    itens_js = []
    for _, r in df_mes.iterrows():
        itens_js.append(
            {
                "Codigo": str(r["Codigo"]),
                "Setor": str(r["Setor"]),
                "Produto": str(r["Produto"]),
                "Marca1": str(r["Marca1"]),
                "Marca2": str(r["Marca2"]),
                "Unidade": str(r["Unidade"]),
                "QtdPadrao": round(parse_float(r["QtdPadrao"], 1.0), 3),
                "Comprar": bool(r["Comprar"]),
                "QtdPlanejada": round(parse_float(r["QtdPlanejada"], 1.0), 3),
                "PrecoUnit": round(parse_float(r["PrecoUnit"], 0.0), 2),
                "Comprado": bool(r["Comprado"]),
                "QtdReal": round(parse_float(r["QtdReal"], 1.0), 3),
                "PrecoRealUnit": round(parse_float(r["PrecoRealUnit"], 0.0), 2),
                "Fracionado": unidade_e_fracionada(str(r["Unidade"])),
            }
        )

    payload = {
        "versao": VERSAO_APP,
        "mesAno": mes_ano_str,
        "setorFarmacia": SETOR_FARMACIA,
        "ordemSetores": ORDEM_SETORES,
        "formasPagamento": FORMAS_PAGAMENTO,
        "gruposTroca": GRUPOS_TROCA_MUTUA,
        "itens": itens_js,
        "fechamento": fech,
    }
    json_inicial = json.dumps(payload, ensure_ascii=False).replace("</script>", "<\\/script>")
    logo_b64 = obter_logo_b64()
    logo_html = (
        f'<div class="logo-wrap"><img src="data:image/png;base64,{logo_b64}" width="{TAMANHO_LOGO_OFFLINE_PX}" alt="By Tiko"/></div>'
        if logo_b64
        else ""
    )

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>{mes_ano_str} Compras Offline — By Tiko</title>
<style>
  :root {{
    --bg: #000000;
    --card: #0a0a0c;
    --card-head: #0e1014;
    --border: #1f2937;
    --neon: #00c8ff;
    --green: #22c55e;
    --blue: #3b82f6;
    --amber: #f59e0b;
    --red: #ef4444;
    --text: #f8fafc;
    --muted: #94a3b8;
  }}
  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  body {{
    margin: 0;
    padding: 14px 12px 72px 12px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    max-width: 780px;
    margin-left: auto;
    margin-right: auto;
  }}
  .logo-wrap {{
    display: flex;
    justify-content: center;
    margin: 4px 0 8px 0;
  }}
  .logo-wrap img {{
    display: block;
    filter: drop-shadow(0 0 10px rgba(0, 200, 255, 0.35));
  }}
  .header-title {{
    text-align: center;
    margin: 0 0 4px 0;
    font-size: 1.25rem;
    font-weight: 800;
  }}
  .header-sub {{
    text-align: center;
    font-size: 0.78rem;
    color: var(--muted);
    margin-bottom: 12px;
  }}
  .kpis {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-bottom: 12px;
  }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 8px;
    text-align: center;
  }}
  .kpi-lbl {{ font-size: 0.7rem; color: var(--muted); }}
  .kpi-val {{ font-size: 1.02rem; font-weight: 800; margin-top: 3px; }}
  .kpi-val.green {{ color: #4ade80; }}
  .kpi-val.cyan {{ color: #38bdf8; }}
  .toolbar {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .btn {{
    border: 1px solid var(--border);
    background: #111318;
    color: var(--text);
    border-radius: 10px;
    padding: 10px 10px;
    font-size: 0.85rem;
    font-weight: 700;
    cursor: pointer;
    text-align: center;
  }}
  .btn.active {{
    background: #0c2338;
    border-color: var(--neon);
    color: #e0f2fe;
  }}
  .btn-green {{
    background: #14532d;
    border-color: #22c55e;
    color: #ecfdf5;
    width: 100%;
    padding: 13px;
    font-size: 0.95rem;
    margin-top: 8px;
  }}
  .btn-amber {{
    background: #451a03;
    border-color: #f59e0b;
    color: #fef3c7;
    width: 100%;
    padding: 13px;
    font-size: 0.95rem;
    margin-top: 8px;
  }}
  .btn-danger {{
    background: #2c0b0e;
    border-color: #991b1b;
    color: #fecaca;
    width: 100%;
    padding: 10px;
    font-size: 0.82rem;
    margin-top: 10px;
  }}
  .btn-skip {{
    background: #0b1929;
    border: 1px solid #0284c7;
    color: #bae6fd;
    width: 100%;
    padding: 9px 10px;
    border-radius: 9px;
    font-size: 0.82rem;
    font-weight: 700;
    margin-bottom: 10px;
    cursor: pointer;
  }}
  .sector {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 13px;
    margin-bottom: 10px;
    overflow: hidden;
    transition: border-color 0.2s, box-shadow 0.2s;
  }}
  .sector.proximo {{
    border: 2px solid var(--neon);
    box-shadow: 0 0 14px rgba(0, 200, 255, 0.38), inset 0 0 8px rgba(0, 200, 255, 0.12);
  }}
  .sector.concluido {{
    border-color: #14532d;
  }}
  .sector-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 12px 12px;
    background: var(--card-head);
    cursor: pointer;
    user-select: none;
  }}
  .sector-title {{
    font-size: 0.92rem;
    font-weight: 700;
    line-height: 1.3;
  }}
  .sector-sub {{
    font-size: 0.76rem;
    color: var(--muted);
    margin-top: 2px;
  }}
  .badge {{
    display: inline-block;
    font-size: 0.68rem;
    font-weight: 800;
    padding: 2px 7px;
    border-radius: 999px;
    margin-left: 6px;
    vertical-align: middle;
  }}
  .badge-prox {{
    background: rgba(0, 200, 255, 0.18);
    color: #38bdf8;
    border: 1px solid #00c8ff;
  }}
  .badge-ok {{
    background: rgba(34, 197, 94, 0.18);
    color: #4ade80;
    border: 1px solid #16a34a;
  }}
  .badge-skip {{
    background: rgba(148, 163, 184, 0.16);
    color: #cbd5e1;
    border: 1px solid #475569;
  }}
  .sector-body {{
    display: none;
    padding: 10px 10px 12px 10px;
    border-top: 1px solid #161b22;
  }}
  .sector.aberto .sector-body {{
    display: block;
  }}
  .item-card {{
    background: #050608;
    border: 1px solid #1e293b;
    border-radius: 10px;
    padding: 9px 10px;
    margin-bottom: 8px;
  }}
  .item-card.comprado {{
    border-color: #16a34a;
    background: #04140b;
  }}
  .item-top {{
    display: flex;
    align-items: flex-start;
    gap: 10px;
  }}
  .chk-wrap input[type="checkbox"] {{
    width: 24px;
    height: 24px;
    accent-color: #22c55e;
    margin-top: 2px;
    cursor: pointer;
  }}
  .item-info {{ flex: 1; min-width: 0; }}
  .item-name {{ font-weight: 700; font-size: 0.94rem; }}
  .item-meta {{ font-size: 0.76rem; color: var(--muted); margin-top: 2px; }}
  .item-inputs {{
    display: grid;
    grid-template-columns: 1fr 1fr auto;
    gap: 8px;
    align-items: end;
    margin-top: 8px;
  }}
  .field-lbl {{
    display: block;
    font-size: 0.7rem;
    color: var(--muted);
    margin-bottom: 3px;
  }}
  input[type="number"], input[type="text"], select {{
    width: 100%;
    background: #111318;
    border: 1px solid #2b3441;
    color: var(--text);
    border-radius: 8px;
    padding: 8px 8px;
    font-size: 0.95rem;
    font-weight: 600;
  }}
  .sub-pill {{
    font-size: 0.84rem;
    font-weight: 800;
    color: #4ade80;
    padding: 8px 4px;
    white-space: nowrap;
  }}
  .btn-cancel-plan {{
    background: transparent;
    border: 1px solid #7f1d1d;
    color: #fca5a5;
    border-radius: 7px;
    font-size: 0.72rem;
    padding: 4px 8px;
    cursor: pointer;
    margin-top: 6px;
  }}
  .panel {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 13px;
    padding: 12px;
    margin-top: 12px;
  }}
  .panel-title {{
    font-size: 0.96rem;
    font-weight: 800;
    margin: 0 0 10px 0;
  }}
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-bottom: 8px;
  }}
  .box-verde {{
    background: linear-gradient(135deg, #062816 0%, #09351e 100%);
    border: 1px solid #16a34a;
    border-radius: 11px;
    padding: 10px 12px;
    margin: 10px 0;
    font-size: 0.86rem;
    line-height: 1.55;
  }}
  .box-geral {{
    background: #0a0f18;
    border: 1px solid #1d4ed8;
    border-radius: 11px;
    padding: 10px 12px;
    margin: 10px 0;
    font-size: 0.86rem;
    line-height: 1.6;
  }}
  .status-msg {{
    margin-top: 8px;
    padding: 9px 10px;
    border-radius: 9px;
    font-size: 0.82rem;
    display: none;
  }}
  .status-msg.ok {{ display: block; background: #052e16; border: 1px solid #16a34a; color: #bbf7d0; }}
  .status-msg.err {{ display: block; background: #450a0a; border: 1px solid #ef4444; color: #fecaca; }}
</style>
</head>
<body>
  {logo_html}
  <h1 class="header-title">🛒 Compras Offline — {mes_ano_str}</h1>
  <div class="header-sub">Versão {VERSAO_APP} • Salvo automaticamente na memória do celular</div>

  <div class="kpis">
    <div class="kpi">
      <div class="kpi-lbl">🛒 Mercado Líq.</div>
      <div class="kpi-val green" id="kpiMercado">R$ 0,00</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">💊 Farmácia</div>
      <div class="kpi-val cyan" id="kpiFarmacia">R$ 0,00</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">✅ Carrinho</div>
      <div class="kpi-val" id="kpiItens">0/0</div>
    </div>
  </div>

  <div class="toolbar">
    <button class="btn active" id="btnModoPlan" onclick="setFiltro('plan')">🎯 Só Planejados</button>
    <button class="btn" id="btnModoTodos" onclick="setFiltro('todos')">📋 Todos (Preços)</button>
    <button class="btn" onclick="abrirTodos(true)">📂 Abrir Todos</button>
    <button class="btn" onclick="abrirTodos(false)">📁 Fechar Todos</button>
  </div>

  <!-- Adicionar item extra rápido -->
  <div class="sector" id="secExtraWrap">
    <div class="sector-head" onclick="toggleExtraPanel()">
      <div class="sector-title">➕ Adicionar Item Extra de Última Hora</div>
      <div>▾</div>
    </div>
    <div class="sector-body" id="bodyExtra">
      <div class="grid-2">
        <div>
          <label class="field-lbl">Produto</label>
          <input type="text" id="extProd" placeholder="Ex.: Panetone" />
        </div>
        <div>
          <label class="field-lbl">Setor</label>
          <select id="extSetor"></select>
        </div>
      </div>
      <div class="grid-2">
        <div>
          <label class="field-lbl">Marca / Detalhe</label>
          <input type="text" id="extMarca" placeholder="Opcional" />
        </div>
        <div>
          <label class="field-lbl">Unidade</label>
          <input type="text" id="extUnid" value="Unidade" />
        </div>
      </div>
      <div class="grid-2">
        <div>
          <label class="field-lbl">Quantidade</label>
          <input type="number" step="any" inputmode="decimal" id="extQtd" value="1" onfocus="limparZero(this)" />
        </div>
        <div>
          <label class="field-lbl">Preço Unit. (R$)</label>
          <input type="number" step="any" inputmode="decimal" id="extPreco" value="0" onfocus="limparZero(this)" />
        </div>
      </div>
      <button class="btn btn-green" onclick="adicionarExtra()">✅ Incluir no Carrinho</button>
    </div>
  </div>

  <!-- Lista de Setores -->
  <div id="listaSetores"></div>

  <!-- Fechamento do Caixa -->
  <div class="panel">
    <div class="panel-title">🧾 Fechamento do Caixa (Mercado & Transporte)</div>
    <div class="grid-2">
      <div>
        <label class="field-lbl">📅 Data da Compra</label>
        <input type="text" id="fData" onchange="atualizarFech('DataCompra', this.value)" />
      </div>
      <div>
        <label class="field-lbl">🏷️ Desconto Clube (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fClube" onfocus="limparZero(this)" oninput="atualizarFechNum('DescontoClube', this.value)" />
      </div>
    </div>
    <div style="margin-bottom:8px;">
      <label class="field-lbl">💵 1º Pagamento — Dinheiro no Mercado (R$)</label>
      <input type="number" step="any" inputmode="decimal" id="fDinheiro" onfocus="limparZero(this)" oninput="atualizarFechNum('DinheiroMercado', this.value)" />
    </div>

    <div class="box-verde" id="boxCaixaVerde"></div>

    <div class="grid-2">
      <div>
        <label class="field-lbl">Bradesco - Débito (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fBradDeb" onfocus="limparZero(this)" oninput="atualizarFechNum('BradescoDebito', this.value)" />
      </div>
      <div>
        <label class="field-lbl">Bradesco - Crédito (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fBradCred" onfocus="limparZero(this)" oninput="atualizarFechNum('BradescoCredito', this.value)" />
      </div>
      <div>
        <label class="field-lbl">Mercado Pago - Débito (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fMpDeb" onfocus="limparZero(this)" oninput="atualizarFechNum('MercadoPagoDebito', this.value)" />
      </div>
      <div>
        <label class="field-lbl">Mercado Pago - Crédito (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fMpCred" onfocus="limparZero(this)" oninput="atualizarFechNum('MercadoPagoCredito', this.value)" />
      </div>
      <div>
        <label class="field-lbl">Nubank - Débito (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fNuDeb" onfocus="limparZero(this)" oninput="atualizarFechNum('NubankDebito', this.value)" />
      </div>
      <div>
        <label class="field-lbl">Nubank - Crédito (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fNuCred" onfocus="limparZero(this)" oninput="atualizarFechNum('NubankCredito', this.value)" />
      </div>
    </div>

    <div class="grid-2">
      <div>
        <label class="field-lbl">🚕 Transporte Ida (Pag.)</label>
        <select id="fTIdaPag" onchange="atualizarFech('TranspIdaPag', this.value)"></select>
      </div>
      <div>
        <label class="field-lbl">🚕 Transporte Ida (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fTIdaVal" onfocus="limparZero(this)" oninput="atualizarFechNum('TranspIdaValor', this.value)" />
      </div>
      <div>
        <label class="field-lbl">🚕 Transporte Volta (Pag.)</label>
        <select id="fTVoltaPag" onchange="atualizarFech('TranspVoltaPag', this.value)"></select>
      </div>
      <div>
        <label class="field-lbl">🚕 Transporte Volta (R$)</label>
        <input type="number" step="any" inputmode="decimal" id="fTVoltaVal" onfocus="limparZero(this)" oninput="atualizarFechNum('TranspVoltaValor', this.value)" />
      </div>
    </div>

    <div class="box-geral" id="boxTotalGeral"></div>
  </div>

  <!-- Exportação / Sincronização -->
  <div class="panel">
    <div class="panel-title">📤 Voltar para Casa (Sincronizar no Wi-Fi)</div>
    <button class="btn btn-green" onclick="baixarRetornoJson()">💾 Baixar Retorno ({mes_ano_str} Compras Retorno.json)</button>
    <button class="btn btn-amber" onclick="copiarCodigoRetorno()">📋 Copiar Código de Retorno (Colar no App)</button>
    <div id="statusExport" class="status-msg"></div>
    <button class="btn btn-danger" id="btnResetMem" onclick="resetarMemoria()">🔄 Restaurar Memória Inicial (Limpar Edições Locais)</button>
  </div>

<script>
const DADOS_INICIAIS = {json_inicial};
const STORAGE_KEY = "compras_offline_" + DADOS_INICIAIS.mesAno.replace(/\\s+/g, "_");

let estado = null;
let filtroAtual = "plan";
let setoresAbertos = {{}};
let setoresPulados = {{}};
let confirmReset = false;

function num(v) {{
  if (v === null || v === undefined || v === "") return 0;
  const s = String(v).replace(",", ".");
  const n = parseFloat(s);
  return isNaN(n) ? 0 : n;
}}

function fmtBRL(v) {{
  const n = num(v);
  return (n < 0 ? "-R$ " : "R$ ") + Math.abs(n).toFixed(2).replace(".", ",").replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ".");
}}

function limparZero(el) {{
  const v = num(el.value);
  if (v === 0) {{
    el.value = "";
  }} else {{
    setTimeout(() => {{ try {{ el.select(); }} catch(e) {{}} }}, 10);
  }}
}}

function carregarEstado() {{
  try {{
    const salvo = localStorage.getItem(STORAGE_KEY);
    if (salvo) {{
      const parsed = JSON.parse(salvo);
      if (parsed && Array.isArray(parsed.itens)) {{
        estado = parsed;
        if (!estado.fechamento) estado.fechamento = JSON.parse(JSON.stringify(DADOS_INICIAIS.fechamento));
        if (!estado.setoresPulados) estado.setoresPulados = {{}};
        setoresPulados = estado.setoresPulados;
        return;
      }}
    }}
  }} catch (e) {{}}
  estado = JSON.parse(JSON.stringify(DADOS_INICIAIS));
  estado.setoresPulados = {{}};
  setoresPulados = estado.setoresPulados;
}}

function salvarEstado() {{
  try {{
    estado.setoresPulados = setoresPulados;
    localStorage.setItem(STORAGE_KEY, JSON.stringify(estado));
  }} catch (e) {{}}
}}

function ehFarmacia(s) {{
  return String(s || "").toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").includes("farmac");
}}

function popularSelects() {{
  const selExt = document.getElementById("extSetor");
  selExt.innerHTML = "";
  DADOS_INICIAIS.ordemSetores.forEach(s => {{
    const o = document.createElement("option");
    o.value = s;
    o.textContent = s;
    selExt.appendChild(o);
  }});
  selExt.value = DADOS_INICIAIS.ordemSetores[DADOS_INICIAIS.ordemSetores.length - 1];

  ["fTIdaPag", "fTVoltaPag"].forEach(id => {{
    const sel = document.getElementById(id);
    sel.innerHTML = "";
    DADOS_INICIAIS.formasPagamento.forEach(fp => {{
      const o = document.createElement("option");
      o.value = fp;
      o.textContent = fp;
      sel.appendChild(o);
    }});
  }});
}}

function preencherFechamentoInputs() {{
  const f = estado.fechamento;
  document.getElementById("fData").value = f.DataCompra || "";
  document.getElementById("fClube").value = num(f.DescontoClube) ? num(f.DescontoClube).toFixed(2) : "0.00";
  document.getElementById("fDinheiro").value = num(f.DinheiroMercado) ? num(f.DinheiroMercado).toFixed(2) : "0.00";
  document.getElementById("fBradDeb").value = num(f.BradescoDebito) ? num(f.BradescoDebito).toFixed(2) : "0.00";
  document.getElementById("fBradCred").value = num(f.BradescoCredito) ? num(f.BradescoCredito).toFixed(2) : "0.00";
  document.getElementById("fMpDeb").value = num(f.MercadoPagoDebito) ? num(f.MercadoPagoDebito).toFixed(2) : "0.00";
  document.getElementById("fMpCred").value = num(f.MercadoPagoCredito) ? num(f.MercadoPagoCredito).toFixed(2) : "0.00";
  document.getElementById("fNuDeb").value = num(f.NubankDebito) ? num(f.NubankDebito).toFixed(2) : "0.00";
  document.getElementById("fNuCred").value = num(f.NubankCredito) ? num(f.NubankCredito).toFixed(2) : "0.00";
  document.getElementById("fTIdaPag").value = f.TranspIdaPag || "Bradesco - Débito";
  document.getElementById("fTIdaVal").value = num(f.TranspIdaValor) ? num(f.TranspIdaValor).toFixed(2) : "0.00";
  document.getElementById("fTVoltaPag").value = f.TranspVoltaPag || "Bradesco - Débito";
  document.getElementById("fTVoltaVal").value = num(f.TranspVoltaValor) ? num(f.TranspVoltaValor).toFixed(2) : "0.00";
}}

function atualizarFech(campo, val) {{
  estado.fechamento[campo] = val;
  salvarEstado();
  atualizarKPIs();
}}

function atualizarFechNum(campo, val) {{
  estado.fechamento[campo] = Math.max(0, num(val));
  salvarEstado();
  atualizarKPIs();
}}

function setFiltro(modo) {{
  filtroAtual = modo;
  document.getElementById("btnModoPlan").classList.toggle("active", modo === "plan");
  document.getElementById("btnModoTodos").classList.toggle("active", modo === "todos");
  renderSetores();
}}

function abrirTodos(abrir) {{
  DADOS_INICIAIS.ordemSetores.forEach(s => {{
    setoresAbertos[s] = abrir;
  }});
  renderSetores();
}}

function toggleExtraPanel() {{
  document.getElementById("secExtraWrap").classList.toggle("aberto");
}}

function obterProximoSetor(grupos) {{
  for (const s of DADOS_INICIAIS.ordemSetores) {{
    const arr = grupos[s] || [];
    if (arr.length === 0) continue;
    const planejados = arr.filter(x => x.Comprar || x.Comprado);
    if (planejados.length === 0) continue;
    const todosComp = planejados.every(x => x.Comprado);
    if (!todosComp && !setoresPulados[s]) {{
      return s;
    }}
  }}
  return null;
}}

function toggleSetor(setor) {{
  const estavaAberto = !!setoresAbertos[setor];
  if (estavaAberto) {{
    // Ao fechar um setor aberto que ainda tinha pendentes, assume que o usuário encerrou esse corredor e avança o foco
    setoresAbertos[setor] = false;
    const itensS = estado.itens.filter(x => x.Setor === setor && (x.Comprar || x.Comprado));
    const todosComp = itensS.length > 0 && itensS.every(x => x.Comprado);
    if (!todosComp && itensS.length > 0) {{
      setoresPulados[setor] = true;
    }}
  }} else {{
    // Ao abrir um setor mais à frente, marca os anteriores ainda pendentes como fechados/pulados
    const idxAtual = DADOS_INICIAIS.ordemSetores.indexOf(setor);
    for (let i = 0; i < idxAtual; i++) {{
      const sAnt = DADOS_INICIAIS.ordemSetores[i];
      const itensAnt = estado.itens.filter(x => x.Setor === sAnt && (x.Comprar || x.Comprado));
      if (itensAnt.length > 0 && !itensAnt.every(x => x.Comprado)) {{
        setoresPulados[sAnt] = true;
        setoresAbertos[sAnt] = false;
      }}
    }}
    delete setoresPulados[setor];
    setoresAbertos[setor] = true;
  }}
  salvarEstado();
  renderSetores();
}}

function pularSetor(setor) {{
  setoresPulados[setor] = true;
  setoresAbertos[setor] = false;
  salvarEstado();
  renderSetores();
}}

function aplicarTrocaOffline(codigoAtivado) {{
  const cod = String(codigoAtivado).toUpperCase();
  (DADOS_INICIAIS.gruposTroca || []).forEach(par => {{
    const ga = par[0].map(x => x.toUpperCase());
    const gb = par[1].map(x => x.toUpperCase());
    let alvo = [];
    if (ga.includes(cod)) alvo = gb;
    else if (gb.includes(cod)) alvo = ga;
    if (alvo.length) {{
      estado.itens.forEach(it => {{
        if (alvo.includes(String(it.Codigo).toUpperCase())) {{
          it.Comprado = false;
          it.Comprar = false;
        }}
      }});
    }}
  }});
}}

function toggleComprado(idx, marcado) {{
  const it = estado.itens[idx];
  it.Comprado = !!marcado;
  if (marcado) {{
    if (num(it.QtdReal) <= 0) it.QtdReal = num(it.QtdPlanejada) > 0 ? num(it.QtdPlanejada) : 1;
    if (num(it.PrecoRealUnit) <= 0 && num(it.PrecoUnit) > 0) it.PrecoRealUnit = num(it.PrecoUnit);
    aplicarTrocaOffline(it.Codigo);
  }}
  // Se completou todos os itens planejados do setor, fecha automaticamente e avança o brilho neon
  const s = it.Setor;
  const planSetor = estado.itens.filter(x => x.Setor === s && (x.Comprar || x.Comprado));
  if (planSetor.length > 0 && planSetor.every(x => x.Comprado)) {{
    setoresAbertos[s] = false;
    delete setoresPulados[s];
  }}
  salvarEstado();
  renderSetores();
}}

function editarQtd(idx, val) {{
  estado.itens[idx].QtdReal = Math.max(0, num(val));
  salvarEstado();
  atualizarSubItem(idx);
  atualizarKPIs();
}}

function editarPreco(idx, val) {{
  const p = Math.max(0, num(val));
  estado.itens[idx].PrecoRealUnit = p;
  if (num(estado.itens[idx].PrecoUnit) <= 0 && p > 0) {{
    estado.itens[idx].PrecoUnit = p;
  }}
  salvarEstado();
  atualizarSubItem(idx);
  atualizarKPIs();
}}

function cancelarPlanejado(idx) {{
  estado.itens[idx].Comprar = false;
  estado.itens[idx].Comprado = false;
  salvarEstado();
  renderSetores();
}}

function adicionarExtra() {{
  const prod = document.getElementById("extProd").value.trim();
  if (!prod) return;
  const setor = document.getElementById("extSetor").value;
  const marca = document.getElementById("extMarca").value.trim();
  const unid = document.getElementById("extUnid").value.trim() || "Unidade";
  const qtd = Math.max(0.001, num(document.getElementById("extQtd").value) || 1);
  const preco = Math.max(0, num(document.getElementById("extPreco").value));

  let maxN = 81;
  estado.itens.forEach(it => {{
    const m = String(it.Codigo).match(/^#(\\d+)$/);
    if (m) maxN = Math.max(maxN, parseInt(m[1], 10));
  }});
  const novoCod = ehFarmacia(setor) ? ("F" + (estado.itens.filter(x => ehFarmacia(x.Setor)).length + 1)) : ("#" + (maxN + 1));

  estado.itens.push({{
    Codigo: novoCod,
    Setor: setor,
    Produto: prod,
    Marca1: marca,
    Marca2: "",
    Unidade: unid,
    QtdPadrao: qtd,
    Comprar: true,
    QtdPlanejada: qtd,
    PrecoUnit: preco,
    Comprado: true,
    QtdReal: qtd,
    PrecoRealUnit: preco,
    Fracionado: unid.toLowerCase().includes("kg")
  }});

  document.getElementById("extProd").value = "";
  document.getElementById("extMarca").value = "";
  document.getElementById("extQtd").value = "1";
  document.getElementById("extPreco").value = "0";
  document.getElementById("secExtraWrap").classList.remove("aberto");
  salvarEstado();
  renderSetores();
}}

function atualizarSubItem(idx) {{
  const it = estado.itens[idx];
  const el = document.getElementById("sub_" + idx);
  if (el) {{
    const sub = it.Comprado ? num(it.QtdReal) * num(it.PrecoRealUnit) : 0;
    el.textContent = fmtBRL(sub);
  }}
}}

function atualizarKPIs() {{
  let mercBruto = 0;
  let farmReal = 0;
  let totalPlan = 0;
  let totalComp = 0;

  estado.itens.forEach(it => {{
    if (it.Comprar || it.Comprado) totalPlan++;
    if (it.Comprado) {{
      totalComp++;
      const sub = Math.round(num(it.QtdReal) * num(it.PrecoRealUnit) * 100) / 100;
      if (ehFarmacia(it.Setor)) farmReal += sub;
      else mercBruto += sub;
    }}
  }});

  const f = estado.fechamento;
  const clube = Math.max(0, num(f.DescontoClube));
  const mercLiq = Math.max(0, mercBruto - clube);
  const dinMerc = Math.max(0, num(f.DinheiroMercado));
  const troco = Math.max(0, dinMerc - mercLiq);
  const faltaCartao = Math.max(0, mercLiq - dinMerc);
  const transpTotal = Math.max(0, num(f.TranspIdaValor)) + Math.max(0, num(f.TranspVoltaValor));
  const totalGeral = mercLiq + farmReal + transpTotal;
  const pagFarm = f.PagFarmacia || "Dinheiro";

  let dinTotalDia = Math.min(dinMerc, mercLiq);
  if (pagFarm === "Dinheiro") dinTotalDia += farmReal;
  if ((f.TranspIdaPag || "") === "Dinheiro") dinTotalDia += Math.max(0, num(f.TranspIdaValor));
  if ((f.TranspVoltaPag || "") === "Dinheiro") dinTotalDia += Math.max(0, num(f.TranspVoltaValor));

  document.getElementById("kpiMercado").textContent = fmtBRL(mercLiq);
  document.getElementById("kpiFarmacia").textContent = fmtBRL(farmReal);
  document.getElementById("kpiItens").textContent = totalComp + "/" + totalPlan;

  const linhaSaldo = dinMerc >= mercLiq
    ? `🪙 <b>Troco previsto no Mercado:</b> ${{fmtBRL(troco)}}`
    : `💳 <b>Restante para Cartões no Mercado:</b> ${{fmtBRL(faltaCartao)}}`;

  document.getElementById("boxCaixaVerde").innerHTML =
    `🛒 <b>Supermercado Bruto:</b> ${{fmtBRL(mercBruto)}} – <b>Clube:</b> ${{fmtBRL(clube)}} = <b>Líquido: ${{fmtBRL(mercLiq)}}</b><br>` +
    `${{linhaSaldo}}<br>` +
    `<span style="font-size:0.76rem;color:#a7f3d0;">(Farmácia ${{fmtBRL(farmReal)}} paga em ${{pagFarm}} — contabilizada no Total Geral abaixo)</span>`;

  document.getElementById("boxTotalGeral").innerHTML =
    `🛒 <b>Supermercado Líquido:</b> ${{fmtBRL(mercLiq)}}<br>` +
    `💊 <b>Farmácia (${{pagFarm}}):</b> ${{fmtBRL(farmReal)}}<br>` +
    `🚕 <b>Transporte (Ida + Volta):</b> ${{fmtBRL(transpTotal)}}<br>` +
    `💵 <b>Total gasto em Dinheiro no dia:</b> ${{fmtBRL(dinTotalDia)}}<br>` +
    `<div style="margin-top:6px;padding-top:6px;border-top:1px solid #1e3a8a;font-size:0.96rem;">` +
    `🏁 <b>TOTAL GERAL DO DIA: ${{fmtBRL(totalGeral)}}</b></div>`;
}}

function renderSetores() {{
  const wrap = document.getElementById("listaSetores");
  const grupos = {{}};
  DADOS_INICIAIS.ordemSetores.forEach(s => {{ grupos[s] = []; }});

  estado.itens.forEach((it, idx) => {{
    if (!grupos[it.Setor]) grupos[it.Setor] = [];
    grupos[it.Setor].push({{ item: it, idx: idx }});
  }});

  const gruposSimples = {{}};
  Object.keys(grupos).forEach(s => {{ gruposSimples[s] = grupos[s].map(o => o.item); }});
  const proximoSetor = obterProximoSetor(gruposSimples);

  let html = "";
  DADOS_INICIAIS.ordemSetores.forEach(setor => {{
    const todos = grupos[setor] || [];
    const visiveis = filtroAtual === "plan"
      ? todos.filter(o => o.item.Comprar || o.item.Comprado)
      : todos;
    if (visiveis.length === 0) return;

    const plan = todos.filter(o => o.item.Comprar || o.item.Comprado);
    const comp = plan.filter(o => o.item.Comprado);
    const totalSetor = comp.reduce((acc, o) => acc + (num(o.item.QtdReal) * num(o.item.PrecoRealUnit)), 0);
    const concluido = plan.length > 0 && comp.length === plan.length;
    const pulado = !!setoresPulados[setor] && !concluido;
    const eProx = setor === proximoSetor;
    const aberto = !!setoresAbertos[setor];

    let badge = "";
    if (concluido) badge = '<span class="badge badge-ok">✅ CONCLUÍDO</span>';
    else if (eProx) badge = '<span class="badge badge-prox">⚡ PRÓXIMO</span>';
    else if (pulado) badge = '<span class="badge badge-skip">⏭️ FECHADO</span>';

    const classes = ["sector"];
    if (aberto) classes.push("aberto");
    if (eProx) classes.push("proximo");
    if (concluido) classes.push("concluido");

    const safeSetor = setor.replace(/'/g, "\\\\'");
    html += `<div class="${{classes.join(" ")}}">`;
    html += `<div class="sector-head" onclick="toggleSetor('${{safeSetor}}')">`;
    html += `<div><div class="sector-title">${{setor}}${{badge}}</div>`;
    html += `<div class="sector-sub">${{comp.length}}/${{plan.length}} comprados • ${{fmtBRL(totalSetor)}}</div></div>`;
    html += `<div>${{aberto ? "▴" : "▾"}}</div>`;
    html += `</div>`;

    html += `<div class="sector-body">`;
    if (ehFarmacia(setor)) {{
      const pagAtual = estado.fechamento.PagFarmacia || "Dinheiro";
      html += `<div style="margin-bottom:10px;">`;
      html += `<label class="field-lbl">💊 Forma de Pagamento da Farmácia</label>`;
      html += `<select onchange="atualizarFech('PagFarmacia', this.value)">`;
      DADOS_INICIAIS.formasPagamento.forEach(fp => {{
        html += `<option value="${{fp}}" ${{fp === pagAtual ? "selected" : ""}}>${{fp}}</option>`;
      }});
      html += `</select></div>`;
    }}

    if (!concluido && plan.length > 0) {{
      html += `<button class="btn-skip" onclick="pularSetor('${{safeSetor}}')">⏭️ Fechar setor e passar ⚡ PRÓXIMO ao seguinte</button>`;
    }}

    visiveis.forEach(o => {{
      const it = o.item;
      const idx = o.idx;
      const sub = it.Comprado ? num(it.QtdReal) * num(it.PrecoRealUnit) : 0;
      const marcas = [it.Marca1, it.Marca2].filter(Boolean).join(" • ");
      const qtdVal = it.Fracionado ? num(it.QtdReal).toFixed(3) : String(num(it.QtdReal));
      const precoVal = num(it.PrecoRealUnit).toFixed(2);

      html += `<div class="item-card ${{it.Comprado ? "comprado" : ""}}">`;
      html += `<div class="item-top">`;
      html += `<div class="chk-wrap"><input type="checkbox" ${{it.Comprado ? "checked" : ""}} onchange="toggleComprado(${{idx}}, this.checked)"/></div>`;
      html += `<div class="item-info">`;
      html += `<div class="item-name">${{it.Produto}}</div>`;
      html += `<div class="item-meta">${{it.Codigo}} ${{marcas ? "• " + marcas : ""}} (${{it.Unidade}})</div>`;
      html += `</div></div>`;

      html += `<div class="item-inputs">`;
      html += `<div><label class="field-lbl">Qtd (${{it.Unidade}})</label><input type="number" step="any" inputmode="decimal" value="${{qtdVal}}" onfocus="limparZero(this)" oninput="editarQtd(${{idx}}, this.value)"/></div>`;
      html += `<div><label class="field-lbl">Preço Unit. (R$)</label><input type="number" step="any" inputmode="decimal" value="${{precoVal}}" onfocus="limparZero(this)" oninput="editarPreco(${{idx}}, this.value)"/></div>`;
      html += `<div class="sub-pill" id="sub_${{idx}}">${{fmtBRL(sub)}}</div>`;
      html += `</div>`;

      if (it.Comprar && !it.Comprado) {{
        html += `<button class="btn-cancel-plan" onclick="cancelarPlanejado(${{idx}})">🚫 Cancelar Plan. (não vai para Faltou)</button>`;
      }}
      html += `</div>`;
    }});

    html += `</div></div>`;
  }});

  wrap.innerHTML = html || '<div class="panel" style="text-align:center;color:#94a3b8;">Nenhum item neste filtro. Toque em "📋 Todos (Preços)" para ver o catálogo completo.</div>';
  atualizarKPIs();
}}

function montarPacoteRetorno() {{
  return JSON.stringify({{
    versao: VERSAO_APP_JS,
    mesAno: estado.mesAno,
    geradoEm: new Date().toISOString(),
    itens: estado.itens,
    fechamento: estado.fechamento
  }});
}}
const VERSAO_APP_JS = "{VERSAO_APP}";

function mostrarStatus(msg, ok) {{
  const el = document.getElementById("statusExport");
  el.textContent = msg;
  el.className = "status-msg " + (ok ? "ok" : "err");
}}

function baixarRetornoJson() {{
  try {{
    const dados = montarPacoteRetorno();
    const blob = new Blob([dados], {{ type: "application/json;charset=utf-8" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = estado.mesAno + " Compras Retorno.json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    mostrarStatus("✅ Arquivo de retorno baixado! Agora envie na guia Compras (Mercado) no Wi-Fi.", true);
  }} catch (e) {{
    mostrarStatus("❌ Erro ao gerar arquivo: " + e.message, false);
  }}
}}

async function copiarCodigoRetorno() {{
  const dados = montarPacoteRetorno();
  try {{
    await navigator.clipboard.writeText(dados);
    mostrarStatus("✅ Código copiado! Abra o app no Wi-Fi → Modo Offline → Colar Código.", true);
  }} catch (e) {{
    const ta = document.createElement("textarea");
    ta.value = dados;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
    mostrarStatus("✅ Código copiado! Cole na aba de sincronização no Wi-Fi.", true);
  }}
}}

function resetarMemoria() {{
  const btn = document.getElementById("btnResetMem");
  if (!confirmReset) {{
    confirmReset = true;
    btn.textContent = "⚠️ Toque novamente para CONFIRMAR limpeza da memória local";
    setTimeout(() => {{
      confirmReset = false;
      btn.textContent = "🔄 Restaurar Memória Inicial (Limpar Edições Locais)";
    }}, 5000);
    return;
  }}
  localStorage.removeItem(STORAGE_KEY);
  confirmReset = false;
  btn.textContent = "🔄 Restaurar Memória Inicial (Limpar Edições Locais)";
  carregarEstado();
  preencherFechamentoInputs();
  renderSetores();
  mostrarStatus("🔄 Memória local restaurada para o estado inicial baixado de casa.", true);
}}

// Inicialização
carregarEstado();
popularSelects();
preencherFechamentoInputs();
renderSetores();
</script>
</body>
</html>
"""
    return html


def processar_retorno_offline(
    sh: gspread.Spreadsheet,
    df_cat: pd.DataFrame,
    df_mes: pd.DataFrame,
    fech_atual: Dict[str, Any],
    pacote_json: str,
    mes: int,
    ano: int,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any], str]:
    """Sincroniza o JSON de retorno do HTML Offline com a aba do mês, Resumo_Mensal e Catálogo."""
    dados = json.loads(pacote_json)
    itens_ret = dados.get("itens", [])
    fech_ret = dados.get("fechamento", {})
    if not isinstance(itens_ret, list) or not itens_ret:
        raise ValueError("O pacote de retorno não contém itens válidos.")

    df_novo = df_mes.copy()
    mapa_idx = {str(r["Codigo"]): idx for idx, r in df_novo.iterrows()}
    precos_upd: Dict[str, float] = {}
    novos_extras = []
    novos_cat = []

    for it in itens_ret:
        cod = str(it.get("Codigo", "")).strip()
        if not cod:
            continue
        comprar = parse_bool(it.get("Comprar", False))
        comprado = parse_bool(it.get("Comprado", False))
        qtd_plan = max(0.0, parse_float(it.get("QtdPlanejada", 1.0), 1.0))
        qtd_real = max(0.0, parse_float(it.get("QtdReal", 1.0), 1.0))
        preco_real = max(0.0, round(parse_float(it.get("PrecoRealUnit", 0.0), 0.0), 2))
        preco_unit = max(0.0, round(parse_float(it.get("PrecoUnit", 0.0), 0.0), 2))

        if preco_real > 0:
            precos_upd[cod] = preco_real
        elif preco_unit > 0:
            precos_upd[cod] = preco_unit

        if cod in mapa_idx:
            idx = mapa_idx[cod]
            df_novo.at[idx, "Comprar"] = comprar
            df_novo.at[idx, "Comprado"] = comprado
            df_novo.at[idx, "QtdReal"] = qtd_real
            if preco_real > 0:
                df_novo.at[idx, "PrecoRealUnit"] = preco_real
                # Protege o preço planejado original se já existia (>0); se era 0, preenche
                if parse_float(df_novo.at[idx, "PrecoUnit"], 0.0) <= 0:
                    df_novo.at[idx, "PrecoUnit"] = preco_real
        else:
            setor_it = normalizar_setor_nome(it.get("Setor", SETOR_BEBIDAS))
            unid_it = str(it.get("Unidade", "Unidade")).strip() or "Unidade"
            qp = max(0.001, parse_float(it.get("QtdPadrao", qtd_real or 1.0), 1.0))
            p_final = preco_real if preco_real > 0 else preco_unit
            novos_extras.append(
                {
                    "Codigo": cod,
                    "Setor": setor_it,
                    "Produto": str(it.get("Produto", "Extra")).strip(),
                    "Marca1": str(it.get("Marca1", "")).strip(),
                    "Marca2": str(it.get("Marca2", "")).strip(),
                    "Unidade": unid_it,
                    "QtdPadrao": qp,
                    "Comprar": comprar,
                    "QtdPlanejada": qtd_plan,
                    "PrecoUnit": p_final,
                    "SubtotalPrev": 0.0,
                    "Comprado": comprado,
                    "QtdReal": qtd_real,
                    "PrecoRealUnit": p_final,
                    "SubtotalReal": 0.0,
                }
            )
            novos_cat.append(
                {
                    "Codigo": cod,
                    "Setor": setor_it,
                    "Produto": str(it.get("Produto", "Extra")).strip(),
                    "Marca1": str(it.get("Marca1", "")).strip(),
                    "Marca2": str(it.get("Marca2", "")).strip(),
                    "Unidade": unid_it,
                    "QtdPadrao": qp,
                    "UltimoPreco": p_final,
                }
            )

    if novos_extras:
        df_novo = pd.concat([df_novo, pd.DataFrame(novos_extras)], ignore_index=True)
    df_novo = recalcular_subtotais_mes(df_novo)

    novo_cat = df_cat.copy()
    if novos_cat:
        novo_cat = normalizar_df_catalogo(pd.concat([novo_cat, pd.DataFrame(novos_cat)], ignore_index=True))

    mes_ano_str = f"{mes:02d} {ano}"
    fech_merged = dict(fech_atual)
    if isinstance(fech_ret, dict):
        for k in COLUNAS_RESUMO:
            if k in fech_ret and fech_ret[k] not in (None, ""):
                fech_merged[k] = fech_ret[k]
    fech_merged["MesAno"] = mes_ano_str
    fech_merged = calcular_totais_fechamento(df_novo, fech_merged)

    salvar_mes(sh, df_novo, mes, ano)
    salvar_fechamento_mes(sh, fech_merged)
    novo_cat = propagar_precos_para_catalogo_e_proximo_mes(sh, novo_cat, precos_upd, mes, ano)

    qtd_comp = int(df_novo["Comprado"].sum())
    return novo_cat, df_novo, fech_merged, (
        f"✅ Retorno offline de {mes_ano_str} sincronizado com sucesso! "
        f"({qtd_comp} itens comprados • Mercado Líq.: {fmt_brl(fech_merged['TotalMercadoRealLiquido'])})"
    )


def renderizar_box_modo_offline(
    sh: gspread.Spreadsheet,
    df_cat: pd.DataFrame,
    df_mes: pd.DataFrame,
    fech: Dict[str, Any],
    mes: int,
    ano: int,
    mes_ano_str: str,
    prefixo_key: str,
):
    """Expander compartilhado entre Planejamento e Compras para baixar HTML Offline ou sincronizar retorno."""
    with st.expander("📴 Modo Offline (Usar no Mercado sem Internet e Sincronizar no Wi-Fi)", expanded=False):
        tab1, tab2 = st.tabs(["📲 1. Antes de Sair (Baixar HTML)", "📤 2. Na Volta no Wi-Fi (Sincronizar)"])
        with tab1:
            st.caption(
                "Baixe o aplicativo offline completo para abrir no Chrome do celular dentro do mercado, "
                "sem depender de sinal de internet."
            )
            html_str = gerar_html_offline(df_mes, fech, mes_ano_str)
            st.download_button(
                label=f"📲 Baixar Aplicativo Offline ({mes_ano_str} Compras.html)",
                data=html_str.encode("utf-8"),
                file_name=f"{mes_ano_str} Compras.html",
                mime="text/html",
                use_container_width=True,
                key=f"{prefixo_key}_dl_html",
            )

        with tab2:
            st.caption("Envie o arquivo .json baixado no mercado OU cole o código copiado no botão laranja.")
            arq_json = st.file_uploader(
                "Enviar arquivo de retorno (.json):",
                type=["json"],
                key=f"{prefixo_key}_up_json",
            )
            cod_colado = st.text_area(
                "Ou cole aqui o código de retorno copiado:",
                height=90,
                key=f"{prefixo_key}_txt_json",
            )
            if st.button(
                "🚀 Sincronizar Compra Offline com a Planilha",
                type="primary",
                use_container_width=True,
                key=f"{prefixo_key}_btn_sync",
            ):
                conteudo = ""
                if arq_json is not None:
                    conteudo = arq_json.read().decode("utf-8", errors="ignore")
                elif cod_colado.strip():
                    conteudo = cod_colado.strip()

                if not conteudo:
                    st.warning("Envie o arquivo .json ou cole o código copiado antes de sincronizar.")
                else:
                    try:
                        with st.spinner("Sincronizando compra offline no Google Drive..."):
                            n_cat, n_mes, n_fech, msg = processar_retorno_offline(
                                sh, df_cat, df_mes, fech, conteudo, mes, ano
                            )
                        st.session_state["dados_mes_cache"] = (sh, n_cat, n_mes, n_fech)
                        st.session_state.pop("conf_draft_chave", None)
                        registrar_periodo_ativo(mes, ano)
                        st.session_state["msg_global"] = msg
                        st.rerun()
                    except Exception as err:
                        st.error(f"Não foi possível sincronizar o retorno offline: {err}")


# ==============================================================================
# 7. INICIALIZAÇÃO VISUAL, BARRA LATERAL E CARREGAMENTO DE DADOS
# ==============================================================================
aplicar_css_amoled()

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

# Logo centralizado no topo de todas as páginas
renderizar_logo_topo()

# Exibe mensagem global de confirmação (quando houver)
if st.session_state.get("msg_global"):
    st.success(st.session_state.pop("msg_global"))

# Carrega (ou usa cache em sessão) da planilha e aba do mês ativo
chave_cache = (mes_int, ano_int)
if st.session_state.get("dados_mes_chave") != chave_cache or "dados_mes_cache" not in st.session_state:
    try:
        with st.spinner(f"Carregando dados de {mes_ano_str} no Google Drive..."):
            sh_carregada = abrir_planilha_ano(ano_int, criar_se_nao_existir=True)
            df_cat_carregado, cat_precisa_salvar = ler_catalogo(sh_carregada, ano_int)
            if cat_precisa_salvar:
                salvar_catalogo(sh_carregada, df_cat_carregado)
            df_cat_carregado, df_mes_carregado = carregar_ou_criar_mes(
                sh_carregada, df_cat_carregado, mes_int, ano_int
            )
            fech_carregado = carregar_fechamento_mes(sh_carregada, mes_ano_str)
            fech_carregado = calcular_totais_fechamento(df_mes_carregado, fech_carregado)
            st.session_state["dados_mes_cache"] = (
                sh_carregada,
                df_cat_carregado,
                df_mes_carregado,
                fech_carregado,
            )
            st.session_state["dados_mes_chave"] = chave_cache
    except Exception as err:
        st.error(f"Erro ao conectar ao Google Drive / Sheets para {mes_ano_str}: {err}")
        st.stop()

sh_atual, df_cat_atual, df_mes_atual, fech_atual = st.session_state["dados_mes_cache"]


# ==============================================================================
# 8. GUIA 1 — PLANEJAMENTO (CASA)
# ==============================================================================
if pagina == "1. 📝 Planejamento (Casa)":
    st.markdown(f"## 📝 Planejamento em Casa — `{mes_ano_str}`")

    fech_calc = calcular_totais_fechamento(df_mes_atual, fech_atual)
    qtd_marcados = int(df_mes_atual["Comprar"].sum())

    c1, c2, c3 = st.columns(3)
    c1.metric("🛒 Mercado Previsto", fmt_brl(fech_calc["TotalMercadoPrev"]))
    c2.metric("💊 Farmácia Prevista", fmt_brl(fech_calc["TotalFarmaciaPrev"]))
    c3.metric("🔵 Itens Marcados", f"{qtd_marcados} itens")

    renderizar_box_modo_offline(
        sh_atual, df_cat_atual, df_mes_atual, fech_calc, mes_int, ano_int, mes_ano_str, "plan"
    )

    with st.expander("💵 Planejamento de Caixa (Opcional)", expanded=False):
        with st.form("form_plan_caixa"):
            col_cx1, col_cx2 = st.columns(2)
            din_prev = col_cx1.number_input(
                "💵 Dinheiro reservado para o Mercado (R$):",
                min_value=0.0,
                step=10.0,
                format="%.2f",
                value=float(fech_calc.get("DinheiroMercado", 0.0)),
            )
            pag_farm_prev = col_cx2.selectbox(
                "💊 Pagamento previsto da Farmácia:",
                FORMAS_PAGAMENTO,
                index=FORMAS_PAGAMENTO.index(fech_calc.get("PagFarmacia", "Dinheiro"))
                if fech_calc.get("PagFarmacia", "Dinheiro") in FORMAS_PAGAMENTO
                else 0,
            )
            if st.form_submit_button("💾 Salvar Planejamento de Caixa", use_container_width=True):
                fech_upd = dict(fech_calc)
                fech_upd["DinheiroMercado"] = round(din_prev, 2)
                fech_upd["PagFarmacia"] = pag_farm_prev
                fech_upd = calcular_totais_fechamento(df_mes_atual, fech_upd)
                salvar_fechamento_mes(sh_atual, fech_upd)
                st.session_state["dados_mes_cache"] = (sh_atual, df_cat_atual, df_mes_atual, fech_upd)
                registrar_periodo_ativo(mes_int, ano_int)
                st.session_state["msg_global"] = "✅ Planejamento de caixa salvo!"
                st.rerun()

    st.caption("Marque em azul (🔵 Comprar) o que precisa repor na despensa e ajuste quantidades e preços.")

    if "plan_expandir_todos" not in st.session_state:
        st.session_state["plan_expandir_todos"] = False

    b_col1, b_col2 = st.columns(2)
    if b_col1.button("📂 Abrir Todos os Setores", use_container_width=True, key="plan_btn_abrir"):
        st.session_state["plan_expandir_todos"] = True
        st.rerun()
    if b_col2.button("📁 Fechar Todos os Setores", use_container_width=True, key="plan_btn_fechar"):
        st.session_state["plan_expandir_todos"] = False
        st.rerun()

    with st.form("form_planejamento_mensal"):
        edicoes_plan: Dict[int, Tuple[bool, float, float]] = {}

        for setor in ORDEM_SETORES:
            df_set = df_mes_atual[df_mes_atual["Setor"] == setor]
            if df_set.empty:
                continue
            marc_set = int(df_set["Comprar"].sum())
            sub_set = float(df_set["SubtotalPrev"].sum())
            titulo_exp = f"{setor} — ({marc_set} marcados • {fmt_brl(sub_set)})"

            with st.expander(titulo_exp, expanded=st.session_state["plan_expandir_todos"]):
                for idx, row in df_set.iterrows():
                    cod = str(row["Codigo"])
                    unid = str(row["Unidade"])
                    frac = unidade_e_fracionada(unid)
                    marcas = " • ".join([m for m in [str(row["Marca1"]).strip(), str(row["Marca2"]).strip()] if m])

                    col_chk, col_info, col_qtd, col_prc = st.columns([0.9, 3.2, 1.5, 1.5])
                    marcado = col_chk.checkbox(
                        "🔵",
                        value=bool(row["Comprar"]),
                        key=f"pl_chk_{mes_ano_str}_{cod}",
                    )
                    col_info.markdown(f"**{row['Produto']}**")
                    col_info.markdown(
                        f'<div class="item-meta">{cod} {("• " + marcas) if marcas else ""} ({unid})</div>',
                        unsafe_allow_html=True,
                    )

                    if frac:
                        qtd_in = col_qtd.number_input(
                            "Qtd",
                            min_value=0.0,
                            step=0.001,
                            format="%.3f",
                            value=float(row["QtdPlanejada"]),
                            label_visibility="collapsed",
                            key=f"pl_qtd_{mes_ano_str}_{cod}",
                        )
                    else:
                        qtd_in = float(
                            col_qtd.number_input(
                                "Qtd",
                                min_value=0,
                                step=1,
                                value=int(round(parse_float(row["QtdPlanejada"], 1.0))),
                                label_visibility="collapsed",
                                key=f"pl_qtd_{mes_ano_str}_{cod}",
                            )
                        )

                    prc_in = col_prc.number_input(
                        "Preço",
                        min_value=0.0,
                        step=0.01,
                        format="%.2f",
                        value=float(row["PrecoUnit"]),
                        label_visibility="collapsed",
                        key=f"pl_prc_{mes_ano_str}_{cod}",
                    )
                    edicoes_plan[idx] = (marcado, float(qtd_in), round(float(prc_in), 2))

        salvar_plan = st.form_submit_button(
            "💾 Salvar Planejamento do Mês",
            type="primary",
            use_container_width=True,
        )

        if salvar_plan:
            try:
                with st.spinner(f"Salvando planejamento de {mes_ano_str} no Google Drive..."):
                    df_upd = df_mes_atual.copy()
                    precos_novos: Dict[str, float] = {}
                    codigos_recem_marcados: List[str] = []

                    for idx, (m_novo, q_novo, p_novo) in edicoes_plan.items():
                        era_marcado = bool(df_upd.at[idx, "Comprar"])
                        cod = str(df_upd.at[idx, "Codigo"])
                        df_upd.at[idx, "Comprar"] = m_novo
                        df_upd.at[idx, "QtdPlanejada"] = q_novo
                        if m_novo and not era_marcado:
                            codigos_recem_marcados.append(cod)
                        if not bool(df_upd.at[idx, "Comprado"]):
                            df_upd.at[idx, "QtdReal"] = q_novo
                            df_upd.at[idx, "PrecoRealUnit"] = p_novo
                        if abs(parse_float(df_upd.at[idx, "PrecoUnit"], 0.0) - p_novo) > 0.001 and p_novo > 0:
                            precos_novos[cod] = p_novo
                        df_upd.at[idx, "PrecoUnit"] = p_novo

                    for cod_m in codigos_recem_marcados:
                        aplicar_troca_mutua(df_upd, cod_m, "Comprar")

                    df_upd = recalcular_subtotais_mes(df_upd)
                    fech_upd = calcular_totais_fechamento(df_upd, fech_atual)

                    sh_s = abrir_planilha_ano(ano_int, criar_se_nao_existir=True)
                    salvar_mes(sh_s, df_upd, mes_int, ano_int)
                    salvar_fechamento_mes(sh_s, fech_upd)
                    n_cat = propagar_precos_para_catalogo_e_proximo_mes(
                        sh_s, df_cat_atual, precos_novos, mes_int, ano_int
                    )

                st.session_state["dados_mes_cache"] = (sh_s, n_cat, df_upd, fech_upd)
                st.session_state.pop("conf_draft_chave", None)
                registrar_periodo_ativo(mes_int, ano_int)
                st.session_state["msg_global"] = f"✅ Planejamento de {mes_ano_str} salvo no Google Drive!"
                st.rerun()
            except Exception as err:
                st.error(f"Erro ao salvar o planejamento: {err}")


# ==============================================================================
# 9. GUIA 2 — COMPRAS (MERCADO) — INTERATIVA AO VIVO
# ==============================================================================
elif pagina == "2. ✅ Compras (Mercado)":
    st.markdown(f"## ✅ Compras no Mercado — `{mes_ano_str}`")

    # Inicializa rascunho interativo da compra para a sessão atual
    if st.session_state.get("conf_draft_chave") != chave_cache:
        st.session_state["conf_draft_df"] = df_mes_atual.copy()
        st.session_state["conf_draft_fech"] = dict(fech_atual)
        st.session_state["conf_draft_chave"] = chave_cache
        st.session_state["conf_setores_abertos"] = {}
        st.session_state["conf_setores_pulados"] = set()
        st.session_state["conf_dirty"] = False

    df_c: pd.DataFrame = st.session_state["conf_draft_df"]
    f_c: Dict[str, Any] = calcular_totais_fechamento(df_c, st.session_state["conf_draft_fech"])
    st.session_state["conf_draft_fech"] = f_c

    def persistir_compras() -> bool:
        """Grava todo o rascunho de Compras e Fechamento no Google Drive."""
        try:
            with st.spinner(f"Salvando compras e fechamento de {mes_ano_str} no Google Drive..."):
                df_final = recalcular_subtotais_mes(st.session_state["conf_draft_df"])
                fech_final = calcular_totais_fechamento(df_final, st.session_state["conf_draft_fech"])
                fech_final["MesAno"] = mes_ano_str

                precos_novos: Dict[str, float] = {}
                for _, r in df_final.iterrows():
                    pr = round(parse_float(r["PrecoRealUnit"], 0.0), 2)
                    if pr > 0 and (bool(r["Comprado"]) or pr != round(parse_float(r["PrecoUnit"], 0.0), 2)):
                        precos_novos[str(r["Codigo"])] = pr

                salvar_mes(sh_atual, df_final, mes_int, ano_int)
                salvar_fechamento_mes(sh_atual, fech_final)
                novo_cat = propagar_precos_para_catalogo_e_proximo_mes(
                    sh_atual, df_cat_atual, precos_novos, mes_int, ano_int
                )

            st.session_state["dados_mes_cache"] = (sh_atual, novo_cat, df_final.copy(), dict(fech_final))
            st.session_state["conf_draft_df"] = df_final.copy()
            st.session_state["conf_draft_fech"] = dict(fech_final)
            st.session_state["conf_dirty"] = False
            registrar_periodo_ativo(mes_int, ano_int)
            st.session_state["msg_global"] = f"✅ Compras e fechamento de {mes_ano_str} salvos no Google Drive!"
            return True
        except Exception as err:
            st.error(f"Erro ao salvar no Google Drive (tente novamente em instantes): {err}")
            return False

    plan_mask = df_c["Comprar"] | df_c["Comprado"]
    total_plan = int(plan_mask.sum())
    total_comp = int(df_c["Comprado"].sum())

    k1, k2, k3 = st.columns(3)
    k1.metric("🛒 Mercado Real (Líq.)", fmt_brl(f_c["TotalMercadoRealLiquido"]))
    k2.metric("💊 Farmácia Real", fmt_brl(f_c["TotalFarmaciaReal"]))
    k3.metric("✅ No Carrinho", f"{total_comp}/{total_plan}")

    renderizar_box_modo_offline(
        sh_atual, df_cat_atual, df_c, f_c, mes_int, ano_int, mes_ano_str, "conf"
    )

    if st.session_state.get("conf_dirty"):
        st.warning("Você tem alterações ainda não enviadas para o Google Drive. Clique em **💾 Salvar Agora** quando terminar.")

    f_col1, f_col2 = st.columns([2.2, 1.2])
    so_planejados = f_col1.checkbox(
        "🎯 Mostrar apenas planejados / comprados",
        value=True,
        key="conf_chk_so_plan",
    )
    if f_col2.button("💾 Salvar Agora", type="primary", use_container_width=True, key="conf_btn_salvar_topo"):
        if persistir_compras():
            st.rerun()

    ac1, ac2 = st.columns(2)
    if ac1.button("📂 Abrir Todos os Setores", use_container_width=True, key="conf_abrir_todos"):
        for s in ORDEM_SETORES:
            st.session_state["conf_setores_abertos"][s] = True
        st.rerun()
    if ac2.button("📁 Fechar Todos os Setores", use_container_width=True, key="conf_fechar_todos"):
        for s in ORDEM_SETORES:
            st.session_state["conf_setores_abertos"][s] = False
        st.rerun()

    # Adicionar item extra rápido direto durante as compras
    with st.expander("➕ Adicionar Item Extra na Hora", expanded=False):
        with st.form("form_extra_conf"):
            ex1, ex2 = st.columns(2)
            ex_prod = ex1.text_input("Nome do produto:", placeholder="Ex.: Pernil Suíno")
            ex_setor = ex2.selectbox("Setor:", ORDEM_SETORES, index=len(ORDEM_SETORES) - 1)
            ex3, ex4 = st.columns(2)
            ex_marca = ex3.text_input("Marca / Detalhe:", placeholder="Opcional")
            ex_unid = ex4.text_input("Unidade:", value="Unidade")
            ex5, ex6 = st.columns(2)
            ex_qtd = ex5.number_input("Quantidade:", min_value=0.001, step=0.001, format="%.3f", value=1.0)
            ex_prc = ex6.number_input("Preço Unitário (R$):", min_value=0.0, step=0.01, format="%.2f", value=0.0)
            ex_cat = st.checkbox("Salvar também no Catálogo para os próximos meses", value=True)
            if st.form_submit_button("✅ Incluir Item no Carrinho", use_container_width=True):
                if not ex_prod.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    todos_cods = list(set(df_c["Codigo"].tolist() + df_cat_atual["Codigo"].tolist()))
                    novo_cod = gerar_proximo_codigo(todos_cods, ex_setor)
                    nova_linha = pd.DataFrame(
                        [
                            {
                                "Codigo": novo_cod,
                                "Setor": ex_setor,
                                "Produto": ex_prod.strip(),
                                "Marca1": ex_marca.strip(),
                                "Marca2": "",
                                "Unidade": ex_unid.strip() or "Unidade",
                                "QtdPadrao": round(ex_qtd, 3),
                                "Comprar": True,
                                "QtdPlanejada": round(ex_qtd, 3),
                                "PrecoUnit": round(ex_prc, 2),
                                "SubtotalPrev": round(ex_qtd * ex_prc, 2),
                                "Comprado": True,
                                "QtdReal": round(ex_qtd, 3),
                                "PrecoRealUnit": round(ex_prc, 2),
                                "SubtotalReal": round(ex_qtd * ex_prc, 2),
                            }
                        ]
                    )
                    df_c = recalcular_subtotais_mes(pd.concat([df_c, nova_linha], ignore_index=True))
                    st.session_state["conf_draft_df"] = df_c
                    st.session_state["conf_dirty"] = True

                    if ex_cat:
                        cat_extra = pd.DataFrame(
                            [
                                {
                                    "Codigo": novo_cod,
                                    "Setor": ex_setor,
                                    "Produto": ex_prod.strip(),
                                    "Marca1": ex_marca.strip(),
                                    "Marca2": "",
                                    "Unidade": ex_unid.strip() or "Unidade",
                                    "QtdPadrao": round(ex_qtd, 3),
                                    "UltimoPreco": round(ex_prc, 2),
                                }
                            ]
                        )
                        novo_cat = normalizar_df_catalogo(pd.concat([df_cat_atual, cat_extra], ignore_index=True))
                        salvar_catalogo(sh_atual, novo_cat)
                        st.session_state["dados_mes_cache"] = (sh_atual, novo_cat, df_mes_atual, fech_atual)
                    st.rerun()

    # Determina qual é o próximo setor da vez (⚡ PRÓXIMO)
    setores_pulados: set = st.session_state["conf_setores_pulados"]
    proximo_setor: Optional[str] = None
    for s in ORDEM_SETORES:
        df_s_plan = df_c[(df_c["Setor"] == s) & (df_c["Comprar"] | df_c["Comprado"])]
        if df_s_plan.empty:
            continue
        if not bool(df_s_plan["Comprado"].all()) and s not in setores_pulados:
            proximo_setor = s
            break

    # Callbacks ao vivo para cada item (sem pop-up / toast!)
    def _on_toggle_item(idx_item: int, setor_item: str, cod_item: str, key_chk: str):
        marcado = bool(st.session_state[key_chk])
        df_loc = st.session_state["conf_draft_df"]
        df_loc.at[idx_item, "Comprado"] = marcado
        if marcado:
            if parse_float(df_loc.at[idx_item, "QtdReal"], 0.0) <= 0:
                df_loc.at[idx_item, "QtdReal"] = max(1.0, parse_float(df_loc.at[idx_item, "QtdPlanejada"], 1.0))
            if parse_float(df_loc.at[idx_item, "PrecoRealUnit"], 0.0) <= 0:
                df_loc.at[idx_item, "PrecoRealUnit"] = parse_float(df_loc.at[idx_item, "PrecoUnit"], 0.0)
            aplicar_troca_mutua(df_loc, cod_item, "Comprado")
            # Se marcou item em um setor mais adiante, avança automaticamente setores anteriores pendentes
            idx_s = ordem_setor_idx(setor_item)
            for s_ant in ORDEM_SETORES[:idx_s]:
                sub_ant = df_loc[(df_loc["Setor"] == s_ant) & (df_loc["Comprar"] | df_loc["Comprado"])]
                if not sub_ant.empty and not bool(sub_ant["Comprado"].all()):
                    st.session_state["conf_setores_pulados"].add(s_ant)
                    st.session_state["conf_setores_abertos"][s_ant] = False
            st.session_state["conf_setores_pulados"].discard(setor_item)

        df_loc = recalcular_subtotais_mes(df_loc)
        st.session_state["conf_draft_df"] = df_loc
        st.session_state["conf_dirty"] = True

        # Se concluiu todos os planejados do setor, fecha automaticamente (sem pop-up)
        sub_s = df_loc[(df_loc["Setor"] == setor_item) & (df_loc["Comprar"] | df_loc["Comprado"])]
        if not sub_s.empty and bool(sub_s["Comprado"].all()):
            st.session_state["conf_setores_abertos"][setor_item] = False
            st.session_state["conf_setores_pulados"].discard(setor_item)

    def _on_edit_item(idx_item: int, setor_item: str, campo: str, key_inp: str):
        val = parse_float(st.session_state[key_inp], 0.0)
        df_loc = st.session_state["conf_draft_df"]
        df_loc.at[idx_item, campo] = round(max(0.0, val), 3 if campo == "QtdReal" else 2)
        df_loc = recalcular_subtotais_mes(df_loc)
        st.session_state["conf_draft_df"] = df_loc
        st.session_state["conf_dirty"] = True
        st.session_state["conf_setores_abertos"][setor_item] = True

    # Renderização dos setores da Compra
    for setor in ORDEM_SETORES:
        df_todos_s = df_c[df_c["Setor"] == setor]
        if so_planejados:
            df_vis = df_todos_s[df_todos_s["Comprar"] | df_todos_s["Comprado"]]
        else:
            df_vis = df_todos_s
        if df_vis.empty:
            continue

        df_plan_s = df_todos_s[df_todos_s["Comprar"] | df_todos_s["Comprado"]]
        n_plan_s = len(df_plan_s)
        n_comp_s = int(df_plan_s["Comprado"].sum()) if n_plan_s else 0
        tot_s = float(df_todos_s["SubtotalReal"].sum())

        concluido_s = n_plan_s > 0 and n_comp_s == n_plan_s
        eh_prox = setor == proximo_setor
        pulado_s = (setor in setores_pulados) and not concluido_s

        if concluido_s:
            sufixo = " ✅"
        elif eh_prox:
            sufixo = " • ⚡ PRÓXIMO"
        elif pulado_s:
            sufixo = " • ⏭️ FECHADO"
        else:
            sufixo = ""

        titulo_exp = f"{setor} — ({n_comp_s}/{n_plan_s} comprados • {fmt_brl(tot_s)}){sufixo}"
        esta_aberto = bool(st.session_state["conf_setores_abertos"].get(setor, False))

        with st.expander(titulo_exp, expanded=esta_aberto):
            # Seletor de pagamento da Farmácia inline dentro do setor dela (limpo, sem div fantasma!)
            if eh_farmacia(setor):
                pag_atual_f = f_c.get("PagFarmacia", "Dinheiro")
                if pag_atual_f not in FORMAS_PAGAMENTO:
                    pag_atual_f = "Dinheiro"
                nova_pag_f = st.selectbox(
                    "💊 Forma de Pagamento da Farmácia:",
                    FORMAS_PAGAMENTO,
                    index=FORMAS_PAGAMENTO.index(pag_atual_f),
                    key=f"conf_pag_farm_{mes_ano_str}",
                )
                if nova_pag_f != f_c.get("PagFarmacia"):
                    st.session_state["conf_draft_fech"]["PagFarmacia"] = nova_pag_f
                    st.session_state["conf_dirty"] = True

            if not concluido_s and n_plan_s > 0:
                if st.button(
                    "⏭️ Encerrar setor e passar ⚡ PRÓXIMO ao seguinte",
                    use_container_width=True,
                    key=f"btn_skip_{mes_ano_str}_{ordem_setor_idx(setor)}",
                ):
                    st.session_state["conf_setores_pulados"].add(setor)
                    st.session_state["conf_setores_abertos"][setor] = False
                    st.rerun()

            for idx, row in df_vis.iterrows():
                cod = str(row["Codigo"])
                unid = str(row["Unidade"])
                frac = unidade_e_fracionada(unid)
                marcas = " • ".join([m for m in [str(row["Marca1"]).strip(), str(row["Marca2"]).strip()] if m])

                c_chk, c_inf, c_qtd, c_prc, c_sub = st.columns([0.75, 2.8, 1.35, 1.35, 1.05])
                k_chk = f"cf_chk_{mes_ano_str}_{cod}"
                k_qtd = f"cf_qtd_{mes_ano_str}_{cod}"
                k_prc = f"cf_prc_{mes_ano_str}_{cod}"

                c_chk.checkbox(
                    "✅",
                    value=bool(row["Comprado"]),
                    key=k_chk,
                    on_change=_on_toggle_item,
                    args=(idx, setor, cod, k_chk),
                )
                c_inf.markdown(f"**{row['Produto']}**")
                c_inf.markdown(
                    f'<div class="item-meta">{cod} {("• " + marcas) if marcas else ""} ({unid})</div>',
                    unsafe_allow_html=True,
                )

                if frac:
                    c_qtd.number_input(
                        "Qtd",
                        min_value=0.0,
                        step=0.001,
                        format="%.3f",
                        value=float(row["QtdReal"]),
                        label_visibility="collapsed",
                        key=k_qtd,
                        on_change=_on_edit_item,
                        args=(idx, setor, "QtdReal", k_qtd),
                    )
                else:
                    c_qtd.number_input(
                        "Qtd",
                        min_value=0,
                        step=1,
                        value=int(round(parse_float(row["QtdReal"], 1.0))),
                        label_visibility="collapsed",
                        key=k_qtd,
                        on_change=_on_edit_item,
                        args=(idx, setor, "QtdReal", k_qtd),
                    )

                c_prc.number_input(
                    "Preço",
                    min_value=0.0,
                    step=0.01,
                    format="%.2f",
                    value=float(row["PrecoRealUnit"]),
                    label_visibility="collapsed",
                    key=k_prc,
                    on_change=_on_edit_item,
                    args=(idx, setor, "PrecoRealUnit", k_prc),
                )
                c_sub.markdown(f"**{fmt_brl(row['SubtotalReal'])}**")

    st.divider()
    st.markdown("### 🧾 Fechamento do Caixa (Supermercado & Transporte)")

    f_c = calcular_totais_fechamento(st.session_state["conf_draft_df"], st.session_state["conf_draft_fech"])
    st.session_state["conf_draft_fech"] = f_c

    def _on_fech_change(campo: str, key_w: str, numerico: bool = True):
        v = st.session_state[key_w]
        st.session_state["conf_draft_fech"][campo] = round(max(0.0, parse_float(v, 0.0)), 2) if numerico else str(v)
        st.session_state["conf_dirty"] = True

    fc1, fc2 = st.columns(2)
    fc1.text_input(
        "📅 Data da Compra:",
        value=str(f_c.get("DataCompra", agora_brt().strftime("%d/%m/%Y"))),
        key=f"fech_data_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("DataCompra", f"fech_data_{mes_ano_str}", False),
    )
    fc2.number_input(
        "🏷️ Desconto Clube (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("DescontoClube", 0.0)),
        key=f"fech_clube_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("DescontoClube", f"fech_clube_{mes_ano_str}", True),
    )

    st.number_input(
        "💵 1º Pagamento — Dinheiro no Mercado (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("DinheiroMercado", 0.0)),
        key=f"fech_din_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("DinheiroMercado", f"fech_din_{mes_ano_str}", True),
    )

    f_c = calcular_totais_fechamento(st.session_state["conf_draft_df"], st.session_state["conf_draft_fech"])
    din_m = f_c["DinheiroMercado"]
    liq_m = f_c["TotalMercadoRealLiquido"]
    falta_m = round(max(0.0, liq_m - din_m), 2)

    if din_m >= liq_m:
        linha_troco = f"🪙 **Troco previsto em dinheiro no Mercado:** {fmt_brl(f_c['TrocoMercado'])}"
        classe_box = "box-caixa-verde"
    else:
        linha_troco = f"💳 **Restante para pagar nos Cartões (Mercado):** {fmt_brl(falta_m)}"
        classe_box = "box-caixa-alerta"

    st.markdown(
        f'<div class="{classe_box}">'
        f"🛒 <strong>Supermercado Bruto:</strong> {fmt_brl(f_c['TotalMercadoRealBruto'])} "
        f"– <strong>Clube:</strong> {fmt_brl(f_c['DescontoClube'])} "
        f"= <strong>Líquido na Nota: {fmt_brl(liq_m)}</strong><br/>"
        f"{linha_troco.replace('**', '')}<br/>"
        f"<span style='font-size:0.82rem;opacity:0.88;'>Obs.: Este quadro confere apenas o caixa do Supermercado. "
        f"A Farmácia ({fmt_brl(f_c['TotalFarmaciaReal'])} em {f_c['PagFarmacia']}) é somada no Total Geral abaixo.</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    p1, p2 = st.columns(2)
    p1.number_input(
        "Bradesco - Débito (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("BradescoDebito", 0.0)),
        key=f"fech_bdeb_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("BradescoDebito", f"fech_bdeb_{mes_ano_str}", True),
    )
    p2.number_input(
        "Bradesco - Crédito (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("BradescoCredito", 0.0)),
        key=f"fech_bcred_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("BradescoCredito", f"fech_bcred_{mes_ano_str}", True),
    )

    p3, p4 = st.columns(2)
    p3.number_input(
        "Mercado Pago - Débito (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("MercadoPagoDebito", 0.0)),
        key=f"fech_mpdeb_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("MercadoPagoDebito", f"fech_mpdeb_{mes_ano_str}", True),
    )
    p4.number_input(
        "Mercado Pago - Crédito (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("MercadoPagoCredito", 0.0)),
        key=f"fech_mpcred_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("MercadoPagoCredito", f"fech_mpcred_{mes_ano_str}", True),
    )

    p5, p6 = st.columns(2)
    p5.number_input(
        "Nubank - Débito (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("NubankDebito", 0.0)),
        key=f"fech_nudeb_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("NubankDebito", f"fech_nudeb_{mes_ano_str}", True),
    )
    p6.number_input(
        "Nubank - Crédito (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("NubankCredito", 0.0)),
        key=f"fech_nucred_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("NubankCredito", f"fech_nucred_{mes_ano_str}", True),
    )

    t1, t2 = st.columns(2)
    t_ida_pag = f_c.get("TranspIdaPag", "Bradesco - Débito")
    t1.selectbox(
        "🚕 Transporte Ida (Pag.):",
        FORMAS_PAGAMENTO,
        index=FORMAS_PAGAMENTO.index(t_ida_pag) if t_ida_pag in FORMAS_PAGAMENTO else 1,
        key=f"fech_tipag_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("TranspIdaPag", f"fech_tipag_{mes_ano_str}", False),
    )
    t2.number_input(
        "🚕 Transporte Ida (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("TranspIdaValor", 0.0)),
        key=f"fech_tival_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("TranspIdaValor", f"fech_tival_{mes_ano_str}", True),
    )

    t3, t4 = st.columns(2)
    t_volta_pag = f_c.get("TranspVoltaPag", "Bradesco - Débito")
    t3.selectbox(
        "🚕 Transporte Volta (Pag.):",
        FORMAS_PAGAMENTO,
        index=FORMAS_PAGAMENTO.index(t_volta_pag) if t_volta_pag in FORMAS_PAGAMENTO else 1,
        key=f"fech_tvpag_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("TranspVoltaPag", f"fech_tvpag_{mes_ano_str}", False),
    )
    t4.number_input(
        "🚕 Transporte Volta (R$):",
        min_value=0.0,
        step=0.01,
        format="%.2f",
        value=float(f_c.get("TranspVoltaValor", 0.0)),
        key=f"fech_tvval_{mes_ano_str}",
        on_change=_on_fech_change,
        args=("TranspVoltaValor", f"fech_tvval_{mes_ano_str}", True),
    )

    # Quadro consolidado do Total Geral do Dia
    f_c = calcular_totais_fechamento(st.session_state["conf_draft_df"], st.session_state["conf_draft_fech"])
    din_total_dia = min(f_c["DinheiroMercado"], f_c["TotalMercadoRealLiquido"])
    if f_c["PagFarmacia"] == "Dinheiro":
        din_total_dia += f_c["TotalFarmaciaReal"]
    if f_c["TranspIdaPag"] == "Dinheiro":
        din_total_dia += f_c["TranspIdaValor"]
    if f_c["TranspVoltaPag"] == "Dinheiro":
        din_total_dia += f_c["TranspVoltaValor"]

    st.markdown(
        f'<div class="box-total-geral">'
        f"🛒 <strong>Supermercado Líquido:</strong> {fmt_brl(f_c['TotalMercadoRealLiquido'])}<br/>"
        f"💊 <strong>Farmácia ({f_c['PagFarmacia']}):</strong> {fmt_brl(f_c['TotalFarmaciaReal'])}<br/>"
        f"🚕 <strong>Transporte (Ida + Volta):</strong> {fmt_brl(f_c['TotalTransporte'])}<br/>"
        f"💵 <strong>Total efetivamente pago em Dinheiro no dia:</strong> {fmt_brl(din_total_dia)}<br/>"
        f"<div style='margin-top:6px;padding-top:6px;border-top:1px solid #1e3a8a;font-size:1.05rem;'>"
        f"🏁 <strong>TOTAL GERAL DO DIA: {fmt_brl(f_c['TotalGeral'])}</strong></div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    if st.button(
        "💾 Salvar Compras e Fechamento no Google Drive",
        type="primary",
        use_container_width=True,
        key="conf_btn_salvar_rodape",
    ):
        if persistir_compras():
            st.rerun()


# ==============================================================================
# 10. GUIA 3 — O QUE FALTOU COMPRAR
# ==============================================================================
elif pagina == "3. ⚠️ O que Faltou Comprar":
    st.markdown(f"## ⚠️ O que Faltou Comprar — `{mes_ano_str}`")

    pendencias = []
    for _, r in df_mes_atual.iterrows():
        if not bool(r["Comprar"]):
            continue
        qp = parse_float(r["QtdPlanejada"], 0.0)
        qr = parse_float(r["QtdReal"], 0.0) if bool(r["Comprado"]) else 0.0
        faltou = round(qp - qr, 3)
        if not bool(r["Comprado"]) or faltou > 0.001:
            qtd_f = qp if not bool(r["Comprado"]) else faltou
            pu = parse_float(r["PrecoUnit"], 0.0)
            pendencias.append(
                {
                    "Setor": str(r["Setor"]),
                    "Código": str(r["Codigo"]),
                    "Produto": str(r["Produto"]),
                    "Marca": " • ".join([m for m in [str(r["Marca1"]).strip(), str(r["Marca2"]).strip()] if m]),
                    "Unidade": str(r["Unidade"]),
                    "Faltou": qtd_f,
                    "Custo Est.": round(qtd_f * pu, 2),
                }
            )

    if not pendencias:
        st.success("🎉 Tudo o que foi planejado neste mês já foi comprado!")
    else:
        df_pend = pd.DataFrame(pendencias)
        custo_est = float(df_pend["Custo Est."].sum())
        c1, c2 = st.columns(2)
        c1.metric("⚠️ Itens Pendentes", f"{len(df_pend)} itens")
        c2.metric("💰 Custo Estimado Restante", fmt_brl(custo_est))

        st.dataframe(
            df_pend,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Custo Est.": st.column_config.NumberColumn(format="R$ %.2f"),
            },
        )

        # Lista pronta para copiar e colar no WhatsApp
        linhas_wpp = [f"⚠️ *O que faltou comprar ({mes_ano_str}):*"]
        for setor_p in ORDEM_SETORES:
            sub_p = df_pend[df_pend["Setor"] == setor_p]
            if sub_p.empty:
                continue
            linhas_wpp.append(f"\n*{setor_p}*")
            for _, rp in sub_p.iterrows():
                qf_str = f"{rp['Faltou']:.3f}".rstrip("0").rstrip(".")
                marca_str = f" ({rp['Marca']})" if rp["Marca"] else ""
                linhas_wpp.append(f"- {rp['Produto']}{marca_str}: {qf_str} {rp['Unidade']}")
        linhas_wpp.append(f"\n💰 *Estimativa:* {fmt_brl(custo_est)}")

        st.markdown("### 📋 Lista pronta para copiar (WhatsApp)")
        st.code("\n".join(linhas_wpp), language=None)


# ==============================================================================
# 11. GUIA 4 — TABELA DE PREÇOS DO MÊS
# ==============================================================================
elif pagina == "4. 💲 Tabela de Preços do Mês":
    st.markdown(f"## 💲 Tabela de Preços — `{mes_ano_str}`")
    st.caption(
        "Atalho rápido estilo Excel para atualizar preços unitários (com centavos liberados) "
        "e sincronizar automaticamente com o Catálogo e os próximos meses."
    )

    f1, f2 = st.columns([1.3, 1.7])
    so_sem_preco = f1.checkbox("Mostrar apenas itens sem preço (R$ 0,00)", value=False)
    setor_filtro = f2.selectbox("Filtrar por Setor:", ["Todos os Setores"] + ORDEM_SETORES)

    df_tab = df_mes_atual.copy()
    if so_sem_preco:
        df_tab = df_tab[df_tab["PrecoUnit"] <= 0.0]
    if setor_filtro != "Todos os Setores":
        df_tab = df_tab[df_tab["Setor"] == setor_filtro]

    df_view = df_tab[["Codigo", "Setor", "Produto", "Marca1", "Unidade", "PrecoUnit"]].rename(
        columns={
            "Codigo": "Código",
            "Marca1": "Marca",
            "PrecoUnit": "Preço Unit. (R$)",
        }
    )

    editado = st.data_editor(
        df_view,
        use_container_width=True,
        hide_index=True,
        disabled=["Código", "Setor", "Produto", "Marca", "Unidade"],
        column_config={
            "Preço Unit. (R$)": st.column_config.NumberColumn(
                "Preço Unit. (R$)",
                min_value=0.0,
                step=0.01,
                format="R$ %.2f",
            )
        },
        key=f"editor_precos_{mes_ano_str}",
    )

    if st.button("💾 Salvar Tabela de Preços e Atualizar Catálogo", type="primary", use_container_width=True):
        try:
            with st.spinner("Salvando tabela de preços no Google Drive..."):
                df_upd = df_mes_atual.copy()
                precos_novos: Dict[str, float] = {}
                mapa_ed = {
                    str(r["Código"]): round(max(0.0, parse_float(r["Preço Unit. (R$)"], 0.0)), 2)
                    for _, r in editado.iterrows()
                }
                for idx, r in df_upd.iterrows():
                    cod = str(r["Codigo"])
                    if cod in mapa_ed:
                        np = mapa_ed[cod]
                        df_upd.at[idx, "PrecoUnit"] = np
                        if not bool(r["Comprado"]):
                            df_upd.at[idx, "PrecoRealUnit"] = np
                        if np > 0:
                            precos_novos[cod] = np

                df_upd = recalcular_subtotais_mes(df_upd)
                fech_upd = calcular_totais_fechamento(df_upd, fech_atual)
                salvar_mes(sh_atual, df_upd, mes_int, ano_int)
                salvar_fechamento_mes(sh_atual, fech_upd)
                n_cat = propagar_precos_para_catalogo_e_proximo_mes(
                    sh_atual, df_cat_atual, precos_novos, mes_int, ano_int
                )

            st.session_state["dados_mes_cache"] = (sh_atual, n_cat, df_upd, fech_upd)
            st.session_state.pop("conf_draft_chave", None)
            st.session_state["msg_global"] = f"✅ Tabela de preços de {mes_ano_str} salva e sincronizada!"
            st.rerun()
        except Exception as err:
            st.error(f"Erro ao salvar tabela de preços: {err}")


# ==============================================================================
# 12. GUIA 5 — RELATÓRIO / HISTÓRICO ANUAL
# ==============================================================================
elif pagina == "5. 📊 Relatório / Histórico":
    st.markdown(f"## 📊 Relatório / Histórico — `Compras {ano_int}`")

    _, regs_raw = ler_todos_resumos(sh_atual)
    if not regs_raw:
        st.info(f"Ainda não há fechamentos registrados na aba Resumo_Mensal de {ano_int}.")
    else:
        regs = [normalizar_registro_resumo(r) for r in regs_raw if str(_resolver_valor_alias(r, "MesAno", "")).strip()]
        df_hist = pd.DataFrame(regs)

        tot_merc = float(df_hist["TotalMercadoRealLiquido"].sum())
        tot_farm = float(df_hist["TotalFarmaciaReal"].sum())
        tot_transp = float(df_hist["TotalTransporte"].sum())
        tot_geral = float(df_hist["TotalGeral"].sum())

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("🛒 Mercado Ano", fmt_brl(tot_merc))
        r2.metric("💊 Farmácia Ano", fmt_brl(tot_farm))
        r3.metric("🚕 Transporte Ano", fmt_brl(tot_transp))
        r4.metric("🏁 Total Geral", fmt_brl(tot_geral))

        st.markdown("### 📅 Evolução Mensal (Previsto vs. Real)")
        df_chart = df_hist.set_index("MesAno")[
            ["TotalMercadoPrev", "TotalMercadoRealLiquido", "TotalFarmaciaReal", "TotalTransporte"]
        ].rename(
            columns={
                "TotalMercadoPrev": "Mercado Previsto",
                "TotalMercadoRealLiquido": "Mercado Real (Líq.)",
                "TotalFarmaciaReal": "Farmácia Real",
                "TotalTransporte": "Transporte",
            }
        )
        st.bar_chart(df_chart)

        st.markdown("### 📋 Tabela Consolidada por Mês")
        cols_exibir = [
            "MesAno",
            "DataCompra",
            "TotalMercadoPrev",
            "TotalMercadoRealBruto",
            "DescontoClube",
            "TotalMercadoRealLiquido",
            "TotalFarmaciaReal",
            "PagFarmacia",
            "TotalTransporte",
            "TotalGeral",
        ]
        st.dataframe(
            df_hist[cols_exibir],
            use_container_width=True,
            hide_index=True,
            column_config={
                "TotalMercadoPrev": st.column_config.NumberColumn("Merc. Prev.", format="R$ %.2f"),
                "TotalMercadoRealBruto": st.column_config.NumberColumn("Merc. Bruto", format="R$ %.2f"),
                "DescontoClube": st.column_config.NumberColumn("Clube", format="R$ %.2f"),
                "TotalMercadoRealLiquido": st.column_config.NumberColumn("Merc. Líq.", format="R$ %.2f"),
                "TotalFarmaciaReal": st.column_config.NumberColumn("Farmácia", format="R$ %.2f"),
                "TotalTransporte": st.column_config.NumberColumn("Transporte", format="R$ %.2f"),
                "TotalGeral": st.column_config.NumberColumn("Total Geral", format="R$ %.2f"),
            },
        )

        st.markdown("### 💳 Abertura de Pagamentos no Ano")
        din_merc_ano = float(
            sum(
                min(parse_float(r["DinheiroMercado"]), parse_float(r["TotalMercadoRealLiquido"]))
                for _, r in df_hist.iterrows()
            )
        )
        din_farm_ano = float(
            df_hist.loc[df_hist["PagFarmacia"] == "Dinheiro", "TotalFarmaciaReal"].sum()
        )
        resumo_pag = pd.DataFrame(
            [
                {"Forma de Pagamento": "💵 Dinheiro (Mercado + Farmácia)", "Total": round(din_merc_ano + din_farm_ano, 2)},
                {"Forma de Pagamento": "Bradesco - Débito", "Total": round(float(df_hist["BradescoDebito"].sum()), 2)},
                {"Forma de Pagamento": "Bradesco - Crédito", "Total": round(float(df_hist["BradescoCredito"].sum()), 2)},
                {"Forma de Pagamento": "Mercado Pago - Débito", "Total": round(float(df_hist["MercadoPagoDebito"].sum()), 2)},
                {"Forma de Pagamento": "Mercado Pago - Crédito", "Total": round(float(df_hist["MercadoPagoCredito"].sum()), 2)},
                {"Forma de Pagamento": "Nubank - Débito", "Total": round(float(df_hist["NubankDebito"].sum()), 2)},
                {"Forma de Pagamento": "Nubank - Crédito", "Total": round(float(df_hist["NubankCredito"].sum()), 2)},
            ]
        )
        st.dataframe(
            resumo_pag,
            use_container_width=True,
            hide_index=True,
            column_config={"Total": st.column_config.NumberColumn(format="R$ %.2f")},
        )


# ==============================================================================
# 13. GUIA 6 — CADASTRO DE PRODUTOS (CATÁLOGO MESTRE + SINCRONIZAÇÃO)
# ==============================================================================
elif pagina == "6. 🗂️ Cadastro de Produtos":
    st.markdown(f"## 🗂️ Cadastro de Produtos (Catálogo `{ano_int}`)")
    st.caption(
        "Edite nomes, marcas, unidades, quantidades padrão, preços base ou exclua produtos "
        "(selecione a caixinha à esquerda e aperte Delete). Ao salvar, o mês ativo também é atualizado!"
    )

    with st.expander("➕ Cadastrar Novo Produto Fixo", expanded=False):
        with st.form("form_novo_produto_cat"):
            n1, n2 = st.columns(2)
            n_prod = n1.text_input("Nome do Produto:", placeholder="Ex.: Azeite Extra Virgem")
            n_setor = n2.selectbox("Setor:", ORDEM_SETORES)
            n3, n4 = st.columns(2)
            n_m1 = n3.text_input("Marca 1 / Detalhe:", placeholder="Ex.: Gallo 500ml")
            n_m2 = n4.text_input("Marca 2 / Observação:", placeholder="Opcional")
            n5, n6, n7 = st.columns(3)
            n_unid = n5.text_input("Unidade:", value="Unidade")
            n_qtd = n6.number_input("Qtd Padrão:", min_value=0.001, step=0.001, format="%.3f", value=1.0)
            n_prc = n7.number_input("Último Preço (R$):", min_value=0.0, step=0.01, format="%.2f", value=0.0)

            if st.form_submit_button("✅ Adicionar ao Catálogo", type="primary", use_container_width=True):
                if not n_prod.strip():
                    st.warning("Informe o nome do produto.")
                else:
                    novo_cod = gerar_proximo_codigo(df_cat_atual["Codigo"].tolist(), n_setor)
                    novo_reg = pd.DataFrame(
                        [
                            {
                                "Codigo": novo_cod,
                                "Setor": n_setor,
                                "Produto": n_prod.strip(),
                                "Marca1": n_m1.strip(),
                                "Marca2": n_m2.strip(),
                                "Unidade": n_unid.strip() or "Unidade",
                                "QtdPadrao": round(n_qtd, 3),
                                "UltimoPreco": round(n_prc, 2),
                            }
                        ]
                    )
                    n_cat = normalizar_df_catalogo(pd.concat([df_cat_atual, novo_reg], ignore_index=True))
                    salvar_catalogo(sh_atual, n_cat)
                    n_cat, n_mes = carregar_ou_criar_mes(sh_atual, n_cat, mes_int, ano_int)
                    st.session_state["dados_mes_cache"] = (sh_atual, n_cat, n_mes, fech_atual)
                    st.session_state.pop("conf_draft_chave", None)
                    st.session_state["msg_global"] = f"✅ Produto '{n_prod.strip()}' ({novo_cod}) cadastrado!"
                    st.rerun()

    cat_editado = st.data_editor(
        df_cat_atual,
        use_container_width=True,
        hide_index=True,
        num_rows="dynamic",
        column_config={
            "Codigo": st.column_config.TextColumn("Código", required=True),
            "Setor": st.column_config.SelectboxColumn("Setor", options=ORDEM_SETORES, required=True),
            "Produto": st.column_config.TextColumn("Produto", required=True),
            "Marca1": st.column_config.TextColumn("Marca 1"),
            "Marca2": st.column_config.TextColumn("Marca 2"),
            "Unidade": st.column_config.TextColumn("Unidade"),
            "QtdPadrao": st.column_config.NumberColumn("Qtd Padrão", min_value=0.001, step=0.001, format="%.3f"),
            "UltimoPreco": st.column_config.NumberColumn("Último Preço (R$)", min_value=0.0, step=0.01, format="R$ %.2f"),
        },
        key=f"editor_catalogo_{ano_int}",
    )

    if st.button("💾 Salvar Alterações do Catálogo", type="primary", use_container_width=True):
        try:
            with st.spinner("Salvando Catálogo e sincronizando com o mês ativo..."):
                n_cat = normalizar_df_catalogo(cat_editado)
                salvar_catalogo(sh_atual, n_cat)

                # Sincroniza edições, exclusões e preços nos itens ainda NÃO comprados do mês ativo
                cods_validos = set(n_cat["Codigo"].tolist())
                cat_map = {str(r["Codigo"]): r for _, r in n_cat.iterrows()}
                df_upd = df_mes_atual.copy()

                # Remove itens excluídos do catálogo (apenas se ainda não foram comprados neste mês)
                df_upd = df_upd[df_upd["Codigo"].isin(cods_validos) | df_upd["Comprado"]].copy()

                for idx, r in df_upd.iterrows():
                    cod = str(r["Codigo"])
                    if cod in cat_map:
                        cr = cat_map[cod]
                        df_upd.at[idx, "Setor"] = str(cr["Setor"])
                        df_upd.at[idx, "Produto"] = str(cr["Produto"])
                        df_upd.at[idx, "Marca1"] = str(cr["Marca1"])
                        df_upd.at[idx, "Marca2"] = str(cr["Marca2"])
                        df_upd.at[idx, "Unidade"] = str(cr["Unidade"])
                        df_upd.at[idx, "QtdPadrao"] = parse_float(cr["QtdPadrao"], 1.0)
                        if not bool(r["Comprado"]):
                            p_cat = round(parse_float(cr["UltimoPreco"], 0.0), 2)
                            df_upd.at[idx, "PrecoUnit"] = p_cat
                            df_upd.at[idx, "PrecoRealUnit"] = p_cat

                # Inclui novos itens adicionados diretamente na tabela
                existentes = set(df_upd["Codigo"].tolist())
                novas_m = []
                for _, cr in n_cat.iterrows():
                    cod = str(cr["Codigo"])
                    if cod not in existentes:
                        qp = max(0.001, parse_float(cr["QtdPadrao"], 1.0))
                        pc = round(parse_float(cr["UltimoPreco"], 0.0), 2)
                        novas_m.append(
                            {
                                "Codigo": cod,
                                "Setor": str(cr["Setor"]),
                                "Produto": str(cr["Produto"]),
                                "Marca1": str(cr["Marca1"]),
                                "Marca2": str(cr["Marca2"]),
                                "Unidade": str(cr["Unidade"]),
                                "QtdPadrao": qp,
                                "Comprar": False,
                                "QtdPlanejada": qp,
                                "PrecoUnit": pc,
                                "SubtotalPrev": 0.0,
                                "Comprado": False,
                                "QtdReal": qp,
                                "PrecoRealUnit": pc,
                                "SubtotalReal": 0.0,
                            }
                        )
                if novas_m:
                    df_upd = pd.concat([df_upd, pd.DataFrame(novas_m)], ignore_index=True)

                df_upd = recalcular_subtotais_mes(df_upd)
                fech_upd = calcular_totais_fechamento(df_upd, fech_atual)
                salvar_mes(sh_atual, df_upd, mes_int, ano_int)
                salvar_fechamento_mes(sh_atual, fech_upd)

            st.session_state["dados_mes_cache"] = (sh_atual, n_cat, df_upd, fech_upd)
            st.session_state.pop("conf_draft_chave", None)
            st.session_state["msg_global"] = f"✅ Catálogo salvo e sincronizado com {mes_ano_str}!"
            st.rerun()
        except Exception as err:
            st.error(f"Erro ao salvar o Catálogo: {err}")

    with st.expander(f"🔄 Sincronização Manual: Espelhar Preços do Catálogo em {mes_ano_str}", expanded=False):
        st.caption(
            "Use este botão somente se quiser copiar os preços do Catálogo também para itens "
            "que JÁ foram marcados como Comprados neste mês (as quantidades compradas permanecem intactas)."
        )
        if st.button(f"🔄 Aplicar Preços do Catálogo em todos os itens de {mes_ano_str}", use_container_width=True):
            try:
                with st.spinner("Espelhando preços do Catálogo..."):
                    cat_map = {str(r["Codigo"]): round(parse_float(r["UltimoPreco"], 0.0), 2) for _, r in df_cat_atual.iterrows()}
                    df_upd = df_mes_atual.copy()
                    for idx, r in df_upd.iterrows():
                        cod = str(r["Codigo"])
                        if cod in cat_map and cat_map[cod] > 0:
                            df_upd.at[idx, "PrecoUnit"] = cat_map[cod]
                            df_upd.at[idx, "PrecoRealUnit"] = cat_map[cod]
                    df_upd = recalcular_subtotais_mes(df_upd)
                    fech_upd = calcular_totais_fechamento(df_upd, fech_atual)
                    salvar_mes(sh_atual, df_upd, mes_int, ano_int)
                    salvar_fechamento_mes(sh_atual, fech_upd)
                st.session_state["dados_mes_cache"] = (sh_atual, df_cat_atual, df_upd, fech_upd)
                st.session_state.pop("conf_draft_chave", None)
                st.session_state["msg_global"] = f"✅ Preços do Catálogo aplicados em {mes_ano_str}!"
                st.rerun()
            except Exception as err:
                st.error(f"Erro ao espelhar preços: {err}")

# === FIM DO CÓDIGO - VERSÃO v.1.24.4 ===
