import csv

fieldnames = [
    "measurement_scenario",
    "scope_type",
    "reported_rss_mb",
    "budget_target_mb",
    "budget_utilization_pct",
    "root_cause_and_conditions",
    "reconciliation_verdict"
]

rows = [
    {
        "measurement_scenario": "Baseline Worker Idle Startup",
        "scope_type": "Single Process (FastAPI Worker)",
        "reported_rss_mb": "358.80",
        "budget_target_mb": "400.00",
        "budget_utilization_pct": "89.70%",
        "root_cause_and_conditions": "Clean FastAPI process initialized on Python 3.13 + PyTorch 2.6 CPU + timm + transformers. 0 models loaded in RAM.",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Worker After Full 51-Model & 20-Run Sweep",
        "scope_type": "Single Process (FastAPI Worker)",
        "reported_rss_mb": "933.15",
        "budget_target_mb": "3000.00",
        "budget_utilization_pct": "31.11%",
        "root_cause_and_conditions": "Accumulated Python heap, internal PyTorch caching allocator, and libc arena retention after executing 20 full inference iterations.",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Total Gari Process Tree (Worker + Cloudflared)",
        "scope_type": "Process Tree (FastAPI + Tunnel)",
        "reported_rss_mb": "985.45",
        "budget_target_mb": "3000.00",
        "budget_utilization_pct": "32.85%",
        "root_cause_and_conditions": "Sum of FastAPI AI Worker (933.15 MB) + cloudflared.exe subprocess (52.30 MB). No other Gari processes active.",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Single Model Profile Peak (Pear ConvNeXt)",
        "scope_type": "Single Process (FastAPI Worker)",
        "reported_rss_mb": "997.91",
        "budget_target_mb": "1200.00",
        "budget_utilization_pct": "83.16%",
        "root_cause_and_conditions": "Peak RSS during independent load and warmup of Pear disease model (ConvNeXt-Small architecture).",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Global Multi-Crop Model Inference (Model tong ViT-Base)",
        "scope_type": "Single Process (FastAPI Worker)",
        "reported_rss_mb": "1217.40",
        "budget_target_mb": "3000.00",
        "budget_utilization_pct": "40.58%",
        "root_cause_and_conditions": "Peak RSS during forward inference of 86M-parameter ViT-Base PlantVillage model (327.43 MB weights + patch embeddings + self-attention buffers).",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Single Diagnosis + GradCAM (Tomato)",
        "scope_type": "Single Process (FastAPI Worker)",
        "reported_rss_mb": "641.14",
        "budget_target_mb": "2000.00",
        "budget_utilization_pct": "32.06%",
        "root_cause_and_conditions": "Single-shot inference + Grad-CAM activation mapping on fresh worker with single ConvNeXt model loaded.",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Post-Unload RSS Artifact (Without del net)",
        "scope_type": "Benchmark Harness Artifact",
        "reported_rss_mb": "730.97",
        "budget_target_mb": "N/A",
        "budget_utilization_pct": "N/A",
        "root_cause_and_conditions": "Artifact caused by test harness holding 'net' reference in loop variable, preventing Python GC from freeing weights despite engine.unload_model() call.",
        "reconciliation_verdict": "EXPLAINED ARTIFACT"
    },
    {
        "measurement_scenario": "Post-Unload RSS Reconciled (With del net & gc.collect)",
        "scope_type": "Single Process (FastAPI Worker)",
        "reported_rss_mb": "519.68",
        "budget_target_mb": "800.00",
        "budget_utilization_pct": "64.96%",
        "root_cause_and_conditions": "True post-unload memory after explicitly dropping harness references and calling gc.collect(). Successfully reclaims 211.29 MB back to heap.",
        "reconciliation_verdict": "RECONCILED / PASS"
    },
    {
        "measurement_scenario": "Application Memory Admission Guard",
        "scope_type": "Software Gate (FastAPI Middleware)",
        "reported_rss_mb": "2600.00",
        "budget_target_mb": "3000.00",
        "budget_utilization_pct": "86.67%",
        "root_cause_and_conditions": "If worker RSS exceeds 2,600 MB, api_server rejects new requests with HTTP 503 and triggers emergency model unloading. Queue depth bounded to 3.",
        "reconciliation_verdict": "APPLICATION GUARD ONLY"
    },
    {
        "measurement_scenario": "OS-Level Memory Enforcement (Job Object / cgroups)",
        "scope_type": "Operating System Kernel Limit",
        "reported_rss_mb": "NONE",
        "budget_target_mb": "3000.00",
        "budget_utilization_pct": "0.00%",
        "root_cause_and_conditions": "No Windows Job Object limit or Linux cgroup hard ceiling is configured. Process relies entirely on internal application-level admission control.",
        "reconciliation_verdict": "NO OS HARD LIMIT"
    }
]

csv_file = "GARI_MEMORY_ACCOUNTING_RECONCILIATION.csv"
with open(csv_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print(f"Successfully generated {csv_file} with {len(rows)} entries.")
