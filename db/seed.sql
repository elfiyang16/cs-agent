-- Synthetic demo order data.
-- Dates are relative to CURRENT_DATE so eval behavior is stable across runs.

INSERT INTO orders (order_id, status, item, price, purchased_at)
VALUES
    ('A101', 'Delivered',  'Wireless Keyboard', 50,  CURRENT_DATE - INTERVAL '10 days'),
    ('B202', 'In Transit', 'Gaming Mouse',      30,  CURRENT_DATE - INTERVAL '3 days'),
    ('C303', 'Preparing',  '27-inch Monitor',   250, CURRENT_DATE)
ON CONFLICT (order_id) DO NOTHING;
