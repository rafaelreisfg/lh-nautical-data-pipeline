"""
Questão 6 - Previsão de Demanda (Baseline de Média Móvel).
Constrói série mensal sem lacunas para "Bússola de Bordo 702", projeta o
1º trimestre de 2026 com janela móvel de 3 meses e avalia o erro via MAE e WMAPE.
"""

import argparse
from pathlib import Path
import pandas as pd

from src.config import DEFAULT_DATA_DIR
from src.models.data_loader import carregar_vendas_consolidadas

NOME_PRODUTO_ALVO = "Bússola de Bordo 702"
INICIO_TESTE = "2026-01"
FIM_TESTE = "2026-03"
JANELA_MEDIA_MOVEL = 3


def construir_serie_mensal(diretorio: Path = DEFAULT_DATA_DIR, nome_produto: str = NOME_PRODUTO_ALVO) -> pd.DataFrame:
    """
    Filtra vendas pelo nome comercial do produto (unificando IDs duplicados no cadastro)
    e preenche meses sem venda com zero para manter a continuidade temporal.
    """
    vendas_validas, _ = carregar_vendas_consolidadas(diretorio)
    vendas_produto = vendas_validas[vendas_validas["name"] == nome_produto].copy()

    vendas_produto["ano_mes"] = pd.to_datetime(vendas_produto["placed_at"]).dt.to_period("M")
    vendas_mensais = vendas_produto.groupby("ano_mes", as_index=False)["quantity"].sum()

    primeiro_mes = vendas_mensais["ano_mes"].min()
    calendario = pd.DataFrame({"ano_mes": pd.period_range(start=primeiro_mes, end=FIM_TESTE, freq="M")})

    serie_completa = calendario.merge(vendas_mensais, on="ano_mes", how="left")
    serie_completa["quantity"] = serie_completa["quantity"].fillna(0)
    return serie_completa


def calcular_media_movel_baseline(serie_mensal: pd.DataFrame, janela: int = JANELA_MEDIA_MOVEL) -> pd.DataFrame:
    """Usa shift(1) antes do rolling() para garantir ausência de vazamento de dados (data leakage)."""
    df = serie_mensal.copy()
    df["previsao_baseline"] = df["quantity"].shift(1).rolling(window=janela).mean()
    return df


def calcular_metricas_erro(real: pd.Series, previsto: pd.Series) -> tuple[float, float]:
    """Calcula MAE (erro médio em unidades) e WMAPE (erro percentual ponderado pelo volume)."""
    erro_absoluto = (real - previsto).abs()
    mae = erro_absoluto.mean()
    wmape = (erro_absoluto.sum() / real.sum()) * 100 if real.sum() > 0 else float("nan")
    return mae, wmape


def main(diretorio: Path = DEFAULT_DATA_DIR):
    serie_mensal = construir_serie_mensal(diretorio)
    serie_com_previsao = calcular_media_movel_baseline(serie_mensal)

    mascara_teste = (serie_com_previsao["ano_mes"] >= pd.Period(INICIO_TESTE, freq="M")) & (
        serie_com_previsao["ano_mes"] <= pd.Period(FIM_TESTE, freq="M")
    )
    periodo_teste = serie_com_previsao[mascara_teste].copy()

    mae, wmape = calcular_metricas_erro(periodo_teste["quantity"], periodo_teste["previsao_baseline"])

    print("=== Série mensal completa (últimos 9 meses) ===")
    print(serie_com_previsao.tail(9).to_string(index=False))

    print("\n=== Previsão vs Real - Q1 2026 ===")
    print(
        periodo_teste[["ano_mes", "quantity", "previsao_baseline"]]
        .rename(columns={"quantity": "vendas_reais"})
        .to_string(index=False)
    )
    print(f"\nMAE (Mean Absolute Error): {mae:.2f} unidades")
    print(f"WMAPE (Weighted MAPE):     {wmape:.2f}%")

    return serie_com_previsao, periodo_teste, mae


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Previsão de demanda por média móvel.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()
    main(args.data_dir)