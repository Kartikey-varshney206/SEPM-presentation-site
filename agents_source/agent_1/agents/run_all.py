"""Run the demo of every agent."""
import subprocess, sys, pathlib
root = pathlib.Path(__file__).parent
for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "agent.py").exists()):
    print(f"\n===== {d.name} =====", flush=True)
    subprocess.run([sys.executable, str(d / "agent.py")], check=False)
