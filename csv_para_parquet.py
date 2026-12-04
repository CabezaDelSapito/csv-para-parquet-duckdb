"""
Converte um ou mais CSVs em Parquet e registra cada um como tabela/view
num banco DuckDB (.duckdb), pronto para consultar no DBeaver.

Uso:
    python csv_para_parquet.py ARQUIVO.csv [ARQUIVO2.csv | PASTA ...] [opções]

Exemplos:
    python csv_para_parquet.py "D:\\dados\\arquivo.csv"
    python csv_para_parquet.py "D:\\dados\\"  --saida "D:\\analise"
    python csv_para_parquet.py dados.csv --encoding latin-1 --delim ";"
    python csv_para_parquet.py dados.csv --tudo-texto      # se a detecção de tipos falhar
    python csv_para_parquet.py dados.csv --materializar    # copia os dados para dentro do .duckdb

Requisitos: Python 3.11+  e  pip install "duckdb>=2.0"
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import unicodedata
from pathlib import Path

try:
    import duckdb
except ImportError:
    sys.exit("DuckDB não instalado. Rode:  pip install duckdb")

# Tudo o que o script gera vai para cá (Parquet, banco .duckdb, temporários).
PASTA_PADRAO = Path(r"D:\analise_duckdb")


def nome_tabela(arquivo: Path) -> str:
    """'Relatório Vendas-2024.csv' -> 'relatorio_vendas_2024'."""
    base = unicodedata.normalize("NFKD", arquivo.stem).encode("ascii", "ignore").decode()
    base = re.sub(r"[^0-9a-zA-Z]+", "_", base).strip("_").lower() or "tabela"
    return f"t_{base}" if base[0].isdigit() else base


def sql_str(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def tamanho(bytes_: int) -> str:
    for unidade in ("B", "KB", "MB", "GB"):
        if bytes_ < 1024:
            return f"{bytes_:.1f} {unidade}"
        bytes_ /= 1024
    return f"{bytes_:.1f} TB"


def listar_csvs(entradas: list[str]) -> list[Path]:
    arquivos: list[Path] = []
    for e in entradas:
        p = Path(e).expanduser().resolve()
        if p.is_dir():
            arquivos += sorted(x for x in p.rglob("*") if x.suffix.lower() in (".csv", ".txt", ".tsv"))
        elif p.is_file():
            arquivos.append(p)
        else:
            print(f"[aviso] não encontrado: {p}")
    return arquivos


def opcoes_leitura(args) -> str:
    opts = [
        "header = true",
        "sample_size = -1" if args.amostra_total else "sample_size = 100000",
        "max_line_size = 100000000",  # linhas longas (JSON embutido etc.)
        f"encoding = {sql_str(args.encoding)}",
        "normalize_names = true",     # nomes de coluna sem espaço/acento
    ]
    if args.delim:
        opts.append(f"delim = {sql_str(args.delim)}")
    if args.tudo_texto:
        opts.append("all_varchar = true")
    if args.ignorar_erros:
        opts += ["ignore_errors = true", "store_rejects = true"]
    return ", ".join(opts)


def converter(con, csv: Path, pasta_saida: Path, args) -> None:
    tabela = nome_tabela(csv)
    parquet = pasta_saida / f"{tabela}.parquet"
    print(f"\n=== {csv.name}  ({tamanho(csv.stat().st_size)})")
    print(f"    -> {parquet}")

    if parquet.exists() and not args.sobrescrever:
        print("    Parquet já existe; pulando conversão (use --sobrescrever para refazer).")
    else:
        t0 = time.time()
        leitura = f"read_csv({sql_str(str(csv))}, {opcoes_leitura(args)})"
        con.execute(f"""
            COPY (SELECT * FROM {leitura})
            TO {sql_str(str(parquet))}
            (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 122880)
        """)
        print(f"    Convertido em {time.time() - t0:.1f}s  ({tamanho(parquet.stat().st_size)})")
        if args.ignorar_erros:
            rej = con.execute("SELECT count(*) FROM reject_errors").fetchone()[0]
            if rej:
                print(f"    [aviso] {rej} linhas rejeitadas. Exemplo:")
                for linha in con.execute("SELECT line, error_message FROM reject_errors LIMIT 3").fetchall():
                    print(f"       linha {linha[0]}: {linha[1][:150]}")

    # Registra no banco DuckDB
    origem = f"read_parquet({sql_str(str(parquet))})"
    con.execute(f'DROP VIEW IF EXISTS "{tabela}"')
    con.execute(f'DROP TABLE IF EXISTS "{tabela}"')
    if args.materializar:
        con.execute(f'CREATE TABLE "{tabela}" AS SELECT * FROM {origem}')
        tipo = "TABELA"
    else:
        con.execute(f'CREATE VIEW "{tabela}" AS SELECT * FROM {origem}')
        tipo = "VIEW"

    linhas = con.execute(f'SELECT count(*) FROM "{tabela}"').fetchone()[0]
    print(f"    {tipo} \"{tabela}\": {linhas:,} linhas".replace(",", "."))
    print("    Colunas:")
    for nome, tipo_col, *_ in con.execute(f'DESCRIBE "{tabela}"').fetchall():
        print(f"      - {nome}: {tipo_col}")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # evita erro de acento no console do Windows
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="CSV -> Parquet + banco DuckDB para análise/DBeaver")
    ap.add_argument("entradas", nargs="+", help="arquivos CSV ou pastas com CSVs")
    ap.add_argument("--saida", help=f"pasta de trabalho (padrão: {PASTA_PADRAO})")
    ap.add_argument("--banco", help="arquivo .duckdb (padrão: <pasta de trabalho>\\analise.duckdb)")
    ap.add_argument("--delim", help="separador (padrão: detecta sozinho). Ex: ';'  ','  '|'  '\\t'")
    ap.add_argument("--encoding", default="utf-8", help="utf-8 (padrão), latin-1 ou utf-16")
    ap.add_argument("--tudo-texto", action="store_true", help="lê todas as colunas como texto (VARCHAR)")
    ap.add_argument("--amostra-total", action="store_true", help="detecta tipos lendo o arquivo inteiro (mais lento, mais seguro)")
    ap.add_argument("--ignorar-erros", action="store_true", help="pula linhas malformadas e mostra quais foram")
    ap.add_argument("--materializar", action="store_true", help="copia os dados para dentro do .duckdb (em vez de VIEW sobre o Parquet)")
    ap.add_argument("--sobrescrever", action="store_true", help="refaz o Parquet mesmo se já existir")
    ap.add_argument("--memoria", default="4GB", help="limite de RAM do DuckDB (padrão 4GB)")
    args = ap.parse_args()

    if args.delim == "\\t":
        args.delim = "\t"

    csvs = listar_csvs(args.entradas)
    if not csvs:
        sys.exit("Nenhum CSV encontrado.")

    if args.saida:
        pasta_base = Path(args.saida).resolve()
    elif Path(PASTA_PADRAO.anchor).exists():
        pasta_base = PASTA_PADRAO
    else:
        pasta_base = Path.home() / PASTA_PADRAO.name
        print(f"[aviso] Unidade {PASTA_PADRAO.drive} não existe nesta máquina; usando {pasta_base}")
    pasta_saida = pasta_base / "parquet"
    pasta_saida.mkdir(parents=True, exist_ok=True)
    banco = Path(args.banco).resolve() if args.banco else pasta_base / "analise.duckdb"
    print(f"Pasta de trabalho: {pasta_base}")

    try:
        con = duckdb.connect(str(banco))
    except duckdb.IOException as e:
        sys.exit(f"Não consegui abrir {banco}. Está aberto no DBeaver? Desconecte lá e rode de novo.\n{e}")

    con.execute(f"SET memory_limit = {sql_str(args.memoria)}")
    con.execute(f"SET temp_directory = {sql_str(str(pasta_base / '.tmp_duckdb'))}")
    con.execute("SET preserve_insertion_order = false")  # menos memória em arquivos grandes

    falhas = []
    for csv in csvs:
        try:
            converter(con, csv, pasta_saida, args)
        except duckdb.Error as e:
            falhas.append(csv.name)
            print(f"    [ERRO] {e}".splitlines()[0][:500])
            print("    Dicas: --delim ';'  |  --encoding latin-1  |  --tudo-texto  |  --ignorar-erros")

    con.close()
    print(f"\nBanco DuckDB: {banco}")
    print("No DBeaver: Nova conexão > DuckDB > Path = o arquivo acima.")
    if falhas:
        print(f"Falharam: {', '.join(falhas)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
