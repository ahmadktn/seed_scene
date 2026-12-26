"""Stub llama_cpp so tests run without the native library or model download."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
stub = types.ModuleType("llama_cpp")
stub.Llama = object
sys.modules.setdefault("llama_cpp", stub)
