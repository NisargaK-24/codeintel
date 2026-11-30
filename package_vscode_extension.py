"""
CodeIntel VS Code Extension Installer & Packager
1. Builds a standalone .vsix package for one-click installation via VS Code UI.
2. Directly installs the extension into VS Code's extensions folder (~/.vscode/extensions/codeintel.codeintel-vscode-0.1.0).
"""

import os
import sys
import json
import shutil
import zipfile
from pathlib import Path


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="json" ContentType="application/json"/>
  <Default Extension="js" ContentType="application/javascript"/>
  <Default Extension="svg" ContentType="image/svg+xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="md" ContentType="text/markdown"/>
  <Default Extension="vsixmanifest" ContentType="text/xml"/>
</Types>
"""

def generate_vsix_manifest(pkg: dict) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Id="{pkg['name']}" Version="{pkg['version']}" Language="en-US" Publisher="{pkg['publisher']}"/>
    <DisplayName>{pkg['displayName']}</DisplayName>
    <Description xml:space="preserve">{pkg['description']}</Description>
    <Tags>{','.join(pkg.get('keywords', []))}</Tags>
    <Categories>{','.join(pkg.get('categories', []))}</Categories>
    <Icon>extension/media/sidebar-icon.svg</Icon>
  </Metadata>
  <Installation>
    <InstallationTarget Id="Microsoft.VisualStudio.Code"/>
  </Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>
  </Assets>
</PackageManifest>
"""


def build_vsix(ext_dir: Path, out_vsix: Path, pkg: dict) -> Path:
    """Pack extension folder into an installable .vsix package."""
    manifest_xml = generate_vsix_manifest(pkg)

    with zipfile.ZipFile(out_vsix, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        # 1. Standard OPC metadata
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML.strip())
        zf.writestr("extension.vsixmanifest", manifest_xml.strip())

        # 2. Add extension contents
        for file in ext_dir.rglob("*"):
            if file.is_file() and not file.name.endswith(".vsix"):
                arcname = "extension/" + file.relative_to(ext_dir).as_posix()
                zf.write(file, arcname)

    return out_vsix


def install_extension():
    root = Path(__file__).parent.resolve()
    ext_src = root / "extensions" / "vscode"

    if not ext_src.exists():
        print(f"Error: Extension source not found at {ext_src}")
        return 1

    pkg_file = ext_src / "package.json"
    with open(pkg_file, "r", encoding="utf-8") as f:
        pkg = json.load(f)

    # 1. Build .vsix installer
    out_vsix = root / f"{pkg['name']}-{pkg['version']}.vsix"
    build_vsix(ext_src, out_vsix, pkg)
    print(f"[1/2] Built standalone .vsix installer:\n      {out_vsix}")

    # 2. Copy into VS Code extensions directory with proper folder naming convention
    user_home = Path.home()
    folder_name = f"{pkg['publisher']}.{pkg['name']}-{pkg['version']}"
    vscode_ext_dir = user_home / ".vscode" / "extensions" / folder_name

    print(f"\n[2/2] Installing directly into VS Code extensions directory:\n      {vscode_ext_dir}")
    vscode_ext_dir.parent.mkdir(parents=True, exist_ok=True)

    if vscode_ext_dir.exists():
        shutil.rmtree(vscode_ext_dir)

    shutil.copytree(ext_src, vscode_ext_dir)

    # Clean up old unversioned folder if present
    old_dir = user_home / ".vscode" / "extensions" / "codeintel"
    if old_dir.exists():
        try:
            shutil.rmtree(old_dir)
        except Exception:
            pass

    print("\n" + "=" * 65)
    print("SUCCESS: CodeIntel Extension is Ready!")
    print("=" * 65)
    print(f"Option A (Automatic): Reload VS Code (Ctrl+Shift+P -> 'Developer: Reload Window')")
    print(f"Option B (VSIX File): In VS Code Extensions view, click '...' at the top")
    print(f"                      select 'Install from VSIX...', and pick:")
    print(f"                      {out_vsix}")
    print("=" * 65)
    return 0


if __name__ == "__main__":
    sys.exit(install_extension())
