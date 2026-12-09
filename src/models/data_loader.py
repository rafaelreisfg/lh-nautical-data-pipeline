"""Módulo compartilhado para leitura e unificação das tabelas de vendas."""

from pathlib import Path
import pandas as pd
from src.config import DEFAULT_DATA_DIR, STATUS_VENDA_VALIDA


def carregar_dados_brutos(diretorio: Path = DEFAULT_DATA_DIR) -> tuple[pd.DataFrame, ...]:
    """Lê os 4 CSVs principais do catálogo e pedidos."""
    diretorio = Path(diretorio)
    products = pd.read_csv(diretorio / "products.csv")
    product_variants = pd.read_csv(diretorio / "product_variants.csv")
    orders = pd.read_csv(diretorio / "orders.csv")
    order_items = pd.read_csv(diretorio / "order_items.csv")
    return products, product_variants, orders, order_items


def carregar_vendas_consolidadas(
    diretorio: Path = DEFAULT_DATA_DIR,
    status_validos: list[str] = STATUS_VENDA_VALIDA,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Une order_items -> product_variants -> products -> orders, filtrando apenas
    vendas efetivadas (paid/confirmed).
    """
    products, product_variants, orders, order_items = carregar_dados_brutos(diretorio)

    itens_variantes = order_items.merge(
        product_variants[["id", "product_id"]],
        left_on="product_variant_id",
        right_on="id",
    )
    itens_produtos = itens_variantes.merge(
        products[["id", "name", "category_id"]],
        left_on="product_id",
        right_on="id",
        suffixes=("_item", "_product"),
    )
    vendas = itens_produtos.merge(
        orders[["id", "customer_id", "status", "placed_at"]],
        left_on="order_id",
        right_on="id",
    )

    vendas_validas = vendas[vendas["status"].isin(status_validos)].copy()
    return vendas_validas, products