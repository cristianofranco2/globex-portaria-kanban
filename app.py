import streamlit as st
from db import atualizar_etapa_portaria, listar_portaria
from pages_cadastros import (
    tela_cadastro_clientes,
    tela_cadastro_colaboradores,
    tela_cadastro_motoristas_transportadores,
    tela_cadastro_portaria,
)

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
    tela_cadastro_portaria()
elif pagina == "Cadastro - Motoristas e Transportadores":
    tela_cadastro_motoristas_transportadores()
elif pagina == "Cadastro - Clientes":
    tela_cadastro_clientes()
elif pagina == "Cadastro - Colaboradores e Terceiros":
    tela_cadastro_colaboradores()
