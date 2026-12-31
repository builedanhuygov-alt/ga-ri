from pathlib import Path

html_path = Path("frontend2/predict.html")
content = html_path.read_text(encoding="utf-8")

# 1. Update the crop select HTML
old_crop_html = """                            <!-- Manual Crop Selector (Shown when Manual Mode is active) -->
                            <div class="form-group" id="manualCropGroup" style="display:none;">
                                <label class="form-label" for="cropSelect" style="font-weight:700;">Chọn cây trồng (7 loại cây ưu tiên)</label>
                                <select class="select" id="cropSelect">
                                    <option value="coffee">Cà phê (Coffee) — Có mô hình bệnh</option>
                                    <option value="pepper">Hồ tiêu (Black Pepper) — Có mô hình bệnh</option>
                                    <option value="rice">Lúa (Rice) — Có mô hình bệnh</option>
                                    <option value="durian">Sầu riêng (Durian) — Mô hình bệnh chưa sẵn sàng</option>
                                    <option value="tomato">Cà chua (Tomato) — Có mô hình bệnh</option>
                                    <option value="chili">Ớt (Chili / Pepper Bell) — Có mô hình bệnh (Model tong)</option>
                                    <option value="maize">Ngô (Maize) — Có mô hình bệnh</option>
                                </select>
                                <div class="form-hint" id="cropHint">Kiểm định lá cây -> Chạy trực tiếp mô hình bệnh học chuyên biệt cho cây đã chọn.</div>
                            </div>"""

new_crop_html = """                            <!-- Canonical Crop Selector (Crop Scope Gate - Mandatory Confirmation) -->
                            <div class="form-group" id="manualCropGroup" style="display:block;">
                                <label class="form-label" for="cropSelect" style="font-weight:700;">Loài cây trồng mục tiêu (Bắt buộc xác nhận) <span style="color:#ef4444;">*</span></label>
                                <select class="select" id="cropSelect">
                                    <option value="">-- Vui lòng chọn loại cây trồng (Bắt buộc) --</option>
                                    <option value="coffee" selected>Cà phê (Coffee - Coffea) — Có mô hình chuyên biệt</option>
                                    <option value="black_pepper">Hồ tiêu (Black Pepper - Piper nigrum) — Có mô hình chuyên biệt</option>
                                    <option value="rice">Lúa (Rice - Oryza sativa) — Có mô hình chuyên biệt</option>
                                    <option value="tomato">Cà chua (Tomato - Solanum lycopersicum) — Có mô hình chuyên biệt</option>
                                    <option value="maize">Ngô (Maize - Zea mays) — Có mô hình chuyên biệt</option>
                                    <option value="bell_pepper">Ớt chuông (Bell Pepper - Capsicum annuum) — Có mô hình (2 lớp)</option>
                                    <option value="durian">Sầu riêng (Durian - Durio zibethinus) — Chưa có mô hình bệnh</option>
                                    <option value="chili">Ớt cay / ớt chỉ thiên (Chili - Capsicum frutescens) — Chưa có mô hình bệnh</option>
                                </select>
                                <div class="form-hint" id="cropHint">Hệ thống áp dụng Crop Scope Gate: Chạy mô hình bệnh học chuyên biệt tương ứng để bảo vệ ranh giới bệnh lý.</div>
                            </div>"""

if old_crop_html in content:
    content = content.replace(old_crop_html, new_crop_html, 1)
    print("Crop selector HTML replaced successfully!")
else:
    print("Warning: old_crop_html target not found.")

# 2. Prevent auto buttons from hiding the crop selector
content = content.replace("manualCropGroup.style.display = 'none';", "manualCropGroup.style.display = 'block';")

# 3. Update JavaScript form submission to enforce crop selection
old_fd_crop = """            const activeMode = overrideCrop ? 'manual' : currentDiagnosisMode;
            fd.append('mode', activeMode);

            if (activeMode === 'manual') {
                const cropVal = overrideCrop || document.getElementById('cropSelect').value;
                if (cropVal) fd.append('crop', cropVal);
            }"""

new_fd_crop = """            const cropVal = overrideCrop || document.getElementById('cropSelect')?.value;
            if (!cropVal) {
                toast('Vui lòng chọn loại cây trồng trước khi chẩn đoán để đảm bảo định tuyến an toàn.', 'warning');
                btn.disabled = false;
                btn.innerHTML = 'Bắt đầu chẩn đoán AI';
                hideAllResults();
                return;
            }
            fd.append('crop', cropVal);
            fd.append('mode', 'canonical_specialist');"""

if old_fd_crop in content:
    content = content.replace(old_fd_crop, new_fd_crop, 1)
    print("JavaScript crop validation replaced successfully!")
else:
    print("Warning: old_fd_crop target not found.")

html_path.write_text(content, encoding="utf-8")
print("SUCCESS: frontend2/predict.html patched successfully!")
