import sys
import os

# Ensure project root is on sys.path for imports
project_root = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, project_root)

# Setup module aliases for backward compatibility
import setup_paths  # noqa: F401, E402
