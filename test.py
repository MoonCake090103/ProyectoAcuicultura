import customtkinter as ctk
from PIL import Image
import sys
import os

print("=" * 50)
print("🔧 VERIFICACIÓN DE LIBRERÍAS")
print("=" * 50)
print(f"✅ Python: {sys.version}")
print(f"✅ CustomTkinter: {ctk.__version__}")
print(f"✅ Pillow: {Image.__name__}")
print(f"✅ Carpeta actual: {os.getcwd()}")
print("=" * 50)
print("\n🎉 ¡Todo funciona correctamente!")