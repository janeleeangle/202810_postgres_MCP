-- 耗材庫存主檔（單表設計，未正規化）
CREATE TABLE IF NOT EXISTS "耗材庫存" (
    "品號"       VARCHAR(20)  PRIMARY KEY,                                           -- 唯一值，禁止重複與空值
    "品名"       VARCHAR(100) NOT NULL CHECK (TRIM("品名") <> ''),                    -- 必填，禁止空字串
    "規格"       VARCHAR(100),                                                       -- 允許 NULL（如白板筆無規格）
    "類別"       VARCHAR(20)  NOT NULL CHECK ("類別" IN (
                     '紙張', '碳粉墨水', '文具', '清潔用品'
                 )),                                                                 -- 限定既有 4 種類別
    "單位"       VARCHAR(10)  NOT NULL CHECK (TRIM("單位") <> ''),                    -- 必填
    "單價"       INTEGER      NOT NULL CHECK ("單價" >= 0),                          -- 不可為負數（若有小數需求可改 NUMERIC(10, 2)）
    "現有庫存"   INTEGER      NOT NULL DEFAULT 0 CHECK ("現有庫存" >= 0),            -- 允許 0，禁止負數
    "安全庫存"   INTEGER      NOT NULL DEFAULT 0 CHECK ("安全庫存" >= 0),            -- 禁止負數
    "存放位置"   VARCHAR(100) NOT NULL CHECK (TRIM("存放位置") <> ''),                -- 必填
    "最後盤點日" DATE                                                                -- 允許 NULL（如膠帶、酒精尚未盤點）
);

COMMENT ON TABLE "耗材庫存" IS '總務耗材庫存表（未正規化單表）';