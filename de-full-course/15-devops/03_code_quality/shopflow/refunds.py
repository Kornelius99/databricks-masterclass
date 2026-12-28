def refund_total(refunds):
    try:
        return sum(r["amount"] for r in refunds)
    except:
        return 0
