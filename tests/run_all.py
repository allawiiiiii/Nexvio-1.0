"""
Kör alla tester, vart och ett i en egen process med en egen tom databas.
Inga riktiga AI-anrop görs.

    docker compose exec backend python tests/run_all.py
"""

import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main() -> int:
    failed = []

    for path in sorted(glob.glob(os.path.join(HERE, "test_*.py"))):
        name = os.path.basename(path)
        result = subprocess.run(
            [sys.executable, "-W", "ignore", path],
            capture_output=True,
            text=True,
            timeout=300,
        )

        lines = result.stdout.splitlines()
        passed = sum(line.startswith("OK ") for line in lines)

        if result.returncode == 0:
            print(f"OK   {name}: {passed} kontroller")
            continue

        failed.append(name)
        print(f"FEL  {name}")

        for line in lines:
            if line.startswith("FEL "):
                print(f"     {line}")

        if result.stderr.strip():
            print("     " + result.stderr.strip().splitlines()[-1])

    print()
    print("Alla tester gick igenom." if not failed else f"{len(failed)} tester misslyckades.")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
