"""
Carrega arquivos CSV no PostgreSQL via COPY nativo de forma idempotente e segura,
preservando os dados brutos exatamente como estão na origem.
"""

import argparse
import os
import sys
from pathlib import Path

import psycopg2
from psycopg2 import sql


def get_connection(args: argparse.Namespace):
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        return psycopg2.connect(database_url)

    return psycopg2.connect(
        host=args.host,
        port=args.port,
        dbname=args.dbname,
        user=args.user,
        password=args.password,
    )


def load_csv_into_table(cursor, table_name: str, filepath: Path, truncate: bool = True) -> None:
    """Carrega um CSV via COPY usando identificadores SQL seguros e encoding UTF-8 explícito."""
    table_ident = sql.Identifier(table_name.lower())

    if truncate:
        cursor.execute(sql.SQL("TRUNCATE TABLE {} RESTART IDENTITY CASCADE").format(table_ident))

    copy_query = sql.SQL(
        "COPY {} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, DELIMITER ',', ENCODING 'UTF8')"
    ).format(table_ident)

    with filepath.open("r", encoding="utf-8") as csv_file:
        cursor.copy_expert(copy_query.as_string(cursor), csv_file)


def load_all(input_dir: Path, conn, truncate: bool = True) -> list[tuple[str, int]]:
    csv_files = sorted(input_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"Nenhum arquivo .csv encontrado em '{input_dir}'.")

    results = []
    with conn:
        with conn.cursor() as cursor:
            for filepath in csv_files:
                table_name = filepath.stem.lower()
                try:
                    load_csv_into_table(cursor, table_name, filepath, truncate=truncate)
                    cursor.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table_name)))
                    row_count = cursor.fetchone()[0]
                    results.append((table_name, row_count))
                    print(f"[OK]    {table_name:30s} -> {row_count} linhas carregadas")
                except psycopg2.Error as exc:
                    print(f"[FALHA] {table_name:30s} -> {exc}", file=sys.stderr)
                    raise

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Carrega CSVs no PostgreSQL via COPY.")
    parser.add_argument("--input-dir", type=Path, default=Path("./data"))
    parser.add_argument("--host", default=os.environ.get("PGHOST", "localhost"))
    parser.add_argument("--port", default=os.environ.get("PGPORT", "5432"))
    parser.add_argument("--dbname", default=os.environ.get("PGDATABASE", "postgres"))
    parser.add_argument("--user", default=os.environ.get("PGUSER", "postgres"))
    parser.add_argument("--password", default=os.environ.get("PGPASSWORD", ""))
    parser.add_argument(
        "--no-truncate",
        action="store_true",
        help="Adiciona linhas sem limpar a tabela antes (por padrão, limpa para evitar duplicidade)",
    )
    args = parser.parse_args()

    conn = get_connection(args)
    try:
        results = load_all(args.input_dir, conn, truncate=not args.no_truncate)
        total_rows = sum(r[1] for r in results)
        print(f"\n[RESUMO] {len(results)} tabela(s) carregada(s), {total_rows} linha(s) no total.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()