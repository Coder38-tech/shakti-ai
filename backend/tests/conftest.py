import os
import sys

# Add the root directory to the python path so `app` can be imported in tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
