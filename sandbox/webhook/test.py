import requests  
import json

WEBHOOK_URL = "https://webhooks.us.posthog.com/public/webhooks/019f93d3-cba5-0000-01a6-d8124125c438"

payload = {  
 "full_name": "Jane Smith",  
 "company_name": "Acme Corp",  
 "email": "jane@acme.com",  
 "phone_number": "+1 555 000 0000",  
 "message": "Hi, I would like to learn more about your services."  
}

response = requests.post(  
 WEBHOOK_URL,  
 headers={"Content-Type": "application/json"},  
 data=json.dumps(payload)  
)

print(f"Status code: {response.status_code}")  
print(f"Response: {response.text}")  