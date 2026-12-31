import subprocess
import sys
import os

def main():
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", "research/field_benchmark/tests", "-t", ".", "-p", "test_*.py", "-v"]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    
    os.makedirs("research/field_benchmark/reports", exist_ok=True)
    log_file = "research/field_benchmark/reports/test_execution_log.txt"
    with open(log_file, "w", encoding="utf-8") as f:
        f.write(res.stdout)
    
    print(f"Tests exit code: {res.returncode}")
    print(f"Log written to: {log_file}")
    if res.returncode != 0:
        print(res.stdout)
        sys.exit(res.returncode)

if __name__ == "__main__":
    main()
