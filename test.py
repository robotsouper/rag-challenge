import requests, json

resp = requests.post("http://127.0.0.1:5000/ask", json={"prompt":"What does Eluvio do?"})
print(json.dumps(resp.json(), indent=2))