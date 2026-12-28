import re
import streamlit as st
from streamlit_sortables import sort_items

from db import atualizar_etapa_portaria, listar_portaria
from pages_cadastros import (
    ETAPAS_KANBAN,
    tela_cadastro_clientes,
    tela_cadastro_colaboradores,
    tela_cadastro_portaria,
)

st.set_page_config(
    page_title="Portaria & Cadastros — Globex",
    layout="wide",
)

menu = st.sidebar.radio(
    "Navegação",
    [
        "Quadro Kanban (Portaria)",
        "Cadastro - Portaria / Transportadoras",
        "Cadastro - Clientes",
        "Cadastro - Colaboradores e Terceiros",
    ],
)

if menu == "Quadro Kanban (Portaria)":
    st.title("Controle de Portaria — Kanban")
    registros = listar_portaria()

    containers = [{"header": etapa, "items": []} for etapa in ETAPAS_KANBAN]
    mapa_etapas = {c["header"]: c["items"] for c in containers}
    indice_registros = {}

    for r in registros:
        etapa = r.get("etapa_kanban") if r.get("etapa_kanban") in mapa_etapas else ETAPAS_KANBAN[0]
        cliente_info = r.get("cadastro_clientes") or {}
        cliente_label = cliente_info.get("nome_fantasia") or cliente_info.get("razao_social") or "-"
        label = (
            f"[{r['id'][:8]}] {r['placa_cavalo']} | {r['nome_motorista']} "
            f"({r['entrega_coleta']} • {cliente_label})"
        )
        mapa_etapas[etapa].append(label)
        indice_registros[label] = r["id"]

    resultado = sort_items(containers, multi_containers=True, direction="horizontal")

    if resultado != containers:
        for col in resultado:
            etapa_destino = col["header"]
            for pos, item_label in enumerate(col["items"]):
                match = re.match(r"^\[([0-9a-fA-F]{8})\]", item_label)
                if match:
                    prefixo = match.group(1).lower()
                    registro_id = next(
                        (rid for lbl, rid in indice_registros.items() if rid.startswith(prefixo) and lbl == item_label),
                        None,
                    )
                    if not registro_id:
                        registro_id = next(
                            (rid for rid in indice_registros.values() if rid.startswith(prefixo)),
                            None,
                        )
                    if registro_id:
                        atualizar_etapa_portaria(registro_id, etapa_destino, pos)
        st.toast("Movimentação salva no Supabase.", icon="✅")
        st.rerun()

elif menu == "Cadastro - Portaria / Transportadoras":
    tela_cadastro_portaria()
elif menu == "Cadastro - Clientes":
    tela_cadastro_clientes()
elif menu == "Cadastro - Colaboradores e Terceiros":
    tela_cadastro_colaboradores()
