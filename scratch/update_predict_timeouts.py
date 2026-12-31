with open('frontend2/predict.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace login timeout 15000 -> 30000
content = content.replace(
    "reject(new Error('Yêu cầu đăng nhập quá thời gian chờ (15s). Vui lòng kiểm tra kết nối và thử lại.'));\r\n                            }, 15000);",
    "reject(new Error('Yêu cầu đăng nhập quá thời gian chờ (30s). Vui lòng kiểm tra kết nối và thử lại.'));\r\n                            }, 30000);"
).replace(
    "reject(new Error('Yêu cầu đăng nhập quá thời gian chờ (15s). Vui lòng kiểm tra kết nối và thử lại.'));\n                            }, 15000);",
    "reject(new Error('Yêu cầu đăng nhập quá thời gian chờ (30s). Vui lòng kiểm tra kết nối và thử lại.'));\n                            }, 30000);"
)

# Replace register timeout 15000 -> 35000 and improve double-submit & error message
old_reg = "setTimeout(() => reject(new Error('Yêu cầu tạo tài khoản quá thời gian chờ (15s). Vui lòng thử lại.')), 15000)"
new_reg = "setTimeout(() => reject(new Error('Yêu cầu tạo tài khoản vượt quá thời gian phản hồi (35s). Vui lòng thử đăng nhập hoặc kiểm tra kết nối.')), 35000)"
content = content.replace(old_reg, new_reg)

with open('frontend2/predict.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated predict.html!')
