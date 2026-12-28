# Python for Data Engineering · Module 5: validating rows with pydantic, and quarantining bad rows with a reason
# The code from the video, in the order it is shown.

# ---- A schema as a class
from datetime import date
from pydantic import BaseModel, Field, field_validator

class Order(BaseModel):
    order_id: int
    order_date: date
    customer_id: str = Field(min_length=1)
    product_id: str
    quantity: int = Field(gt=0)
    unit_price: float = Field(ge=0)

    @field_validator("customer_id", mode="before")
    @classmethod
    def strip(cls, v): return v.strip() if isinstance(v, str) else v

Order(**rows[0])

# ---- A bad row explains itself
from pydantic import ValidationError
bad = next(r for r in rows if r["quantity"] == "-1")
try:
    Order(**bad)
except ValidationError as e:
    print(e.errors()[0]["loc"], e.errors()[0]["msg"])

# ---- Split good rows and quarantine
good, quarantine = [], []
for r in rows:
    try:
        good.append(Order(**r).model_dump())
    except ValidationError as e:
        err = e.errors()[0]
        quarantine.append({**r, "_reason": f"{err['loc'][0]}: {err['msg']}"})
print(len(rows), "rows:", len(good), "good,", len(quarantine), "quarantined")
for q in quarantine: print(q["_source_file"], q["order_id"], "|", q["_reason"])

