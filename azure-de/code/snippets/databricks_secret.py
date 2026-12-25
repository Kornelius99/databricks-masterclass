# scope 'kv-rideflow' is backed by the Key Vault kv-rideflow-prod
api_key = dbutils.secrets.get(scope="kv-rideflow", key="payments-api-key")

print(api_key)          # -> [REDACTED]   Databricks masks secret values in output

resp = requests.get("https://payments.example.com/v1/payments?page=1",
                    headers={"Authorization": f"Bearer {api_key}"}, timeout=30)
