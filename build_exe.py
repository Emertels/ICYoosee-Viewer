import os
import sys
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON_EXE = sys.executable
ICON_SRC = os.path.join(BASE_DIR, "app_icon.ico")

# v2.2.0: Optimized fast-startup build
# - upx=False avoids Windows Defender scanning delays on launch (~15-25s saved!)
# - Dropped unused onvif/zeep/wsdl bloat (replaced by zero-dependency FastOnvifClient)
# - Excluded heavy unused stdlib/third-party modules
cmd = [
    PYTHON_EXE,
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--windowed",
    "--noupx",
    "--onedir",
    "--name=ICYoosee Viewer",
    f"--icon={ICON_SRC}",
    f"--add-data={ICON_SRC};.",
    "--hidden-import=PyQt6.QtMultimedia",
    "--hidden-import=PyQt6.QtCore",
    "--hidden-import=PyQt6.QtGui",
    "--hidden-import=PyQt6.QtWidgets",
    "--hidden-import=cv2",
    "--hidden-import=numpy",
    "--hidden-import=av",
    "--hidden-import=audio_manager",
    "--hidden-import=camera_manager",
    "--hidden-import=video_worker",
    "--hidden-import=gamepad_worker",
    "--hidden-import=main_window",
    "--hidden-import=yoosee_panel",
    "--hidden-import=sd_playback_panel",
    "--hidden-import=i18n",
    "--collect-all=av",
    "--exclude-module=onvif",
    "--exclude-module=zeep",
    "--exclude-module=lxml",
    "--exclude-module=tkinter",
    "--exclude-module=matplotlib",
    "--exclude-module=scipy",
    "--exclude-module=PIL",
    "--exclude-module=unittest",
    "--exclude-module=pydoc",
    "--exclude-module=doctest",
    "--exclude-module=pytest",
    "--exclude-module=IPython",
    "--exclude-module=lib2to3",
    os.path.join(BASE_DIR, "app.py"),
]

print("Running optimized PyInstaller build (ICYoosee Viewer v2.2.0)...")
res = subprocess.run(cmd, cwd=BASE_DIR)
print(f"Build exited with code: {res.returncode}")
sys.exit(res.returncode)
