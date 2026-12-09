"""
Questão 7 - Sistema de Recomendação (Filtragem Colaborativa Item-Item).
Constrói matriz esparsa binária Cliente x Produto, calcula similaridade de cosseno
e exibe o ranking com número de clientes em comum para validação de suporte.
"""

import argparse
from pathlib import Path
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.metrics.pairwise import cosine_similarity

from src.config import DEFAULT_DATA_DIR
from src.models.data_loader import carregar_vendas_consolidadas

PRODUTO_REFERENCIA = "Motor de Popa 1949"
TOP_N_RECOMENDACOES = 5


def construir_matriz_esparsa_usuario_produto(
    vendas_validas: pd.DataFrame, products: pd.DataFrame
) -> tuple[csr_matrix, pd.Index, pd.Index, pd.DataFrame]:
    """
    Mapeia produtos pelo nome comercial (evitando fragmentação caso existam IDs duplicados
    no catálogo) e constrói uma matriz esparsa binária Cliente x Produto.
    """
    catalogo_canonico = (
        products.groupby("name", as_index=False)["id"]
        .min()
        .rename(columns={"id": "product_id"})
    )

    interacoes = vendas_validas[["customer_id", "name"]].drop_duplicates()
    interacoes = interacoes.merge(catalogo_canonico, on="name")

    clientes_cat = pd.Categorical(interacoes["customer_id"])
    produtos_cat = pd.Categorical(interacoes["product_id"])

    matriz_esparsa = csr_matrix(
        ([1] * len(interacoes), (clientes_cat.codes, produtos_cat.codes)),
        shape=(len(clientes_cat.categories), len(produtos_cat.categories)),
    )

    return matriz_esparsa, clientes_cat.categories, produtos_cat.categories, catalogo_canonico


def recomendar_produtos_similares(
    matriz_esparsa: csr_matrix,
    product_ids: pd.Index,
    catalogo_canonico: pd.DataFrame,
    nome_referencia: str = PRODUTO_REFERENCIA,
    top_n: int = TOP_N_RECOMENDACOES,
) -> pd.DataFrame:
    """Calcula similaridade de cosseno item-item e a interseção de compradores."""
    linha_ref = catalogo_canonico[catalogo_canonico["name"] == nome_referencia]
    if linha_ref.empty:
        raise ValueError(f"Produto '{nome_referencia}' não encontrado no catálogo.")

    id_ref = linha_ref["product_id"].iloc[0]
    idx_ref = product_ids.get_loc(id_ref)

    # Transposta: produtos nas linhas, clientes nas colunas
    matriz_produto_cliente = matriz_esparsa.T.tocsr()
    vetor_ref = matriz_produto_cliente[idx_ref]

    similaridades = cosine_similarity(vetor_ref, matriz_produto_cliente).flatten()
    clientes_em_comum = (matriz_produto_cliente @ vetor_ref.T).toarray().flatten()

    resultado = pd.DataFrame({
        "product_id": product_ids,
        "similaridade_cosseno": similaridades,
        "clientes_em_comum": clientes_em_comum,
    })

    resultado = resultado[resultado["product_id"] != id_ref]
    resultado = resultado.sort_values(
        by=["similaridade_cosseno", "clientes_em_comum"], ascending=[False, False]
    ).head(top_n)

    ranking = resultado.merge(catalogo_canonico, on="product_id")
    return ranking[["product_id", "name", "similaridade_cosseno", "clientes_em_comum"]]


def main(diretorio: Path = DEFAULT_DATA_DIR):
    vendas_validas, products = carregar_vendas_consolidadas(diretorio)
    matriz_esparsa, clientes_idx, produtos_idx, catalogo = construir_matriz_esparsa_usuario_produto(
        vendas_validas, products
    )

    print(f"Matriz Esparsa Usuário x Produto: {len(clientes_idx)} clientes x {len(produtos_idx)} produtos")

    ranking = recomendar_produtos_similares(
        matriz_esparsa, produtos_idx, catalogo, PRODUTO_REFERENCIA, TOP_N_RECOMENDACOES
    )

    print(f"\n=== Top {TOP_N_RECOMENDACOES} produtos mais similares a '{PRODUTO_REFERENCIA}' ===")
    print(ranking.to_string(index=False))
    return ranking


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sistema de recomendação item-item por cosseno.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()
    main(args.data_dir)