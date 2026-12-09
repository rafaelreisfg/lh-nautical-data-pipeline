"""
Gera automaticamente o arquivo schema.sql (PostgreSQL) a partir de arquivos CSV.
Inclui detecção de chaves primárias, índices para chaves estrangeiras e proteção
contra palavras reservadas do SQL.
"""

import argparse
import csv
import re
from datetime import datetime
from pathlib import Path

INT_PATTERN = re.compile(r"^[+-]?\d+$")
FLOAT_PATTERN = re.compile(r"^[+-]?\d+\.\d+$")
BOOL_VALUES = {"true", "false", "t", "f"}
DATE_FORMAT = "%Y-%m-%d"
TIMESTAMP_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
]

PG_INTEGER_MAX = 2_147_483_647
PG_INTEGER_MIN = -2_147_483_648


class ColumnStats:
    """Coleta estatísticas linha a linha de uma coluna para inferir seu tipo PostgreSQL."""

    def __init__(self, name: str):
        self.name = name
        self.has_null = False
        self.max_len = 0
        self.is_int = True
        self.is_float = True
        self.is_bool = True
        self.is_date = True
        self.is_timestamp = True
        self.max_int_value = None
        self.min_int_value = None
        self.non_null_seen = False

    def observe(self, raw_value: str | None) -> None:
        value = raw_value.strip() if raw_value is not None else ""

        if value == "":
            self.has_null = True
            return

        self.non_null_seen = True
        self.max_len = max(self.max_len, len(value))

        if self.is_int:
            if INT_PATTERN.match(value):
                int_val = int(value)
                self.max_int_value = int_val if self.max_int_value is None else max(self.max_int_value, int_val)
                self.min_int_value = int_val if self.min_int_value is None else min(self.min_int_value, int_val)
            else:
                self.is_int = False

        if self.is_float and not (INT_PATTERN.match(value) or FLOAT_PATTERN.match(value)):
            self.is_float = False

        if self.is_bool and value.lower() not in BOOL_VALUES:
            self.is_bool = False

        if self.is_date:
            try:
                datetime.strptime(value, DATE_FORMAT)
            except ValueError:
                self.is_date = False

        if self.is_timestamp and not self._matches_timestamp(value):
            self.is_timestamp = False

    @staticmethod
    def _matches_timestamp(value: str) -> bool:
        for fmt in TIMESTAMP_FORMATS:
            try:
                datetime.strptime(value, fmt)
                return True
            except ValueError:
                continue
        return False

    def resolve_pg_type(self) -> str:
        """Prioridade de inferência: bool > int > numeric > date > timestamp > varchar/text."""
        if not self.non_null_seen:
            return "TEXT"
        if self.is_bool:
            return "BOOLEAN"
        if self.is_int:
            if self.max_int_value > PG_INTEGER_MAX or self.min_int_value < PG_INTEGER_MIN:
                return "BIGINT"
            return "INTEGER"
        if self.is_float:
            return "NUMERIC"
        if self.is_date:
            return "DATE"
        if self.is_timestamp:
            return "TIMESTAMP"
        if self.max_len <= 255:
            padded_len = min(255, ((self.max_len // 50) + 1) * 50)
            return f"VARCHAR({padded_len})"
        return "TEXT"


def quote_identifier(identifier: str) -> str:
    """Envolve identificadores em aspas duplas para evitar conflito com palavras reservadas (ex: order, user)."""
    clean_id = identifier.lower().replace('"', '""')
    return f'"{clean_id}"'


def analyze_csv(filepath: Path) -> tuple[list[str], list[ColumnStats]]:
    with filepath.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        try:
            header = next(reader)
        except StopIteration:
            return [], []

        stats = [ColumnStats(col.strip()) for col in header]
        for row in reader:
            for idx, col_stat in enumerate(stats):
                raw_value = row[idx] if idx < len(row) else ""
                col_stat.observe(raw_value)

    return header, stats


def build_table_ddl(table_name: str, stats: list[ColumnStats], strict_not_null: bool = False) -> str:
    quoted_table = quote_identifier(table_name)
    column_defs = []
    index_statements = []

    for col_stat in stats:
        raw_col_name = col_stat.name.lower()
        quoted_col = quote_identifier(raw_col_name)
        pg_type = col_stat.resolve_pg_type()

        constraints = []
        if raw_col_name == "id" and pg_type in ("INTEGER", "BIGINT"):
            constraints.append("PRIMARY KEY")
        elif strict_not_null and not col_stat.has_null:
            constraints.append("NOT NULL")

        # Cria índice automaticamente para prováveis chaves estrangeiras (*_id)
        if raw_col_name.endswith("_id") and pg_type in ("INTEGER", "BIGINT"):
            idx_name = quote_identifier(f"idx_{table_name.lower()}_{raw_col_name}")
            index_statements.append(f"CREATE INDEX {idx_name} ON {quoted_table} ({quoted_col});")

        constraint_sql = f" {' '.join(constraints)}" if constraints else ""
        column_defs.append(f"    {quoted_col} {pg_type}{constraint_sql}")

    ddl_parts = [
        f"CREATE TABLE {quoted_table} (",
        ",\n".join(column_defs),
        ");",
    ]
    if index_statements:
        ddl_parts.extend(index_statements)

    return "\n".join(ddl_parts)


def generate_schema(input_dir: Path, output_path: Path, strict_not_null: bool = False) -> None:
    csv_files = sorted(input_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"Nenhum arquivo .csv encontrado em '{input_dir}'.")

    statements = [
        "-- Schema gerado automaticamente a partir dos arquivos CSV",
        f"-- Gerado em: {datetime.now().isoformat(timespec='seconds')}",
        f"-- Total de tabelas: {len(csv_files)}",
        "",
    ]

    for filepath in csv_files:
        header, stats = analyze_csv(filepath)
        if not header:
            statements.append(f"-- AVISO: '{filepath.name}' está vazio, tabela ignorada.\n")
            continue

        statements.append(build_table_ddl(filepath.stem, stats, strict_not_null))
        statements.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(statements), encoding="utf-8")
    print(f"[OK] {len(csv_files)} tabela(s) processada(s). Schema salvo em: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera schema.sql (PostgreSQL) a partir de CSVs.")
    parser.add_argument("--input-dir", type=Path, default=Path("./data"), help="Diretório dos CSVs")
    parser.add_argument("--output", type=Path, default=Path("./sql/ddl/schema.sql"), help="Arquivo .sql de saída")
    parser.add_argument(
        "--strict-not-null",
        action="store_true",
        help="Aplica NOT NULL em colunas sem vazios na amostra (desativado por padrão para evitar quebra em cargas futuras)",
    )
    args = parser.parse_args()
    generate_schema(args.input_dir, args.output, args.strict_not_null)


if __name__ == "__main__":
    main()