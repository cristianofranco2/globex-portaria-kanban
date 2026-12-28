import re


def _normalizar_texto(valor: str | None) -> str:
    return re.sub(r"\s+", " ", (valor or "").strip().lower())


def _normalizar_doc(valor: str | None) -> str:
    return re.sub(r"\D", "", (valor or "").strip())


def existe_colaborador_duplicado(
    nome_completo: str,
    documento_rg_cpf: str | None,
    ignorar_id: str | None = None,
) -> bool:
    nome_norm = _normalizar_texto(nome_completo)
    doc_norm = _normalizar_doc(documento_rg_cpf)
    registros = listar_colaboradores()

    for r in registros:
        if ignorar_id and r.get("id") == ignorar_id:
            continue
        r_nome = _normalizar_texto(r.get("nome_completo"))
        r_doc = _normalizar_doc(r.get("documento_rg_cpf"))

        if r_nome == nome_norm and (
            (doc_norm and r_doc == doc_norm) or (not doc_norm and not r_doc)
        ):
            return True
    return False
