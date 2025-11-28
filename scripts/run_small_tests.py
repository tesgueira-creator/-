import subprocess
import sys
import os

scripts = [
    "scripts/test_small_related.py",
    "scripts/test_small_duplicate.py",
    "scripts/test_small_summarizer.py",
]

for s in scripts:
    print("\n=== Running", s, "===")
    try:
        result = subprocess.run(
            [sys.executable, s],
            cwd=os.path.dirname(os.path.dirname(__file__)),
            timeout=30,
        )
        code = result.returncode
    except subprocess.TimeoutExpired:
        print(f"Script {s} timed out after 30 seconds")
        sys.exit(124)
    if code != 0:
        print(f"Script {s} failed with exit code {code}")
        sys.exit(code)

print("\nAll small tests passed.")
