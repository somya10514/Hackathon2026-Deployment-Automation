select order_id, store_id, amount from {{ ref('stg_orders_v2') }}
