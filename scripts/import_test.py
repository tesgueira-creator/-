import pkgutil, sys, importlib
import os

sys.path.insert(0, os.getcwd())
errors = []
for root, dirs, files in os.walk("."):
    for f in files:
        if f.endswith(".py") and f != "__init__.py":
            path = os.path.join(root, f)
            module_name = os.path.relpath(path, ".").replace(os.sep, ".")[:-3]
            try:
                importlib.import_module(module_name)
                print(f"OK: {module_name}")
            except Exception as e:
                errors.append((module_name, str(e)))

print("\nIMPORT ERRORS:")
if not errors:
    print("None")
else:
    for m, e in errors:
        print(m, "->", e)
