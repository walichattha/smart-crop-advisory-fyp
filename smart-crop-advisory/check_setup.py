"""Run: python check_setup.py  -> confirms the environment is ready."""
import sys, importlib

print("Python:", sys.version.split()[0])
mods = ["pandas", "numpy", "sklearn", "xgboost", "shap", "fastapi", "uvicorn",
        "sqlalchemy", "matplotlib", "pyarrow", "requests"]
bad = []
for m in mods:
    try:
        mod = importlib.import_module(m)
        print(f"  OK   {m} {getattr(mod, '__version__', '')}")
    except Exception as e:
        bad.append(m)
        print(f"  FAIL {m}: {e}")
print("\nAll good." if not bad else f"\nMissing: {bad}. Run: pip install -r requirements.txt")
