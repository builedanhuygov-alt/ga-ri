with open('api_server.py', 'r', encoding='utf-8') as src:
    lines = src.readlines()

for i, line in enumerate(lines):
    if '@app.get("/predict")' in line or "@app.get('/predict')" in line:
        print(f"Line {i+1}:")
        for j in range(i, min(len(lines), i+30)):
            print(lines[j], end="")
