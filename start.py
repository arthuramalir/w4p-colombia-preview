"""Run with Python 3.12. Installs into a private environment on the first launch."""
from pathlib import Path
import os, subprocess, sys, venv, webbrowser, time, urllib.request, socket

def main():
    if sys.version_info[:2] != (3,12):
        raise RuntimeError("Please use Python 3.12 as described in README.txt.")
    root=Path(__file__).resolve().parent
    os.chdir(root)
    env=root/".venv"
    py=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    ready=env/"installed.txt"
    deps=Path("requirements.txt").read_bytes()
    if not py.exists() or not ready.exists() or ready.read_bytes()!=deps:
        print("Setting up Work4Progress for the first time. Internet access is required.",flush=True)
        venv.create(env,with_pip=True)
        subprocess.run([str(py),"-m","pip","install","-r","requirements.txt"],check=True)
        ready.write_bytes(deps)
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port=s.getsockname()[1]
    url=f"http://127.0.0.1:{port}"
    print("Open",url,"in your browser. Press Ctrl+C here to stop.",flush=True)
    proc=subprocess.Popen([str(py),"-m","streamlit","run","streamlit_app.py","--server.address","127.0.0.1",
                           "--server.port",str(port),"--server.headless","true","--browser.gatherUsageStats","false"])
    try:
        for _ in range(100):
            if proc.poll() is not None: break
            try:
                with urllib.request.urlopen(url+"/_stcore/health",timeout=1) as response:
                    if response.status==200:
                        webbrowser.open(url)
                        break
            except OSError: time.sleep(.25)
        if proc.wait()!=0: raise RuntimeError("Streamlit stopped. See the error above.")
    finally:
        if proc.poll() is None:proc.terminate()

if __name__=="__main__":
    try: main()
    except KeyboardInterrupt: pass
    except Exception as exc:
        print("Startup failed.",exc)
        if sys.stdin and sys.stdin.isatty():input("Press Enter to close.")
        sys.exit(1)
