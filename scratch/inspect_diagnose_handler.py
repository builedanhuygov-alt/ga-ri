with open("api_server.py", encoding="utf-8") as f:
    lines = f.readlines()

for i in range(4815, 4880):
    print(f"{i+1:4d}: {lines[i]}", end="")
