# Python for Data (pandas) · Module 5: Cleaning messy data (nulls, text, dates, duplicates)
# The code from the video, in the order it is shown.

# ---- Meet the mess
raw = pd.read_csv("messy_customers.csv")
raw

# ---- Step 1: measure missing values
print(raw.isna().sum())
print()
print("N/A became:", raw.loc[9, "signup_date"])

# ---- Step 2: clean the text
df = raw.copy()
df["full_name"] = (df["full_name"].str.strip()
                   .str.replace(r"\s+", " ", regex=True)
                   .str.title())
df["email"] = df["email"].str.strip().str.lower()
df[["full_name", "email"]]

# ---- Step 3: standardise categories with a mapping
country_map = {"india": "India", "usa": "USA", "u.s.a": "USA",
               "uk": "UK", "united kingdom": "UK", "uae": "UAE",
               "china": "China", "germany": "Germany"}

key = df["country"].str.strip().str.lower()
df["country"] = key.map(country_map)

unmapped = key[df["country"].isna()].unique()
print("unmapped:", list(unmapped))
print(df["country"].value_counts())

# ---- Step 4: dates, the dangerous one
s = df["signup_date"]
guess = pd.to_datetime(s, format="mixed", dayfirst=True, errors="coerce")

print(pd.DataFrame({"raw": s, "guessed": guess.dt.date}).head(4))

# ---- Dates done right: explicit formats, in order
formats = ["%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"]
parsed = pd.Series(pd.NaT, index=s.index)
for fmt in formats:
    parsed = parsed.fillna(pd.to_datetime(s, format=fmt, errors="coerce"))

df["signup_date"] = parsed
bad = raw.loc[parsed.isna(), ["full_name", "signup_date"]]
print(df[["full_name", "signup_date"]].head(4)); print("\nUnparsed:\n", bad)

# ---- Step 5: validate and deduplicate
df["email_ok"] = df["email"].str.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$")
print("exact duplicate rows:", df.duplicated().sum())
print("duplicate emails:   ", df.duplicated(subset=["email"]).sum())

clean = (df[df["email_ok"] == True]
         .drop_duplicates(subset=["email"], keep="first")
         .drop(columns="email_ok"))
print(len(raw), "->", len(clean)); clean

# ---- Missing values: fill, flag or drop?
orders = pd.read_csv("orders.csv")

orders["channel_missing"] = orders["channel"].isna()
orders["channel"] = orders["channel"].fillna("unknown")

print(orders["channel"].value_counts())
print(orders["channel_missing"].sum(), "flagged")

# ---- The chained-assignment trap (pandas 3)
orders = pd.read_csv("orders.csv")

orders[orders["status"] == "pending"]["channel"] = "manual"    # does NOTHING
print("after chained:", (orders["channel"] == "manual").sum())

orders.loc[orders["status"] == "pending", "channel"] = "manual"   # correct
print("after .loc:   ", (orders["channel"] == "manual").sum())

