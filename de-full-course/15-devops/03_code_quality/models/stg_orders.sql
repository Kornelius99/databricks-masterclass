select order_id,Customer_ID as customer_id, AMOUNT,status
FROM raw_orders o
where status!='TEST' and amount>0
