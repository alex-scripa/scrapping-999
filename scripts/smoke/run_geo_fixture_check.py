"""Run the tiny OSM parse fixture in an owned offline container."""
import hashlib
import json
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "sha256:6b910ab0e2267e623369a3eb05f185410facca6282f378af56bdde7d3d84fa49"
FILES = ["ml/geo/import_osm_pois.py", "ml/geo/test_import_osm_pois.py", "ml/geo/test-fixtures/sample.osm"]


def main():
    token = uuid.uuid4().hex
    name = "p01-geo-" + token
    out = ROOT / "docs/evidence/p01-integrated-stabilization" / name
    out.mkdir()
    events = []
    created = False
    deadline = time.monotonic() + 60

    def docker(*args, cleanup=False):
        result = subprocess.run(
            ["docker", "--host", "npipe:////./pipe/dockerDesktopLinuxEngine", *args],
            capture_output=True, text=True,
            timeout=20 if cleanup else max(1, min(20, deadline - time.monotonic())))
        events.append({"args": args, "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
        result.check_returncode()
        return result.stdout

    try:
        docker("create", "--pull=never", "--name", name, "--label", "scrapping999.geo-fixture=" + token,
               "--network=none", "--memory=256m", "--cpus=1", "--pids-limit=64",
               "--cap-drop=ALL", "--security-opt=no-new-privileges", "--entrypoint", "python",
               IMAGE, "-m", "unittest", "-v", "test_import_osm_pois")
        created = True
        info = json.loads(docker("inspect", name))[0]
        assert info["Image"] == IMAGE
        assert info["HostConfig"]["NetworkMode"] == "none"
        assert not info["HostConfig"].get("Binds") and not info["Mounts"]
        assert info["Config"]["Labels"]["scrapping999.geo-fixture"] == token
        for path in FILES:
            if path.endswith("sample.osm"):
                continue
            target = "/app/" + Path(path).name
            docker("cp", str(ROOT / path), name + ":" + target)
        # The unittest fixture resolves its input relative to __file__.
        assert sorted(p.name for p in (ROOT / "ml/geo/test-fixtures").iterdir()) == ["sample.osm"]
        docker("cp", str(ROOT / "ml/geo/test-fixtures"), name + ":/app/test-fixtures")
        docker("start", "-a", name)
        state = json.loads(docker("inspect", name))[0]["State"]
        assert state["ExitCode"] == 0
    finally:
        if created:
            info = json.loads(docker("inspect", name, cleanup=True))[0]
            assert info["Config"]["Labels"]["scrapping999.geo-fixture"] == token
            docker("rm", "-f", name, cleanup=True)
        postcheck = docker("ps", "-a", "--filter", "label=scrapping999.geo-fixture=" + token,
                           "--format", "{{.ID}}", cleanup=True)
        assert postcheck.strip() == ""
        (out / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
        (out / "inputs.json").write_text(json.dumps({
            path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in FILES
        }, indent=2), encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
