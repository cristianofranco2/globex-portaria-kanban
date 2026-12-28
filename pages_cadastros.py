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
                            rotulos = [
                                f"{row.get('Tipo', '').strip().upper()} — {row.get('Razão Social', '').strip()} ({row.get('CNPJ') or row.get('CPF') or 'SEM DOC'})"
                                for _, row in df_filtrado.iterrows()
                            ]
                            idx_sel = st.selectbox(
                                "Carregar linha no formulário (para revisar ou informar CNH)",
                                options=list(range(len(rotulos))),
                                format_func=lambda i: rotulos[i],
                                key="mt_csv_idx",
                            )
                            if st.button("Carregar no Formulário", key="btn_load_csv_mt"):
                                row = df_filtrado.iloc[idx_sel]
                                tipo_csv = str(row.get("Tipo", "")).strip().upper()
                                if tipo_csv == "MOTORISTA":
                                    st.session_state["mt_tipo"] = "Motorista"
                                    st.session_state["mt_nome_motorista"] = str(row.get("Razão Social", "")).strip().upper()
                                    st.session_state["mt_rg"] = str(row.get("RG", "")).strip().upper()
                                    st.session_state["mt_cpf"] = str(row.get("CPF", "")).strip().upper()
                                else:
                                    st.session_state["mt_tipo"] = "Transportador"
                                    st.session_state["mt_razao_social"] = str(row.get("Razão Social", "")).strip().upper()
                                    st.session_state["mt_nome_fantasia"] = str(row.get("Nome Fantasia", "")).strip().upper()
                                    st.session_state["mt_cnpj"] = str(row.get("CNPJ", "")).strip().upper()
                                    st.session_state["mt_ie"] = str(row.get("Inscrição Estadual", "")).strip().upper()
                                st.rerun()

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
                                    inserir_motoristas_transportadores_lote(lotes_novos)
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
