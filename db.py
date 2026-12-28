import streamlit as st
from supabase import Client, create_client


@st.cache_resource
def get_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)


def listar_clientes(ativos_apenas: bool = True) -> list[dict]:
    sb = get_supabase()
    query = sb.table("cadastro_clientes").select("*").order("razao_social")
    if ativos_apenas:
        query = query.eq("status", "Ativo")
    return query.execute().data or []


def inserir_cliente(payload: dict) -> None:
    sb = get_supabase()
    sb.table("cadastro_clientes").insert(payload).execute()


def listar_portaria() -> list[dict]:
    sb = get_supabase()
    return (
        sb.table("cadastro_transportadoras_portaria")
        .select("*, cadastro_clientes(razao_social, nome_fantasia)")
        .order("posicao_kanban")
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )


def inserir_portaria(payload: dict) -> None:
    sb = get_supabase()
    sb.table("cadastro_transportadoras_portaria").insert(payload).execute()


def atualizar_etapa_portaria(registro_id: str, etapa: str, posicao: int) -> None:
    sb = get_supabase()
    sb.table("cadastro_transportadoras_portaria").update(
        {"etapa_kanban": etapa, "posicao_kanban": posicao}
    ).eq("id", registro_id).execute()


def listar_colaboradores() -> list[dict]:
    sb = get_supabase()
    return (
        sb.table("cadastro_colaboradores_terceiros")
        .select("*")
        .order("nome_completo")
        .execute()
        .data
        or []
    )


def inserir_colaborador(payload: dict) -> None:
    sb = get_supabase()
    sb.table("cadastro_colaboradores_terceiros").insert(payload).execute()
