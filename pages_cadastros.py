import io
import re
import pandas as pd
import streamlit as st
from db import (
    atualizar_cliente,
    atualizar_colaborador,
    atualizar_motorista_transportador,
    atualizar_portaria,
    excluir_cliente,
    excluir_colaborador,
    excluir_motorista_transportador,
    excluir_portaria,
    inserir_cliente,
    inserir_colaborador,
    inserir_motorista_transportador,
    inserir_motoristas_transportadores_lote,
    inserir_portaria,
    listar_clientes,
    listar_colaboradores,
    listar_motoristas_transportadores,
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
TIPOS_MOT_TRANSP = ["Motorista", "Transportador"]
ETAPAS_KANBAN = [
    "1. Aguardando",
    "2. Em Operação",
    "3. Pátio / Conferência",
    "4. Liberado / Saída",
]
ETAPA_INICIAL_PADRAO = "1. Aguardando"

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
    "tipo",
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


def _classificar_documento_cliente(doc: str | None) -> str:
    digitos = _normalizar_doc(doc)
    if len(digitos) == 14:
        return "CNPJ (Pessoa Jurídica)"
    if len(digitos) == 11:
        return "CPF (Pessoa Física)"
    if not digitos:
        return "Sem documento"
    return f"Documento ({len(digitos)} dígitos — confira CNPJ/CPF)"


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


def _limpar_form_cliente() -> None:
    for chave, valor in [
        ("cli_razao_social", ""),
        ("cli_nome_fantasia", ""),
        ("cli_cnpj_cpf", ""),
        ("cli_status", "Ativo"),
    ]:
        st.session_state[chave] = valor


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


def _limpar_form_mot_transp() -> None:
    for chave, valor in [
        ("mt_tipo", "Motorista"),
        ("mt_nome_motorista", ""),
        ("mt_cnh", ""),
        ("mt_rg", ""),
        ("mt_cpf", ""),
        ("mt_razao_social", ""),
        ("mt_nome_fantasia", ""),
        ("mt_cnpj", ""),
        ("mt_ie", ""),
        ("mt_ativo", True),
    ]:
        st.session_state[chave] = valor


def _limpar_form_card() -> None:
    for chave in [
        "port_entidade",
        "port_cliente_sel",
        "port_motorista_sel",
        "port_motorista_anterior",
        "port_motorista_id_alvo",
        "port_motorista_sel_alvo",
        "port_cnh_rg",
        "port_cnh_rg_input",
        "port_transportadora_sel",
        "port_transportadora_txt",
        "port_placa_cavalo",
        "port_placa_carreta",
        "port_tipo_veiculo",
        "port_modelo",
        "port_operacao",
    ]:
        st.session_state.pop(chave, None)
    st.session_state.pop("cnh_popup_motorista_id", None)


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


def _mot_transp_duplicado(
    tipo: str,
    payload: dict,
    existentes: list[dict],
    ignorar_id: str | None = None,
) -> bool:
    cnpj_novo = _normalizar_doc(payload.get("cnpj"))
    cpf_novo = _normalizar_doc(payload.get("cpf"))
    cnh_novo = _normalizar_doc(payload.get("cnh"))
    nome_novo = _normalizar_texto(payload.get("nome_motorista"))
    razao_novo = _normalizar_texto(payload.get("razao_social"))

    for item in existentes:
        if ignorar_id and item.get("id") == ignorar_id:
            continue
        if item.get("tipo") != tipo:
            continue

        if tipo == "Transportador":
            cnpj_ex = _normalizar_doc(item.get("cnpj"))
            razao_ex = _normalizar_texto(item.get("razao_social"))
            if cnpj_novo and cnpj_ex == cnpj_novo:
                return True
            if razao_novo and razao_ex == razao_novo:
                return True
        else:
            cpf_ex = _normalizar_doc(item.get("cpf"))
            cnh_ex = _normalizar_doc(item.get("cnh"))
            nome_ex = _normalizar_texto(item.get("nome_motorista"))
            if cpf_novo and cpf_ex == cpf_novo:
                return True
            if cnh_novo and cnh_ex == cnh_novo:
                return True
            if nome_novo and nome_ex == nome_novo:
                return True
    return False


def _ler_csv_upload(arquivo) -> pd.DataFrame:
    raw = arquivo.getvalue()
    for enc in ("utf-8-sig", "utf-8", "latin1", "cp1252"):
        try:
            texto = raw.decode(enc)
            sep = ";" if texto.count(";") > texto.count(",") else ","
            df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str)
            df.columns = [str(c).strip() for c in df.columns]
            return df.fillna("")
        except Exception:
            continue
    raise ValueError("Não foi possível ler o arquivo CSV.")


@st.dialog("CNH Pendente — Atualização Obrigatória")
def _popup_cnh_obrigatoria(motorista: dict) -> None:
    nome = (motorista.get("nome_motorista") or "MOTORISTA").upper()
    st.warning(
        f"A CNH de **{nome}** consta como **PENDENTE**. "
        "Informe o número da CNH para atualizar no Supabase e continuar."
    )
    nova_cnh = st.text_input("Número da CNH *", key="dialog_nova_cnh").upper()

    c1, c2 = st.columns(2)
    if c1.button("Salvar CNH", type="primary", use_container_width=True, key="btn_dialog_salvar_cnh"):
        cnh_limpa = (nova_cnh or "").strip().upper()
        if not cnh_limpa or cnh_limpa == "PENDENTE":
            st.error("Digite um número de CNH válido (diferente de PENDENTE).")
            return
        try:
            atualizar_motorista_transportador(motorista["id"], {"cnh": cnh_limpa})
            doc_ref = (motorista.get("cpf") or cnh_limpa).strip().upper()
            st.session_state["port_motorista_sel_alvo"] = (
                f"{nome} | CNH: {cnh_limpa if motorista.get('cnh') is not None else doc_ref}"
            )
            st.session_state["port_motorista_id_alvo"] = motorista["id"]
            st.session_state["port_cnh_rg"] = cnh_limpa
            st.session_state["port_cnh_rg_input"] = cnh_limpa
            st.session_state.pop("cnh_popup_motorista_id", None)
            _agendar_aviso("success", f"CNH de {nome} atualizada para {cnh_limpa}!", "aviso_portaria")
            st.rerun()
        except Exception as exc:
            st.error(f"Falha ao atualizar CNH no Supabase: {exc}")

    if c2.button("Cancelar", use_container_width=True, key="btn_dialog_cancelar_cnh"):
        st.session_state.pop("cnh_popup_motorista_id", None)
        st.session_state.pop("port_motorista_sel", None)
        st.session_state.pop("port_motorista_anterior", None)
        st.session_state.pop("port_cnh_rg", None)
        st.session_state.pop("port_cnh_rg_input", None)
        st.rerun()


def tela_cadastro_clientes() -> None:
    st.subheader("Cadastro de Clientes")

    if st.session_state.pop("limpar_form_cli", False):
        _limpar_form_cliente()

    _mostrar_aviso_pendente("aviso_clientes")

    modo = _seletor_modo("modo_clientes", ["➕ Adicionar Novo", "🔍 Consultar"])

    if modo == "➕ Adicionar Novo":
        c1, c2 = st.columns([2, 1.5])
        razao_social = c1.text_input("Razão Social *", key="cli_razao_social")
        nome_fantasia = c2.text_input("Nome Fantasia", key="cli_nome_fantasia")

        c3, c4 = st.columns([2, 1])
        cnpj_cpf = c3.text_input(
            "CNPJ / CPF",
            key="cli_cnpj_cpf",
            placeholder="Digite 11 dígitos (CPF) ou 14 dígitos (CNPJ)",
        )
        status = c4.selectbox("Status", ["Ativo", "Inativo"], key="cli_status")

        doc_rotulo = _classificar_documento_cliente(cnpj_cpf)
        if _normalizar_doc(cnpj_cpf):
            st.caption(f"Identificação automática: **{doc_rotulo}**")

        b1, b2 = st.columns([3, 1])
        if b1.button("Salvar Cliente", type="primary", use_container_width=True, key="btn_salvar_cli"):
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
                        "status": status,
                    }
                )
                inserir_cliente(payload)
                st.session_state["limpar_form_cli"] = True
                _agendar_aviso("success", "Cliente adicionado com sucesso!", "aviso_clientes")
                st.rerun()
            except Exception as exc:
                st.error(f"Falha ao salvar cliente: {exc}")

        if b2.button("Cancelar", use_container_width=True, key="btn_cancelar_cli"):
            _limpar_form_cliente()
            st.rerun()

    else:
        c_filtro, c_busca = st.columns([1.2, 3])
        filtro_status = c_filtro.selectbox("Status", ["Todos", "Ativo", "Inativo"], key="cli_filtro_status")
        busca = c_busca.text_input(
            "Pesquisar por Razão Social, Nome Fantasia ou CNPJ/CPF",
            key="busca_cliente",
        )
        clientes = listar_clientes(ativos_apenas=False)

        if filtro_status != "Todos":
            clientes = [c for c in clientes if (c.get("status") or "Ativo") == filtro_status]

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
                col_info.markdown(
                    f"**{cli['razao_social']}**{fantasia}  \n"
                    f"Doc: `{doc}` | Status: **{cli.get('status', 'Ativo')}**"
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
                    if c_conf1.button("Confirmar Exclusão", type="primary", key=f"conf_del_cli_{cli['id']}"):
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
                        c3, c4 = st.columns([2, 1])
                        e_cnpj = c3.text_input("CNPJ / CPF", value=cli.get("cnpj_cpf") or "")
                        idx_status = 0 if cli.get("status") == "Ativo" else 1
                        e_status = c4.selectbox("Status", ["Ativo", "Inativo"], index=idx_status)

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


def tela_cadastro_motoristas_transportadores() -> None:
    st.subheader("Cadastro de Motoristas e Transportadores")

    if st.session_state.pop("limpar_form_mt", False):
        _limpar_form_mot_transp()

    _mostrar_aviso_pendente("aviso_mt")

    modo = _seletor_modo("modo_mt", ["➕ Adicionar Novo", "🔍 Consultar"])

    if modo == "➕ Adicionar Novo":
        with st.expander("📄 Importar de arquivo CSV (Exportação)", expanded=False):
            arquivo = st.file_uploader("Selecione o arquivo CSV", type=["csv"], key="mt_csv_file")
            if arquivo is not None:
                try:
                    df_csv = _ler_csv_upload(arquivo)
                    if "Tipo" not in df_csv.columns:
                        st.error("Coluna 'Tipo' não encontrada no CSV.")
                    else:
                        df_filtrado = df_csv[
                            df_csv["Tipo"].str.strip().str.upper().isin(["MOTORISTA", "TRANSPORTADORA"])
                        ].copy()
                        qtd_mot = int((df_filtrado["Tipo"].str.strip().str.upper() == "MOTORISTA").sum())
                        qtd_tr = int((df_filtrado["Tipo"].str.strip().str.upper() == "TRANSPORTADORA").sum())
                        st.caption(
                            f"{len(df_filtrado)} registro(s) no CSV — "
                            f"**{qtd_mot}** Motorista(s) e **{qtd_tr}** Transportador(es)."
                        )

                        if not df_filtrado.empty:
                            st.divider()
                            cnh_lote = st.text_input(
                                "CNH padrão para importação em lote de Motoristas (CSV não possui CNH)",
                                value="PENDENTE",
                                key="mt_csv_cnh_lote",
                            )
                            col_batch_tr, col_batch_mot = st.columns(2)

                            if col_batch_tr.button(
                                "Importar Transportadores (sem duplicar)",
                                key="btn_batch_csv_tr",
                                use_container_width=True,
                            ):
                                existentes = listar_motoristas_transportadores()
                                lotes_novos = []
                                ignorados = 0
                                for _, row in df_filtrado.iterrows():
                                    if str(row.get("Tipo", "")).strip().upper() != "TRANSPORTADORA":
                                        continue
                                    payload_row = _preparar_payload_upper(
                                        {
                                            "tipo": "Transportador",
                                            "razao_social": row.get("Razão Social") or None,
                                            "nome_fantasia": row.get("Nome Fantasia") or None,
                                            "cnpj": row.get("CNPJ") or None,
                                            "inscricao_estadual": row.get("Inscrição Estadual") or None,
                                            "ativo": True,
                                        }
                                    )
                                    if not payload_row.get("cnpj") or _mot_transp_duplicado(
                                        "Transportador", payload_row, existentes
                                    ):
                                        ignorados += 1
                                        continue
                                    lotes_novos.append(payload_row)
                                    existentes.append(payload_row)
                                try:
                                    for i in range(0, len(lotes_novos), 500):
                                        inserir_motoristas_transportadores_lote(lotes_novos[i : i + 500])
                                    _agendar_aviso(
                                        "success",
                                        f"Transportadores: {len(lotes_novos)} salvo(s), {ignorados} ignorado(s) por duplicidade/CNPJ.",
                                        "aviso_mt",
                                    )
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Falha na importação de transportadores: {exc}")

                            if col_batch_mot.button(
                                "Importar Motoristas (sem duplicar)",
                                key="btn_batch_csv_mot",
                                use_container_width=True,
                            ):
                                cnh_padrao = (cnh_lote or "").strip().upper()
                                if not cnh_padrao:
                                    st.error("Informe uma CNH padrão para importação em lote de Motoristas.")
                                else:
                                    existentes = listar_motoristas_transportadores()
                                    lotes_novos = []
                                    ignorados = 0
                                    for _, row in df_filtrado.iterrows():
                                        if str(row.get("Tipo", "")).strip().upper() != "MOTORISTA":
                                            continue
                                        payload_row = _preparar_payload_upper(
                                            {
                                                "tipo": "Motorista",
                                                "nome_motorista": row.get("Razão Social") or None,
                                                "cnh": cnh_padrao,
                                                "rg": row.get("RG") or None,
                                                "cpf": row.get("CPF") or None,
                                                "ativo": True,
                                            }
                                        )
                                        if not payload_row.get("nome_motorista") or _mot_transp_duplicado(
                                            "Motorista", payload_row, existentes
                                        ):
                                            ignorados += 1
                                            continue
                                        lotes_novos.append(payload_row)
                                        existentes.append(payload_row)
                                    try:
                                        for i in range(0, len(lotes_novos), 500):
                                            inserir_motoristas_transportadores_lote(lotes_novos[i : i + 500])
                                        _agendar_aviso(
                                            "success",
                                            f"Motoristas: {len(lotes_novos)} salvo(s), {ignorados} ignorado(s) por duplicidade/nome.",
                                            "aviso_mt",
                                        )
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(f"Falha na importação de motoristas: {exc}")
                except Exception as exc:
                    st.error(f"Erro ao ler CSV: {exc}")

        tipo = st.selectbox("Tipo *", TIPOS_MOT_TRANSP, key="mt_tipo")

        if tipo == "Motorista":
            c1, c2 = st.columns(2)
            nome_motorista = c1.text_input("Nome do Motorista *", key="mt_nome_motorista")
            cnh = c2.text_input("CNH *", key="mt_cnh")
            c3, c4 = st.columns(2)
            rg = c3.text_input("RG", key="mt_rg")
            cpf = c4.text_input("CPF", key="mt_cpf")
            razao_social = ""
            nome_fantasia = ""
            cnpj = ""
            ie = ""
        else:
            c1, c2 = st.columns(2)
            razao_social = c1.text_input("Razão Social *", key="mt_razao_social")
            nome_fantasia = c2.text_input("Nome Fantasia", key="mt_nome_fantasia")
            c3, c4 = st.columns(2)
            cnpj = c3.text_input("CNPJ *", key="mt_cnpj")
            ie = c4.text_input("Inscrição Estadual", key="mt_ie")
            nome_motorista = ""
            cnh = ""
            rg = ""
            cpf = ""

        ativo = st.checkbox("Cadastro Ativo", value=True, key="mt_ativo")

        b1, b2 = st.columns([3, 1])
        if b1.button("Salvar Cadastro", type="primary", use_container_width=True, key="btn_salvar_mt"):
            if tipo == "Motorista":
                if not nome_motorista.strip() or not cnh.strip():
                    st.error("Para Motorista, Nome do Motorista e CNH são obrigatórios.")
                    return
                payload = _preparar_payload_upper(
                    {
                        "tipo": "Motorista",
                        "nome_motorista": nome_motorista,
                        "cnh": cnh,
                        "rg": rg or None,
                        "cpf": cpf or None,
                        "ativo": ativo,
                    }
                )
            else:
                if not razao_social.strip() or not cnpj.strip():
                    st.error("Para Transportador, Razão Social e CNPJ são obrigatórios.")
                    return
                payload = _preparar_payload_upper(
                    {
                        "tipo": "Transportador",
                        "razao_social": razao_social,
                        "nome_fantasia": nome_fantasia or None,
                        "cnpj": cnpj,
                        "inscricao_estadual": ie or None,
                        "ativo": ativo,
                    }
                )

            existentes = listar_motoristas_transportadores()
            if _mot_transp_duplicado(tipo, payload, existentes):
                st.error("Registro duplicado detectado. Verifique Nome/Razão Social, CPF, CNH ou CNPJ.")
                return

            try:
                inserir_motorista_transportador(payload)
                st.session_state["limpar_form_mt"] = True
                _agendar_aviso("success", f"{tipo} adicionado com sucesso!", "aviso_mt")
                st.rerun()
            except Exception as exc:
                st.error(f"Falha ao salvar cadastro: {exc}")

        if b2.button("Cancelar", use_container_width=True, key="btn_cancelar_mt"):
            _limpar_form_mot_transp()
            st.rerun()

    else:
        c_filtro, c_busca = st.columns([1.5, 3])
        filtro_tipo = c_filtro.selectbox("Filtrar por Tipo", ["Todos"] + TIPOS_MOT_TRANSP, key="mt_filtro_tipo")
        busca = c_busca.text_input("Pesquisar por Nome, Razão Social, CNPJ, CPF ou CNH", key="mt_busca")

        registros = listar_motoristas_transportadores()
        if filtro_tipo != "Todos":
            registros = [r for r in registros if r.get("tipo") == filtro_tipo]
        if busca.strip():
            termo = busca.strip().lower()
            registros = [
                r
                for r in registros
                if termo in (r.get("nome_motorista") or "").lower()
                or termo in (r.get("razao_social") or "").lower()
                or termo in (r.get("nome_fantasia") or "").lower()
                or termo in (r.get("cnpj") or "").lower()
                or termo in (r.get("cpf") or "").lower()
                or termo in (r.get("cnh") or "").lower()
            ]

        if not registros:
            st.info("Nenhum registro encontrado.")
            return

        st.caption(f"{len(registros)} registro(s) encontrado(s)")
        for item in registros:
            with st.container(border=True):
                col_info, col_edit, col_del = st.columns([6, 1.3, 1.3])
                tipo_item = item.get("tipo", "Motorista")
                status_txt = "Ativo" if item.get("ativo", True) else "Inativo"

                if tipo_item == "Motorista":
                    col_info.markdown(
                        f"**{item.get('nome_motorista') or '-'}** — `MOTORISTA`  \n"
                        f"CNH: `{item.get('cnh') or '-'}` | CPF: `{item.get('cpf') or '-'}` | "
                        f"RG: `{item.get('rg') or '-'}` | Status: **{status_txt}**"
                    )
                else:
                    fant = f" ({item['nome_fantasia']})" if item.get("nome_fantasia") else ""
                    col_info.markdown(
                        f"**{item.get('razao_social') or '-'}**{fant} — `TRANSPORTADOR`  \n"
                        f"CNPJ: `{item.get('cnpj') or '-'}` | IE: `{item.get('inscricao_estadual') or '-'}` | "
                        f"Status: **{status_txt}**"
                    )

                if col_edit.button("✏️ Editar", key=f"btn_ed_mt_{item['id']}", use_container_width=True):
                    st.session_state["editando_mt_id"] = item["id"]
                    st.session_state.pop("confirmar_del_mt", None)
                    st.rerun()

                if col_del.button("🗑️ Excluir", key=f"btn_del_mt_{item['id']}", use_container_width=True):
                    st.session_state["confirmar_del_mt"] = item["id"]
                    st.session_state.pop("editando_mt_id", None)
                    st.rerun()

                if st.session_state.get("confirmar_del_mt") == item["id"]:
                    c_conf1, c_conf2, _ = st.columns([2, 2, 4])
                    if c_conf1.button("Confirmar Exclusão", type="primary", key=f"conf_del_mt_{item['id']}"):
                        try:
                            excluir_motorista_transportador(item["id"])
                            st.session_state.pop("confirmar_del_mt", None)
                            _agendar_aviso("warning", "Registro excluído com sucesso!", "aviso_mt")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao excluir: {exc}")
                    if c_conf2.button("Cancelar", key=f"canc_del_mt_{item['id']}"):
                        st.session_state.pop("confirmar_del_mt", None)
                        st.rerun()

                if st.session_state.get("editando_mt_id") == item["id"]:
                    st.divider()
                    idx_t = 0 if tipo_item == "Motorista" else 1
                    e_tipo = st.selectbox("Tipo *", TIPOS_MOT_TRANSP, index=idx_t, key=f"ed_mt_tipo_{item['id']}")

                    if e_tipo == "Motorista":
                        c1, c2 = st.columns(2)
                        e_nome = c1.text_input("Nome do Motorista *", value=item.get("nome_motorista") or "", key=f"ed_mt_nome_{item['id']}")
                        e_cnh = c2.text_input("CNH *", value=item.get("cnh") or "", key=f"ed_mt_cnh_{item['id']}")
                        c3, c4 = st.columns(2)
                        e_rg = c3.text_input("RG", value=item.get("rg") or "", key=f"ed_mt_rg_{item['id']}")
                        e_cpf = c4.text_input("CPF", value=item.get("cpf") or "", key=f"ed_mt_cpf_{item['id']}")
                        payload_ed = {
                            "tipo": "Motorista",
                            "nome_motorista": e_nome,
                            "cnh": e_cnh,
                            "rg": e_rg or None,
                            "cpf": e_cpf or None,
                            "razao_social": None,
                            "nome_fantasia": None,
                            "cnpj": None,
                            "inscricao_estadual": None,
                        }
                    else:
                        c1, c2 = st.columns(2)
                        e_razao = c1.text_input("Razão Social *", value=item.get("razao_social") or "", key=f"ed_mt_rz_{item['id']}")
                        e_fant = c2.text_input("Nome Fantasia", value=item.get("nome_fantasia") or "", key=f"ed_mt_fn_{item['id']}")
                        c3, c4 = st.columns(2)
                        e_cnpj = c3.text_input("CNPJ *", value=item.get("cnpj") or "", key=f"ed_mt_cnpj_{item['id']}")
                        e_ie = c4.text_input("Inscrição Estadual", value=item.get("inscricao_estadual") or "", key=f"ed_mt_ie_{item['id']}")
                        payload_ed = {
                            "tipo": "Transportador",
                            "razao_social": e_razao,
                            "nome_fantasia": e_fant or None,
                            "cnpj": e_cnpj,
                            "inscricao_estadual": e_ie or None,
                            "nome_motorista": None,
                            "cnh": None,
                            "rg": None,
                            "cpf": None,
                        }

                    e_ativo = st.checkbox("Cadastro Ativo", value=bool(item.get("ativo", True)), key=f"ed_mt_at_{item['id']}")
                    payload_ed["ativo"] = e_ativo

                    col_b1, col_b2, _ = st.columns([2, 2, 4])
                    if col_b1.button("Salvar Alterações", type="primary", key=f"btn_up_mt_{item['id']}"):
                        if e_tipo == "Motorista" and (not (payload_ed.get("nome_motorista") or "").strip() or not (payload_ed.get("cnh") or "").strip()):
                            st.error("Para Motorista, Nome do Motorista e CNH são obrigatórios.")
                            return
                        if e_tipo == "Transportador" and (not (payload_ed.get("razao_social") or "").strip() or not (payload_ed.get("cnpj") or "").strip()):
                            st.error("Para Transportador, Razão Social e CNPJ são obrigatórios.")
                            return

                        payload_final = _preparar_payload_upper(payload_ed)
                        if _mot_transp_duplicado(e_tipo, payload_final, listar_motoristas_transportadores(), ignorar_id=item["id"]):
                            st.error("Já existe outro registro com estes dados.")
                            return

                        try:
                            atualizar_motorista_transportador(item["id"], payload_final)
                            st.session_state.pop("editando_mt_id", None)
                            _agendar_aviso("success", "Registro atualizado com sucesso!", "aviso_mt")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao atualizar: {exc}")

                    if col_b2.button("Cancelar", key=f"btn_canc_mt_{item['id']}"):
                        st.session_state.pop("editando_mt_id", None)
                        st.rerun()


def tela_cadastro_portaria() -> None:
    st.subheader("Cadastrar Novo Card")
    _mostrar_aviso_pendente("aviso_portaria")

    modo = _seletor_modo("modo_portaria", ["➕ Cadastrar Novo Card", "🔍 Consultar / Editar Cards"])

    if modo == "➕ Cadastrar Novo Card":
        clientes = listar_clientes(ativos_apenas=True)
        mapa_clientes = {
            f"{(c.get('nome_fantasia') or c['razao_social']).strip().upper()} | DOC: {c.get('cnpj_cpf') or 'SEM DOC'}": c["id"]
            for c in clientes
        }
        rotulos_clientes = list(mapa_clientes.keys())

        cadastros_mt = listar_motoristas_transportadores()
        motoristas_ativos = [
            m for m in cadastros_mt if m.get("tipo") == "Motorista" and m.get("ativo", True)
        ]
        mapa_motoristas: dict[str, dict] = {}
        for m in motoristas_ativos:
            nome = (m.get("nome_motorista") or "").strip().upper()
            if not nome:
                continue
            doc = (m.get("cnh") or m.get("cpf") or "PENDENTE").strip().upper()
            rotulo = f"{nome} | CNH: {doc}"
            mapa_motoristas[rotulo] = m
        rotulos_motoristas = list(mapa_motoristas.keys())

        alvo_id = st.session_state.pop("port_motorista_id_alvo", None)
        st.session_state.pop("port_motorista_sel_alvo", None)
        if alvo_id:
            for rotulo, m_item in mapa_motoristas.items():
                if m_item.get("id") == alvo_id:
                    cnh_atual = (m_item.get("cnh") or "").strip().upper()
                    st.session_state["port_motorista_sel"] = rotulo
                    st.session_state["port_motorista_anterior"] = rotulo
                    st.session_state["port_cnh_rg"] = cnh_atual
                    st.session_state["port_cnh_rg_input"] = cnh_atual
                    break

        transportadoras_ativas = sorted(
            {
                (t.get("razao_social") or t.get("nome_fantasia") or "").strip().upper()
                for t in cadastros_mt
                if t.get("tipo") == "Transportador" and t.get("ativo", True)
            }
            - {""}
        )

        if not rotulos_clientes:
            st.warning("Cadastre ao menos um cliente ativo antes de cadastrar um card.")
        if not rotulos_motoristas:
            st.warning("Cadastre ao menos um motorista ativo antes de cadastrar um card.")

        c1, c2 = st.columns(2)
        entidade = c1.text_input(
            "Entidade",
            value="CONTROLE DE ENTRADA E SAÍDA DE VEÍCULOS TRANSPORTADORES",
            key="port_entidade",
        )
        cliente_sel = c2.selectbox(
            "Cliente cadastrado *",
            options=[""] + rotulos_clientes,
            key="port_cliente_sel",
        )

        c3, c4, c5 = st.columns(3)
        motorista_sel = c3.selectbox(
            "Motorista cadastrado *",
            options=[""] + rotulos_motoristas,
            key="port_motorista_sel",
        )
        mot_obj = mapa_motoristas.get(motorista_sel, {})

        if motorista_sel and st.session_state.get("port_motorista_anterior") != motorista_sel:
            st.session_state["port_motorista_anterior"] = motorista_sel
            cnh_db = (mot_obj.get("cnh") or "").strip().upper()
            st.session_state["port_cnh_rg"] = cnh_db
            st.session_state["port_cnh_rg_input"] = cnh_db
            if not cnh_db or cnh_db == "PENDENTE":
                st.session_state["cnh_popup_motorista_id"] = mot_obj.get("id")
        elif not motorista_sel:
            st.session_state.pop("port_motorista_anterior", None)
            st.session_state.pop("port_cnh_rg", None)
            st.session_state.pop("port_cnh_rg_input", None)
        elif mot_obj and "port_cnh_rg_input" not in st.session_state:
            cnh_db = (mot_obj.get("cnh") or "").strip().upper()
            st.session_state["port_cnh_rg"] = cnh_db
            st.session_state["port_cnh_rg_input"] = cnh_db

        popup_id = st.session_state.get("cnh_popup_motorista_id")
        if popup_id and mot_obj.get("id") == popup_id:
            _popup_cnh_obrigatoria(mot_obj)

        cnh_rg = c4.text_input(
            "CNH / RG *",
            key="port_cnh_rg_input",
            placeholder="Preenchido automaticamente ou digite para atualizar",
        )
        st.session_state["port_cnh_rg"] = (cnh_rg or "").strip().upper()

        if transportadoras_ativas:
            transportadora = c5.selectbox(
                "Transportadora *",
                options=[""] + transportadoras_ativas,
                key="port_transportadora_sel",
            )
        else:
            transportadora = c5.text_input("Transportadora *", key="port_transportadora_txt")

        c6, c7, c8, c9 = st.columns(4)
        placa_cavalo = c6.text_input("Placa cavalo *", key="port_placa_cavalo")
        placa_carreta = c7.text_input("Placa carreta", key="port_placa_carreta")
        tipo_veiculo = c8.selectbox("Tipo de veículo", options=[""] + TIPOS_VEICULO, key="port_tipo_veiculo")
        modelo = c9.selectbox("Modelo", options=[""] + MODELOS_VEICULO, key="port_modelo")

        entrega_coleta = st.selectbox("Entrega / Coleta / Devolução *", OPERACOES, key="port_operacao")
        st.caption(f"Etapa inicial automática no Kanban: **{ETAPA_INICIAL_PADRAO}**")

        st.markdown(
            """
            <style>
            .btn-destaque-card button[kind="primary"] {
                min-height: 3.6rem;
                font-size: 1.08rem;
                font-weight: 700;
                letter-spacing: 0.02em;
                border-radius: 10px;
                box-shadow: 0 6px 18px rgba(217, 48, 37, 0.28);
                transition: transform 0.12s ease, box-shadow 0.12s ease;
            }
            .btn-destaque-card button[kind="primary"]:hover {
                transform: translateY(-1px);
                box-shadow: 0 8px 22px rgba(217, 48, 37, 0.38);
            }
            .btn-destaque-card button[kind="secondary"] {
                min-height: 3.6rem;
                border-radius: 10px;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="btn-destaque-card">', unsafe_allow_html=True)
        b1, b2 = st.columns([4, 1])
        if b1.button("🚀 Cadastrar Novo Card", type="primary", use_container_width=True, key="btn_cadastrar_card"):
            nome_motorista_final = (mot_obj.get("nome_motorista") or "").strip().upper()
            cnh_final = (cnh_rg or mot_obj.get("cnh") or "").strip().upper()

            if mot_obj and (not cnh_final or cnh_final == "PENDENTE"):
                st.session_state["cnh_popup_motorista_id"] = mot_obj.get("id")
                st.rerun()

            faltantes = [
                label
                for label, val in [
                    ("Cliente", cliente_sel),
                    ("Motorista", nome_motorista_final),
                    ("CNH / RG", cnh_final),
                    ("Transportadora", transportadora),
                    ("Placa cavalo", placa_cavalo),
                ]
                if not str(val).strip()
            ]
            if faltantes:
                st.error(f"Preencha os campos obrigatórios: {', '.join(faltantes)}.")
                st.markdown("</div>", unsafe_allow_html=True)
                return

            try:
                cnh_db_atual = (mot_obj.get("cnh") or "").strip().upper()
                if mot_obj.get("id") and cnh_final and cnh_final != "PENDENTE" and cnh_final != cnh_db_atual:
                    atualizar_motorista_transportador(mot_obj["id"], {"cnh": cnh_final})

                cards_aguardando = [
                    r for r in listar_portaria() if (r.get("etapa_kanban") or ETAPA_INICIAL_PADRAO) == ETAPA_INICIAL_PADRAO
                ]
                payload = _preparar_payload_upper(
                    {
                        "entidade": entidade,
                        "cliente_id": mapa_clientes[cliente_sel],
                        "nome_motorista": nome_motorista_final,
                        "cnh_rg": cnh_final,
                        "transportadora": transportadora,
                        "placa_cavalo": placa_cavalo,
                        "placa_carreta": placa_carreta or None,
                        "tipo_veiculo": tipo_veiculo or None,
                        "modelo": modelo or None,
                        "entrega_coleta": entrega_coleta,
                        "etapa_kanban": ETAPA_INICIAL_PADRAO,
                        "posicao_kanban": len(cards_aguardando),
                    }
                )
                inserir_portaria(payload)
                _limpar_form_card()
                _agendar_aviso(
                    "success",
                    f"Card cadastrado em CAIXA ALTA na etapa '{ETAPA_INICIAL_PADRAO}'!",
                    "aviso_portaria",
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Falha ao cadastrar card: {exc}")

        if b2.button("Cancelar", use_container_width=True, key="btn_cancelar_card"):
            _limpar_form_card()
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    else:
        busca_port = st.text_input("Pesquisar por Placa, Motorista, Transportadora ou Cliente", key="port_busca_hist")
        registros = listar_portaria()
        if busca_port.strip():
            termo = busca_port.strip().lower()
            registros = [
                r
                for r in registros
                if termo in (r.get("placa_cavalo") or "").lower()
                or termo in (r.get("nome_motorista") or "").lower()
                or termo in (r.get("transportadora") or "").lower()
                or termo in ((r.get("cadastro_clientes") or {}).get("razao_social") or "").lower()
                or termo in ((r.get("cadastro_clientes") or {}).get("nome_fantasia") or "").lower()
            ]
        if not registros:
            st.info("Nenhum card encontrado.")
            return

        clientes_all = listar_clientes(ativos_apenas=False)
        mapa_cli_ed = {
            (c.get("nome_fantasia") or c["razao_social"]).strip().upper(): c["id"]
            for c in clientes_all
        }
        nomes_cli_ed = list(mapa_cli_ed.keys())

        for r in registros:
            cli_info = r.get("cadastro_clientes") or {}
            cli_nome = (cli_info.get("nome_fantasia") or cli_info.get("razao_social") or "-").upper()
            with st.container(border=True):
                col_info, col_edit, col_del = st.columns([6, 1.3, 1.3])
                col_info.markdown(
                    f"**{r['placa_cavalo']}** | {r['nome_motorista']} (Doc: `{r['cnh_rg']}`)  \n"
                    f"Transportadora: {r['transportadora']} | Operação: **{r['entrega_coleta']}** | "
                    f"Cliente: {cli_nome} | Etapa: `{r['etapa_kanban']}`"
                )

                if col_edit.button("✏️ Editar", key=f"btn_ed_port_{r['id']}", use_container_width=True):
                    st.session_state["editando_port_id"] = r["id"]
                    st.session_state.pop("confirmar_del_port", None)
                    st.rerun()

                if col_del.button("🗑️ Excluir", key=f"btn_del_port_{r['id']}", use_container_width=True):
                    st.session_state["confirmar_del_port"] = r["id"]
                    st.session_state.pop("editando_port_id", None)
                    st.rerun()

                if st.session_state.get("confirmar_del_port") == r["id"]:
                    c_conf1, c_conf2, _ = st.columns([2, 2, 4])
                    if c_conf1.button("Confirmar Exclusão", type="primary", key=f"conf_del_port_{r['id']}"):
                        try:
                            excluir_portaria(r["id"])
                            st.session_state.pop("confirmar_del_port", None)
                            _agendar_aviso("warning", "Card excluído com sucesso!", "aviso_portaria")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao excluir card: {exc}")
                    if c_conf2.button("Cancelar", key=f"canc_del_port_{r['id']}"):
                        st.session_state.pop("confirmar_del_port", None)
                        st.rerun()

                if st.session_state.get("editando_port_id") == r["id"]:
                    st.divider()
                    with st.form(f"form_ed_port_{r['id']}"):
                        c1, c2 = st.columns(2)
                        e_entidade = c1.text_input("Entidade", value=r.get("entidade") or "")
                        idx_cli = nomes_cli_ed.index(cli_nome) if cli_nome in nomes_cli_ed else 0
                        e_cli_nome = c2.selectbox("Cliente *", options=nomes_cli_ed or [cli_nome], index=idx_cli)

                        c3, c4, c5 = st.columns(3)
                        e_mot = c3.text_input("Nome Motorista *", value=r.get("nome_motorista") or "")
                        e_cnh = c4.text_input("CNH / RG *", value=r.get("cnh_rg") or "")
                        e_transp = c5.text_input("Transportadora *", value=r.get("transportadora") or "")

                        c6, c7, c8, c9 = st.columns(4)
                        e_cavalo = c6.text_input("Placa cavalo *", value=r.get("placa_cavalo") or "")
                        e_carreta = c7.text_input("Placa carreta", value=r.get("placa_carreta") or "")
                        idx_tv = TIPOS_VEICULO.index(r["tipo_veiculo"]) + 1 if r.get("tipo_veiculo") in TIPOS_VEICULO else 0
                        e_tv = c8.selectbox("Tipo de veículo", options=[""] + TIPOS_VEICULO, index=idx_tv)
                        idx_md = MODELOS_VEICULO.index(r["modelo"]) + 1 if r.get("modelo") in MODELOS_VEICULO else 0
                        e_md = c9.selectbox("Modelo", options=[""] + MODELOS_VEICULO, index=idx_md)

                        c10, c11 = st.columns(2)
                        idx_op = OPERACOES.index(r["entrega_coleta"]) if r.get("entrega_coleta") in OPERACOES else 0
                        e_op = c10.selectbox("Entrega / Coleta / Devolução *", OPERACOES, index=idx_op)
                        idx_et = ETAPAS_KANBAN.index(r["etapa_kanban"]) if r.get("etapa_kanban") in ETAPAS_KANBAN else 0
                        e_et = c11.selectbox("Etapa do Kanban", ETAPAS_KANBAN, index=idx_et)

                        col_b1, col_b2, _ = st.columns([2, 2, 4])
                        salvar_ed = col_b1.form_submit_button("Salvar Alterações", type="primary")
                        cancelar_ed = col_b2.form_submit_button("Cancelar")

                        if salvar_ed:
                            if not e_mot.strip() or not e_cnh.strip() or not e_transp.strip() or not e_cavalo.strip():
                                st.error("Preencha Motorista, CNH/RG, Transportadora e Placa cavalo.")
                                return
                            try:
                                payload_ed = _preparar_payload_upper(
                                    {
                                        "entidade": e_entidade,
                                        "cliente_id": mapa_cli_ed.get(e_cli_nome, r.get("cliente_id")),
                                        "nome_motorista": e_mot,
                                        "cnh_rg": e_cnh,
                                        "transportadora": e_transp,
                                        "placa_cavalo": e_cavalo,
                                        "placa_carreta": e_carreta or None,
                                        "tipo_veiculo": e_tv or None,
                                        "modelo": e_md or None,
                                        "entrega_coleta": e_op,
                                        "etapa_kanban": e_et,
                                    }
                                )
                                atualizar_portaria(r["id"], payload_ed)
                                st.session_state.pop("editando_port_id", None)
                                _agendar_aviso("success", "Card atualizado com sucesso!", "aviso_portaria")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Falha ao atualizar card: {exc}")

                        if cancelar_ed:
                            st.session_state.pop("editando_port_id", None)
                            st.rerun()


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
        documento = st.text_input("Documento (RG / CPF) *", key="novo_colab_doc") if exige_doc else ""
        c3, c4 = st.columns(2)
        empresa_origem = c3.text_input("Empresa / Origem", key="novo_colab_empresa")
        funcao_cargo = c4.text_input("Função / Cargo", key="novo_colab_funcao")
        ativo = st.checkbox("Cadastro Ativo", value=True, key="novo_colab_ativo")

        b1, b2 = st.columns([3, 1])
        if b1.button("Salvar Cadastro", type="primary", use_container_width=True, key="btn_salvar_novo_colab"):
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
                _agendar_aviso("success", "Cadastro adicionado com sucesso!", "aviso_colaboradores")
                st.rerun()
            except Exception as exc:
                st.error(f"Falha ao salvar cadastro: {exc}")

        if b2.button("Cancelar", use_container_width=True, key="btn_cancelar_novo_colab"):
            _limpar_form_colaborador()
            st.rerun()

    else:
        busca = st.text_input("Pesquisar por Nome, Documento ou Empresa", key="busca_colab")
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
                doc_txt = f" | Doc: `{item['documento_rg_cpf']}`" if item.get("documento_rg_cpf") else ""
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
                    if c_conf1.button("Confirmar Exclusão", type="primary", key=f"conf_del_col_{item['id']}"):
                        try:
                            excluir_colaborador(item["id"])
                            st.session_state.pop("confirmar_del_col", None)
                            _agendar_aviso("warning", "Cadastro excluído com sucesso!", "aviso_colaboradores")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao excluir cadastro: {exc}")
                    if c_conf2.button("Cancelar", key=f"canc_del_col_{item['id']}"):
                        st.session_state.pop("confirmar_del_col", None)
                        st.rerun()
                if st.session_state.get("editando_col_id") == item["id"]:
                    st.divider()
                    c1, c2 = st.columns(2)
                    e_nome = c1.text_input("Nome Completo *", value=item.get("nome_completo") or "", key=f"ed_nome_{item['id']}")
                    idx_vinc = VINCULOS.index(item["tipo_vinculo"]) if item.get("tipo_vinculo") in VINCULOS else 0
                    e_vinculo = c2.selectbox("Tipo de Vínculo *", VINCULOS, index=idx_vinc, key=f"ed_vinc_{item['id']}")
                    e_exige_doc = e_vinculo in ["Visitante", "Prestador", "Terceiro"]
                    e_doc = (
                        st.text_input("Documento (RG / CPF) *", value=item.get("documento_rg_cpf") or "", key=f"ed_doc_{item['id']}")
                        if e_exige_doc
                        else ""
                    )
                    c3, c4 = st.columns(2)
                    e_empresa = c3.text_input("Empresa / Origem", value=item.get("empresa_origem") or "", key=f"ed_emp_{item['id']}")
                    e_funcao = c4.text_input("Função / Cargo", value=item.get("funcao_cargo") or "", key=f"ed_func_{item['id']}")
                    e_ativo = st.checkbox("Cadastro Ativo", value=bool(item.get("ativo", True)), key=f"ed_at_{item['id']}")
                    col_b1, col_b2, _ = st.columns([2, 2, 4])
                    if col_b1.button("Salvar Alterações", type="primary", key=f"btn_up_{item['id']}"):
                        if not e_nome.strip():
                            st.error("Informe o Nome Completo.")
                            return
                        if e_exige_doc and not e_doc.strip():
                            st.error(f"O campo Documento (RG / CPF) é obrigatório para {e_vinculo}.")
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
                            _agendar_aviso("success", "Cadastro atualizado com sucesso!", "aviso_colaboradores")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Falha ao atualizar cadastro: {exc}")
                    if col_b2.button("Cancelar", key=f"btn_canc_ed_{item['id']}"):
                        st.session_state.pop("editando_col_id", None)
                        st.rerun()
