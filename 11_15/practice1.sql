CREATE TABLE stores (
    store_id SERIAL PRIMARY KEY,      -- 門市編號，自動產生
    name     VARCHAR(30)  NOT NULL,   -- 門市名稱，必填
    address  VARCHAR(100) NOT NULL,   -- 地址，必填
    region   VARCHAR(10)  NOT NULL,   -- 區域：北部、中部、南部
    phone    VARCHAR(20)              -- 電話，可以空白
);

CREATE TABLE IF NOT EXISTS public."商店" (
    "商店id"   SERIAL PRIMARY KEY,         -- 自動遞增編號 (1, 2, 3...)
    "門市名稱" VARCHAR(100) NOT NULL,      -- 門市名稱 (必填)
    "地址"     VARCHAR(255) NOT NULL,      -- 門市完整地址 (必填)
    "區域"     VARCHAR(50) NOT NULL,       -- 所屬區域 (必填，如：大安區、板橋區)
    "電話"     VARCHAR(20)                 -- 聯絡電話 (選填)
);


ALTER TABLE stores ADD COLUMN seat_count INT DEFAULT 0;

ALTER TABLE stores DROP COLUMN seat_count;

ALTER TABLE stores RENAME COLUMN phone TO tel;       -- 改欄位名稱

ALTER TABLE stores RENAME COLUMN tel TO phone;       -- 改回來，下一課要用

ALTER TABLE stores ALTER COLUMN name TYPE VARCHAR(50); -- 放寬長度

create table temp_notes (note text);

drop table if exists temp_notes ;




CREATE TABLE IF NOT EXISTS public.employees (
    employee_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 員工編號（自動產生、主鍵）
    name           VARCHAR(50)  NOT NULL,                        -- 姓名（必填）
    job_title      VARCHAR(50)  NOT NULL,                        -- 職稱（必填）
    hire_date      DATE         NOT NULL,                        -- 到職日（必填）
    monthly_salary INTEGER      NOT NULL CHECK (monthly_salary >= 0) -- 月薪（整數、必填、非負數）
);

drop table if exists public.employees ;

CREATE TABLE IF NOT EXISTS public.employees (
    employee_id     SERIAL PRIMARY KEY, -- 員工編號（自動產生、主鍵）
    name           VARCHAR(50)  NOT NULL,                        -- 姓名（必填）
    job_title      VARCHAR(50)  NOT NULL,                        -- 職稱（必填）
    hire_date      DATE         NOT NULL,                        -- 到職日（必填）
    monthly_salary INTEGER      NOT NULL CHECK (monthly_salary >= 0) -- 月薪（整數、必填、非負數）
);


CREATE TABLE sample_products (
    product_id SERIAL PRIMARY KEY,                     -- 身分證
    name       VARCHAR(50) NOT NULL UNIQUE,            -- 必填且不可重複
    price      NUMERIC(10, 2) NOT NULL CHECK (price >= 0), -- 售價不可為負
    cost       NUMERIC(10, 2) CHECK (cost >= 0),       -- 成本不可為負
    is_active  BOOLEAN NOT NULL DEFAULT true,          -- 沒填就是供應中
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP   -- 沒填就是現在時間
);

INSERT INTO sample_products (name, price, cost) VALUES ('經典拿鐵', 95, 35);


