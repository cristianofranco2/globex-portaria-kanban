import pandas as pd
import streamlit as st
from db import (
    inserir_cliente,
    inserir_colaborador,
    inserir_portaria,
    listar_clientes,
    listar_colaboradores,
    listar_portaria,
)

TIPOS_VEICULO = [
    "Truck",
    "Carreta",
    "Toco",
    "3/4",
    "Van",
    "Fiorino",
    "Moto",
    "Proprio",
    "Container 20",
]

MODELOS_VEICULO = [
    'Container 20"',
    'Container 40"',
    "Sider",
    "Carroceria Aberta",
    "Refrigerado",
    "Baú",
]

OPERACOES = ["Entrega", "Coleta", "Devolução"]
ETAPAS_KANBAN = [
    "1. Aguardando",
    "2. Em Operação",
    "3. Pátio / Conferência",
    "4. Liberado / Saída",
]


def tela_cadastro_clientes() -> None:
    st.subheader("Cadastro de Clientes")
    with st.form("form_cliente", clear_on_submit=True):
        c1, c2 = st.columns(2)
        razao_social = c1.text_input("Razão Social *")
        nome_fantasia = c2.text_input("Nome Fantasia")

        c3, c4, c5 = st.columns(3)
        cnpj_cpf = c3.text_input("CNPJ / CPF")
        telefone = c4.text_input("Telefone")
        status = c5.selectbox("Status", ["Ativo", "Inativo"])

        c6, c7 = st.columns(2)
        contato_nome = c6.text_input("Contato")
        email = c7.text_input("E-mail")

        endereco = st.text_input("Endereço")
        observacoes = st.text_area("Observações")

        if st.form_submit_button("Salvar Cliente", type="primary"):
            if not razao_social.strip():
                st.error("Informe a Razão Social.")
                return
            inserir_cliente(
                {
                    "razao_social": razao_social.strip(),
                    "nome_fantasia": nome_fantasia.strip() or None,
                    "cnpj_cpf": cnpj_cpf.strip() or None,
                    "contato_nome": contato_nome.strip() or None,
                    "telefone": telefone.strip() or None,
                    "email": email.strip() or None,
                    "endereco": endereco.strip() or None,
                    "status": status,
                    "observacoes": observacoes.strip() or None,
                }
            )
            st.success("Cliente cadastrado no Supabase.")
            st.rerun()

    st.divider()
    dados = listar_clientes(ativos_apenas=False)
    if dados:
        st.dataframe(pd.DataFrame(dados), use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum cliente cadastrado ainda.")


def tela_cadastro_portaria() -> None:
    st.subheader("Controle de Portaria / Transportadoras")
    clientes = listar_clientes(ativos_apenas=True)
    mapa_clientes = {
        (c.get("nome_fantasia") or c["razao_social"]): c["id"] for c in clientes
    }

    if not mapa_clientes:
        st.warning("Cadastre ao menos um cliente ativo antes de lançar na portaria.")

    with st.form("form_portaria", clear_on_submit=True):
        c1, c2 = st.columns(2)
        entidade = c1.text_input(
            "Entidade",
            value="Controle de entrada e saída de veículos transportadores",
        )
        cliente_nome = c2.selectbox(
            "Cliente *",
            options=[""] + list(mapa_clientes.keys()),
        )

        c3, c4, c5 = st.columns(3)
        nome_motorista = c3.text_input("Nome Motorista *")
        cnh_rg = c4.text_input("CNH / RG *")
        transportadora = c5.text_input("Transportadora *")

        c6, c7, c8, c9 = st.columns(4)
        placa_cavalo = c6.text_input("Placa cavalo *")
        placa_carreta = c7.text_input("Placa carreta")
        tipo_veiculo = c8.selectbox("Tipo de veículo", options=[""] + TIPOS_VEICULO)
        modelo = c9.selectbox("Modelo", options=[""] + MODELOS_VEICULO)

        c10, c11 = st.columns(2)
        entrega_coleta = c10.selectbox("Entrega / Coleta / Devolução *", OPERACOES)
        etapa_inicial = c11.selectbox("Etapa Inicial do Kanban", ETAPAS_KANBAN)

        observacoes = st.text_area("Observações")

        if st.form_submit_button("Registrar Entrada", type="primary"):
            faltantes = [
                label
                for label, val in [
                    ("Cliente", cliente_nome),
                    ("Nome Motorista", nome_motorista),
                    ("CNH / RG", cnh_rg),
                    ("Transportadora", transportadora),
                    ("Placa cavalo", placa_cavalo),
                ]
                if not str(val).strip()
            ]
            if faltantes:
                st.error(f"Preencha os campos obrigatórios: {', '.join(faltantes)}.")
                return

            inserir_portaria(
                {
                    "entidade": entidade.strip(),
                    "cliente_id": mapa_clientes[cliente_nome],
                    "nome_motorista": nome_motorista.strip(),
                    "cnh_rg": cnh_rg.strip(),
                    "transportadora": transportadora.strip(),
                    "placa_cavalo": placa_cavalo.strip().upper(),
                    "placa_carreta": placa_carreta.strip().upper() or None,
                    "tipo_veiculo": tipo_veiculo or None,
                    "modelo": modelo or None,
                    "entrega_coleta": entrega_coleta,
                    "etapa_kanban": etapa_inicial,
                    "observacoes": observacoes.strip() or None,
                }
            )
            st.success("Movimentação registrada no Kanban.")
            st.rerun()

    st.divider()
    registros = listar_portaria()
    if registros:
        df = pd.DataFrame(registros)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Nenhuma movimentação registrada.")


def tela_cadastro_colaboradores() -> None:
    st.subheader("Cadastro de Colaboradores e Terceiros")
    with st.form("form_colaborador", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        nome_completo = c1.text_input("Nome Completo *")
        documento = c2.text_input("Documento (RG / CPF) *")
        tipo_vinculo = c3.selectbox(
            "Tipo de Vínculo *", ["Colaborador", "Terceiro", "Prestador"]
        )

        c4, c5, c6 = st.columns(3)
        empresa_origem = c4.text_input("Empresa / Origem")
        funcao_cargo = c5.text_input("Função / Cargo")
        placa_veiculo = c6.text_input("Placa do Veículo")

        ativo = st.checkbox("Cadastro Ativo", value=True)
        observacoes = st.text_area("Observações")

        if st.form_submit_button("Salvar Cadastro", type="primary"):
            if not nome_completo.strip() or not documento.strip():
                st.error("Informe Nome Completo e Documento.")
                return
            inserir_colaborador(
                {
                    "nome_completo": nome_completo.strip(),
                    "documento_rg_cpf": documento.strip(),
                    "tipo_vinculo": tipo_vinculo,
                    "empresa_origem": empresa_origem.strip() or None,
                    "funcao_cargo": funcao_cargo.strip() or None,
                    "placa_veiculo": placa_veiculo.strip().upper() or None,
                    "ativo": ativo,
                    "observacoes": observacoes.strip() or None,
                }
            )
            st.success("Cadastro salvo no Supabase.")
            st.rerun()

    st.divider()
    dados = listar_colaboradores()
    if dados:
        st.dataframe(pd.DataFrame(dados), use_container_width=True, hide_index=True)
    else:
        st.info("Nenhum colaborador ou terceiro cadastrado.")
