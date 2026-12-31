import os
import secrets
import subprocess
import sys
from pathlib import Path

def main():
    root_dir = Path(__file__).resolve().parent.parent
    env_local_path = root_dir / ".env.local"
    
    if not env_local_path.exists():
        print("ERROR: .env.local does not exist.")
        sys.exit(1)
        
    env_content = env_local_path.read_text(encoding="utf-8")
    existing_keys = [
        line.split("=", 1)[0].strip()
        for line in env_content.splitlines()
        if "=" in line and not line.strip().startswith("#")
    ]
    
    if "GARI_GATEWAY_SECRET" in existing_keys:
        print("ERROR: GARI_GATEWAY_SECRET already exists in .env.local. Aborting to avoid overwrite.")
        sys.exit(1)
        
    # Generate 32 bytes (64 hex characters) CSPRNG secret
    secret = secrets.token_hex(32)
    assert len(secret) == 64, "Secret length must be 64 hex chars (32 bytes)"
    
    # Append to .env.local
    separator = "\n" if not env_content.endswith("\n") else ""
    env_local_path.write_text(
        env_content + f"{separator}GARI_GATEWAY_SECRET={secret}\n",
        encoding="utf-8"
    )
    print("SUCCESS: GARI_GATEWAY_SECRET appended to .env.local")
    
    # Configure on Vercel Preview
    vercel_cmd = "vercel.cmd" if sys.platform == "win32" else "vercel"
    res = subprocess.run(
        [
            vercel_cmd,
            "env",
            "add",
            "GARI_GATEWAY_SECRET",
            "--environment",
            "preview",
            "--sensitive",
            "--value",
            secret,
            "--yes"
        ],
        cwd=str(root_dir),
        capture_output=True,
        text=True,
        shell=(sys.platform == "win32")
    )
    
    if res.returncode != 0:
        print("ERROR configuring Vercel Preview secret:")
        # Sanitize any output to prevent secret leak
        err_msg = res.stderr.replace(secret, "[REDACTED]")
        print(err_msg)
        sys.exit(res.returncode)
        
    print("SUCCESS: Vercel Preview secret configured successfully.")

if __name__ == "__main__":
    main()
