BEGIN; -- 開啟交易
-- 1. 如果已存在舊表則先刪除
DROP TABLE IF EXISTS consumable_inventory;
-- 2. 建立耗材庫存表 (DDL)
CREATE TABLE consumable_inventory (
    item_code            VARCHAR(20)     PRIMARY KEY,                    -- 品號 (主鍵，防重複)
    item_name            VARCHAR(100)    NOT NULL,                       -- 品名 (不可為空)
    specification        VARCHAR(100),                                   -- 規格
    category             VARCHAR(50)     NOT NULL,                       -- 類別 (自由輸入，無 CHECK)
    unit                 VARCHAR(10)     NOT NULL,                       -- 單位
    unit_price           NUMERIC(10, 2)  NOT NULL DEFAULT 0 CHECK (unit_price >= 0),       -- 單價 (防負數)
    current_stock        INTEGER         NOT NULL DEFAULT 0 CHECK (current_stock >= 0),    -- 現有庫存 (防負數)
    safety_stock         INTEGER         NOT NULL DEFAULT 0 CHECK (safety_stock >= 0),     -- 安全庫存 (防負數)
    storage_location     VARCHAR(100)    NOT NULL CHECK (storage_location = TRIM(storage_location) AND TRIM(storage_location) <> ''), -- 存放位置 (前後不可有空白且去空白不可為空)
    last_inventory_date  DATE                                            -- 最後盤點日
);
-- 3. 欄位註解
COMMENT ON TABLE  consumable_inventory                      IS '總務耗材庫存表';
COMMENT ON COLUMN consumable_inventory.item_code            IS '品號 (主鍵)';
COMMENT ON COLUMN consumable_inventory.item_name            IS '品名';
COMMENT ON COLUMN consumable_inventory.specification        IS '規格';
COMMENT ON COLUMN consumable_inventory.category             IS '類別';
COMMENT ON COLUMN consumable_inventory.unit                 IS '計量單位';
COMMENT ON COLUMN consumable_inventory.unit_price           IS '單價 (不可為負數)';
COMMENT ON COLUMN consumable_inventory.current_stock        IS '現有庫存量 (不可為負數)';
COMMENT ON COLUMN consumable_inventory.safety_stock         IS '安全庫存水位 (不可為負數)';
COMMENT ON COLUMN consumable_inventory.storage_location     IS '存放庫房與櫃位編號 (不可為 NULL、去空白不可為空)';
COMMENT ON COLUMN consumable_inventory.last_inventory_date  IS '最後盤點日期 (YYYY-MM-DD)';

COMMIT; -- 提交交易