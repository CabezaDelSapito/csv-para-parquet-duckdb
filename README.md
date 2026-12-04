# CSV → Parquet + DuckDB (com DBeaver)

Converte qualquer CSV (inclusive de vários GB) para Parquet e registra cada arquivo
como uma tabela num banco DuckDB (`analise.duckdb`), que pode ser aberto no DBeaver.

Desempenho de referência: um CSV de 1,2 GB com ~400 mil linhas (e uma coluna JSON grande)
virou um Parquet de ~115 MB em ~5 segundos.

## Requisitos

- **Python 3.11 ou mais novo** (testado no 3.14). É o mínimo exigido pelo DuckDB 2.x.
  Para conferir: `python --version`. Baixe em https://www.python.org/downloads/ e, na
  instalação, marque **"Add python.exe to PATH"**.
- **DuckDB 2.0 ou mais novo**: o banco gerado deve ser aberto por uma versão igual ou mais
  nova que a que o criou, por isso todos da equipe devem usar a mesma versão.

## Instalação (uma vez)

```powershell
pip install "duckdb>=2.0"
```

## Uso

```powershell
python csv_para_parquet.py "D:\dados\ARQUIVO.csv"
```

Ou arraste o(s) CSV(s) / uma pasta para cima do `converter.bat`.

Tudo o que o script gera fica em **`D:\analise_duckdb\`** na máquina de quem rodou
(a pasta é criada na primeira execução):

```
D:\analise_duckdb\
  analise.duckdb           <- banco com uma VIEW por CSV (é este que o DBeaver abre)
  parquet\
    arquivo.parquet        <- dados comprimidos (zstd)
  .tmp_duckdb\             <- temporário, só aparece em arquivos muito grandes
```

Cada CSV novo vira mais uma tabela no mesmo banco. Se a máquina não tiver unidade `D:`,
o script usa `%USERPROFILE%\analise_duckdb` e avisa. Para outro local, use `--saida`.

### Opções

| Opção | Para que serve |
|---|---|
| `--saida PASTA` | Outra pasta de trabalho no lugar de `D:\analise_duckdb` |
| `--banco ARQ.duckdb` | Nome/local do banco |
| `--delim ";"` | Força o separador (por padrão detecta sozinho) |
| `--encoding latin-1` | CSV exportado do Windows/Oracle com acentos quebrados |
| `--tudo-texto` | Lê tudo como texto — use se a detecção de tipos falhar |
| `--amostra-total` | Detecta tipos lendo o arquivo todo (mais lento, mais seguro) |
| `--ignorar-erros` | Pula linhas malformadas e mostra quais foram |
| `--materializar` | Copia os dados para dentro do `.duckdb` (banco autossuficiente, não depende dos .parquet) |
| `--sobrescrever` | Refaz o Parquet se já existir |
| `--memoria 8GB` | Limite de RAM (padrão 4GB) |

## Conectando no DBeaver

1. **Banco de Dados → Nova Conexão → DuckDB** (o DBeaver baixa o driver na primeira vez).
2. Em **Path**, selecione `D:\analise_duckdb\analise.duckdb`.
3. Concluir. As tabelas aparecem em `analise → main → Views`.
4. Abra um editor SQL e use as consultas de `exemplos.sql`.

Cuidados:

- **O DuckDB só permite um processo escrevendo no arquivo.** Para rodar o script de novo,
  desconecte o DBeaver antes. Se várias pessoas forem abrir o mesmo arquivo, marque
  **Read-only** nas configurações da conexão (Driver properties → `duckdb.read_only=true`).
- Sem `--materializar`, o banco guarda o **caminho absoluto** do `.parquet`. Se mover a pasta
  ou abrir de outra máquina, rode o script de novo apontando para o novo local
  (ou use `--materializar`).
- Num compartilhamento de rede, prefira copiar para o disco local: fica bem mais rápido.

## Coluna com JSON

Se uma coluna (ex.: `itens`) traz uma lista JSON como texto, o DuckDB abre isso direto:

```sql
WITH it AS (
    SELECT id, unnest(from_json(itens, '["JSON"]')) AS item
    FROM minha_tabela
)
SELECT id, item->>'id' AS item_id, item->>'tipo' AS tipo FROM it;
```

Deixe o `unnest()` no SELECT, como acima. Escrever `FROM tabela, unnest(...)` dá o mesmo
resultado, mas num arquivo de 1,2 GB levou 60 s contra 0,1 s.

Mais exemplos em [exemplos.sql](exemplos.sql).
