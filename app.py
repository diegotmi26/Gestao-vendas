import streamlit as st
from supabase import create_client
import pandas as pd
from datetime import datetime

# ================= DESIGN E LAYOUT =================
st.set_page_config(page_title="Painel de Backoffice", layout="wide")

# Estilização: Dark Theme / Cimento Queimado e Preto
st.markdown("""
    <style>
    .stApp {
        background-color: #1e1e1e; /* Cinza escuro industrial */
        color: #e0e0e0;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 20px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        background-color: #000000;
        border-radius: 4px;
        color: #ffffff;
    }
    div[data-testid="metric-container"] {
        background-color: #2b2b2b;
        border: 1px solid #3d3d3d;
        padding: 15px;
        border-radius: 5px;
    }
    </style>
""", unsafe_allow_html=True)

# ================= CONEXÃO COM O BANCO =================
@st.cache_resource
def init_connection():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_connection()

st.title("📦 Central de Operações e Vendas")

aba1, aba2, aba3 = st.tabs(["🛒 Registrar Venda", "📋 Gestão de Catálogo", "📊 Dashboard Financeiro"])

# ================= ABA 1: PEDIDOS =================
with aba1:
    st.subheader("Lançamento de Pedidos")
    
    # Busca produtos com estoque disponível
    resposta_cat = supabase.table("catalogo").select("*").gt("estoque_atual", 0).execute()
    df_cat = pd.DataFrame(resposta_cat.data)
    
    if not df_cat.empty:
        opcoes = df_cat.apply(lambda row: f"{row['marca']} - {row['produto']} | R$ {row['preco_venda']} (Estoque: {row['estoque_atual']})", axis=1)
        produto_selecionado = st.selectbox("Selecione o Produto:", opcoes)
        
        idx = opcoes[opcoes == produto_selecionado].index[0]
        prod_id = df_cat.loc[idx, 'id']
        preco = float(df_cat.loc[idx, 'preco_venda'])
        custo = float(df_cat.loc[idx, 'custo'])
        estoque_max = int(df_cat.loc[idx, 'estoque_atual'])
        
        col1, col2 = st.columns(2)
        cliente = col1.text_input("Nome do Cliente:")
        qtd = col2.number_input("Quantidade:", min_value=1, max_value=estoque_max, step=1)
        
        total_venda = qtd * preco
        lucro = total_venda - (qtd * custo)
        
        st.write(f"**Total da Venda:** R$ {total_venda:.2f} | **Lucro da Operação:** R$ {lucro:.2f}")
        
        if st.button("Confirmar Transação", type="primary"):
            if cliente:
                # 1. Registra o pedido
                supabase.table("pedidos").insert({
                    "cliente": cliente,
                    "produto_id": int(prod_id),
                    "quantidade": qtd,
                    "total_venda": total_venda,
                    "lucro_total": lucro
                }).execute()
                
                # 2. Deduz o estoque automaticamente (Lógica da Planilha)
                novo_estoque = estoque_max - qtd
                supabase.table("catalogo").update({"estoque_atual": novo_estoque}).eq("id", int(prod_id)).execute()
                
                st.success("Operação registrada com sucesso!")
                st.rerun()
            else:
                st.error("Preencha o nome do cliente.")
    else:
        st.warning("Nenhum produto com estoque disponível.")

# ================= ABA 2: CATÁLOGO =================
with aba2:
    st.subheader("Cadastrar Novo Item no Inventário")
    with st.form("form_novo_produto"):
        c1, c2 = st.columns(2)
        marca = c1.text_input("Marca (Ex: Natura, O Boticário)")
        produto = c2.text_input("Nome do Produto / Kit")
        
        c3, c4, c5 = st.columns(3)
        custo_novo = c3.number_input("Custo de Compra (R$)", min_value=0.0)
        preco_novo = c4.number_input("Preço de Tabela (R$)", min_value=0.0)
        estoque_novo = c5.number_input("Quantidade (Entrada)", min_value=0, step=1)
        
        submit = st.form_submit_button("Salvar no Banco de Dados")
        if submit and marca and produto:
            supabase.table("catalogo").insert({
                "marca": marca, "produto": produto, "custo": custo_novo, 
                "preco_venda": preco_novo, "estoque_atual": estoque_novo
            }).execute()
            st.success("Item adicionado ao catálogo!")
            st.rerun()
            
    st.divider()
    st.subheader("Estoque Consolidado")
    cat_atual = supabase.table("catalogo").select("*").execute()
    if cat_atual.data:
        st.dataframe(pd.DataFrame(cat_atual.data)[['id', 'marca', 'produto', 'custo', 'preco_venda', 'estoque_atual']], use_container_width=True, hide_index=True)

# ================= ABA 3: DASHBOARD =================
with aba3:
    st.subheader("Indicadores de Performance")
    pedidos_req = supabase.table("pedidos").select("*, catalogo(marca, produto)").execute()
    
    if pedidos_req.data:
        df_dash = pd.json_normalize(pedidos_req.data)
        
        # Métricas Globais
        m1, m2, m3 = st.columns(3)
        m1.metric("Faturamento Líquido", f"R$ {df_dash['total_venda'].sum():,.2f}")
        m2.metric("Lucro Operacional", f"R$ {df_dash['lucro_total'].sum():,.2f}")
        m3.metric("Volume de Pedidos", len(df_dash))
        
        # Tabela visual formatada
        df_view = df_dash[['data_venda', 'cliente', 'catalogo.marca', 'catalogo.produto', 'quantidade', 'total_venda', 'lucro_total']].copy()
        st.dataframe(df_view, use_container_width=True, hide_index=True)
    else:
        st.info("Aguardando novas transações para gerar o relatório.")