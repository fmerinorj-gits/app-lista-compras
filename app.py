# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.21 ===
import base64
import json
import math
import time
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from datetime import datetime, date, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
import gspread
from google.oauth2.service_account import Credentials

VERSAO_APP = "v.1.21"
# ... existing code ...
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

    # 🪥 SETOR G: HIGIENE PESSOAL E PERFUMARIA (SHAMPOO/KITS + SABONETE PACK/AVULSO)
    (35, "#28", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Creme dental", "Sensodyne “Original”", "-", 1.0, "Tubo"),
    (36, "#29A", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Shampoo", "Seda \"Roxo\"", "Individual", 1.0, "Unidade"),
    (37, "#30A", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Condicionador", "Seda \"Roxo\"", "Individual", 1.0, "Unidade"),
    (38, "#29K", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Kit Shampoo + Condicionador", "Seda \"Roxo\"", "Embalagem Econômica", 1.0, "Unidade"),
    (39, "#29B", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Shampoo", "Pantene Liso Extremo", "Individual", 1.0, "Unidade"),
    (40, "#30B", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Condicionador", "Pantene Liso Extremo", "Individual", 1.0, "Unidade"),
    (41, "#30K", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Kit Shampoo + Condicionador", "Pantene Liso Extremo", "Embalagem Econômica", 1.0, "Unidade"),
    (42, "#31P", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Sabonete (Pack c/ 6)", "Protex", "Erva Doce - Pacote Fechado", 1.0, "Pacote (6 Unid.)"),
    (43, "#31U", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Sabonete (Unidade Avulsa)", "Protex", "Erva Doce - Se não houver Pack", 6.0, "Unidade"),
    (44, "#32", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Cotonetes", "Johnson’s", "-", 1.0, "Caixa"),
    (45, "#76", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Desodorante Sem perfume", "--", "-", 1.0, "Lata"),
    (46, "#77", "🪥 Setor G: Higiene Pessoal e Perfumaria", "Escova Dental", "--", "-", 1.0, "Unidade"),

    # 🧻 SETOR H: SACOS, PAPÉIS E DESCARTÁVEIS (PAPEL HIGIÊNICO 16 / 12 / 4 ROLOS)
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

    # ➕ SETOR L: EXTRAS (SOMADOS AO MERCADO)
    (90, "#E1", "➕ Setor L: Extras", "Soja clara pequena - PTS", "--", "-", 1.0, "Kg"),
    (91, "#E2", "➕ Setor L: Extras", "Refil Filtro Cozinha", "--", "-", 2.0, "Unidade")
]

# Grupos de Equivalência Inteligente (Shampoo + Condicionador Avulsos <-> Kit Econômico)
GRUPOS_SHAMPOO_EQUIV = [
    {"avulsos": ["#29A", "#30A"], "kit": "#29K", "todos": {"#29A", "#30A", "#29K"}},
    {"avulsos": ["#29B", "#30B"], "kit": "#30K", "todos": {"#29B", "#30B", "#30K"}}
]

# Grupos de Alternativas Mutuamente Exclusivas (Sabonete Pack vs Avulso | Papel Higiênico 16 vs 12 vs 4)
GRUPOS_ALTERNATIVAS = [
    {"nome": "Sabonete Protex", "codigos": ["#31P", "#31U"]},
    {"nome": "Papel Higiênico", "codigos": ["#26A", "#26B", "#26C"]}
]
# ... existing code ...
            if nome.startswith("Compras "):
                partes = nome.split(" ")
                if len(partes) >= 2 and partes[-1].isdigit() and len(partes[-1]) == 4:
                    anos.add(int(partes[-1]))
# ... existing code ...
        if len(vals) <= 1:
            raise gspread.WorksheetNotFound("Catálogo vazio")
        # Migração automática para v.1.21 (Bifes/Alho em Kg, Pacotes fechados 1x, Sabonete Pack/Unid, Papel Hig. 16/12/4)
        codigos_atuais = {str(r[1]).strip() for r in vals[1:] if len(r) > 1}
        mapa_unid_atuais = {str(r[1]).strip(): (r[7] if len(r) > 7 else "") for r in vals[1:] if len(r) > 1}
        mapa_prod_atuais = {str(r[1]).strip(): (r[3] if len(r) > 3 else "") for r in vals[1:] if len(r) > 1}
        tem_erro_formula = any(
            (len(r) > 4 and "ERROR" in str(r[4]).upper()) or (len(r) > 5 and "ERROR" in str(r[5]).upper())
            for r in vals[1:]
        )
        precisa_migrar_v121 = (
            tem_erro_formula
            or "#22A" not in codigos_atuais
            or "#29A" not in codigos_atuais
            or "#30K" not in codigos_atuais
            or "#31P" not in codigos_atuais
            or "#31U" not in codigos_atuais
            or "#26A" not in codigos_atuais
            or "#26B" not in codigos_atuais
            or "#26C" not in codigos_atuais
            or mapa_prod_atuais.get("#63") != "Bifes"
            or mapa_unid_atuais.get("#63") != "Kg"
            or mapa_unid_atuais.get("#69") != "Kg"
            or mapa_unid_atuais.get("#70") != "Pacote"
            or mapa_unid_atuais.get("#13") != "Garrafa (2L)"
            or mapa_unid_atuais.get("#11") != "Caixa"
            or mapa_unid_atuais.get("#48") != "Garrafa (500ml)"
            or mapa_unid_atuais.get("#56") != "Pacote (500g)"
            or mapa_unid_atuais.get("#1") != "Pacote (5Kg)"
            or any(len(r) > 7 and r[7] in ["Un", "Lt", "Pct", "Cx", "Sc", "Sq", "Vd", "Tb", "Rol"] for r in vals[1:])
        )
        if precisa_migrar_v121:
            precos_antigos = {str(r[1]).strip(): (r[8] if len(r) > 8 else "0,00") for r in vals[1:] if len(r) > 1}
            qtds_antigas = {str(r[1]).strip(): safe_float(r[6]) for r in vals[1:] if len(r) > 6}
            if "#22" in precos_antigos and "#22A" not in precos_antigos:
                precos_antigos["#22A"] = precos_antigos["#22"]
                precos_antigos["#22B"] = precos_antigos["#22"]
            if "#29" in precos_antigos and "#29A" not in precos_antigos:
                precos_antigos["#29A"] = precos_antigos["#29"]
            if "#30" in precos_antigos and "#30A" not in precos_antigos:
                precos_antigos["#30A"] = precos_antigos["#30"]
            if "#26" in precos_antigos and "#26A" not in precos_antigos:
                precos_antigos["#26A"] = precos_antigos["#26"]
            if "#31" in precos_antigos:
                pr_sab_un = safe_float(precos_antigos["#31"])
                if "#31U" not in precos_antigos:
                    precos_antigos["#31U"] = formatar_num_planilha(pr_sab_un, 2)
                if "#31P" not in precos_antigos and pr_sab_un > 0:
                    precos_antigos["#31P"] = formatar_num_planilha(arredondar_moeda(pr_sab_un * 6.0, 2), 2)

            # Itens cuja métrica mudou para evitar multiplicações indevidas (força nova QtdPadrao)
            cods_forcar_nova_qtd = {"#1", "#63", "#70", "#69", "#13", "#11", "#26A", "#26B", "#26C", "#31P", "#31U"}
            linhas_mig = [COLUNAS_CATALOGO]
            cods_oficiais = {it[1] for it in CATALOGO_INICIAL}
            cods_obsoletos_cat = {"#22", "#29", "#30", "#26", "#31"}
            for item in CATALOGO_INICIAL:
                ordem, cod, setor, prod, m1, m2, qtd_p, unid = item
                pr_salvo = precos_antigos.get(cod, "0,00")
                qtd_usar = (
                    qtd_p
                    if cod in cods_forcar_nova_qtd
                    else (qtds_antigas.get(cod, qtd_p) if (cod in qtds_antigas and qtds_antigas[cod] > 0) else qtd_p)
                )
                linhas_mig.append([
                    str(ordem), cod, setor, prod,
                    escapar_texto_sheets(m1), escapar_texto_sheets(m2),
                    formatar_num_planilha(qtd_usar, 3), unid, pr_salvo, "TRUE"
                ])
            for r in vals[1:]:
                if len(r) > 1 and str(r[1]).strip() not in cods_oficiais and str(r[1]).strip() not in cods_obsoletos_cat:
                    r_copia = list(r[:len(COLUNAS_CATALOGO)])
                    if len(r_copia) > 4:
                        r_copia[4] = escapar_texto_sheets(limpar_marca_lida(r_copia[4], r_copia[1]))
                    linhas_mig.append(r_copia)
            executar_com_retry(sheet.clear)
            executar_com_retry(sheet.append_rows, linhas_mig, value_input_option="USER_ENTERED")
        return sheet
# ... existing code ...
    # Sincroniza nomes/unidades/ordem/quantidades padrão do Catálogo e repara eventual #ERROR! nas marcas
    df_cat = carregar_df_catalogo(ano_str)
    cods_atuais_mes = set(df["Codigo"].astype(str).str.strip().tolist())
    # Captura se #26 ou #31 estavam planejados antes de remover os códigos obsoletos (para preservar no mês em aberto)
    plan_26_antigo = False
    plan_31_antigo = False
    if "#26" in cods_atuais_mes and "#26A" not in cods_atuais_mes:
        lin_26 = df[df["Codigo"].astype(str).str.strip() == "#26"]
        if not lin_26.empty:
            plan_26_antigo = safe_bool(lin_26.iloc[0]["Planejado"]) and not safe_bool(lin_26.iloc[0]["Comprado"])
    if "#31" in cods_atuais_mes and "#31P" not in cods_atuais_mes:
        lin_31 = df[df["Codigo"].astype(str).str.strip() == "#31"]
        if not lin_31.empty:
            plan_31_antigo = safe_bool(lin_31.iloc[0]["Planejado"]) and not safe_bool(lin_31.iloc[0]["Comprado"])

    cods_obsoletos = {"#22", "#29", "#30", "#26", "#31"}
    if any(c in cods_atuais_mes for c in cods_obsoletos):
        df = df[~df["Codigo"].astype(str).str.strip().isin(cods_obsoletos)].copy()

    mapa_cat_meta = {str(rc["Codigo"]).strip(): rc for _, rc in df_cat.iterrows()}
    mapa_qtd_fabrica = {str(it[1]).strip(): float(it[6]) for it in CATALOGO_INICIAL}
    cods_unid_corrigida_v121 = {"#1", "#63", "#70", "#69", "#13", "#11", "#48", "#56"}
    precisa_salvar_migracao = any(c in cods_atuais_mes for c in cods_obsoletos)
    for idx_m, rm in df.iterrows():
        c_m = str(rm["Codigo"]).strip()
        m1_limpa = limpar_marca_lida(rm["Marca1"], c_m)
        if m1_limpa != str(rm["Marca1"]):
            df.at[idx_m, "Marca1"] = m1_limpa
            precisa_salvar_migracao = True

        if c_m in mapa_cat_meta:
            rc_ref = mapa_cat_meta[c_m]
            qtd_cat_atual = safe_float(rc_ref["QtdPadrao_num"])
            qtd_plan_mes = safe_float(rm["QtdPlanejada"])
            qtd_fab = mapa_qtd_fabrica.get(c_m, qtd_cat_atual)
            plan_b_atual = safe_bool(rm["Planejado"])
            comp_b_atual = safe_bool(rm["Comprado"])
            unid_mudou = str(rm["Unidade"]) != str(rc_ref["Unidade"])

            # Migra automaticamente QtdPlanejada/QtdComprada de itens que mudaram de unidade na v.1.21 (sem alterar itens já comprados)
            if c_m in cods_unid_corrigida_v121 and unid_mudou and not comp_b_atual:
                df.at[idx_m, "QtdPlanejada"] = formatar_num_planilha(qtd_cat_atual, 3)
                df.at[idx_m, "QtdComprada"] = formatar_num_planilha(qtd_cat_atual, 3)
                precisa_salvar_migracao = True
            elif qtd_cat_atual > 0 and abs(qtd_plan_mes - qtd_cat_atual) > 1e-4:
                if (not plan_b_atual and not comp_b_atual) or (abs(qtd_cat_atual - qtd_fab) > 1e-4 and abs(qtd_plan_mes - qtd_fab) < 1e-4):
                    df.at[idx_m, "QtdPlanejada"] = formatar_num_planilha(qtd_cat_atual, 3)
                    if not comp_b_atual:
                        df.at[idx_m, "QtdComprada"] = formatar_num_planilha(qtd_cat_atual, 3)
                    precisa_salvar_migracao = True

            if (str(rm["Produto"]) != str(rc_ref["Produto"]) or
                unid_mudou or
                str(df.at[idx_m, "Marca1"]) != str(rc_ref["Marca1"]) or
                str(rm["Marca2"]) != str(rc_ref["Marca2"]) or
                str(rm["Ordem"]) != str(int(rc_ref["Ordem_num"]))):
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
            qtd_p = safe_float(rc["QtdPadrao_num"])
            pr_p = safe_float(rc["PrecoRef_num"])
            herda_plan = (cod_c == "#26A" and plan_26_antigo) or (cod_c == "#31P" and plan_31_antigo)
            sub_herda = arredondar_moeda(qtd_p * pr_p, 2) if herda_plan else 0.0
            nova = {
                "Ordem": str(int(rc["Ordem_num"])),
                "Codigo": cod_c,
                "Setor": str(rc["Setor"]),
                "Produto": str(rc["Produto"]),
                "Marca1": str(rc["Marca1"]),
                "Marca2": str(rc["Marca2"]),
                "Unidade": str(rc["Unidade"]),
                "Planejado": "TRUE" if herda_plan else "FALSE",
                "QtdPlanejada": formatar_num_planilha(qtd_p, 3),
                "PrecoUnit": formatar_num_planilha(pr_p, 2),
                "SubtotalPlanejado": formatar_num_planilha(sub_herda, 2),
                "Comprado": "FALSE",
                "QtdComprada": formatar_num_planilha(qtd_p, 3),
                "PrecoRealUnit": formatar_num_planilha(pr_p, 2),
                "SubtotalReal": "0,00",
                "ObsMes": ""
            }
            novas_linhas.append(nova)
            precisa_salvar_migracao = True
# ... existing code ...
def codigos_visiveis_conferencia(df_mes):
    """
    Retorna o conjunto de códigos que devem aparecer na Conferência quando 'Mostrar só itens planejados' está ativo.
    Se qualquer item de um grupo equivalente (Shampoo/Kit, Sabonete Pack/Unid, Papel Hig. 16/12/4) estiver planejado,
    exibe todas as opções daquele grupo para facilitar a troca na gôndola!
    """
    planejados_ou_comprados = set(
        df_mes[df_mes["Planejado_bool"] | df_mes["Comprado_bool"]]["Codigo"].astype(str).str.strip().tolist()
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

def aplicar_equivalencia_kits_shampoo(df_mes):
    """
    Substituição automática inteligente:
    1) Shampoo + Condicionador Avulsos <-> Kit Econômico (Seda e Pantene).
    2) Alternativas Mutuamente Exclusivas:
       - Sabonete Pack c/ 6 (#31P) <-> Unidade Avulsa (#31U)
       - Papel Higiênico 16 Rolos (#26A) <-> 12 Rolos (#26B) <-> 4 Rolos (#26C)
    Ao comprar qualquer alternativa do grupo, transfere o planejamento para o item comprado
    e dá baixa automática nos demais do mesmo grupo para não irem para 'O que Faltou Comprar'.
    """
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
                if c in comprados_alt:
                    df_mes.at[idx_por_cod[c], "Planejado_bool"] = True
                else:
                    df_mes.at[idx_por_cod[c], "Planejado_bool"] = False
    return df_mes
# ... existing code ...
    json_embutido = json.dumps(payload_inicial, ensure_ascii=False)
    chave_storage = f"compras_offline_v121_{mes_ano_str.replace(' ', '_')}"
    nome_arq_retorno = f"{mes_ano_str} Compras Retorno.json"
# ... existing code ...
const GRUPOS_SHAMPOO = [
  {{ avulsos: ["#29A", "#30A"], kit: "#29K", todos: ["#29A", "#30A", "#29K"] }},
  {{ avulsos: ["#29B", "#30B"], kit: "#30K", todos: ["#29B", "#30B", "#30K"] }}
];

const GRUPOS_ALTERNATIVAS = [
  ["#31P", "#31U"],
  ["#26A", "#26B", "#26C"]
];
# ... existing code ...
function aplicarEquivalenciaKits() {{
  GRUPOS_SHAMPOO.forEach(grp => {{
    let itemKit = estado.itens.find(i => i.codigo === grp.kit);
    let itensAv = estado.itens.filter(i => grp.avulsos.includes(i.codigo));
    if (!itemKit) return;
    let algumAvPlan = itensAv.some(i => i.planejado);
    let algumAvComp = itensAv.some(i => i.comprado);
    if (itemKit.comprado && algumAvPlan) {{
      itemKit.planejado = true;
      itensAv.forEach(i => {{ if (!i.comprado) i.planejado = false; }});
    }} else if (algumAvComp && itemKit.planejado && !itemKit.comprado) {{
      itemKit.planejado = false;
      itensAv.forEach(i => {{ if (i.comprado) i.planejado = true; }});
    }}
  }});
  GRUPOS_ALTERNATIVAS.forEach(cods => {{
    let itensAlt = estado.itens.filter(i => cods.includes(i.codigo));
    let algumComp = itensAlt.some(i => i.comprado);
    if (algumComp) {{
      itensAlt.forEach(i => {{
        i.planejado = Boolean(i.comprado);
      }});
    }}
  }});
}}

function codigosVisiveisModoPlanejado() {{
  let vis = new Set();
  estado.itens.forEach(i => {{
    if (i.planejado || i.comprado) vis.add(i.codigo);
  }});
  GRUPOS_SHAMPOO.forEach(grp => {{
    if (grp.todos.some(c => vis.has(c))) {{
      grp.todos.forEach(c => vis.add(c));
    }}
  }});
  GRUPOS_ALTERNATIVAS.forEach(cods => {{
    if (cods.some(c => vis.has(c))) {{
      cods.forEach(c => vis.add(c));
    }}
  }});
  return vis;
}}
# ... existing code ...
          <div>
            <span class="lbl-mini">${{it.unidade}}</span>
            <input type="number" step="${{stepQtd}}" value="${{it.qtd_comp}}"
              onfocus="if(this.value=='0'||this.value=='0.00'||this.value=='0,00'){{this.value='';}}else{{this.select();}}"
              onchange="atualizarItem('${{it.codigo}}', 'qtd_comp', this.value)">
          </div>
          <div>
            <span class="lbl-mini">Preço Unit. (R$)</span>
            <input type="number" step="0.10" value="${{prExib.toFixed(2)}}"
              onfocus="if(this.value=='0'||this.value=='0.00'||this.value=='0,00'){{this.value='';}}else{{this.select();}}"
              onchange="atualizarItem('${{it.codigo}}', 'preco_comp', this.value)">
          </div>
# ... existing code ...
  }} else if (campo === "preco_comp") {{
    let p = numSeguro(valor);
    it.preco_comp = p;
    if (p > 0 && numSeguro(it.preco_plan) <= 0) it.preco_plan = p;
  }} else if (campo === "obs") {{
# ... existing code ...
    if btn_salvar_conf:
        for idx_r, (chk_v, m_plan, q_r, p_r, ob_r) in valores_conf.items():
            df_mes.at[idx_r, "Comprado_bool"] = chk_v
            df_mes.at[idx_r, "Planejado_bool"] = True if chk_v else bool(m_plan)
            df_mes.at[idx_r, "QtdComprada_num"] = q_r
            df_mes.at[idx_r, "PrecoRealUnit_num"] = p_r
            if p_r > 0 and df_mes.at[idx_r, "PrecoUnit_num"] <= 0:
                df_mes.at[idx_r, "PrecoUnit_num"] = p_r
            df_mes.at[idx_r, "ObsMes"] = ob_r
# ... existing code ...
                np_unid = st.selectbox(
                    "Unidade / Métrica:",
                    [
                        "Unidade", "Kg", "Pacote (1Kg)", "Pacote (5Kg)", "Pacote (0,5Kg)",
                        "Pacote (500g)", "Pacote (6 Unid.)", "Pacote (16 Rolos)", "Pacote (12 Rolos)", "Pacote (4 Rolos)",
                        "Garrafa (2L)", "Garrafa (500ml)",
                        "Litro", "Lata", "Pacote", "Caixa", "Caixa Pequena",
                        "Saco", "Saco / Unidade", "Vidro", "Refil", "Rolo",
                        "Saquinho", "Tubo", "Pote", "Bifes",
                        "Caixa (30 Comprimidos)", "Frasco (0,5 Litro)", "Unidade (100g)", "Unidade / Kit"
                    ]
                )
# ... existing code ...
        limpar_cache_dados()
        st.session_state["msg_cat"] = "✅ Catálogo de produtos atualizado e sincronizado com o mês ativo!"
        st.rerun()
# === FIM DO CÓDIGO - VERSÃO v.1.21 ===
