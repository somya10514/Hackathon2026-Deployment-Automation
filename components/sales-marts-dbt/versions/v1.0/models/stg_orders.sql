select order_id, store_id, amount from {{ source('raw', 'orders') }}
