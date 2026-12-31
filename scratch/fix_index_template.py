with open('frontend2/index.html', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if 'el.textContent = `' in line and 'lượt' in line:
        lines[i] = "                    if (el) el.textContent = `${used} / ${max} lượt`;\n"
    elif 'fill.style.width = `' in line and '%' in line:
        lines[i] = "                    if (fill) fill.style.width = `${Math.min(100, Math.round((used / max) * 100))}%`;\n"
    elif 'notice.textContent = `' in line and 'Sử dụng 1 lượt' in line:
        lines[i] = "                    if (notice) notice.textContent = `Sử dụng 1 lượt chẩn đoán (còn ${rem} lượt hôm nay)`;\n"

with open('frontend2/index.html', 'w', encoding='utf-8', newline='') as f:
    f.writelines(lines)

print("FIXED INDEX TEMPLATE STRINGS")
