"""Cross-repository contract check; explicitly invoked, never silently skipped.

Run against a verified checkout of one class AddOn and a Lua 5.4 interpreter.
The probe compares editor acceptance with the real runtime, not a second
hardcoded list of categories/placeholder rules.
"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from character_pool_kinds import AMBIENT_CATEGORIES, ambient_keys
from character_text_edit import validate_entries
from character_texts import CharacterDataError


def cases(addon, key):
    # Test the editor's decision independently on each placeholder and on a
    # context-free line; assert that Lua agrees with the resulting decision.
    samples = (("plain", "plain"), ("100%%", "100%"),
               ("%s", "Target"), ("%p", "Demon"), ("%s / %p", "Target / Demon"))
    results = []
    for line, rendered in samples:
        try:
            validate_entries(addon, "direkt", (line,), key=key)
            accepted = True
        except CharacterDataError:
            accepted = False
        results.append("{line=" + json.dumps(line) + ",rendered=" + json.dumps(rendered)
                       + ",accept=" + str(accepted).lower() + "}")
    return "{" + ",".join(results) + "}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--addon", choices=AMBIENT_CATEGORIES, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--lua", default="lua5.4")
    args = parser.parse_args()
    runtime = args.runtime.resolve()
    if not (runtime / (args.addon + ".toc")).is_file():
        parser.error("Missing class runtime checkout: " + str(runtime))
    catalog = json.loads((ROOT / "addon_catalog.json").read_text(encoding="utf-8"))
    cls, = next(entry["classes"] for entry in catalog["addons"] if entry["id"] == args.addon)
    keys = ambient_keys(args.addon)
    source = (
        "local profile = " + json.dumps(args.addon) + "\n"
        "local classToken = " + json.dumps(cls) + "\n"
        "local expectedKeys = {" + ",".join(map(json.dumps, keys)) + "}\n"
        "local ambientCases = " + cases(args.addon, keys[1] if len(keys) > 1 else keys[0]) + "\n"
        "local musicCases = " + cases(args.addon, "MUSIC_CONTRACT_TEST") + "\n"
        + (ROOT / "tests/fixtures/personal_runtime_probe.lua").read_text(encoding="utf-8")
    )
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "probe.lua"
        probe.write_text(source, encoding="utf-8")
        subprocess.run([args.lua, str(probe)], cwd=runtime, check=True, timeout=30)
    # Also run upstream's own personal-locale regression on the same checkout.
    subprocess.run([args.lua, "tests/test_personal_locale.lua"], cwd=runtime, check=True, timeout=30)


if __name__ == "__main__":
    main()
