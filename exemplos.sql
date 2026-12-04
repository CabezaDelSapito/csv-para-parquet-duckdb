-- Consultas de exemplo (DuckDB)
-- Rode no DBeaver conectado ao D:\analise_duckdb\analise.duckdb.
--
-- Troque "minha_tabela" pelo nome da tabela gerada (o script mostra o nome ao final:
-- é o nome do CSV em minúsculas, sem acentos e com "_" no lugar de espaços).
-- Os nomes de coluna abaixo (categoria, codigo, itens...) também são ilustrativos.

-- 1) Listar as tabelas do banco
SHOW TABLES;

-- 2) Estrutura e estatísticas de cada coluna (pode demorar em colunas de texto grandes)
DESCRIBE minha_tabela;
SUMMARIZE minha_tabela;

-- 3) Contagem por categoria
SELECT categoria, count(*) AS qtd
FROM minha_tabela
GROUP BY ALL ORDER BY qtd DESC;

-- 4) Abrir uma coluna com lista JSON (uma linha por elemento)
--    Exemplo de conteúdo da coluna "itens":
--    [{"id": 1, "tipo": "A", "tags": [{"nome": "x"}]}, {"id": 2, "tipo": "B", "tags": []}]
--
--    Use unnest() no SELECT dentro de um WITH, como abaixo.
--    A forma "FROM tabela, unnest(...)" funciona mas pode ser centenas de vezes mais lenta.
WITH it AS (
    SELECT id, unnest(from_json(itens, '["JSON"]')) AS item
    FROM minha_tabela
)
SELECT
    id,
    item->>'id'   AS item_id,
    item->>'tipo' AS tipo
FROM it
LIMIT 100;

-- 5) Lista JSON dentro de outra lista JSON
WITH it AS (
    SELECT id, unnest(from_json(itens, '["JSON"]')) AS item
    FROM minha_tabela
),
tg AS (
    SELECT id, unnest(from_json(item->'tags', '["JSON"]')) AS tag
    FROM it
)
SELECT tag->>'nome' AS tag, count(*) AS qtd
FROM tg
GROUP BY ALL ORDER BY qtd DESC;

-- 6) Buscar um registro específico
SELECT * FROM minha_tabela
WHERE codigo = 'ABC-123';

-- 7) Juntar duas tabelas com a mesma estrutura
SELECT 'origem_1' AS origem, * FROM minha_tabela
UNION ALL
SELECT 'origem_2', * FROM outra_tabela;

-- 8) Exportar um resultado para CSV (abre no Excel)
COPY (
    SELECT categoria, count(*) AS qtd
    FROM minha_tabela GROUP BY ALL
) TO 'D:/analise_duckdb/resultado.csv' (HEADER, DELIMITER ';');

-- 9) Consultar arquivos Parquet direto, sem estarem registrados no banco
SELECT count(*) FROM 'D:/analise_duckdb/parquet/*.parquet';
