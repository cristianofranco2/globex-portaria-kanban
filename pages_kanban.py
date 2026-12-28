import streamlit as st
from db import (
    atualizar_etapa_portaria,
    atualizar_portaria,
    listar_portaria,
)

try:
    from streamlit_sortables import sort_items
    HAS_SORTABLES = True
except Exception:
    HAS_SORTABLES = False

AREAS_PADRAO = [
    "1. AGUARDANDO",
    "2. EM OPERAÇÃO",
    "3. PÁTIO / CONFERÊNCIA",
    "4. LIBERADO / SAÍDA",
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
    # Primeiro a chegar sempre fica no topo (menor timestamp / menor posição)
    chegada = card.get("data_hora_entrada") or card.get("created_at") or ""
    pos = card.get("posicao_kanban")
    pos_num = int(pos) if isinstance(pos, (int, float, str)) and str(pos).isdigit() else 999999
    return (str(chegada), pos_num, str(card.get("id") or ""))


def _cliente_nome(card: dict) -> str:
    cli = card.get("cadastro_clientes") or {}
    return (cli.get("nome_fantasia") or cli.get("razao_social") or card.get("cliente_nome") or "CLIENTE NÃO INFORMADO").strip().upper()


def _transportadora_nome(card: dict) -> str:
    return (card.get("transportadora") or "TRANSPORTADORA NÃO INFORMADA").strip().upper()


@st.dialog("Detalhes do Card")
def _popup_detalhes_card(card: dict, areas_nomes: list[str]) -> None:
    cliente = _cliente_nome(card)
    transp = _transportadora_nome(card)

    st.markdown(f"### {cliente}")
    st.markdown(f"**Transportadora:** {transp}")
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
    with st.expander("⚙️ Gerenciar Áreas do Kanban (Cadastrar / Renomear / Excluir)", expanded=False):
        c_add, c_btn = st.columns([4, 1])
        novo_nome = c_add.text_input("Nova área", placeholder="EX.: 5. FATURAMENTO", key="kanban_nova_area_txt")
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


def tela_quadro_kanban() -> None:
    st.subheader("Quadro Kanban — Controle de Portaria")

    st.markdown(
        """
        <style>
        .kanban-card {
            background: #ffffff;
            border: 1px solid #d9dee7;
            border-left: 5px solid #c62828;
            border-radius: 10px;
            padding: 10px 12px;
            margin-bottom: 8px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06);
        }
        .kanban-cliente {
            font-size: 0.98rem;
            font-weight: 800;
            color: #111827;
            line-height: 1.25;
            margin-bottom: 2px;
        }
        .kanban-transp {
            font-size: 0.84rem;
            font-weight: 600;
            color: #374151;
        }
        .kanban-col-header {
            background: #f3f4f6;
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 8px 10px;
            font-weight: 700;
            font-size: 0.9rem;
            margin-bottom: 10px;
            text-align: center;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    areas = _carregar_areas()
    areas_nomes = [a["nome"] for a in areas]
    _render_gerenciador_areas(areas)

    busca = st.text_input("Filtrar cards por Cliente, Transportadora, Motorista ou Placa", key="kanban_busca")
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

    # Agrupa cards por área mantendo o primeiro a chegar no topo
    primeira_area = areas_nomes[0]
    grupos: dict[str, list[dict]] = {nome: [] for nome in areas_nomes}
    for r in registros:
        etapa = (r.get("etapa_kanban") or primeira_area).strip().upper()
        if etapa not in grupos:
            etapa = primeira_area
        grupos[etapa].append(r)

    for nome in areas_nomes:
        grupos[nome].sort(key=_ordem_chegada_chave)

    # Modo 1: Arrastar e soltar entre colunas verticais (streamlit-sortables)
    if HAS_SORTABLES:
        containers = []
        mapa_rotulo_card: dict[str, dict] = {}

        for nome in areas_nomes:
            itens_col = []
            for idx, card in enumerate(grupos[nome], start=1):
                cid = str(card.get("id"))
                rotulo = f"#{idx} • {_cliente_nome(card)} — {_transportadora_nome(card)} [{cid[:6]}]"
                mapa_rotulo_card[rotulo] = card
                itens_col.append(rotulo)
            containers.append({"header": nome, "items": itens_col})

        resultado = sort_items(containers, multi_containers=True, direction="vertical")

        if isinstance(resultado, list):
            alteracoes = 0
            for col_idx, col_data in enumerate(resultado):
                if col_idx >= len(areas_nomes):
                    continue
                area_destino = areas_nomes[col_idx]
                itens = col_data.get("items", []) if isinstance(col_data, dict) else []
                for pos, rotulo in enumerate(itens):
                    card = mapa_rotulo_card.get(rotulo)
                    if not card:
                        continue
                    etapa_ant = (card.get("etapa_kanban") or primeira_area).strip().upper()
                    pos_ant = int(card.get("posicao_kanban") or 0)
                    if etapa_ant != area_destino or pos_ant != pos:
                        try:
                            atualizar_etapa_portaria(card["id"], area_destino, pos)
                            alteracoes += 1
                        except Exception:
                            pass
            if alteracoes > 0:
                st.rerun()

    st.divider()

    # Colunas verticais com cartões compactos (Cliente + Transportadora em destaque)
    cols = st.columns(len(areas_nomes))
    for i, nome in enumerate(areas_nomes):
        with cols[i]:
            cards_col = grupos[nome]
            st.markdown(
                f'<div class="kanban-col-header">{nome} ({len(cards_col)})</div>',
                unsafe_allow_html=True,
            )

            for card in cards_col:
                cliente = _cliente_nome(card)
                transp = _transportadora_nome(card)
                cid = card.get("id")

                st.markdown(
                    f"""
                    <div class="kanban-card">
                        <div class="kanban-cliente">{cliente}</div>
                        <div class="kanban-transp">{transp}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                c_exp, c_move = st.columns([2, 1.3])
                if c_exp.button("🔍 Expandir", key=f"exp_{cid}", use_container_width=True):
                    st.session_state["kanban_card_aberto_id"] = cid
                    st.rerun()

                if not HAS_SORTABLES:
                    idx_atual = areas_nomes.index(nome)
                    if idx_atual < len(areas_nomes) - 1:
                        if c_move.button("➡️", key=f"mv_{cid}", help="Mover para próxima área", use_container_width=True):
                            atualizar_etapa_portaria(cid, areas_nomes[idx_atual + 1], 0)
                            st.rerun()

    aberto_id = st.session_state.get("kanban_card_aberto_id")
    if aberto_id:
        card_alvo = next((r for r in registros if r.get("id") == aberto_id), None)
        if card_alvo:
            _popup_detalhes_card(card_alvo, areas_nomes)
