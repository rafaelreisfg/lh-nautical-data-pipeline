-- QUESTÃO 4 - ANÁLISE DE CLIENTES: MAPEANDO OS CLIENTES DE ELITE

-- CONSULTA 1: Ranking dos 10 Clientes de Elite
-- Critério: diversidade de >= 13 categorias distintas, ordenados pelo maior ticket médio.
-- Nota: Separa-se a agregação de pedidos (metricas_pedido) dos itens (diversidade_cliente)
-- para evitar "fan-out" (multiplicação indevida do total do pedido pelo número de itens).
WITH metricas_pedido AS (
    SELECT
        customer_id,
        SUM(total)                       AS faturamento_total,
        COUNT(order_number)              AS frequencia,
        SUM(total) / COUNT(order_number) AS ticket_medio
    FROM orders
    -- Nota de negócio: se a regra exigir apenas pedidos concluídos, descomente abaixo:
    -- WHERE status IN ('paid', 'confirmed')
    GROUP BY customer_id
),
diversidade_cliente AS (
    SELECT
        o.customer_id,
        COUNT(DISTINCT p.category_id) AS diversidade_categorias
    FROM orders o
    JOIN order_items oi      ON oi.order_id = o.id
    JOIN product_variants pv ON oi.product_variant_id = pv.id
    JOIN products p          ON pv.product_id = p.id
    GROUP BY o.customer_id
)
SELECT
    m.customer_id,
    ROUND(m.ticket_medio, 2) AS ticket_medio,
    d.diversidade_categorias
FROM metricas_pedido m
JOIN diversidade_cliente d ON m.customer_id = d.customer_id
WHERE d.diversidade_categorias >= 13
ORDER BY m.ticket_medio DESC, m.customer_id ASC
LIMIT 10;


-- CONSULTA 2: Categoria campeã em volume entre os 10 Clientes de Elite
-- Melhoria: Reutiliza as CTEs dinamicamente em vez de fixar IDs manualmente no IN (...),
-- garantindo que a consulta continue válida caso novos pedidos entrem no banco.
WITH metricas_pedido AS (
    SELECT
        customer_id,
        SUM(total) / COUNT(order_number) AS ticket_medio
    FROM orders
    GROUP BY customer_id
),
diversidade_cliente AS (
    SELECT
        o.customer_id,
        COUNT(DISTINCT p.category_id) AS diversidade_categorias
    FROM orders o
    JOIN order_items oi      ON oi.order_id = o.id
    JOIN product_variants pv ON oi.product_variant_id = pv.id
    JOIN products p          ON pv.product_id = p.id
    GROUP BY o.customer_id
),
top_10_elite AS (
    SELECT m.customer_id
    FROM metricas_pedido m
    JOIN diversidade_cliente d ON m.customer_id = d.customer_id
    WHERE d.diversidade_categorias >= 13
    ORDER BY m.ticket_medio DESC, m.customer_id ASC
    LIMIT 10
)
SELECT
    p.category_id,
    SUM(oi.quantity) AS total_itens_comprados
FROM orders o
JOIN top_10_elite t      ON o.customer_id = t.customer_id
JOIN order_items oi      ON oi.order_id = o.id
JOIN product_variants pv ON oi.product_variant_id = pv.id
JOIN products p          ON pv.product_id = p.id
GROUP BY p.category_id
ORDER BY total_itens_comprados DESC
LIMIT 1;