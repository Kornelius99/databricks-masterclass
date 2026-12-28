# Data Engineering System Design · Module 3: Batch vs streaming, micro-batch, Lambda vs Kappa, event time, watermarks and exactly-once
# The code from the video, in the order it is shown.

# ---- Nine order events, as they arrive
print("order  event_time  arrived   late_by")
for oid, ev, arr, amt in sorted(EVENTS, key=lambda e: e[2]):
    print(f"{oid:<6} {ev:%H:%M:%S}    {arr:%H:%M:%S}  {(arr - ev).seconds // 60:>3} min")

# ---- 5-minute windows with a 10-minute watermark
WATERMARK = timedelta(minutes=10)
windows, seen, dropped, dupes = {}, set(), [], []
max_event = T0
for oid, ev, arr, amt in sorted(EVENTS, key=lambda e: e[2]):
    max_event = max(max_event, ev)
    if oid in seen:
        dupes.append(oid); continue                 # dedupe on a business key
    if ev < max_event - WATERMARK:
        dropped.append(oid); continue               # too late for the stream
    seen.add(oid)
    w = T0 + timedelta(minutes=(ev - T0).seconds // 60 // 5 * 5)
    windows[w] = windows.get(w, 0) + amt

for w, total in sorted(windows.items()):
    print(f"window {w:%H:%M}-{w + timedelta(minutes=5):%H:%M}  revenue {total}")
print("duplicates ignored:", dupes, "| too late for the stream:", dropped)

