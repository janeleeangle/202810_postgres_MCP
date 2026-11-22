SELECT
    (SELECT COUNT(*) FROM stores)      AS 門市,
    (SELECT COUNT(*) FROM products)    AS 商品,
    (SELECT COUNT(*) FROM customers)   AS 會員,
    (SELECT COUNT(*) FROM orders)      AS 訂單,
    (SELECT COUNT(*) FROM order_items) AS 明細;


select * from stores

insert into stores (name, address, region, phone)
values ('台北松山店','台北市信義區忠孝東路五段','北部','02-2720-1111');


INSERT INTO stores (name, address, region, phone)
VALUES
    ('台北車站店1', '台北市中正區忠孝西路一段', '北部', '02-2311-2222'),
    ('新竹巨城店1', '新竹市東區中央路',         '北部', '03-535-3333'),
    ('台中逢甲店1', '台中市西屯區逢甲路',       '中部', '04-2451-4444');


INSERT INTO stores (name, address, region, phone)
values ('台北松山店1','台北市信義區忠孝東路五段','北部','02-2720-1111')
returning store_id, name;

INSERT INTO stores (name, address, region, phone)
VALUES ('台南西門店', '台南市中西區西門路一段', '南部', '06-213-0005')
RETURNING store_id, name;


INSERT INTO stores (store_id,name, address, region, phone)
values (1, '重複id','台北市信義區忠孝東路五段','北部','02-2720-1111');



select
    COUNT(*)            AS 員工數,
    SUM(salary)         AS 月薪總額,
    ROUND(AVG(salary))  AS 平均月薪,
    MAX(salary)         AS 最高月薪,
    MIN(salary)         AS 最低月薪
FROM staff;