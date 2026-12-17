"""Exercise the production OSM importer with synthetic data in an owned isolated database."""
import hashlib
import json
import secrets
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEO = "sha256:6b910ab0e2267e623369a3eb05f185410facca6282f378af56bdde7d3d84fa49"
PG = "sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24"
FILES = ["ml/geo/import_osm_pois.py", "ml/geo/test-fixtures/sample.osm"]


def main():
    token = uuid.uuid4().hex
    geo, pg = "p01-geo-db-" + token, "p01-geo-pg-" + token
    password = secrets.token_hex(16)
    user = "fixture_" + token
    out = ROOT / "docs/evidence/p01-integrated-stabilization" / geo
    out.mkdir()
    events = []
    owned = [(pg, PG, "container:" + geo), (geo, GEO, "none")]
    deadline = time.monotonic() + 270

    def docker(*args, data=None, cleanup=False, check=True):
        result = subprocess.run(
            ["docker", "--host", "npipe:////./pipe/dockerDesktopLinuxEngine", *args],
            input=data, capture_output=True, text=True,
            timeout=20 if cleanup else max(1, min(20, deadline - time.monotonic())))
        events.append({"args": [arg.replace(password, "[fixture-password]") for arg in args],
                       "exit": result.returncode, "stdout": result.stdout.replace(password, "[fixture-password]"),
                       "stderr": result.stderr.replace(password, "[fixture-password]")})
        if check:
            result.check_returncode()
        return result

    def inspect(name, image, network):
        value = json.loads(docker("inspect", name, cleanup=True).stdout)[0]
        assert value["Image"] == image
        assert value["Config"]["Labels"]["scrapping999.geo-import-check"] == token
        if network.startswith("container:"):
            owner = json.loads(docker("inspect", geo, cleanup=True).stdout)[0]
            assert value["HostConfig"]["NetworkMode"] == "container:" + owner["Id"]
        else:
            assert value["HostConfig"]["NetworkMode"] == network
        assert not value["HostConfig"].get("Binds")
        assert not value["HostConfig"].get("PortBindings")
        assert all(mount["Type"] == "tmpfs" for mount in value["Mounts"])

    try:
        common = ["--pull=never", "--label", "scrapping999.geo-import-check=" + token,
                  "--memory=256m", "--cpus=1", "--pids-limit=64", "--cap-drop=ALL",
                  "--security-opt=no-new-privileges"]
        docker("create", "--name", geo, *common, "--network=none", "--entrypoint", "python",
               GEO, "-c", "import time; time.sleep(500)")
        inspect(geo, GEO, "none")
        docker("start", geo)
        for path in FILES:
            docker("cp", str(ROOT / path), geo + ":/app/" + Path(path).name)
        docker("create", "--name", pg, *common, "--network=container:" + geo, "--user=70:70",
               "--tmpfs", "/var/lib/postgresql/data:rw,noexec,nosuid,size=134217728,mode=0700,uid=70,gid=70",
               "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,size=16777216,mode=03775,uid=70,gid=70",
               "-e", "POSTGRES_USER=" + user, "-e", "POSTGRES_PASSWORD=" + password,
               "-e", "POSTGRES_DB=fixture", "--entrypoint", "/bin/sh", PG, "-c",
               "(sleep 450; kill -TERM 1) & exec /usr/local/bin/docker-entrypoint.sh postgres "
               "-c listen_addresses=127.0.0.1 -c shared_buffers=16MB -c max_connections=10")
        inspect(pg, PG, "container:" + geo)
        docker("start", pg)
        while docker("exec", pg, "pg_isready", "-h", "127.0.0.1", "-U", user, check=False).returncode:
            if time.monotonic() >= deadline:
                raise TimeoutError("Owned fixture PostgreSQL readiness deadline")
            time.sleep(0.25)
        docker("exec", "-i", pg, "psql", "-U", user, "-d", "fixture", "-v", "ON_ERROR_STOP=1", data="""
            CREATE TABLE osm_poi(osm_type varchar(8),osm_id bigint,category varchar(24),
                latitude numeric(10,7),longitude numeric(10,7),PRIMARY KEY(osm_type,osm_id,category));
            CREATE TABLE osm_poi_dataset(sha256 varchar(64) PRIMARY KEY,source_file varchar(255),
                imported_at timestamptz,poi_count integer);
            """)
        code = """
from pathlib import Path
import json, os, psycopg
from import_osm_pois import import_pois, sha256
p=Path('/app/sample.osm')
assert import_pois(p)==3
def rows():
    with psycopg.connect(host='127.0.0.1',dbname='fixture',user=os.environ['PGUSER'],password=os.environ['PGPASSWORD']) as c:
        values=c.execute('SELECT osm_type,osm_id,category,latitude,longitude FROM osm_poi ORDER BY osm_type,osm_id,category').fetchall()
        metadata=c.execute('SELECT sha256,source_file,poi_count FROM osm_poi_dataset').fetchall()
        return values,metadata
before=rows()
assert len(before[0])==3
assert before[1]==[(sha256(p),'sample.osm',3)]
print('GEO_IMPORT_ROWS_JSON='+json.dumps({'sha256':sha256(p),'source_file':p.name,'poi_count':len(before[0]),'rows':[
    {'osm_type':row[0],'osm_id':int(row[1]),'category':row[2],
     'latitude':float(row[3]),'longitude':float(row[4])} for row in before[0]
]},separators=(',',':')))
empty=Path('/app/empty.osm')
empty.write_text('<osm version="0.6"></osm>')
try:
    import_pois(empty)
except ValueError:
    pass
else:
    raise AssertionError('Empty input must be rejected')
assert rows()==before
assert import_pois(p)==3
assert rows()==before
print('GEO_IMPORT_CHECK parsed=3 persisted=3 sha256='+sha256(p)+' rejectedEmptyPreservesRows=true repeatedImportStable=true')
"""
        inspect(geo, GEO, "none")
        inspect(pg, PG, "container:" + geo)
        docker("exec", "-e", "PGHOST=127.0.0.1", "-e", "PGDATABASE=fixture", "-e", "PGUSER=" + user,
               "-e", "PGPASSWORD=" + password, geo, "python", "-c", code)
    finally:
        cleanup_errors = []
        for name, image, network in owned:
            try:
                result = docker("inspect", name, cleanup=True, check=False)
                if result.returncode == 0:
                    value = json.loads(result.stdout)[0]
                    assert value["Image"] == image
                    assert value["Config"]["Labels"]["scrapping999.geo-import-check"] == token
                    if network.startswith("container:"):
                        owner = json.loads(docker("inspect", geo, cleanup=True).stdout)[0]
                        assert value["HostConfig"]["NetworkMode"] == "container:" + owner["Id"]
                    else:
                        assert value["HostConfig"]["NetworkMode"] == network
                    docker("rm", "-f", name, cleanup=True)
            except Exception as error:
                cleanup_errors.append(type(error).__name__)
        try:
            result = docker("ps", "-a", "--filter", "label=scrapping999.geo-import-check=" + token,
                            "--format", "{{.ID}}", cleanup=True)
            if result.stdout.strip():
                cleanup_errors.append("OwnedContainerRemains")
        except Exception as error:
            cleanup_errors.append("Postcheck" + type(error).__name__)
        finally:
            (out / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
            (out / "inputs.json").write_text(json.dumps({
                path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in FILES
            }, indent=2), encoding="utf-8")
            (out / "cleanup.json").write_text(json.dumps({"errors": cleanup_errors}, indent=2), encoding="utf-8")
            print(out)
        if cleanup_errors:
            raise RuntimeError("Owned geo fixture cleanup needs attention")


if __name__ == "__main__":
    main()
