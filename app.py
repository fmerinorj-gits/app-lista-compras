# === APLICATIVO LISTA DE COMPRAS & MERCADO - VERSÃO v.1.23.5 ===
# Aplicativo completo em arquivo único (Streamlit + Google Sheets + HTML Offline AMOLED)
# ... existing code ...
# ==============================================================================
# 1. CONSTANTES GERAIS, VERSÃO E CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
VERSAO_APP = "v.1.23.5"
TAMANHO_LOGO_PX = 120
# ... existing code ...
# Grupos de troca automática (se comprou uma alternativa, as demais do grupo são atendidas)
GRUPOS_SUBSTITUICAO = [
    # Seda Roxo: Kit atende Shampoo e Condicionador (e vice-versa)
    {"codigos": ["#29A", "#30A", "#29K"], "kits": ["#29K"], "individuais": ["#29A", "#30A"]},
    # Pantene Liso Extremo
    {"codigos": ["#29B", "#30B", "#30K"], "kits": ["#30K"], "individuais": ["#29B", "#30B"]},
    # Sabonete Protex: Pack c/ 6 (#31 ou #31P) vs Unidade Avulsa
    {"codigos": ["#31", "#31P", "#31U"], "kits": ["#31", "#31P", "#31U"], "individuais": []},
    # Papel Higiênico: 16 (#26 ou #26A) vs 12 vs 4 rolos
    {"codigos": ["#26", "#26A", "#26B", "#26C"], "kits": ["#26", "#26A", "#26B", "#26C"], "individuais": []},
]

COLUNAS_CATALOGO = [
# ... existing code ...
div[data-testid="stExpander"] summary:hover {
    color: #38bdf8 !important;
}
/* Cards informativos */
.item-titulo {
# ... existing code ...
def obter_status_setores_conferencia(df_mes: pd.DataFrame, setores_passados: set = None) -> tuple:
    """
    Calcula o progresso de cada setor na Conferência e identifica o próximo setor da vez.
    Setores já concluídos OU fechados/passados pelo usuário são pulados pelo indicador ⚡ PRÓXIMO.
    Retorna: (dict_status_por_setor, nome_proximo_setor)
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
# ... existing code ...
        if logo_b64
        else ""
    )
    storage_key = f"compras_offline_v1235_{mes_ano_str.replace(' ', '_')}"

    template = """<!DOCTYPE html>
# ... existing code ...
.badge-ok {
  background: #14532d;
  color: #86efac;
  font-size: 0.7rem;
  font-weight: 800;
  padding: 2px 7px;
  border-radius: 999px;
  white-space: nowrap;
}
.badge-skip {
  background: #1e293b;
  color: #cbd5e1;
  font-size: 0.7rem;
  font-weight: 800;
  padding: 2px 7px;
  border-radius: 999px;
  white-space: nowrap;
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
  cursor: pointer;
}
.setor-body { padding: 8px 10px 10px 10px; }
# ... existing code ...
let estado = null;
let apenasPlanejados = true;
let setoresAbertos = {};
let setoresVisitados = {};
let confirmarReset = false;
# ... existing code ...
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
# ... existing code ...
function calcularProximoSetor() {
  const passados = estado.setoresPassados || {};
  for (const s of estado.setores) {
    if (passados[s]) continue;
    const sub = estado.itens.filter(i => i.setor === s && i.planejado);
    if (sub.some(i => !itemAtendido(i.codigo))) return s;
  }
  return null;
}
# ... existing code ...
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
    `<span style="color:#4ade80;font-size:0.98rem">💰 TOTAL GERAL DO DIA: <strong>${fmt(geral)}</strong></span>`;
}
# ... existing code ...
    const planSetor = todosDoSetor.filter(o => o.it.planejado);
    const atendSetor = planSetor.filter(o => itemAtendido(o.it.codigo)).length;
    const concluido = planSetor.length > 0 && atendSetor === planSetor.length;
    const passado = Boolean((estado.setoresPassados || {})[setor]);
    const ehProx = setor === proxSetor;
    const valSetor = todosDoSetor.reduce((acc, o) => acc + (o.it.comprado ? moeda(num(o.it.qtdComp) * moeda(o.it.precoReal)) : 0), 0);

    const classes = ["setor-card"];
    if (ehProx) classes.push("setor-proximo");
    else if (concluido) classes.push("setor-concluido");
    const openAttr = setoresAbertos[setor] ? " open" : "";

    let badge = "";
    if (ehProx) badge = `<span class="badge-prox">⚡ PRÓXIMO</span>`;
    else if (concluido) badge = `<span class="badge-ok">✅ FEITO</span>`;
    else if (passado) badge = `<span class="badge-skip">⏭️ FECHADO</span>`;
# ... existing code ...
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
# ... existing code ...
function onToggleSetor(sIdx, aberto) {
  const setor = estado.setores[sIdx];
  setoresAbertos[setor] = aberto;
  if (aberto) {
    setoresVisitados[setor] = true;
    return;
  }
  // Ao fechar um setor que já foi aberto (mesmo com itens não comprados), pula ⚡ PRÓXIMO para o próximo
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
  mostrarToast(`↩️ ${setor.split(":")[0]} voltou para a fila de ⚡ PRÓXIMO.`);
  renderizarSetores();
}

function toggleComprado(idx, checked) {
# ... existing code ...
  localStorage.removeItem(STORAGE_KEY);
  estado = JSON.parse(JSON.stringify(DADOS_INICIAIS));
  estado.setoresPassados = {};
  setoresAbertos = {};
  setoresVisitados = {};
  confirmarReset = false;
# ... existing code ...
        for k_d in ("conf_draft_mes", "conf_draft_df", "conf_draft_fech", "conf_dirty", "conf_open_map", "conf_setores_passados"):
            st.session_state.pop(k_d, None)
        st.rerun()
# ... existing code ...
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
# ... existing code ...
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
# ... existing code ...
    # Lista de setores com indicador ⚡ PRÓXIMO e opção de encerrar/pular setor
    for setor in SETORES_ORDEM:
        sub_vis = filtrar_itens_conferencia_setor(df_conf, setor, apenas_plan_conf)
        if sub_vis.empty:
            continue
        st_s = status_setores.get(
            setor, {"atendidos": 0, "total_plan": 0, "val_real": 0.0, "concluido": False, "passado": False}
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

        # Sempre inicia fechado até o usuário abrir (ou fecha automaticamente ao concluir/pular)
        aberto_agora = bool(st.session_state["conf_open_map"].get(setor, False))
        with st.expander(titulo_exp, expanded=aberto_agora):
# ... existing code ...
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
                        st.toast(f"⏭️ {setor.split(':')[0]} fechado (pendentes ficam em 'O que Faltou').{msg_p}", icon="⚡")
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
# ... existing code ...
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
# ... existing code ...
        tot_final = calcular_totais_mes(df_conf, fech_conf)
        linha_din_total = ""
        if fech_conf["pag_farmacia"] == "Dinheiro":
            din_total_real = arredondar_moeda(tot_final["mercado_real_liq"] + tot_final["farmacia_real"], 2)
            linha_din_total = (
                f"💵 <strong>Total real gasto em Dinheiro (Mercado Líq. + Farmácia):</strong> "
                f"{formatar_reais(din_total_real)}<br>"
            )
        st.markdown(
            f"<div class='card-resumo'>"
            f"🛒 <strong>Supermercado Líquido:</strong> {formatar_reais(tot_final['mercado_real_liq'])} • "
            f"💊 <strong>Farmácia ({fech_conf['pag_farmacia']}):</strong> {formatar_reais(tot_final['farmacia_real'])} • "
            f"🚕 <strong>Transporte:</strong> {formatar_reais(tot_final['transp_total'])}<br>"
            f"{linha_din_total}"
            f"<strong style='color:#4ade80;font-size:1.05rem'>💰 TOTAL GERAL DO DIA: {formatar_reais(tot_final['total_geral'])}</strong>"
            f"</div>",
            unsafe_allow_html=True,
        )
# ... existing code ...
# === FIM DO CÓDIGO - VERSÃO v.1.23.5 ===
