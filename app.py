import streamlit as st
from db import atualizar_etapa_portaria, listar_portaria
import pages_cadastros

try:
    from streamlit_sortables import sort_items

    HAS_SORTABLES = True
except Exception:
    HAS_SORTABLES = False

ETAPAS_KANBAN = [
    "1. Aguardando",
    "2. Em Operação",
    "3. Pátio / Conferência",
    "4. Liberado / Saída",
]

st.set_page_config(
    page_title="Globex Multimodal — Portaria e Kanban",
    page_icon="🚚",
    layout="wide",
)

st.title("Globex Multimodal — Controle de Portaria")

PAGINAS = [
    "Quadro Kanban (Portaria)",
    "Cadastro - Portaria / Transportadoras",
    "Cadastro - Motoristas e Transportadores",
    "Cadastro - Clientes",
    "Cadastro - Colaboradores e Terceiros",
]

pagina = st.sidebar.radio("Navegação", PAGINAS, key="nav_principal")


def _chamar_tela_segura(nome_funcao: str, titulo: str) -> None:
    fn = getattr(pages_cadastros, nome_funcao, None)
    if callable(fn):
        fn()
    else:
        st.error(
            f"A função `{nome_funcao}` não foi encontrada em `pages_cadastros.py` para '{titulo}'. "
            "Verifique se o ficheiro no GitHub está atualizado."
        )


def tela_kanban() -> None:
    st.subheader("Quadro Kanban (Portaria)")

    aviso = st.session_state.pop("aviso_kanban", None)
    if aviso:
        st.success(aviso)

    try:
        registros = listar_portaria()
    except Exception as exc:
        st.error(f"Erro ao carregar registros do Kanban: {exc}")
        return

    c_busca, c_op, c_ocultar = st.columns([3, 1.5, 1.5])
    busca = c_busca.text_input(
        "Filtrar por placa, motorista, transportadora ou cliente",
        key="kanban_busca",
    )
    op_filtro = c_op.selectbox(
        "Operação",
        ["Todas", "ENTREGA", "COLETA", "DEVOLUÇÃO"],
        key="kanban_op",
    )
    ocultar_saidas = c_ocultar.checkbox(
        "Ocultar liberados/saída",
        value=False,
        key="kanban_ocultar_saida",
    )

    filtrados = []
    termo = busca.strip().lower()
    for r in registros:
        etapa = r.get("etapa_kanban") or ETAPAS_KANBAN[0]
        if ocultar_saidas and etapa == "4. Liberado / Saída":
            continue
        operacao = (r.get("entrega_coleta") or "").upper()
        if op_filtro != "Todas" and operacao != op_filtro:
            continue

        cli_info = r.get("cadastro_clientes") or {}
        cli_nome = (
            cli_info.get("nome_fantasia") or cli_info.get("razao_social") or ""
        ).lower()

        if termo and not (
            termo in (r.get("placa_cavalo") or "").lower()
            or termo in (r.get("nome_motorista") or "").lower()
            or termo in (r.get("transportadora") or "").lower()
            or termo in cli_nome
        ):
            continue
        filtrados.append(r)

    mapa_por_rotulo: dict[str, dict] = {}
    containers = []

    for etapa in ETAPAS_KANBAN:
        cards = [
            r for r in filtrados if (r.get("etapa_kanban") or ETAPAS_KANBAN[0]) == etapa
        ]
        cards.sort(key=lambda x: (x.get("posicao_kanban") or 0, x.get("created_at") or ""))
        itens_col = []
        for card in cards:
            cli_info = card.get("cadastro_clientes") or {}
            cli_nome = (
                cli_info.get("nome_fantasia")
                or cli_info.get("razao_social")
                or "-"
            )
            placa = card.get("placa_cavalo") or "-"
            carreta = card.get("placa_carreta")
            placa_txt = f"{placa} / {carreta}" if carreta else placa
            rotulo = (
                f"[{card['id'][:6]}] {placa_txt} | "
                f"{card.get('nome_motorista') or '-'} | "
                f"{card.get('entrega_coleta') or '-'} | {cli_nome}"
            )
            mapa_por_rotulo[rotulo] = card
            itens_col.append(rotulo)
        containers.append({"header": etapa, "items": itens_col})

    if HAS_SORTABLES:
        resultado = sort_items(containers, multi_containers=True, key="kanban_sortables")
        alteracoes = 0
        for col in resultado:
            nova_etapa = col["header"]
            for pos, rotulo in enumerate(col["items"]):
                card = mapa_por_rotulo.get(rotulo)
                if not card:
                    continue
                etapa_atual = card.get("etapa_kanban") or ETAPAS_KANBAN[0]
                pos_atual = card.get("posicao_kanban") or 0
                if etapa_atual != nova_etapa or pos_atual != pos:
                    try:
                        atualizar_etapa_portaria(card["id"], nova_etapa, pos)
                        alteracoes += 1
                    except Exception as exc:
                        st.error(f"Falha ao atualizar {card.get('placa_cavalo')}: {exc}")
        if alteracoes > 0:
            st.session_state["aviso_kanban"] = (
                f"{alteracoes} movimentação(ões) salva(s) no Kanban."
            )
            st.rerun()
        return

    colunas = st.columns(len(ETAPAS_KANBAN))
    for idx_etapa, etapa in enumerate(ETAPAS_KANBAN):
        cards = [
            r for r in filtrados if (r.get("etapa_kanban") or ETAPAS_KANBAN[0]) == etapa
        ]
        cards.sort(key=lambda x: (x.get("posicao_kanban") or 0, x.get("created_at") or ""))

        with colunas[idx_etapa]:
            st.markdown(f"### {etapa}")
            st.caption(f"{len(cards)} veículo(s)")

            if not cards:
                st.info("Sem registros nesta etapa.")
                continue

            for card in cards:
                cli_info = card.get("cadastro_clientes") or {}
                cli_nome = (
                    cli_info.get("nome_fantasia")
                    or cli_info.get("razao_social")
                    or "-"
                )
                placa = card.get("placa_cavalo") or "-"
                carreta = card.get("placa_carreta")
                placa_txt = f"{placa} / {carreta}" if carreta else placa

                with st.container(border=True):
                    st.markdown(f"**{placa_txt}**")
                    st.caption(
                        f"Motorista: {card.get('nome_motorista') or '-'}  \n"
                        f"Transp.: {card.get('transportadora') or '-'}  \n"
                        f"Cliente: {cli_nome}  \n"
                        f"Operação: **{card.get('entrega_coleta') or '-'}**"
                    )

                    nova_etapa = st.selectbox(
                        "Mover para etapa",
                        options=ETAPAS_KANBAN,
                        index=idx_etapa,
                        key=f"move_etapa_{card['id']}",
                        label_visibility="collapsed",
                    )

                    if nova_etapa != etapa:
                        if st.button(
                            "Confirmar Movimentação",
                            key=f"btn_move_{card['id']}",
                            use_container_width=True,
                        ):
                            try:
                                destino_cards = [
                                    r
                                    for r in registros
                                    if (r.get("etapa_kanban") or ETAPAS_KANBAN[0])
                                    == nova_etapa
                                ]
                                nova_pos = len(destino_cards)
                                atualizar_etapa_portaria(
                                    card["id"], nova_etapa, nova_pos
                                )
                                st.session_state["aviso_kanban"] = (
                                    f"Veículo {placa} movido para {nova_etapa}."
                                )
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Falha ao mover veículo: {exc}")


if pagina == "Quadro Kanban (Portaria)":
    tela_kanban()
elif pagina == "Cadastro - Portaria / Transportadoras":
    _chamar_tela_segura(
        "tela_cadastro_portaria", "Cadastro - Portaria / Transportadoras"
    )
elif pagina == "Cadastro - Motoristas e Transportadores":
    _chamar_tela_segura(
        "tela_cadastro_motoristas_transportadores",
        "Cadastro - Motoristas e Transportadores",
    )
elif pagina == "Cadastro - Clientes":
    _chamar_tela_segura("tela_cadastro_clientes", "Cadastro - Clientes")
elif pagina == "Cadastro - Colaboradores e Terceiros":
    _chamar_tela_segura(
        "tela_cadastro_colaboradores", "Cadastro - Colaboradores e Terceiros"
    )
