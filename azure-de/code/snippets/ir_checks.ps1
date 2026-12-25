# 1 DNS: what does THIS machine resolve?  (private endpoint -> must be 10.x)
Resolve-DnsName sql-ops-01.corp.rideflow.local
Resolve-DnsName stlakerideflowprod.dfs.core.windows.net

# 2 TCP: is the port reachable from here?
Test-NetConnection sql-ops-01.corp.rideflow.local -Port 1433
Test-NetConnection stlakerideflowprod.dfs.core.windows.net -Port 443

# 3 TLS / proxy: can the IR reach Azure at all?
Invoke-WebRequest https://login.microsoftonline.com -UseBasicParsing | Select StatusCode

# IR's own diagnostics: Integration Runtime Configuration Manager -> Diagnostics -> Test connection
