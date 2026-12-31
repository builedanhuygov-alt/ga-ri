import urllib.request
import ssl

ctx = ssl.create_default_context()
url = "https://anthropology-resources-nsw-bibliographic.trycloudflare.com/health"

print("Testing tunnel URL:", url)
try:
    req = urllib.request.Request(url, headers={"User-Agent": "Probe/1.0"})
    with urllib.request.urlopen(req, context=ctx, timeout=5) as resp:
        print("Status:", resp.status)
        print("Body:", resp.read()[:200])
except Exception as e:
    print("Error connecting to tunnel:", e)
