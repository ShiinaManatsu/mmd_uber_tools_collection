import bpy
import subprocess
import sys
import importlib


def ensure_pyperclip():
    try:
        import pyperclip  # Part of pyperclip
        return True
    except ImportError:
        python_exe = sys.executable
        try:
            subprocess.check_call([
                python_exe, "-m", "pip", "install", "pyperclip"
            ])
            importlib.invalidate_caches()
            import pyperclip
            return True
        except Exception as e:
            print("Failed to install pyperclip:", e)
            return False


def ensure_tqdm():
    try:
        import tqdm  # Part of tqdm
        return True
    except ImportError:
        python_exe = sys.executable
        try:
            subprocess.check_call([
                python_exe, "-m", "pip", "install", "tqdm"
            ])
            importlib.invalidate_caches()
            import tqdm
            return True
        except Exception as e:
            print("Failed to install tqdm:", e)
            return False


def ensure_modules():
    ensure_pyperclip()
    ensure_tqdm()
