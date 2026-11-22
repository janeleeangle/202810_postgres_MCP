-- =============================================================================
-- 費用報銷單資料庫匯入交易檔 (Transaction Script)
-- 目標資料庫：Supabase PostgreSQL
-- 包含：資料表建立 (CREATE TABLE)、欄位註釋 (COMMENT) 及 資料寫入 (INSERT)
-- =============================================================================

BEGIN;

-- 1. 建立費用報銷單資料表 (若不存在)
CREATE TABLE IF NOT EXISTS public.expense_claims (
    expense_no      VARCHAR(20) PRIMARY KEY,        -- 報銷單號
    apply_date      DATE NOT NULL,                  -- 申請日期
    employee_no     VARCHAR(20) NOT NULL,          -- 員工編號
    employee_name   VARCHAR(50) NOT NULL,          -- 員工姓名
    department_name VARCHAR(50) NOT NULL,          -- 部門名稱
    manager_name    VARCHAR(50) NOT NULL,          -- 主管姓名
    expense_category VARCHAR(50) NOT NULL,         -- 費用類別
    description     TEXT,                          -- 費用說明
    invoice_no      VARCHAR(50),                   -- 發票號碼
    amount          NUMERIC(10, 2) NOT NULL,       -- 報銷金額
    status          VARCHAR(20) NOT NULL,          -- 審核狀態
    created_at      TIMESTAMPTZ DEFAULT NOW()      -- 資料建立時間
);

-- 2. 設定資料表與欄位註解
COMMENT ON TABLE public.expense_claims IS '員工費用報銷單';
COMMENT ON COLUMN public.expense_claims.expense_no IS '報銷單號';
COMMENT ON COLUMN public.expense_claims.apply_date IS '申請日期';
COMMENT ON COLUMN public.expense_claims.employee_no IS '員工編號';
COMMENT ON COLUMN public.expense_claims.employee_name IS '員工姓名';
COMMENT ON COLUMN public.expense_claims.department_name IS '部門名稱';
COMMENT ON COLUMN public.expense_claims.manager_name IS '主管姓名';
COMMENT ON COLUMN public.expense_claims.expense_category IS '費用類別';
COMMENT ON COLUMN public.expense_claims.description IS '費用說明';
COMMENT ON COLUMN public.expense_claims.invoice_no IS '發票號碼';
COMMENT ON COLUMN public.expense_claims.amount IS '報銷金額';
COMMENT ON COLUMN public.expense_claims.status IS '審核狀態';
COMMENT ON COLUMN public.expense_claims.created_at IS '建立時間';

-- 3. 匯入資料 (使用 ON CONFLICT 避免重複匯入時發生主鍵衝突)
INSERT INTO public.expense_claims (
    expense_no,
    apply_date,
    employee_no,
    employee_name,
    department_name,
    manager_name,
    expense_category,
    description,
    invoice_no,
    amount,
    status
) VALUES
('EXP20240301', '2024-03-01', 'E01', '陳小華', '業務部', '張協理', '市區交通', '拜訪台北市內湖客戶計程車費', 'AB-98765431', 350.00, '已撥款'),
('EXP20240302', '2024-03-02', 'E01', '陳小華', '業務部', '張協理', '長途交通', '台中客戶提案高鐵來回票', 'AB-98765432', 1400.00, '已撥款'),
('EXP20240303', '2024-03-03', 'E02', '林志明', '技術部', '李副總', '雲端服務', 'AWS雲端伺服器月租扣款', 'CD-11223344', 3850.00, '已撥款'),
('EXP20240304', '2024-03-05', 'E03', '黃雅婷', '行銷部', '王經理', '廣告推廣', 'Meta臉書春季促銷廣告費', 'EF-55667788', 8500.00, '已撥款'),
('EXP20240305', '2024-03-08', 'E01', '陳小華', '業務部', '張協理', '商務餐敘', '與VIP簽約客戶工作便餐', 'AB-98765433', 1680.00, '已撥款'),
('EXP20240306', '2024-03-10', 'E04', '張大同', '人事部', '李副總', '辦公耗材', '採購員工報到文具與影印紙', 'GH-99887766', 1200.00, '已撥款'),
('EXP20240307', '2024-03-12', 'E02', '林志明', '技術部', '李副總', '軟體授權', 'JetBrains IDE 開發工具年費', 'CD-11223345', 4500.00, '已撥款'),
('EXP20240308', '2024-03-15', 'E03', '黃雅婷', '行銷部', '王經理', '市區交通', '台北國際烘焙展參展交通費', 'EF-55667789', 280.00, '已撥款'),
('EXP20240309', '2024-03-18', 'E05', '周美玲', '業務部', '張協理', '長途交通', '高雄分部業務巡訪高鐵票', 'JK-33445566', 2980.00, '待撥款'),
('EXP20240310', '2024-03-20', 'E05', '周美玲', '業務部', '張協理', '差旅住宿', '高雄出差商務飯店一晚', 'JK-33445567', 2200.00, '待撥款'),
('EXP20240311', '2024-03-22', 'E02', '林志明', '技術部', '李副總', '外部進修', 'PostgreSQL效能優化研討會報名費', 'CD-11223346', 3600.00, '已批准'),
('EXP20240312', '2024-03-25', 'E03', '黃雅婷', '行銷部', '王經理', '商務餐敘', '行銷外包攝影團隊結案餐敘', 'EF-55667790', 2500.00, '待審核'),
('EXP20240313', '2024-03-28', 'E01', '陳小華', '業務部', '張協理', '市區交通', '拜訪新竹科學園區廠商客運費', 'AB-98765434', 320.00, '待審核')
ON CONFLICT (expense_no) DO UPDATE SET
    apply_date       = EXCLUDED.apply_date,
    employee_no      = EXCLUDED.employee_no,
    employee_name    = EXCLUDED.employee_name,
    department_name  = EXCLUDED.department_name,
    manager_name     = EXCLUDED.manager_name,
    expense_category = EXCLUDED.expense_category,
    description      = EXCLUDED.description,
    invoice_no       = EXCLUDED.invoice_no,
    amount           = EXCLUDED.amount,
    status           = EXCLUDED.status;

COMMIT;
