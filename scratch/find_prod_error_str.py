import urllib.request

url = "https://gari-team.vercel.app/frontend2/predict.html"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode("utf-8", errors="replace")

target = "Máy chủ phản hồi nội dung không hợp lệ hoặc đang bảo trì."
print("Target string in prod html?", target in html)

# Let's find surrounding code if present
idx = html.find(target)
if idx != -1:
    print("Found at index:", idx)
    print(html[idx-300:idx+300])
else:
    # search for bảo trì
    for line in html.splitlines():
        if "bảo trì" in line or "không hợp lệ" in line:
            print("Line:", line[:120])
