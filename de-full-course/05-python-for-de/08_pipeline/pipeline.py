def load(day: str, good: list[dict], bad: list[dict], db: str) -> None:
    con = duckdb.connect(db)
    con.execute("create table if not exists orders (order_id bigint, order_date date, customer_id varchar, product_id varchar, quantity int, unit_price double)")
    con.execute("create table if not exists quarantine (day varchar, order_id varchar, reason varchar)")
    con.execute("begin")
    con.execute("delete from orders where order_date = ?", [day])
    con.execute("delete from quarantine where day = ?", [day])
    con.executemany("insert into orders values (?, ?, ?, ?, ?, ?)", [list(o.values()) for o in good])
    con.executemany("insert into quarantine values (?, ?, ?)", [[day, b["order_id"], b["_reason"]] for b in bad])
    con.execute("commit"); con.close()

def run(day: str, cfg: dict = CONFIG) -> dict:
    rows = extract(day, cfg["landing"])
    good, bad = validate(rows)
    share = len(bad) / max(len(rows), 1)
    if share > cfg["max_bad_share"]:
        raise ValueError(f"{day}: {share:.0%} bad rows, above {cfg['max_bad_share']:.0%}; not loading")
    load(day, good, bad, cfg["db"])
    log.info("day=%s read=%d loaded=%d quarantined=%d", day, len(rows), len(good), len(bad))
    return {"day": day, "read": len(rows), "loaded": len(good), "quarantined": len(bad)}

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run(sys.argv[1])
