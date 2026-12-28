import re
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
    "TRUCK",
    "CARRETA",
    "TOCO",
    "3/4",
    "VAN",
    "FIORINO",
    "MOTO",
    "PROPRIO",
    "CONTAINER 20",
]

MODELOS_VEICULO = [
    'CONTAINER 20"',
    'CONTAINER 40"',
    "SIDER",
    "CARROCERIA ABERTA",
    "REFRIGERADO",
    "BAÚ",
]

OPERACOES = ["ENTREGA", "COLETA", "DEVOLUÇÃO"]
VINCULOS = ["Colaborador", "Visitante", "Prestador", "Terceiro"]
ETAPAS_KANBAN = [
    "1. Aguardando",
    "2. Em Operação",
    "3. Pátio / Conferência",
    "4. Liberado / Saída",
]

CAMPOS_NAO_UPPER = {
    "id",
    "cliente_id",
    "ativo",
    "posicao_kanban",
    "created_at",
    "updated_at",
    "data_hora_entrada",
    "data_hora_saida",
    "tipo_vinculo",
    "etapa_kanban",
    "status",
}


def _upper_clean(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpo = re.sub(r"\s+", " ", str(valor).strip())
    return limpo.upper() if limpo else None


def _preparar_payload_upper(payload: dict) -> dict:
    resultado = {}
    for chave, valor in payload.items():
        if chave in CAMPOS_NAO_UPPER or valor is None:
            resultado[chave] = valor
        elif isinstance(valor, str):
            resultado[chave] = _upper_clean(valor)
        else:
            resultado[chave] = valor
    return resultado


def _normalizar_texto(valor: str | None) -> str:
    return re.sub(r"\s+", " ", (valor or "").strip().lower())


def _normalizar_doc(valor: str | None) -> str:
    return re.sub(r"\D", "", (valor or "").strip())


def _agendar_aviso(tipo: str, mensagem: str, chave: str = "aviso_cadastros") -> None:
    st.session_state[chave] = (tipo, mensagem)


def _mostrar_aviso_pendente(chave: str = "aviso_cadastros") -> None:
    aviso = st.session_state.pop(chave, None)
    if not aviso:
        return
    tipo, mensagem = aviso
    if tipo == "success":
        st.success(mensagem)
    elif tipo == "warning":
        st.warning(mensagem)
    else:
        st.error(mensagem)


def _seletor_modo(chave_estado: str, opcoes: list[str]) -> str:
    if chave_estado not in st.session_state:
        st.session_state[chave_estado] = opcoes[0]
    modo = st.radio(
        "Modo",
        options=opcoes,
        horizontal=True,
        key=chave_estado,
        label_visibility="collapsed",
    )
    st.divider()
    return modo


def _limpar_form_colaborador() -> None:
    for chave, valor in [
        ("novo_colab_nome", ""),
        ("novo_colab_vinculo", "Colaborador"),
        ("novo_colab_doc", ""),
        ("novo_colab_empresa", ""),
        ("novo_colab_funcao", ""),
        ("novo_colab_ativo", True),
    ]:
        st.session_state[chave] = valor


def _cliente_duplicado(
    razao_social: str,
    cnpj_cpf: str | None,
    ignorar_id: str | None = None,
) -> bool:
    razao_norm = _normalizar_texto(razao_social)
    doc_norm = _normalizar_doc(cnpj_cpf)
    for cli in listar_clientes(ativos_apenas=False):
        if ignorar_id and cli.get("id") == ignorar_id:
            continue
        cli_razao = _normalizar_texto(cli.get("razao_social"))
        cli_doc = _normalizar_doc(cli.get("cnpj_cpf"))
        if doc_norm and cli_doc == doc_norm:
            return True
        if cli_razao == razao_norm and (
            (doc_norm and cli_doc == doc_norm) or (not doc_norm and not cli_doc)
        ):
            return True
    return False


def _colaborador_duplicado(
    nome_completo: str,
    documento_rg_cpf: str | None,
    ignorar_id: str | None = None,
) -> bool:
    nome_norm = _normalizar_texto(nome_completo)
    doc_norm = _normalizar_doc(documento_rg_cpf)
    for item in listar_colaboradores():
        if ignorar_id and item.get("id") == ignorar_id:
            continue
        item_nome = _normalizar_texto(item.get("nome_completo"))
        item_doc = _normalizar_doc(item.get("documento_rg_cpf"))
        if item_nome == nome_norm and (
            (doc_norm and item_doc == doc_norm) or (not doc_norm and not item_doc)
        ):
            return True
    return False


# ==============================================================================
# 1. CADASTRO DE CLIENTES
# ==============================================================================
def tela_cadastro_clientes() -> None:
    st.subheader("Cadastro de Clientes")
    _mostrar_aviso_pendente("aviso_clientes")

    modo = _seletor_modo("modo_clientes", ["➕ Adicionar Novo", "🔍 Consultar"])

    if modo == "➕ Adicionar Novo":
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
                if _cliente_duplicado(razao_social, cnpj_cpf):
                    st.error("Já existe um cliente cadastrado com esta Razão Social / CNPJ ou CPF.")
                    return
                try:
                    payload = _preparar_payload_upper(
                        {
                            "razao_social": razao_social,
                            "nome_fantasia": nome_fantasia or None,
                            "cnpj_cpf": cnpj_cpf or None,
                            "contato_nome": contato_nome or None,
                            "telefone": telefone or None,
                            "email": email.strip().lower() or None,
                            "endereco": endereco or None,
                            "status": status,
                        }
                    )
                    inserir_cliente(payload)
                    _agendar_aviso("success", "Cliente adicionado com sucesso!", "aviso_clientes")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Falha ao salvar cliente: {exc}")

    else:
        busca = st.text_input(
            "Pesquisar por Razão Social, Nome Fantasia ou CNPJ/CPF",
            key="busca_cliente",
        )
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

        st.caption(f"{len(clientes)} registro(s) encontrado(s)")
        for cli in clientes:
            with st.container(border=True):
                col_info, col_edit, col_del = st.columns([6, 1.3, 1.3])

                fantasia = f" ({cli['nome_fantasia']})" if cli.get("nome_fantasia") else ""
                doc = cli.get("cnpj_cpf") or "SEM CNPJ/CPF"
                tel = cli.get("telefone") or "-"
                col_info.markdown(
                    f"**{cli['razao_social']}**{fantasia}  \n"
                    f"Doc: `{doc}` | Tel: {tel} | Status: **{cli.get('status', 'Ativo')}**"
                )

                if col_edit.button("✏️ Editar", key=f"btn_ed_cli_{cli['id']}", use_container_width=True):
                    st.session_state["editando_cli_id"] = cli["id"]
                    st.session_state.pop("confirmar_del_cli", None)
                    st.rerun()

                if col_del.button("🗑️ Excluir", key=f"btn_del_cli_{cli['id']}", use_container_width=True):
                    st.session_state["confirmar_del_cli"] = cli["id"]
                    st.session_state.pop("editando_cli_id", None)
                    st.rerun()

                if st.session_state.get("confirmar_del_cli") == cli["id"]:
                    c_conf1, c_conf2, _ = st.columns([2, 2, 4])
                    if c_conf1.button(
                        "Confirmar Exclusão",
                        type="primary",
                        key=f"conf_del_cli_{cli['id']}",
                    ):
                        try:
                            excluir_cliente(cli["id"])
                            st.session_state.pop("confirmar_del_cli", None)
                            _agendar_aviso("warning", "Cliente excluído com sucesso!", "aviso_clientes")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao excluir cliente: {exc}")
                    if c_conf2.button("Cancelar", key=f"canc_del_cli_{cli['id']}"):
                        st.session_state.pop("confirmar_del_cli", None)
                        st.rerun()

                if st.session_state.get("editando_cli_id") == cli["id"]:
                    st.divider()
                    with st.form(f"form_ed_cli_{cli['id']}"):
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

                        col_b1, col_b2, _ = st.columns([2, 2, 4])
                        salvar_ed = col_b1.form_submit_button("Salvar Alterações", type="primary")
                        cancelar_ed = col_b2.form_submit_button("Cancelar")

                        if salvar_ed:
                            if not e_razao.strip():
                                st.error("Informe a Razão Social.")
                                return
                            if _cliente_duplicado(e_razao, e_cnpj, ignorar_id=cli["id"]):
                                st.error("Já existe outro cliente com esta Razão Social / CNPJ ou CPF.")
                                return
                            try:
                                payload = _preparar_payload_upper(
                                    {
                                        "razao_social": e_razao,
                                        "nome_fantasia": e_fantasia or None,
                                        "cnpj_cpf": e_cnpj or None,
                                        "contato_nome": e_contato or None,
                                        "telefone": e_tel or None,
                                        "email": e_email.strip().lower() or None,
                                        "endereco": e_endereco or None,
                                        "status": e_status,
                                    }
                                )
                                atualizar_cliente(cli["id"], payload)
                                st.session_state.pop("editando_cli_id", None)
                                _agendar_aviso("success", "Cliente atualizado com sucesso!", "aviso_clientes")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Falha ao atualizar cliente: {exc}")

                        if cancelar_ed:
                            st.session_state.pop("editando_cli_id", None)
                            st.rerun()


# ==============================================================================
# 2. CONTROLE DE PORTARIA (Histórico Imutável)
# ==============================================================================
def tela_cadastro_portaria() -> None:
    st.subheader("Controle de Portaria — Veículos Transportadores")
    _mostrar_aviso_pendente("aviso_portaria")

    modo = _seletor_modo("modo_portaria", ["➕ Registrar Entrada", "🔍 Consultar Histórico"])

    if modo == "➕ Registrar Entrada":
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
                value="CONTROLE DE ENTRADA E SAÍDA DE VEÍCULOS TRANSPORTADORES",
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

                try:
                    payload = _preparar_payload_upper(
                        {
                            "entidade": entidade,
                            "cliente_id": mapa_clientes[cliente_nome],
                            "nome_motorista": nome_motorista,
                            "cnh_rg": cnh_rg,
                            "transportadora": transportadora,
                            "placa_cavalo": placa_cavalo,
                            "placa_carreta": placa_carreta or None,
                            "tipo_veiculo": tipo_veiculo or None,
                            "modelo": modelo or None,
                            "entrega_coleta": entrega_coleta,
                            "etapa_kanban": etapa_inicial,
                        }
                    )
                    inserir_portaria(payload)
                    _agendar_aviso(
                        "success",
                        "Entrada registrada no histórico e enviada ao Kanban!",
                        "aviso_portaria",
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Falha ao registrar entrada: {exc}")

    else:
        st.caption(
            "Registros operacionais são bloqueados para edição ou exclusão para manter a integridade dos relatórios."
        )
        busca_port = st.text_input("Pesquisar por Placa, Motorista ou Transportadora")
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

        if not registros:
            st.info("Nenhuma movimentação encontrada.")
            return

        for r in registros:
            cli_info = r.get("cadastro_clientes") or {}
            cli_nome = cli_info.get("nome_fantasia") or cli_info.get("razao_social") or "-"
            with st.container(border=True):
                st.markdown(
                    f"**{r['placa_cavalo']}** | {r['nome_motorista']} (Doc: `{r['cnh_rg']}`)  \n"
                    f"Transportadora: {r['transportadora']} | Operação: **{r['entrega_coleta']}** | "
                    f"Cliente: {cli_nome} | Etapa atual: `{r['etapa_kanban']}`"
                )


# ==============================================================================
# 3. CADASTRO DE COLABORADORES E TERCEIROS
# ==============================================================================
def tela_cadastro_colaboradores() -> None:
    st.subheader("Cadastro de Colaboradores, Visitantes, Prestadores e Terceiros")

    if st.session_state.pop("limpar_form_colab", False):
        _limpar_form_colaborador()

    _mostrar_aviso_pendente("aviso_colaboradores")

    modo = _seletor_modo("modo_colaboradores", ["➕ Adicionar Novo", "🔍 Consultar"])

    if modo == "➕ Adicionar Novo":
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

            doc_final = documento.strip() if exige_doc else None
            if _colaborador_duplicado(nome_completo, doc_final):
                st.error("Já existe um cadastro com este Nome Completo e Documento.")
                return

            try:
                payload = _preparar_payload_upper(
                    {
                        "nome_completo": nome_completo,
                        "documento_rg_cpf": doc_final,
                        "tipo_vinculo": tipo_vinculo,
                        "empresa_origem": empresa_origem or None,
                        "funcao_cargo": funcao_cargo or None,
                        "ativo": ativo,
                    }
                )
                inserir_colaborador(payload)
                st.session_state["limpar_form_colab"] = True
                _agendar_aviso(
                    "success",
                    "Cadastro adicionado com sucesso!",
                    "aviso_colaboradores",
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Falha ao salvar cadastro: {exc}")

    else:
        busca = st.text_input(
            "Pesquisar por Nome, Documento ou Empresa",
            key="busca_colab",
        )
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
            st.info("Nenhum registro encontrado.")
            return

        st.caption(f"{len(registros)} registro(s) encontrado(s)")
        for item in registros:
            with st.container(border=True):
                col_info, col_edit, col_del = st.columns([6, 1.3, 1.3])

                doc_txt = (
                    f" | Doc: `{item['documento_rg_cpf']}`"
                    if item.get("documento_rg_cpf")
                    else ""
                )
                emp_txt = item.get("empresa_origem") or "INTERNO"
                cargo_txt = item.get("funcao_cargo") or "-"
                status_txt = "Ativo" if item.get("ativo", True) else "Inativo"

                col_info.markdown(
                    f"**{item['nome_completo']}** — `{item['tipo_vinculo']}`{doc_txt}  \n"
                    f"Empresa: {emp_txt} | Função: {cargo_txt} | Status: **{status_txt}**"
                )

                if col_edit.button("✏️ Editar", key=f"btn_ed_col_{item['id']}", use_container_width=True):
                    st.session_state["editando_col_id"] = item["id"]
                    st.session_state.pop("confirmar_del_col", None)
                    st.rerun()

                if col_del.button("🗑️ Excluir", key=f"btn_del_col_{item['id']}", use_container_width=True):
                    st.session_state["confirmar_del_col"] = item["id"]
                    st.session_state.pop("editando_col_id", None)
                    st.rerun()

                if st.session_state.get("confirmar_del_col") == item["id"]:
                    c_conf1, c_conf2, _ = st.columns([2, 2, 4])
                    if c_conf1.button(
                        "Confirmar Exclusão",
                        type="primary",
                        key=f"conf_del_col_{item['id']}",
                    ):
                        try:
                            excluir_colaborador(item["id"])
                            st.session_state.pop("confirmar_del_col", None)
                            _agendar_aviso(
                                "warning",
                                "Cadastro excluído com sucesso!",
                                "aviso_colaboradores",
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao excluir cadastro: {exc}")
                    if c_conf2.button("Cancelar", key=f"canc_del_col_{item['id']}"):
                        st.session_state.pop("confirmar_del_col", None)
                        st.rerun()

                if st.session_state.get("editando_col_id") == item["id"]:
                    st.divider()
                    c1, c2 = st.columns(2)
                    e_nome = c1.text_input(
                        "Nome Completo *",
                        value=item.get("nome_completo") or "",
                        key=f"ed_nome_{item['id']}",
                    )
                    idx_vinc = (
                        VINCULOS.index(item["tipo_vinculo"])
                        if item.get("tipo_vinculo") in VINCULOS
                        else 0
                    )
                    e_vinculo = c2.selectbox(
                        "Tipo de Vínculo *",
                        VINCULOS,
                        index=idx_vinc,
                        key=f"ed_vinc_{item['id']}",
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
                        "Cadastro Ativo",
                        value=bool(item.get("ativo", True)),
                        key=f"ed_at_{item['id']}",
                    )

                    col_b1, col_b2, _ = st.columns([2, 2, 4])
                    if col_b1.button("Salvar Alterações", type="primary", key=f"btn_up_{item['id']}"):
                        if not e_nome.strip():
                            st.error("Informe o Nome Completo.")
                            return
                        if e_exige_doc and not e_doc.strip():
                            st.error(
                                f"O campo Documento (RG / CPF) é obrigatório para {e_vinculo}."
                            )
                            return

                        e_doc_final = e_doc.strip() if e_exige_doc else None
                        if _colaborador_duplicado(e_nome, e_doc_final, ignorar_id=item["id"]):
                            st.error("Já existe outro cadastro com este Nome Completo e Documento.")
                            return

                        try:
                            payload = _preparar_payload_upper(
                                {
                                    "nome_completo": e_nome,
                                    "documento_rg_cpf": e_doc_final,
                                    "tipo_vinculo": e_vinculo,
                                    "empresa_origem": e_empresa or None,
                                    "funcao_cargo": e_funcao or None,
                                    "ativo": e_ativo,
                                }
                            )
                            atualizar_colaborador(item["id"], payload)
                            st.session_state.pop("editando_col_id", None)
                            _agendar_aviso(
                                "success",
                                "Cadastro atualizado com sucesso!",
                                "aviso_colaboradores",
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao atualizar cadastro: {exc}")

                    if col_b2.button("Cancelar", key=f"btn_canc_ed_{item['id']}"):
                        st.session_state.pop("editando_col_id", None)
                        st.rerun()
