
select 
	name as "姓名", 
	region as "區域", 
	phone as "電話" 
from stores ;


select * from products;

select 
	name as "商品",
	price as "售價",
	cost as "成本",
	(price - cost) as "毛利"
from products;

select * from products;


SELECT COUNT(*) AS 筆數
FROM orders
WHERE order_date BETWEEN '2024-03-01' AND '2024-03-31'
  AND payment_method = '信用卡'
  AND status = '已完成';


SELECT order_id, payment_method
FROM orders
WHERE payment_method = 'LINE Pay' OR payment_method = '街口支付'
ORDER BY order_id
LIMIT 3;

