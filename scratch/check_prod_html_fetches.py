import urllib.request
import re

url = "https://gari-team.vercel.app/frontend2/predict.html"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode("utf-8", errors="replace")

print("HTML length:", len(html))
matches = re.findall(r"fetch\(['\"]([^'\"]+)['\"]", html)
print(f"Total fetches in prod predict.html: {len(matches)}")
for m in sorted(set(matches)):
    print(" ", m)
