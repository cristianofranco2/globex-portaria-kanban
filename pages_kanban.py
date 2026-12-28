import json
import streamlit as st
import streamlit.components.v1 as components
from db import (
    atualizar_etapa_portaria,
    listar_portaria,
)

AREAS_PADRAO = [
    "PORTARIA",
    "DENTRO DA GLOBEX",
    "AGUARDANDO DOCA",
    "DOCA 1",
    "DOCA 2",
    "DOCA 3",
    "DOCA 4",
    "DOCA 5",
]

CORES_COLUNA = [
    "#4f46e5",
    "#0d9488",
    "#0284c7",
    "#d97706",
    "#dc2626",
    "#7c3aed",
    "#059669",
    "#475569",
]


def _get_supabase_client():
    try:
        import db as db_mod
        for attr in ("supabase", "client", "sb"):
            cli = getattr(db_mod, attr, None)
            if cli is not None:
                return cli
        fn = getattr(db_mod, "get_supabase", None)
        if callable(fn):
            return fn()
    except Exception:
        pass
    return None


def _carregar_areas() -> list[dict]:
    sb = _get_supabase_client()
    if sb is not None:
        try:
            resp = sb.table("kanban_areas").select("*").order("ordem").execute()
            rows = resp.data or []
            if rows:
                return [
                    {
                        "id": str(r.get("id") or r.get("nome")),
                        "nome": str(r.get("nome") or "").strip().upper(),
                        "ordem": int(r.get("ordem") or idx),
                    }
                    for idx, r in enumerate(rows)
                    if str(r.get("nome") or "").strip()
                ]
        except Exception:
            pass

    if "kanban_areas_mem" not in st.session_state:
        st.session_state["kanban_areas_mem"] = [
            {"id": f"area_{i}", "nome": nome, "ordem": i}
            for i, nome in enumerate(AREAS_PADRAO)
        ]
    return sorted(st.session_state["kanban_areas_mem"], key=lambda x: x["ordem"])


def _salvar_areas(areas: list[dict]) -> None:
    ordenadas = [
        {"id": a.get("id") or f"area_{i}", "nome": a["nome"].strip().upper(), "ordem": i}
        for i, a in enumerate(areas)
        if a.get("nome", "").strip()
    ]
    st.session_state["kanban_areas_mem"] = ordenadas

    sb = _get_supabase_client()
    if sb is not None:
        try:
            for a in ordenadas:
                payload = {"nome": a["nome"], "ordem": a["ordem"]}
                if str(a.get("id", "")).startswith("area_"):
                    sb.table("kanban_areas").insert(payload).execute()
                else:
                    sb.table("kanban_areas").update(payload).eq("id", a["id"]).execute()
        except Exception:
            pass


def _criar_area(nome: str) -> tuple[bool, str]:
    nome_limpo = " ".join((nome or "").strip().split()).upper()
    if not nome_limpo:
        return False, "Informe o nome da área."
    areas = _carregar_areas()
    if any(a["nome"] == nome_limpo for a in areas):
        return False, "Já existe uma área com esse nome."

    sb = _get_supabase_client()
    novo_id = f"area_{len(areas) + 1}"
    if sb is not None:
        try:
            res = sb.table("kanban_areas").insert({"nome": nome_limpo, "ordem": len(areas)}).execute()
            if res.data:
                novo_id = str(res.data[0].get("id") or novo_id)
        except Exception:
            pass

    areas.append({"id": novo_id, "nome": nome_limpo, "ordem": len(areas)})
    _salvar_areas(areas)
    return True, f"Área '{nome_limpo}' cadastrada."


def _renomear_area(area_id: str, novo_nome: str) -> tuple[bool, str]:
    nome_limpo = " ".join((novo_nome or "").strip().split()).upper()
    if not nome_limpo:
        return False, "Informe o novo nome da área."
    areas = _carregar_areas()
    antigo = next((a["nome"] for a in areas if a["id"] == area_id), None)
    for a in areas:
        if a["id"] == area_id:
            a["nome"] = nome_limpo
    _salvar_areas(areas)

    if antigo and antigo != nome_limpo:
        for card in listar_portaria():
            if (card.get("etapa_kanban") or "").strip().upper() == antigo:
                try:
                    atualizar_etapa_portaria(card["id"], nome_limpo, card.get("posicao_kanban", 0))
                except Exception:
                    pass
    return True, f"Área atualizada para '{nome_limpo}'."


def _excluir_area(area_id: str) -> tuple[bool, str]:
    areas = _carregar_areas()
    if len(areas) <= 1:
        return False, "Mantenha ao menos uma área no quadro."
    alvo = next((a for a in areas if a["id"] == area_id), None)
    restantes = [a for a in areas if a["id"] != area_id]
    destino = restantes[0]["nome"]

    if alvo:
        for card in listar_portaria():
            if (card.get("etapa_kanban") or "").strip().upper() == alvo["nome"]:
                try:
                    atualizar_etapa_portaria(card["id"], destino, card.get("posicao_kanban", 0))
                except Exception:
                    pass

    sb = _get_supabase_client()
    if sb is not None and alvo and not str(alvo.get("id", "")).startswith("area_"):
        try:
            sb.table("kanban_areas").delete().eq("id", alvo["id"]).execute()
        except Exception:
            pass

    _salvar_areas(restantes)
    return True, f"Área removida; cards movidos para '{destino}'."


def _ordem_chegada_chave(card: dict):
    chegada = card.get("data_hora_entrada") or card.get("created_at") or ""
    pos = card.get("posicao_kanban")
    pos_num = int(pos) if isinstance(pos, (int, float, str)) and str(pos).isdigit() else 999999
    return (str(chegada), pos_num, str(card.get("id") or ""))


def _cliente_nome(card: dict) -> str:
    cli = card.get("cadastro_clientes") or {}
    return (
        cli.get("nome_fantasia")
        or cli.get("razao_social")
        or card.get("cliente_nome")
        or "CLIENTE NÃO INFORMADO"
    ).strip().upper()


def _transportadora_nome(card: dict) -> str:
    return (card.get("transportadora") or "TRANSPORTADORA NÃO INFORMADA").strip().upper()


@st.dialog("Detalhes do Card")
def _popup_detalhes_card(card: dict, areas_nomes: list[str]) -> None:
    st.markdown(f"### {_cliente_nome(card)}")
    st.markdown(f"**Transportadora:** {_transportadora_nome(card)}")
    st.divider()

    c1, c2 = st.columns(2)
    c1.markdown(f"**Motorista:** {card.get('nome_motorista') or '-'}")
    c2.markdown(f"**CNH / RG:** `{card.get('cnh_rg') or '-'}`")

    c3, c4 = st.columns(2)
    c3.markdown(f"**Placa Cavalo:** `{card.get('placa_cavalo') or '-'}`")
    c4.markdown(f"**Placa Carreta:** `{card.get('placa_carreta') or '-'}`")

    c5, c6 = st.columns(2)
    c5.markdown(f"**Tipo / Modelo:** {card.get('tipo_veiculo') or '-'} / {card.get('modelo') or '-'}")
    c6.markdown(f"**Operação:** {card.get('entrega_coleta') or '-'}")

    st.markdown(f"**Chegada:** `{card.get('data_hora_entrada') or card.get('created_at') or '-'}`")
    st.markdown(f"**Entidade:** {card.get('entidade') or '-'}")

    etapa_atual = (card.get("etapa_kanban") or areas_nomes[0]).strip().upper()
    idx = areas_nomes.index(etapa_atual) if etapa_atual in areas_nomes else 0
    nova_etapa = st.selectbox("Mover para área", options=areas_nomes, index=idx, key="dlg_nova_etapa")

    b1, b2 = st.columns(2)
    if b1.button("Salvar Área", type="primary", use_container_width=True, key="dlg_btn_salvar"):
        try:
            atualizar_etapa_portaria(card["id"], nova_etapa, 0)
            st.session_state.pop("kanban_card_aberto_id", None)
            st.rerun()
        except Exception as exc:
            st.error(f"Erro ao mover card: {exc}")

    if b2.button("Fechar", use_container_width=True, key="dlg_btn_fechar"):
        st.session_state.pop("kanban_card_aberto_id", None)
        st.rerun()


def _render_gerenciador_areas(areas: list[dict]) -> None:
    with st.expander("⚙️ Gerenciar Áreas (Cadastrar / Renomear / Ordenar / Excluir)", expanded=False):
        c_add, c_btn = st.columns([4, 1])
        novo_nome = c_add.text_input("Nova área", placeholder="EX.: DOCA 6", key="kanban_nova_area_txt")
        if c_btn.button("Adicionar", type="primary", use_container_width=True, key="kanban_btn_add_area"):
            ok, msg = _criar_area(novo_nome)
            (st.success if ok else st.error)(msg)
            if ok:
                st.rerun()

        st.divider()
        for idx, area in enumerate(areas):
            col_ord1, col_ord2, col_inp, col_ren, col_del = st.columns([0.5, 0.5, 3, 1, 1])
            if col_ord1.button("⬆️", key=f"area_up_{area['id']}", disabled=idx == 0, use_container_width=True):
                areas[idx - 1], areas[idx] = areas[idx], areas[idx - 1]
                _salvar_areas(areas)
                st.rerun()
            if col_ord2.button("⬇️", key=f"area_dn_{area['id']}", disabled=idx == len(areas) - 1, use_container_width=True):
                areas[idx + 1], areas[idx] = areas[idx], areas[idx + 1]
                _salvar_areas(areas)
                st.rerun()
            novo_val = col_inp.text_input(
                "Nome da área",
                value=area["nome"],
                key=f"area_nome_{area['id']}",
                label_visibility="collapsed",
            )
            if col_ren.button("Salvar", key=f"area_ren_{area['id']}", use_container_width=True):
                ok, msg = _renomear_area(area["id"], novo_val)
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()
            if col_del.button("🗑️", key=f"area_del_{area['id']}", use_container_width=True):
                ok, msg = _excluir_area(area["id"])
                (st.success if ok else st.error)(msg)
                if ok:
                    st.rerun()


def _processar_query_params_kanban(cards_por_id: dict[str, dict]) -> None:
    qp = st.query_params
    abrir = qp.get("kb_open")
    mover_id = qp.get("kb_move_id")
    mover_area = qp.get("kb_move_area")

    if mover_id and mover_area and mover_id in cards_por_id:
        try:
            atualizar_etapa_portaria(mover_id, mover_area.strip().upper(), 0)
        finally:
            st.query_params.clear()
            st.rerun()

    if abrir and abrir in cards_por_id:
        st.session_state["kanban_card_aberto_id"] = abrir
        st.query_params.clear()
        st.rerun()


def tela_quadro_kanban() -> None:
    st.subheader("Controle de Portaria — Quadro Kanban")

    areas = _carregar_areas()
    areas_nomes = [a["nome"] for a in areas]
    _render_gerenciador_areas(areas)

    busca = st.text_input("Procurar cards (Cliente, Transportadora, Motorista ou Placa)", key="kanban_busca")
    registros = listar_portaria()

    if busca.strip():
        termo = busca.strip().lower()
        registros = [
            r
            for r in registros
            if termo in _cliente_nome(r).lower()
            or termo in _transportadora_nome(r).lower()
            or termo in (r.get("nome_motorista") or "").lower()
            or termo in (r.get("placa_cavalo") or "").lower()
        ]

    cards_por_id = {str(r.get("id")): r for r in registros if r.get("id") is not None}
    _processar_query_params_kanban(cards_por_id)

    primeira_area = areas_nomes[0]
    grupos: dict[str, list[dict]] = {nome: [] for nome in areas_nomes}
    for r in registros:
        etapa = (r.get("etapa_kanban") or primeira_area).strip().upper()
        if etapa not in grupos:
            etapa = primeira_area
        grupos[etapa].append(r)

    payload_colunas = []
    for i, nome in enumerate(areas_nomes):
        cards_ord = sorted(grupos[nome], key=_ordem_chegada_chave)
        payload_colunas.append(
            {
                "nome": nome,
                "cor": CORES_COLUNA[i % len(CORES_COLUNA)],
                "count": len(cards_ord),
                "cards": [
                    {
                        "id": str(c.get("id")),
                        "cliente": _cliente_nome(c),
                        "transportadora": _transportadora_nome(c),
                        "placa": (c.get("placa_cavalo") or "").strip().upper(),
                        "operacao": (c.get("entrega_coleta") or "").strip().upper(),
                    }
                    for c in cards_ord
                ],
            }
        )

    dados_json = json.dumps(payload_colunas, ensure_ascii=False)

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <style>
        * {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
        body {{ margin: 0; padding: 4px 2px 12px 2px; background: transparent; }}
        .board {{
          display: flex;
          flex-direction: row;
          gap: 12px;
          overflow-x: auto;
          align-items: stretch;
          min-height: 680px;
          padding-bottom: 8px;
        }}
        .col {{
          flex: 0 0 265px;
          width: 265px;
          background: #f4f5f7;
          border: 1px solid #e5e7eb;
          border-radius: 6px;
          display: flex;
          flex-direction: column;
          min-height: 660px;
        }}
        .col-header {{
          background: #ffffff;
          border-radius: 6px 6px 0 0;
          padding: 10px 12px;
          font-size: 13px;
          font-weight: 700;
          color: #1f2937;
          display: flex;
          align-items: center;
          justify-content: space-between;
          border-bottom: 1px solid #e5e7eb;
        }}
        .badge {{
          background: #eef2f6;
          color: #374151;
          font-size: 11px;
          font-weight: 700;
          padding: 2px 7px;
          border-radius: 999px;
        }}
        .col-body {{
          padding: 10px;
          display: flex;
          flex-direction: column;
          gap: 10px;
          flex: 1;
        }}
        .col-body.drag-over {{
          background: #e8eef8;
          outline: 2px dashed #4f46e5;
          outline-offset: -4px;
        }}
        .card {{
          background: #ffffff;
          border: 1px solid #dfe3e8;
          border-radius: 6px;
          padding: 11px 12px;
          cursor: pointer;
          box-shadow: 0 1px 2px rgba(0,0,0,0.04);
          transition: transform 0.1s ease, box-shadow 0.1s ease;
        }}
        .card:hover {{
          box-shadow: 0 4px 10px rgba(15,23,42,0.09);
          transform: translateY(-1px);
        }}
        .card-cliente {{
          font-size: 13.5px;
          font-weight: 800;
          color: #111827;
          line-height: 1.25;
          margin-bottom: 4px;
        }}
        .card-transp {{
          font-size: 12px;
          font-weight: 600;
          color: #4b5563;
          line-height: 1.25;
        }}
        .card-meta {{
          margin-top: 6px;
          font-size: 10.5px;
          color: #6b7280;
          display: flex;
          gap: 6px;
          flex-wrap: wrap;
        }}
        .empty-hint {{
          color: #9ca3af;
          font-size: 12px;
          text-align: center;
          padding: 24px 8px;
        }}
      </style>
    </head>
    <body>
      <div class="board" id="board"></div>
      <script>
        const COLUMNS = {dados_json};
        const board = document.getElementById("board");
        let draggedCardId = null;

        function navegarParent(params) {{
          const url = new URL(window.parent.location.href);
          url.search = "";
          Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
          window.parent.location.href = url.toString();
        }}

        COLUMNS.forEach((col) => {{
          const colEl = document.createElement("div");
          colEl.className = "col";

          const header = document.createElement("div");
          header.className = "col-header";
          header.style.borderTop = `3px solid ${{col.cor}}`;
          header.innerHTML = `<span>${{col.nome}}</span><span class="badge">${{col.count}}</span>`;
          colEl.appendChild(header);

          const body = document.createElement("div");
          body.className = "col-body";
          body.dataset.area = col.nome;

          body.addEventListener("dragover", (e) => {{
            e.preventDefault();
            body.classList.add("drag-over");
          }});
          body.addEventListener("dragleave", () => body.classList.remove("drag-over"));
          body.addEventListener("drop", (e) => {{
            e.preventDefault();
            body.classList.remove("drag-over");
            const cid = e.dataTransfer.getData("text/plain") || draggedCardId;
            if (cid) {{
              navegarParent({{ kb_move_id: cid, kb_move_area: col.nome }});
            }}
          }});

          if (!col.cards || col.cards.length === 0) {{
            const empty = document.createElement("div");
            empty.className = "empty-hint";
            empty.textContent = "Arraste um card para esta área";
            body.appendChild(empty);
          }} else {{
            col.cards.forEach((c) => {{
              const cardEl = document.createElement("div");
              cardEl.className = "card";
              cardEl.draggable = true;
              cardEl.innerHTML = `
                <div class="card-cliente">${{c.cliente}}</div>
                <div class="card-transp">${{c.transportadora}}</div>
                <div class="card-meta">
                  ${{c.placa ? `<span>Placa: ${{c.placa}}</span>` : ""}}
                  ${{c.operacao ? `<span>• ${{c.operacao}}</span>` : ""}}
                </div>
              `;
              cardEl.addEventListener("dragstart", (e) => {{
                draggedCardId = c.id;
                e.dataTransfer.setData("text/plain", c.id);
              }});
              cardEl.addEventListener("click", () => {{
                navegarParent({{ kb_open: c.id }});
              }});
              body.appendChild(cardEl);
            }});
          }}

          colEl.appendChild(body);
          board.appendChild(colEl);
        }});
      </script>
    </body>
    </html>
    """
    components.html(html, height=740, scrolling=True)

    aberto_id = st.session_state.get("kanban_card_aberto_id")
    if aberto_id and aberto_id in cards_por_id:
        _popup_detalhes_card(cards_por_id[aberto_id], areas_nomes)
