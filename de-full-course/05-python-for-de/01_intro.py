# Python for Data Engineering · Python for data engineering: what you need, what we'll build, the setup
# The code from the video, in the order it is shown.

# ---- The landing folder
from pathlib import Path
land = Path("landing")
for p in sorted(land.iterdir()):
    print(f"{p.name:<24} {p.stat().st_size:>6,} bytes")

