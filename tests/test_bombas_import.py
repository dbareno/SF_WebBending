
import sys
import os

repo_path = r"C:\Users\smartapps\Documents\GitHub\SF_CurvadoBombas"
sys.path.append(repo_path)

try:
    from src.functions.analyzer import ContourAnalyzer
    print("SUCCESS: ContourAnalyzer imported correctly")
    analyzer = ContourAnalyzer()
    print("SUCCESS: ContourAnalyzer initialized")
except ImportError as e:
    print(f"FAILED: ImportError: {e}")
except Exception as e:
    print(f"FAILED: Unexpected error: {e}")
