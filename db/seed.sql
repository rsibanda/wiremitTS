-- Sample data (fictional people, example.com emails, fake phone numbers).
--
-- Transfer dates are relative to now() so the queries in queries.sql
-- ("older than 1 hour", "this month") always return something on demo day.
-- Fees follow the rule: 3% of amount, minimum 2.00. Total = amount + fee.

INSERT INTO customers (id, full_name, email, created_at) VALUES
    (1, 'Tendai Moyo',       'tendai.moyo@example.com',       now() - INTERVAL '90 days'),
    (2, 'Rutendo Chikwanha', 'rutendo.chikwanha@example.com', now() - INTERVAL '60 days'),
    (3, 'Farai Ncube',       'farai.ncube@example.com',       now() - INTERVAL '45 days'),
    (4, 'Nyasha Dube',       'nyasha.dube@example.com',       now() - INTERVAL '2 days');  -- has never sent a transfer

INSERT INTO recipients (id, customer_id, full_name, phone_number) VALUES
    (1, 1, 'Chipo Moyo',        '+263770000001'),
    (2, 1, 'Tatenda Moyo',      '+263770000002'),
    (3, 2, 'Kudzai Chikwanha',  '+263770000003'),
    (4, 3, 'Blessing Ncube',    '+263770000004'),
    (5, 3, 'Tafadzwa Sithole',  '+263770000005');

INSERT INTO transfers (id, customer_id, recipient_id, amount, fee, total, status, created_at, updated_at) VALUES
    -- PENDING and older than 1 hour (query a)
    ( 1, 1, 1,  100.00,  3.00,  103.00, 'PENDING',   now() - INTERVAL '3 hours',    now() - INTERVAL '3 hours'),
    ( 2, 2, 3,   50.00,  2.00,   52.00, 'PENDING',   now() - INTERVAL '2 hours',    now() - INTERVAL '2 hours'),
    ( 3, 3, 5,  250.00,  7.50,  257.50, 'PENDING',   now() - INTERVAL '26 hours',   now() - INTERVAL '26 hours'),
    -- PENDING but recent: must NOT appear in query a
    ( 4, 1, 2,   66.67,  2.00,   68.67, 'PENDING',   now() - INTERVAL '10 minutes', now() - INTERVAL '10 minutes'),
    -- Settled / ended transfers
    ( 5, 1, 1, 1000.00, 30.00, 1030.00, 'PAID',      now() - INTERVAL '5 hours',    now() - INTERVAL '4 hours'),
    ( 6, 1, 2,   10.00,  2.00,   12.00, 'PAID',      now() - INTERVAL '40 days',    now() - INTERVAL '40 days'),
    ( 7, 2, 3,  500.00, 15.00,  515.00, 'PAID',      now() - INTERVAL '6 hours',    now() - INTERVAL '5 hours'),
    ( 8, 2, 3,  120.00,  3.60,  123.60, 'FAILED',    now() - INTERVAL '8 hours',    now() - INTERVAL '7 hours'),
    ( 9, 3, 4,  300.00,  9.00,  309.00, 'PAID',      now() - INTERVAL '35 days',    now() - INTERVAL '35 days'),
    (10, 3, 4,   75.00,  2.25,   77.25, 'CANCELLED', now() - INTERVAL '4 hours',    now() - INTERVAL '3 hours'),
    (11, 3, 5,  800.00, 24.00,  824.00, 'PAID',      now() - INTERVAL '30 minutes', now() - INTERVAL '20 minutes'),
    (12, 2, 3,   45.50,  2.00,   47.50, 'CANCELLED', now() - INTERVAL '50 days',    now() - INTERVAL '50 days');

-- Ids were given explicitly above, so move each identity sequence past them.
-- Otherwise the first INSERT from the API would try id 1 and fail.
SELECT setval(pg_get_serial_sequence('customers',  'id'), (SELECT max(id) FROM customers));
SELECT setval(pg_get_serial_sequence('recipients', 'id'), (SELECT max(id) FROM recipients));
SELECT setval(pg_get_serial_sequence('transfers',  'id'), (SELECT max(id) FROM transfers));
