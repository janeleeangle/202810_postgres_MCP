SELECT
    0.1::FLOAT8  + 0.2::FLOAT8  AS 浮點數算的,
    0.1::NUMERIC + 0.2::NUMERIC AS 精確數算的;


SELECT '2024-02-30'::DATE;


CREATE TABLE gift_cards (
    card_no        VARCHAR(16) PRIMARY KEY,  -- 卡號不用計算，所以用文字
    balance        NUMERIC(10, 2),           -- 金額用 NUMERIC
    last_top_up_at TIMESTAMPTZ,              -- 日期加時間
    is_active      BOOLEAN                   -- 是或否
);

INSERT INTO gift_cards VALUES
    ('1234567890123456', 500.50, '2024-03-01 10:30:00+08', true);

SELECT card_no, balance, is_active FROM gift_cards;