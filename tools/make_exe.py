"""Build release/ZothLibrarySetup.exe, a one-file installer (Windows). Needs: pip install pyinstaller"""
import os, shutil, subprocess, sys, tempfile, zipfile
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
WORK, APP = os.path.join("build", "exe"), os.path.join("build", "exe", "app", "Zoth Library")
SED = """[Version]
Class=IEXPRESS
SEDVersion=3
[Options]
PackagePurpose=InstallApp
ShowInstallProgramWindow=1
HideExtractAnimation=0
UseLongFileName=1
InsideCompressed=0
CAB_FixedSize=0
CAB_ResvCodeSigning=0
RebootMode=N
InstallPrompt=
DisplayLicense=
FinishMessage=
TargetName={target}
FriendlyName=Zoth Library Setup
AppLaunched=powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File setup.ps1
PostInstallCmd=<None>
AdminQuietInstCmd=
UserQuietInstCmd=
SourceFiles=SourceFiles
[SourceFiles]
SourceFiles0={source}
[SourceFiles0]
payload.zip=
setup.ps1=
"""


def main():
    shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK); os.makedirs("release", exist_ok=True)
    icon = os.path.abspath(os.path.join(WORK, "icon.ico")); pic = Image.open("dist/templates/Edit/Generators/Zoth Motion/ZM Ring Burst.png").convert("RGBA")
    n = min(pic.size); x, y = (pic.width - n) // 2, (pic.height - n) // 2
    pic.crop((x, y, x + n, y + n)).resize((256, 256), Image.LANCZOS).save(icon, sizes=[(s, s) for s in (16, 32, 48, 256)])
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--windowed", "--name", "Zoth Library", "--icon", icon,
                    "--paths", "library", "--paths", "tools", "--exclude-module", "numpy", "--exclude-module", "PIL", "--distpath", os.path.join(WORK, "app"),
                    "--workpath", os.path.join(WORK, "tmp"), "--specpath", WORK, os.path.join("library", "app.py")], check=True)
    for d in ("dist", "previews", "sfx"): shutil.copytree(d, os.path.join(APP, d))
    os.makedirs(os.path.join(APP, "resolve")); shutil.copy("resolve/Zoth Library.lua", os.path.join(APP, "resolve"))
    shutil.copy("install.ps1", APP); shutil.copy("setup/setup.ps1", APP)

    with tempfile.TemporaryDirectory() as data:
        r = subprocess.run([os.path.join(APP, "Zoth Library.exe"), "--self-check"], env={**os.environ, "ZOTH_LIBRARY_DATA": data}, timeout=60)
        note = os.path.join(data, "self-check.txt"); note = open(note, encoding="utf8").read() if os.path.exists(note) else "it stopped before reporting"
    print("Self-check:", note)
    if r.returncode: sys.exit(f"The packaged app failed its self-check (exit code {r.returncode}).")
    bundle()


def bundle():
    """Wrap the finished app folder in a self-extracting setup. IExpress can't cope with spaces in paths, so work in the temp folder."""
    target = os.path.abspath("release/ZothLibrarySetup.exe")
    with tempfile.TemporaryDirectory(prefix="zothsetup") as tmp:
        shutil.copy("setup/setup.ps1", tmp); made = os.path.join(tmp, "out.exe")
        with zipfile.ZipFile(os.path.join(tmp, "payload.zip"), "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for base, _, files in os.walk(APP):
                for f in files: p = os.path.join(base, f); z.write(p, os.path.relpath(p, APP))
        with open(os.path.join(tmp, "setup.sed"), "w", encoding="mbcs") as f: f.write(SED.format(target=made, source=tmp + os.sep))
        subprocess.run(["iexpress.exe", "/N", "/Q", "setup.sed"], cwd=tmp, timeout=600)
        if not os.path.exists(made): sys.exit("IExpress didn't produce the installer.")
        shutil.copy(made, target)
    print(f"{target}  {os.path.getsize(target) / 1e6:.0f} MB")


if __name__ == "__main__": main()
