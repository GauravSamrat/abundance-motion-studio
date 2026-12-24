"""Read a bounded glTF binary header without opening external resources."""
import argparse
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cache import hash_file
from characters import ROOT, catalog, verified_glb


def inspect_binary(path):
    with path.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ValueError("Truncated GLB")
        magic, version, size, length, kind = struct.unpack("<4sIII4s", header)
        if (magic != b"glTF" or version != 2 or size != path.stat().st_size
                or kind != b"JSON" or length > min(size - 20, 4 * 1024**2)):
            raise ValueError("Invalid GLB header or excessive JSON")
        doc = json.loads(stream.read(length))
    extensions = doc.get("extensions", {})
    avatar = next((name for name in ("VRMC_vrm", "VRM") if name in extensions), None)
    return dict(meshes=len(doc.get("meshes", [])), skins=len(doc.get("skins", [])),
                clips=[a.get("name") for a in doc.get("animations", [])],
                avatar_extension=avatar,
                avatar_metadata=extensions[avatar].get("meta", {}) if avatar else None,
                required_extensions=doc.get("extensionsRequired", []))


def audit(asset_id):
    entries = catalog()
    entry = entries[asset_id]
    if not entry.get("path"):
        return dict(entry, registration="generated on first world build")
    path = (ROOT / entry["path"]).resolve()
    if entry["kind"] == "character" and entry["format"] == "glb":
        verified_glb(entry)
    elif not path.is_relative_to(ROOT) or hash_file(path) != entry["sha256"]:
        raise ValueError(f"Asset integrity failure: {asset_id}")
    result = dict(entry)
    if entry["format"] in ("glb", "vrm"):
        result["interchange"] = inspect_binary(path)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", choices=catalog(), nargs="?")
    args = parser.parse_args()
    ids = [args.asset] if args.asset else catalog()
    print(json.dumps({key: audit(key) for key in ids}, indent=2))
