
SELECT 
	COUNT(*) AS 筆數,
	SUM(salary) AS 月薪總額,
	ROUND(AVG(salary)) AS 平均月薪,
	MAX(salary) AS 最高月薪,
	MIN(salary) AS 最低月薪
FROM staff;

SELECT 
	COUNT(*) AS 全部訂單,
	COUNT(customer_id) AS 有會員的訂單,
	COUNT(DISTINCT customer_id) AS 來消費過的會員人數
FROM orders

SELECT 
	title AS 職稱,
	COUNT(*) AS 人數,
	ROUND(AVG(salary)) AS 平均月薪
FROM staff
GROUP BY title
ORDER BY 平均月薪 DESC;

SELECT 
	s.name AS 門市,
	COUNT(DISTINCT o.order_id ) AS 訂單數,
	SUM(i.quantity * i.unit_price ) AS 營業額
FROM orders o
	JOIN stores s ON o.store_id = s.store_id 
	JOIN order_items i ON o.order_id = i.order_id
WHERE o.status = '已完成'
GROUP BY s.name
ORDER BY 營業額;

SELECT
    TO_CHAR(o.order_date, 'YYYY-MM') AS 月份,
    SUM(i.quantity * i.unit_price)   AS 營業額
FROM orders o
JOIN order_items i ON o.order_id = i.order_id
WHERE o.status = '已完成'
GROUP BY TO_CHAR(o.order_date, 'YYYY-MM')
ORDER BY 月份;

SELECT 
	p."name" AS 商品,
	SUM(i.quantity) AS 銷量
FROM order_items i
	JOIN products p ON i.product_id  = p.product_id 
	JOIN orders o ON  i.order_id  = o.order_id
WHERE o.status = '已完成'
GROUP BY p.name
HAVING SUM(i.quantity) > 60
ORDER BY 銷量 DESC;


-- 請連線 supabase 請幫我尋找，連續三個月以上都來消費的顧客，請使用資料表 customers,order_items,orders。
-- 請給我 sql 的語法，不用給我結果。並且說明
WITH monthly_customer_orders AS (
	-- 1. 整理每位會員在各月份的有效消費紀錄（以月為單位去重複）
	SELECT
		c.customer_id,
		c.name,
		c.phone,
		DATE_TRUNC('month', o.order_date)::date AS consume_month,
		COUNT(DISTINCT o.order_id) AS order_count,
		SUM(oi.quantity * oi.unit_price) AS monthly_amount
	FROM customers c
	INNER JOIN orders o
		ON c.customer_id = o.customer_id
	INNER JOIN order_items oi
		ON o.order_id = oi.order_id
	WHERE o.status = '已完成'
	GROUP BY
		c.customer_id,
		c.name,
		c.phone,
		DATE_TRUNC('month', o.order_date)::date
),
grouped_months AS (
	-- 2. 使用「月份減去列號個月份」找出連續區間（Gaps and Islands）
	SELECT
		customer_id,
		name,
		phone,
		consume_month,
		order_count,
		monthly_amount,
		(
			consume_month
			- (ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY consume_month) * INTERVAL '1 month')
		)::date AS streak_group
	FROM monthly_customer_orders
),
streaks AS (
	-- 3. 計算每段連續消費的月數，篩選出連續 3 個月以上的區間
	SELECT
		customer_id,
		name,
		phone,
		MIN(consume_month) AS streak_start_month,
		MAX(consume_month) AS streak_end_month,
		COUNT(*) AS consecutive_months,
		SUM(order_count) AS total_orders,
		SUM(monthly_amount) AS total_amount
	FROM grouped_months
	GROUP BY
		customer_id,
		name,
		phone,
		streak_group
	HAVING COUNT(*) >= 3
)
-- 4. 彙總輸出符合條件的顧客（避免同一位顧客有多段連續紀錄時重複出現）
SELECT
	customer_id,
	name,
	phone,
	MAX(consecutive_months) AS max_consecutive_months,
	SUM(total_orders) AS qualifying_orders,
	SUM(total_amount) AS qualifying_amount
FROM streaks
GROUP BY
	customer_id,
	name,
	phone
ORDER BY
	max_consecutive_months DESC,
	customer_id;


SELECT
    1 * INTERVAL '1 month' AS a,
    2 * INTERVAL '1 month' AS b,
    3 * INTERVAL '1 month' AS c,
    4 * INTERVAL '1 month' AS d;


SELECT
    PG_TYPEOF(1),
    PG_TYPEOF(INTERVAL '1 month'),
    PG_TYPEOF(1 * INTERVAL '1 month');
