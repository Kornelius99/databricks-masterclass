"""Lab 6 helpers.
- OffsetAPI: an API paged with ?offset=, newest-first, while new rows keep arriving (the classic drift bug)
- KeysetAPI: same data, paged with ?after=<last id> (keyset/cursor): stable under inserts
- resolve(): a MODEL of Azure private-endpoint DNS (CNAME to privatelink zone; private zone answers only if linked)"""
class OffsetAPI:
    def __init__(self, n): self.rows = [f"P{i:07d}" for i in range(n, 0, -1)]   # newest first
    def insert_new(self, k):
        top = int(self.rows[0][1:]); self.rows = [f"P{top + i:07d}" for i in range(k, 0, -1)] + self.rows
    def page(self, offset, size): return self.rows[offset:offset + size]

class KeysetAPI(OffsetAPI):
    def page_after(self, after, size):          # ordered by id ascending; WHERE id > after
        asc = sorted(self.rows); i = 0 if after is None else asc.index(after) + 1
        return asc[i:i + size]

def resolve(name, public_dns, private_zones, linked_vnets, caller_vnet):
    """Returns (ip, path). public_dns: name -> CNAME or IP. private_zones: zone -> {name: ip}. linked_vnets: zone -> set(vnet)."""
    path, cur = [name], name
    while cur in public_dns and not public_dns[cur][0].isdigit():
        cur = public_dns[cur]; path.append(cur)
        zone = cur.split(".", 1)[1]
        if zone in private_zones and caller_vnet in linked_vnets.get(zone, set()) and cur in private_zones[zone]:
            ip = private_zones[zone][cur]; path.append(ip); return ip, path
    ip = public_dns.get(cur, "NXDOMAIN"); path.append(ip); return ip, path
