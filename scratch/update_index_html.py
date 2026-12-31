import re

with open('frontend2/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

start_marker = "            <!-- Page Body: Mobile-First Redesigned Home Dashboard -->"
end_marker = "            </main>"

new_body = """            <!-- Page Body: GARI 3.0 Modular Dashboard -->
            <main class="content-body gari3-body-wrap" style="padding: 20px 24px;">
                <div class="gari3-dashboard-grid">
                    
                    <!-- LEFT COLUMN (~68% width) -->
                    <div class="gari3-main-col">
                        <!-- Card 1: VIP 7-DAY CAMPAIGN BANNER (THPT Nguyễn Hồng Đạo) -->
                        <div id="gariVoucherBannerContainer" class="gari-motion-enter stagger-1"></div>

                        <!-- Card 2: 4 KPI STAT METRIC CARDS -->
                        <div class="gari3-kpi-grid gari-motion-enter stagger-2" id="gariKpiGrid">
                            <!-- KPI 1: Lượt chẩn đoán hôm nay -->
                            <div class="gari3-kpi-card gari-interactive-card">
                                <div class="gari3-kpi-header">
                                    <div class="gari3-kpi-icon">
                                        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/></svg>
                                    </div>
                                    <span class="gari3-kpi-label">Lượt chẩn đoán hôm nay</span>
                                </div>
                                <div class="gari3-kpi-body">
                                    <div class="gari3-kpi-value" id="kpiQuotaValue">0 / 5 lượt</div>
                                </div>
                                <div class="gari3-kpi-decor">
                                    <div class="gari3-kpi-decor-fill" id="kpiQuotaFill" style="width: 20%;"></div>
                                </div>
                            </div>

                            <!-- KPI 2: Tổng lượt chẩn đoán -->
                            <div class="gari3-kpi-card gari-interactive-card">
                                <div class="gari3-kpi-header">
                                    <div class="gari3-kpi-icon">
                                        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2"><path d="m12 2 10 5-10 5-10-5 10-5Z"/><path d="m2 12 10 5 10-5"/><path d="m2 17 10 5 10-5"/></svg>
                                    </div>
                                    <span class="gari3-kpi-label">Tổng lượt chẩn đoán</span>
                                </div>
                                <div class="gari3-kpi-body">
                                    <div class="gari3-kpi-value">28 lượt</div>
                                    <span class="gari3-kpi-badge">↗ +12%</span>
                                </div>
                            </div>

                            <!-- KPI 3: Cây trồng theo dõi -->
                            <div class="gari3-kpi-card gari-interactive-card">
                                <div class="gari3-kpi-header">
                                    <div class="gari3-kpi-icon">
                                        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22v-7"/><path d="M17 8a5 5 0 0 0-10 0c0 7 5 9 5 9s5-2 5-9Z"/></svg>
                                    </div>
                                    <span class="gari3-kpi-label">Cây trồng theo dõi</span>
                                </div>
                                <div class="gari3-kpi-body">
                                    <div class="gari3-kpi-value">7 loại</div>
                                    <span style="font-size:14px; opacity:0.85;">🌱🌱🌱</span>
                                </div>
                            </div>

                            <!-- KPI 4: Trạng thái dịch vụ AI -->
                            <div class="gari3-kpi-card gari-interactive-card">
                                <div class="gari3-kpi-header">
                                    <div class="gari3-kpi-icon">
                                        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                                    </div>
                                    <span class="gari3-kpi-label">Trạng thái dịch vụ AI</span>
                                </div>
                                <div class="gari3-kpi-body">
                                    <div class="gari3-kpi-value" style="font-size: 14px; color: #059669; display: flex; align-items: center; gap: 6px;">
                                        <span style="width: 8px; height: 8px; border-radius: 50%; background: #10b981; display: inline-block;"></span>
                                        <span id="kpiAiStatusText">Hoạt động ổn định</span>
                                    </div>
                                </div>
                                <svg class="gari3-kpi-wave" viewBox="0 0 100 20" preserveAspectRatio="none"><path d="M0 10 Q25 20 50 10 T100 10 L100 20 L0 20 Z" fill="#10b981"/></svg>
                            </div>
                        </div>

                        <!-- Card 3: AI DIAGNOSIS WORKSPACE CENTERPIECE -->
                        <div class="gari3-workspace-card gari-interactive-card gari-motion-enter stagger-3" id="aiDiagnosisWorkspace">
                            <div class="gari3-workspace-header">
                                <div class="gari3-workspace-title-wrap">
                                    <div class="gari3-workspace-sparkle">
                                        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.5"><path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/></svg>
                                    </div>
                                    <h2 class="gari3-workspace-title">Chẩn đoán bệnh cây bằng AI</h2>
                                </div>
                                <button type="button" class="gari3-btn-process-guide gari-btn-motion" id="btnProcessGuide">
                                    <span>▷</span> <span>Quy trình phân tích</span>
                                </button>
                            </div>

                            <div class="gari3-workspace-grid">
                                <!-- Sub-col 1: Dropzone -->
                                <div class="gari3-dropzone-box" id="dashboardDropzone" role="button" tabindex="0">
                                    <input type="file" id="dashboardFileInput" accept="image/jpeg,image/png,image/webp" style="display:none;">
                                    
                                    <!-- Corner Botanical Leaf Watermarks -->
                                    <svg class="gari3-corner-leaf top-left gari-leaf-floating" viewBox="0 0 100 100" fill="none" stroke="#10b981" stroke-width="2"><path d="M10 90 C 20 40, 60 20, 90 10 C 60 50, 40 70, 10 90 Z"/><path d="M10 90 L 90 10"/></svg>
                                    <svg class="gari3-corner-leaf bottom-right gari-leaf-floating" viewBox="0 0 100 100" fill="none" stroke="#10b981" stroke-width="2"><path d="M90 10 C 80 60, 40 80, 10 90 C 40 50, 60 30, 90 10 Z"/><path d="M90 10 L 10 90"/></svg>

                                    <!-- Empty State View -->
                                    <div id="dropzoneEmptyView" style="display:flex; flex-direction:column; align-items:center;">
                                        <div class="gari3-upload-cloud-icon">
                                            <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M12 12v9"/><path d="m16 16-4-4-4 4"/></svg>
                                        </div>
                                        <div class="gari3-dropzone-title">Kéo thả ảnh lá cây vào đây</div>
                                        <div class="gari3-dropzone-sub">hoặc nhấn để chọn ảnh từ thiết bị</div>
                                        <div class="gari3-dropzone-formats">Hỗ trợ: JPG, PNG, WEBP (≤ 10MB)</div>
                                        <div class="gari3-dropzone-actions">
                                            <button type="button" class="gari3-btn-dropzone-action secondary gari-btn-motion" id="btnActionBrowse">
                                                <span>🖼 Chọn ảnh</span>
                                            </button>
                                            <button type="button" class="gari3-btn-dropzone-action primary gari-btn-motion" id="btnActionCapture">
                                                <span>📷 Chụp ảnh</span>
                                            </button>
                                        </div>
                                    </div>

                                    <!-- Selected Image Preview State -->
                                    <div id="dropzonePreviewView" style="display:none; width: 100%; position: relative;">
                                        <div class="preview-img-container" style="position:relative; max-height:220px; overflow:hidden; border-radius:12px; display:flex; justify-content:center; background:#000;">
                                            <img id="previewImgElement" src="" alt="Xem trước ảnh chẩn đoán" style="max-height:220px; width:auto; max-width:100%; object-fit:contain; border-radius:12px;">
                                            <div class="gari-scan-laser-beam" id="diagScanBeam"></div>
                                            <button type="button" class="btn-remove-preview" id="btnRemovePreview" title="Hủy ảnh" style="position:absolute; top:8px; right:8px; background:rgba(0,0,0,0.65); color:#fff; border:none; width:28px; height:28px; border-radius:50%; cursor:pointer; font-size:14px; display:flex; align-items:center; justify-content:center;">✕</button>
                                        </div>
                                    </div>
                                </div>

                                <!-- Sub-col 2: Options Panel & Action -->
                                <div class="gari3-options-panel">
                                    <div>
                                        <div class="gari3-options-title">
                                            <span>⚙</span> <span>Tùy chọn phân tích</span>
                                        </div>
                                        
                                        <div class="gari3-form-group" style="margin-top: 14px;">
                                            <label class="gari3-form-label" for="selectCropType">
                                                <span>🌿</span> <span>Cây trồng</span>
                                            </label>
                                            <select id="selectCropType" class="gari3-select">
                                                <option value="auto">🌿 Tự động nhận diện (khuyến dùng)</option>
                                                <option value="Coffee">☕ Cà phê (Coffee)</option>
                                                <option value="Pepper">🌶️ Hồ tiêu (Pepper)</option>
                                                <option value="Durian">🍈 Sầu riêng (Durian)</option>
                                                <option value="Rice">🌾 Lúa (Rice)</option>
                                                <option value="Tomato">🍅 Cà chua (Tomato)</option>
                                                <option value="Potato">🥔 Khoai tây (Potato)</option>
                                                <option value="Corn">🌽 Ngô (Corn)</option>
                                            </select>
                                        </div>

                                        <div class="gari3-form-group" style="margin-top: 12px;">
                                            <label class="gari3-form-label" for="selectModelMode">
                                                <span>👑</span> <span>Chế độ mô hình</span> <span title="Mô hình VIP tăng cường với giải thích sâu">ⓘ</span>
                                            </label>
                                            <select id="selectModelMode" class="gari3-select">
                                                <option value="vip">👑 GARI VIP (Trải nghiệm)</option>
                                                <option value="standard">Tiêu chuẩn (Miễn phí)</option>
                                            </select>
                                        </div>
                                    </div>

                                    <div>
                                        <button type="button" class="gari3-btn-start-diag gari-breathing-cta gari-btn-motion" id="btnExecuteDiagnose">
                                            <span>✦</span> <span>Bắt đầu chẩn đoán</span>
                                        </button>
                                        <div class="gari3-quota-notice" style="margin-top: 8px;">
                                            <span>🔄</span> <span>Sử dụng 1 lượt chẩn đoán (còn 5 lượt hôm nay)</span> <span title="Hạn mức làm mới mỗi ngày">ⓘ</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Card 4: QUICK DISCOVERY ROW -->
                        <div class="gari3-discovery-row gari-motion-enter stagger-4">
                            <div class="gari3-discovery-header">
                                <span>✨</span> <span>Khám phá nhanh</span>
                            </div>
                            <div class="gari3-discovery-grid">
                                <a href="/frontend2/agents.html" class="gari3-discovery-card gari-interactive-card">
                                    <div class="gari3-discovery-icon">💬</div>
                                    <div class="gari3-discovery-title">Trợ lý AI Gari</div>
                                    <div class="gari3-discovery-desc">Hỏi đáp kỹ thuật canh tác, phòng trừ sâu bệnh</div>
                                </a>
                                <a href="/frontend2/disease.html" class="gari3-discovery-card gari-interactive-card">
                                    <div class="gari3-discovery-icon">📖</div>
                                    <div class="gari3-discovery-title">Thư viện bệnh cây</div>
                                    <div class="gari3-discovery-desc">Tra cứu triệu chứng và biện pháp xử lý</div>
                                </a>
                                <a href="/frontend2/calendar.html" class="gari3-discovery-card gari-interactive-card">
                                    <div class="gari3-discovery-icon">📅</div>
                                    <div class="gari3-discovery-title">Lịch canh tác</div>
                                    <div class="gari3-discovery-desc">Lập kế hoạch chăm sóc theo từng giai đoạn</div>
                                </a>
                                <a href="/frontend2/support.html" class="gari3-discovery-card gari-interactive-card">
                                    <div class="gari3-discovery-icon">👥</div>
                                    <div class="gari3-discovery-title">Tư vấn chuyên gia</div>
                                    <div class="gari3-discovery-desc">Nhận hỗ trợ từ chuyên gia nông nghiệp</div>
                                </a>
                            </div>
                        </div>
                    </div>

                    <!-- RIGHT COLUMN (~32% width) -->
                    <div class="gari3-side-col">
                        <!-- Card 1: USER PROFILE & VIP CARD -->
                        <div class="gari3-profile-card gari-interactive-card gari-motion-enter stagger-2" id="gariProfileCard">
                            <svg class="gari3-profile-corner-leaf gari-leaf-floating" viewBox="0 0 100 100" fill="none" stroke="#10b981" stroke-width="2"><path d="M100 0 C 70 30, 40 60, 0 100 C 50 80, 80 50, 100 0 Z"/><path d="M100 0 L 0 100"/></svg>
                            <div class="gari3-profile-header">
                                <div class="gari3-profile-avatar" id="sideProfileAvatar">H</div>
                                <div class="gari3-profile-meta">
                                    <div class="gari3-profile-name" id="sideProfileName">Huy</div>
                                    <div class="gari3-profile-badge">
                                        <span>★</span> <span>VIP Trải nghiệm</span>
                                    </div>
                                </div>
                            </div>
                            <div class="gari3-profile-progress-wrap">
                                <div class="gari3-progress-row">
                                    <span>🕒 Còn 6 ngày</span>
                                </div>
                                <div class="gari3-progress-track">
                                    <div class="gari3-progress-bar gari-progress-fill-animated"></div>
                                </div>
                                <div class="gari3-progress-expiry">Hết hạn: 23/11/2026</div>
                            </div>
                        </div>

                        <!-- Card 2: RECENT DIAGNOSES -->
                        <div class="gari3-recent-card gari-interactive-card gari-motion-enter stagger-3">
                            <div class="gari3-card-header-row">
                                <h3 class="gari3-card-title">
                                    <span>📋</span> <span>Lịch sử chẩn đoán gần đây</span>
                                </h3>
                                <a href="/frontend2/predict.html" class="gari3-card-link">Xem tất cả →</a>
                            </div>
                            <div class="gari3-recent-list">
                                <a href="/frontend2/predict.html" class="gari3-recent-item">
                                    <div class="gari3-recent-thumb-info">
                                        <img src="/static/frontend2/images/farm_coffee.jpg" alt="Cà phê" class="gari3-recent-thumb">
                                        <div>
                                            <div class="gari3-recent-crop">Cà phê</div>
                                            <div class="gari3-recent-disease">Bệnh gỉ sắt</div>
                                        </div>
                                    </div>
                                    <div class="gari3-recent-meta">
                                        <span class="gari3-recent-score">92% ✔</span>
                                        <span class="gari3-recent-time">Hôm qua, 21:34</span>
                                    </div>
                                </a>
                                <a href="/frontend2/predict.html" class="gari3-recent-item">
                                    <div class="gari3-recent-thumb-info">
                                        <img src="/static/frontend2/images/farm_pepper.jpg" alt="Hồ tiêu" class="gari3-recent-thumb">
                                        <div>
                                            <div class="gari3-recent-crop">Hồ tiêu</div>
                                            <div class="gari3-recent-disease">Bệnh thán thư</div>
                                        </div>
                                    </div>
                                    <div class="gari3-recent-meta">
                                        <span class="gari3-recent-score">87% ✔</span>
                                        <span class="gari3-recent-time">14/11, 16:20</span>
                                    </div>
                                </a>
                                <a href="/frontend2/predict.html" class="gari3-recent-item">
                                    <div class="gari3-recent-thumb-info">
                                        <img src="/static/frontend2/images/botanical_leaf_sample.jpg" alt="Cà chua" class="gari3-recent-thumb">
                                        <div>
                                            <div class="gari3-recent-crop">Cà chua</div>
                                            <div class="gari3-recent-disease">Bệnh đốm lá</div>
                                        </div>
                                    </div>
                                    <div class="gari3-recent-meta">
                                        <span class="gari3-recent-score">89% ✔</span>
                                        <span class="gari3-recent-time">13/11, 10:15</span>
                                    </div>
                                </a>
                            </div>
                        </div>

                        <!-- Card 3: DISEASE DETECTION TREND (SPLINE AREA CHART) -->
                        <div class="gari3-trend-card gari-interactive-card gari-motion-enter stagger-4">
                            <div class="gari3-card-header-row">
                                <h3 class="gari3-card-title">
                                    <span>📊</span> <span>Xu hướng phát hiện bệnh</span>
                                </h3>
                                <select class="gari3-card-select-sm">
                                    <option value="7d">7 ngày qua ⌄</option>
                                    <option value="30d">30 ngày qua ⌄</option>
                                </select>
                            </div>
                            <div class="gari3-trend-chart-box">
                                <svg viewBox="0 0 320 135" width="100%" height="135" style="overflow:visible;">
                                    <defs>
                                        <linearGradient id="gariTrendGrad" x1="0" y1="0" x2="0" y2="1">
                                            <stop offset="0%" stop-color="#10b981" stop-opacity="0.38"/>
                                            <stop offset="100%" stop-color="#10b981" stop-opacity="0.02"/>
                                        </linearGradient>
                                    </defs>
                                    <!-- Horizontal Gridlines -->
                                    <line x1="25" y1="15" x2="310" y2="15" stroke="rgba(0,0,0,0.06)" stroke-dasharray="2 2"/>
                                    <text x="10" y="18" font-size="9" fill="#94a3b8">8</text>
                                    <line x1="25" y1="40" x2="310" y2="40" stroke="rgba(0,0,0,0.06)" stroke-dasharray="2 2"/>
                                    <text x="10" y="43" font-size="9" fill="#94a3b8">6</text>
                                    <line x1="25" y1="65" x2="310" y2="65" stroke="rgba(0,0,0,0.06)" stroke-dasharray="2 2"/>
                                    <text x="10" y="68" font-size="9" fill="#94a3b8">4</text>
                                    <line x1="25" y1="90" x2="310" y2="90" stroke="rgba(0,0,0,0.06)" stroke-dasharray="2 2"/>
                                    <text x="10" y="93" font-size="9" fill="#94a3b8">2</text>
                                    <line x1="25" y1="115" x2="310" y2="115" stroke="rgba(0,0,0,0.1)"/>
                                    <text x="10" y="118" font-size="9" fill="#94a3b8">0</text>

                                    <!-- Spline Area Fill -->
                                    <path class="gari-chart-area-fill" d="M 35 105 Q 75 75, 115 95 T 195 60 T 235 25 T 275 85 T 305 70 L 305 115 L 35 115 Z" fill="url(#gariTrendGrad)"/>

                                    <!-- Spline Path Stroke -->
                                    <path class="gari-chart-spline-path" d="M 35 105 Q 75 75, 115 95 T 195 60 T 235 25 T 275 85 T 305 70" fill="none" stroke="#10b981" stroke-width="2.5" stroke-linecap="round"/>

                                    <!-- Markers -->
                                    <circle cx="35" cy="105" r="3" fill="#10b981"/>
                                    <circle cx="80" cy="85" r="3" fill="#10b981"/>
                                    <circle cx="125" cy="98" r="3" fill="#10b981"/>
                                    <circle cx="170" cy="70" r="3" fill="#10b981"/>
                                    <!-- Peak point with pulse dot on 14/11 -->
                                    <circle class="gari-peak-pulse-dot" cx="235" cy="25" r="5" fill="#10b981" stroke="#ffffff" stroke-width="2"/>
                                    <circle cx="275" cy="85" r="3" fill="#10b981"/>
                                    <circle cx="305" cy="70" r="3" fill="#10b981"/>

                                    <!-- X Axis Dates -->
                                    <text x="25" y="130" font-size="8.5" fill="#94a3b8">10/11</text>
                                    <text x="70" y="130" font-size="8.5" fill="#94a3b8">11/11</text>
                                    <text x="115" y="130" font-size="8.5" fill="#94a3b8">12/11</text>
                                    <text x="160" y="130" font-size="8.5" fill="#94a3b8">13/11</text>
                                    <text x="225" y="130" font-size="8.5" fill="#059669" font-weight="700">14/11</text>
                                    <text x="265" y="130" font-size="8.5" fill="#94a3b8">15/11</text>
                                    <text x="295" y="130" font-size="8.5" fill="#94a3b8">16/11</text>
                                </svg>
                            </div>
                        </div>
                    </div>
                </div>"""

idx1 = content.find(start_marker)
idx2 = content.find(end_marker)

if idx1 != -1 and idx2 != -1:
    content = content[:idx1] + new_body + "\n" + content[idx2:]
    with open('frontend2/index.html', 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESS: frontend2/index.html updated successfully!")
else:
    print(f"FAILED: markers not found ({idx1}, {idx2})")
