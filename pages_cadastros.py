import streamlit as st
from db import (
    atualizar_cliente,
    atualizar_colaborador,
    excluir_cliente,
    excluir_colaborador,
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
VINCULOS = ["Colaborador", "Visitante", "Prestador", "Terceiro"]
ETAPAS_KANBAN = [
    "1. Aguardando",
    "2. Em Operação",
    "3. Pátio / Conferência",
    "4. Liberado / Saída",
]


def tela_cadastro_clientes() -> None:
    st.subheader("Cadastro de Clientes")
    aba_novo, aba_consulta = st.tabs(["Adicionar Novo", "Consultar / Editar / Excluir"])

    with aba_novo:
        with st.form("form_cliente_novo", clear_on_submit=True):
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
                    }
                )
                st.success("Cliente cadastrado com sucesso.")
                st.rerun()

    with aba_consulta:
        busca = st.text_input("Buscar por Razão Social, Nome Fantasia ou CNPJ/CPF")
        clientes = listar_clientes(ativos_apenas=False)

        if busca.strip():
            termo = busca.strip().lower()
            clientes = [
                c
                for c in clientes
                if termo in (c.get("razao_social") or "").lower()
                or termo in (c.get("nome_fantasia") or "").lower()
                or termo in (c.get("cnpj_cpf") or "").lower()
            ]

        if not clientes:
            st.info("Nenhum cliente encontrado.")
            return

        opcoes = {
            f"{c['razao_social']} ({c.get('cnpj_cpf') or 'Sem doc'})": c
            for c in clientes
        }
        selecionado_label = st.selectbox("Selecione o Cliente", list(opcoes.keys()))
        cli = opcoes[selecionado_label]

        with st.form("form_cliente_editar"):
            c1, c2 = st.columns(2)
            e_razao = c1.text_input("Razão Social *", value=cli.get("razao_social") or "")
            e_fantasia = c2.text_input("Nome Fantasia", value=cli.get("nome_fantasia") or "")

            c3, c4, c5 = st.columns(3)
            e_cnpj = c3.text_input("CNPJ / CPF", value=cli.get("cnpj_cpf") or "")
            e_tel = c4.text_input("Telefone", value=cli.get("telefone") or "")
            idx_status = 0 if cli.get("status") == "Ativo" else 1
            e_status = c5.selectbox("Status", ["Ativo", "Inativo"], index=idx_status)

            c6, c7 = st.columns(2)
            e_contato = c6.text_input("Contato", value=cli.get("contato_nome") or "")
            e_email = c7.text_input("E-mail", value=cli.get("email") or "")
            e_endereco = st.text_input("Endereço", value=cli.get("endereco") or "")

            col_salvar, col_excluir = st.columns(2)
            btn_atualizar = col_salvar.form_submit_button("Salvar Alterações", type="primary")
            btn_excluir = col_excluir.form_submit_button("Excluir Cliente")

            if btn_atualizar:
                if not e_razao.strip():
                    st.error("Informe a Razão Social.")
                    return
                atualizar_cliente(
                    cli["id"],
                    {
                        "razao_social": e_razao.strip(),
                        "nome_fantasia": e_fantasia.strip() or None,
                        "cnpj_cpf": e_cnpj.strip() or None,
                        "contato_nome": e_contato.strip() or None,
                        "telefone": e_tel.strip() or None,
                        "email": e_email.strip() or None,
                        "endereco": e_endereco.strip() or None,
                        "status": e_status,
                    },
                )
                st.success("Cliente atualizado.")
                st.rerun()

            if btn_excluir:
                excluir_cliente(cli["id"])
                st.warning("Cliente excluído.")
                st.rerun()


def tela_cadastro_portaria() -> None:
    st.subheader("Controle de Portaria — Novo Registro de Veículo")
    st.caption(
        "Para integridade dos relatórios históricos, registros lançados não podem ser editados ou excluídos."
    )

    clientes = listar_clientes(ativos_apenas=True)
    mapa_clientes = {
        (c.get("nome_fantasia") or c["razao_social"]): c["id"] for c in clientes
    }

    if not mapa_clientes:
        st.warning("Cadastre ao menos um cliente ativo antes de registrar na portaria.")

    with st.form("form_portaria", clear_on_submit=True):
        c1, c2 = st.columns(2)
        entidade = c1.text_input(
            "Entidade",
            value="Controle de entrada e saída de veículos transportadores",
        )
        cliente_nome = c2.selectbox("Cliente *", options=[""] + list(mapa_clientes.keys()))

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
                }
            )
            st.success("Movimentação registrada no histórico e enviada ao Kanban.")
            st.rerun()

    st.divider()
    st.markdown("**Consulta Rápida de Registros (Somente Leitura)**")
    busca_port = st.text_input("Filtrar por Placa, Motorista ou Transportadora")
    registros = listar_portaria()

    if busca_port.strip():
        termo = busca_port.strip().lower()
        registros = [
            r
            for r in registros
            if termo in (r.get("placa_cavalo") or "").lower()
            or termo in (r.get("nome_motorista") or "").lower()
            or termo in (r.get("transportadora") or "").lower()
        ]

    for r in registros[:15]:
        cli_info = r.get("cadastro_clientes") or {}
        cli_nome = cli_info.get("nome_fantasia") or cli_info.get("razao_social") or "-"
        st.text(
            f"{r['placa_cavalo']} | {r['nome_motorista']} | {r['transportadora']} | "
            f"{r['entrega_coleta']} | Cliente: {cli_nome} | Etapa: {r['etapa_kanban']}"
        )


def tela_cadastro_colaboradores() -> None:
    st.subheader("Cadastro de Colaboradores, Visitantes, Prestadores e Terceiros")
    aba_novo, aba_consulta = st.tabs(["Adicionar Novo", "Consultar / Editar / Excluir"])

    with aba_novo:
        c1, c2 = st.columns(2)
        nome_completo = c1.text_input("Nome Completo *", key="novo_colab_nome")
        tipo_vinculo = c2.selectbox("Tipo de Vínculo *", VINCULOS, key="novo_colab_vinculo")

        exige_doc = tipo_vinculo in ["Visitante", "Prestador", "Terceiro"]
        documento = ""
        if exige_doc:
            documento = st.text_input("Documento (RG / CPF) *", key="novo_colab_doc")

        c3, c4 = st.columns(2)
        empresa_origem = c3.text_input("Empresa / Origem", key="novo_colab_empresa")
        funcao_cargo = c4.text_input("Função / Cargo", key="novo_colab_funcao")

        ativo = st.checkbox("Cadastro Ativo", value=True, key="novo_colab_ativo")

        if st.button("Salvar Cadastro", type="primary", key="btn_salvar_novo_colab"):
            if not nome_completo.strip():
                st.error("Informe o Nome Completo.")
                return
            if exige_doc and not documento.strip():
                st.error(f"O campo Documento (RG / CPF) é obrigatório para {tipo_vinculo}.")
                return

            inserir_colaborador(
                {
                    "nome_completo": nome_completo.strip(),
                    "documento_rg_cpf": documento.strip() if exige_doc else None,
                    "tipo_vinculo": tipo_vinculo,
                    "empresa_origem": empresa_origem.strip() or None,
                    "funcao_cargo": funcao_cargo.strip() or None,
                    "ativo": ativo,
                }
            )
            st.success("Cadastro salvo com sucesso.")
            st.rerun()

    with aba_consulta:
        busca = st.text_input("Consultar por Nome, Documento ou Empresa")
        registros = listar_colaboradores()

        if busca.strip():
            termo = busca.strip().lower()
            registros = [
                r
                for r in registros
                if termo in (r.get("nome_completo") or "").lower()
                or termo in (r.get("documento_rg_cpf") or "").lower()
                or termo in (r.get("empresa_origem") or "").lower()
            ]

        if not registros:
            st.info("Nenhum cadastro encontrado.")
            return

        opcoes = {
            f"{r['nome_completo']} — {r['tipo_vinculo']} ({r.get('empresa_origem') or 'Interno'})": r
            for r in registros
        }
        sel_label = st.selectbox("Selecione o Registro", list(opcoes.keys()))
        item = opcoes[sel_label]

        c1, c2 = st.columns(2)
        e_nome = c1.text_input(
            "Nome Completo *", value=item.get("nome_completo") or "", key=f"ed_nome_{item['id']}"
        )
        idx_vinc = VINCULOS.index(item["tipo_vinculo"]) if item.get("tipo_vinculo") in VINCULOS else 0
        e_vinculo = c2.selectbox(
            "Tipo de Vínculo *", VINCULOS, index=idx_vinc, key=f"ed_vinc_{item['id']}"
        )

        e_exige_doc = e_vinculo in ["Visitante", "Prestador", "Terceiro"]
        e_doc = ""
        if e_exige_doc:
            e_doc = st.text_input(
                "Documento (RG / CPF) *",
                value=item.get("documento_rg_cpf") or "",
                key=f"ed_doc_{item['id']}",
            )

        c3, c4 = st.columns(2)
        e_empresa = c3.text_input(
            "Empresa / Origem",
            value=item.get("empresa_origem") or "",
            key=f"ed_emp_{item['id']}",
        )
        e_funcao = c4.text_input(
            "Função / Cargo",
            value=item.get("funcao_cargo") or "",
            key=f"ed_func_{item['id']}",
        )

        e_ativo = st.checkbox(
            "Cadastro Ativo", value=bool(item.get("ativo", True)), key=f"ed_at_{item['id']}"
        )

        col_salv, col_exc = st.columns(2)
        if col_salv.button("Salvar Alterações", type="primary", key=f"btn_up_{item['id']}"):
            if not e_nome.strip():
                st.error("Informe o Nome Completo.")
                return
            if e_exige_doc and not e_doc.strip():
                st.error(f"O campo Documento (RG / CPF) é obrigatório para {e_vinculo}.")
                return

            atualizar_colaborador(
                item["id"],
                {
                    "nome_completo": e_nome.strip(),
                    "documento_rg_cpf": e_doc.strip() if e_exige_doc else None,
                    "tipo_vinculo": e_vinculo,
                    "empresa_origem": e_empresa.strip() or None,
                    "funcao_cargo": e_funcao.strip() or None,
                    "ativo": e_ativo,
                },
            )
            st.success("Cadastro atualizado.")
            st.rerun()

        if col_exc.button("Excluir Cadastro", key=f"btn_del_{item['id']}"):
            excluir_colaborador(item["id"])
            st.warning("Cadastro excluído.")
            st.rerun()
