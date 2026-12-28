import streamlit as st
from supabase import Client, create_client


@st.cache_resource
def get_supabase() -> Client:
    url = st.secrets["SUPABASE_URL"].strip()
    key = st.secrets["SUPABASE_KEY"].strip()
    return create_client(url, key)


# --- CLIENTES (Cadastro Base: Adicionar, Editar, Excluir) ---
def listar_clientes(ativos_apenas: bool = True) -> list[dict]:
    sb = get_supabase()
    query = sb.table("cadastro_clientes").select("*").order("razao_social")
    if ativos_apenas:
        query = query.eq("status", "Ativo")
    return query.execute().data or []


def inserir_cliente(payload: dict) -> None:
    get_supabase().table("cadastro_clientes").insert(payload).execute()


def atualizar_cliente(cliente_id: str, payload: dict) -> None:
    (
        get_supabase()
        .table("cadastro_clientes")
        .update(payload)
        .eq("id", cliente_id)
        .execute()
    )


def excluir_cliente(cliente_id: str) -> None:
    get_supabase().table("cadastro_clientes").delete().eq("id", cliente_id).execute()


# --- COLABORADORES E TERCEIROS (Cadastro Base: Adicionar, Editar, Excluir) ---
def listar_colaboradores() -> list[dict]:
    return (
        get_supabase()
        .table("cadastro_colaboradores_terceiros")
        .select("*")
        .order("nome_completo")
        .execute()
        .data
        or []
    )


def inserir_colaborador(payload: dict) -> None:
    get_supabase().table("cadastro_colaboradores_terceiros").insert(payload).execute()


def atualizar_colaborador(colab_id: str, payload: dict) -> None:
    (
        get_supabase()
        .table("cadastro_colaboradores_terceiros")
        .update(payload)
        .eq("id", colab_id)
        .execute()
    )


def excluir_colaborador(colab_id: str) -> None:
    (
        get_supabase()
        .table("cadastro_colaboradores_terceiros")
        .delete()
        .eq("id", colab_id)
        .execute()
    )


# --- MOTORISTAS E TRANSPORTADORES (Cadastro Unificado) ---
def listar_motoristas_transportadores() -> list[dict]:
    return (
        get_supabase()
        .table("cadastro_motoristas_transportadores")
        .select("*")
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )


def inserir_motorista_transportador(payload: dict) -> None:
    (
        get_supabase()
        .table("cadastro_motoristas_transportadores")
        .insert(payload)
        .execute()
    )


def inserir_motoristas_transportadores_lote(payloads: list[dict]) -> None:
    if not payloads:
        return
    (
        get_supabase()
        .table("cadastro_motoristas_transportadores")
        .insert(payloads)
        .execute()
    )


def atualizar_motorista_transportador(reg_id: str, payload: dict) -> None:
    (
        get_supabase()
        .table("cadastro_motoristas_transportadores")
        .update(payload)
        .eq("id", reg_id)
        .execute()
    )


def excluir_motorista_transportador(reg_id: str) -> None:
    (
        get_supabase()
        .table("cadastro_motoristas_transportadores")
        .delete()
        .eq("id", reg_id)
        .execute()
    )


# --- MOVIMENTAÇÃO DE PORTARIA / CARDS KANBAN ---
def listar_portaria() -> list[dict]:
    return (
        get_supabase()
        .table("cadastro_transportadoras_portaria")
        .select("*, cadastro_clientes(razao_social, nome_fantasia)")
        .order("posicao_kanban")
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )


def inserir_portaria(payload: dict) -> None:
    (
        get_supabase()
        .table("cadastro_transportadoras_portaria")
        .insert(payload)
        .execute()
    )


def atualizar_etapa_portaria(registro_id: str, etapa: str, posicao: int) -> None:
    (
        get_supabase()
        .table("cadastro_transportadoras_portaria")
        .update({"etapa_kanban": etapa, "posicao_kanban": posicao})
        .eq("id", registro_id)
        .execute()
    )


def atualizar_portaria(registro_id: str, payload: dict) -> None:
    (
        get_supabase()
        .table("cadastro_transportadoras_portaria")
        .update(payload)
        .eq("id", registro_id)
        .execute()
    )


def excluir_portaria(registro_id: str) -> None:
    (
        get_supabase()
        .table("cadastro_transportadoras_portaria")
        .delete()
        .eq("id", registro_id)
        .execute()
    )
