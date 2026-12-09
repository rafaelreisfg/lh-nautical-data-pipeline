"""Configurações e constantes globais do projeto LH Nautical."""

from pathlib import Path

# Caminhos padrão
BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = BASE_DIR / "data"

# Regras de negócio compartilhadas
STATUS_VENDA_VALIDA = ["paid", "confirmed"]