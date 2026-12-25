"""Azure Data Engineering course: setup check. Run after installing:  python setup_check.py
Checks every tool the course uses and prints OK / MISSING with the fix for your OS."""
import shutil, subprocess, sys, platform, importlib, re

OS = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
FIX = {
    "git":    {"windows": "winget install Git.Git", "macos": "brew install git", "linux": "sudo apt install git"},
    "java":   {"windows": "winget install Microsoft.OpenJDK.17", "macos": "brew install openjdk@17", "linux": "sudo apt install openjdk-17-jdk"},
    "node":   {"windows": "winget install OpenJS.NodeJS.LTS", "macos": "brew install node", "linux": "sudo apt install nodejs npm"},
    "azurite": {"windows": "npm install -g azurite", "macos": "npm install -g azurite", "linux": "sudo npm install -g azurite"},
    "az":     {"windows": "winget install Microsoft.AzureCLI", "macos": "brew install azure-cli", "linux": "curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash"},
    "pip":    {o: "pip install -r requirements.txt" for o in ("windows", "macos", "linux")},
}

def version(cmd, args=("--version",)):
    if not shutil.which(cmd): return None
    out = subprocess.run([cmd, *args], capture_output=True, text=True)
    text = out.stdout + out.stderr
    m = re.search(r'(\d+\.\d+(\.\d+)?)', "\n".join(l for l in text.splitlines() if "JAVA_TOOL_OPTIONS" not in l))
    return m.group(1) if m else "?"

def row(name, ok, detail, fix_key=None, required=True):
    tag = "OK     " if ok else ("MISSING" if required else "optional")
    print(f"  {tag} {name:27} {detail}" + ("" if ok or not fix_key else f"   -> {FIX[fix_key][OS]}"))
    return ok or not required

def main():
    print(f"Setup check on {platform.system()} ({OS}), Python {platform.python_version()}")
    ok = row("python >= 3.11", sys.version_info >= (3, 11), platform.python_version())
    for cmd, key, args, req in [("git", "git", ("--version",), True), ("java", "java", ("-version",), True),
                                ("node", "node", ("--version",), True), ("azurite", "azurite", ("--version",), True),
                                ("az", "az", ("version",), False)]:
        v = version(cmd, args); ok &= row(cmd, v is not None, v or "not found", key, req)
    for mod in ["pyspark", "delta", "duckdb", "azure.storage.blob", "azure.storage.filedatalake", "psycopg", "requests"]:
        try: m = importlib.import_module(mod); ok &= row(mod, True, getattr(m, "__version__", "installed"))
        except ImportError: ok &= row(mod, False, "not installed", "pip")
    print("\nAll required tools present." if ok else "\nFix the MISSING lines above, then run this again.")
    return ok

if __name__ == "__main__":
    sys.exit(0 if main() else 1)
