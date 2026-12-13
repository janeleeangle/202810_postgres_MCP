INSERT INTO 員工主檔 (工號, 姓名, 部門, 職稱)
VALUES ('E01', '陳小華', '業務發展部', '資深業務代表')
ON CONFLICT (工號) DO NOTHING;