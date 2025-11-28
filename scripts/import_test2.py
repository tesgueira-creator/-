modules = [
    "main",
    "storage",
    "web_server",
    "text_analyzer",
    "advanced_filters",
    "collections_manager",
    "trend_analysis",
    "browser_automation",
    "crawler",
    "auth",
    "notifications",
    "image_scraper",
]
import importlib, sys, os

sys.path.insert(0, os.getcwd())
errors = []
for m in modules:
    try:
        importlib.import_module(m)
        print("OK:", m)
    except Exception as e:
        errors.append((m, str(e)))

print("\nIMPORT ERRORS:")
if not errors:
    print("None")
else:
    for m, e in errors:
        print(m, "->", e)
