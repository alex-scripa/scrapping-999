import json
from pathlib import Path

p = Path("docs/evidence/p02/r8-export/runtime-package/r5-topology/topology-contract.json")
c = json.loads(p.read_text(encoding="utf-8"))
c["contract_version"] = 2
c["status"] = "OFFLINE_CORRECTIONS_PREPARED_NOT_APPROVED"
c["purpose"] = "Restore the pinned R8 snapshot in disposable PostgreSQL with the worker confined to the PostgreSQL container's network namespace and loopback only."
c["authorization"]["owner_policy_packet_path"] = "docs/evidence/p02/r8-export/runtime-package/r5-topology/owner-policy-decisions.md"
c["authorization"]["runtime_authorized"] = False
c["authorization"]["fresh_independent_review_required"] = True
c["authorization"]["fresh_exact_one_use_coordinator_grant_required"] = True
c["authorization"]["prior_r4_review_or_grant_authorizes_this_topology"] = False
c["topology"] = {
    "network": {
        "mode": "postgres-none-worker-shared-namespace",
        "postgres_create_network_mode": "none",
        "worker_create_network_mode": "container:<exact-postgres-container-id>",
        "postgres_listen_addresses": ["127.0.0.1", "::1"],
        "worker_destination": "127.0.0.1:5432",
        "host_firewall_dependency": False,
        "bridge_or_host_network": False,
        "ports_published": False,
        "config_identity": "inspect exact PostgreSQL ID/image/labels/NetworkMode=none and worker ID/image/labels/NetworkMode=container:<that exact PostgreSQL ID>; PortBindings and ExposedPorts empty",
        "namespace_identity": "read /proc/1/ns/net from the running PostgreSQL and worker; exact inode namespace token must match",
        "route_check": "inside shared namespace: interfaces exactly lo; IPv4 /proc/net/route and IPv6 /proc/net/ipv6_route may contain only routes whose interface is lo; any other interface/route fails",
        "canary": "after restore is still gated: one TCP connect to 127.0.0.1:5432 with p02_reader credentials; no DNS, non-loopback, host or other destination",
        "inspect_before_source_read": True,
        "firewall_change_during_run": False
    },
    "postgres": {
        "bootstrap_role": "p02_bootstrap; superuser only inside PostgreSQL container local Unix socket path; no worker socket mount",
        "reader_role": "p02_reader; LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS",
        "hba": "local all all trust only inside the private PostgreSQL container socket; TCP p02_export/p02_reader on 127.0.0.1/32 and ::1/128 SCRAM; reject every other TCP identity/address",
        "bootstrap_secret": "runtime-generated protected bootstrap password file mounted only into PostgreSQL; no environment plaintext, stdout or receipt",
        "reader_secret": "runtime-generated protected reader password mounted read-only in PostgreSQL and worker; no stdout or receipt",
        "reader_grants": "CONNECT database; USAGE public schema; SELECT only property_listing, property_sale_listing, property_rental_listing, property_object_listing_link; no CREATE/TEMP or sequence privileges",
        "default_transaction_read_only": True,
        "restore": "pg_restore as p02_bootstrap over local Unix socket before worker release; no network-bootstrap path"
    },
    "worker": {
        "database_role": "p02_reader only",
        "connection": "host=127.0.0.1 port=5432 dbname=p02_export user=p02_reader; password read from protected secret file",
        "sql": "schema-guard and candidate-projection SELECT in read-only transactions; verify role flags, grants, default read-only and expected write denial before schema query",
        "raw_rows": "memory only; never stdout/logs/host files"
    },
    "canaries_before_rows": [
        "verify exact container image, labels, network modes, empty ports and exact approved mounts before any restore/read",
        "verify PostgreSQL and worker /proc/1/ns/net tokens are identical and routes/interfaces are loopback only",
        "verify worker UID 65534 can read HMAC/reader secrets, write only protected output, and remove its own bounded ACL canary",
        "worker authenticates as p02_reader over 127.0.0.1 only; confirm server 17.11, exact role flags/grants, default read-only and denied CREATE",
        "verify namespace/container config again before restore and again immediately before export source SELECT"
    ]
}
c["execution_sequence"] = [
    "Verify pinned evidence and backup metadata; reject reparse/symlink path components before resolving the key/output paths.",
    "Create the token output directory with exclusive mkdir only if absent; write an exclusive ownership receipt before any cleanup-capable action; verify current-user/SYSTEM DACL owner, exact ACEs, inheritance and propagation.",
    "Create protected bootstrap and reader DB passwords only after the fresh grant; mount bootstrap secret only in PostgreSQL and reader secret read-only in PG and worker. HMAC key remains supplied owner key; do not generate it in preparation.",
    "Create PostgreSQL with --network=none, exact pinned image/resources, no published/exposed ports, loopback listen addresses, pinned HBA, bootstrap-only init and tmpfs PGDATA. Inspect exact config and binds before start.",
    "Create worker with --network=container:<exact PostgreSQL container ID>, no ports, UID 65534, read-only rootfs, exact resource caps and exact binds. Inspect config and namespace mode before start.",
    "Start PostgreSQL, check exact loopback-only namespace and Unix socket readiness. Start worker; compare namespace inode, interface and IPv4/IPv6 route checks; test UID secret/output access.",
    "Worker connects only to 127.0.0.1 as p02_reader; before any schema/candidate SELECT, verify server 17.11, reader flags/grants/default-read-only and denied CREATE. Controller confirms the same namespace/config and zero ports.",
    "Restore exact pinned backup as p02_bootstrap over the PostgreSQL local Unix socket; then reinspect exact container config and loopback namespace before releasing worker SELECT gate.",
    "Worker schema guard and bounded read-only projection enforce the existing six counts and candidate/output limits; no research threshold or export algorithm changes.",
    "Verify final output/key ACL and canonical closed output. Remove only exact owned container IDs after full identity/namespace checks. Clean output only when the exact token ownership receipt validates; cleanup/receipt error forces FAILED and nonzero.",
    "Reserve the final 120 seconds of the total run budget for cleanup; ambiguous ownership, namespace or cleanup state stops without broadening deletion scope."
]
c["output_and_key"]["acl"] = "DACL protected; Owner=current Windows user SID; exactly current user and SYSTEM FullControl; explicit entries with expected inheritance flags ContainerInherit|ObjectInherit and Propagation=None on directory, no inheritance flags on file; verify owner/DACL on key and every final output file and worker UID access before accepting output."
c["owner_policy_decisions"][-1] = {"decision": "runtime isolation topology", "owner_status": "SEPARATE_APPROVAL_REQUIRED", "proposal": "PostgreSQL --network=none and worker --network=container:<exact PostgreSQL ID>; PostgreSQL listens only on 127.0.0.1/::1. This topology removes bridge forwarding and host firewall dependencies. Fresh review/grant required."}
c["cleanup"]["failure"] = "Use only an exact exclusive output ownership receipt and inspected exact container identity/network namespace. Unowned or ambiguous paths are never read for deletion; cleanup or receipt failures force FAILED/nonzero and retain exact recovery evidence. Reserve 120 seconds."
c["gates"]["required_before_runtime"] = ["owner legacy/duplicate/geography/key/output policy decisions explicitly accepted", "fresh independent APPROVE covering exact shared-loopback-namespace topology, auth, ACL and cleanup", "fresh exact Coordinator one-use grant for this exact snapshot/resources", "runtime canaries pass before source reads"]
c["gates"]["not_authorized"] = ["Docker container create/start", "DB restore/query", "real rows/export", "training", "external network access", "working database connection", "image pulls/builds/downloads", "firewall/WSL/Docker global configuration changes"]
p.write_text(json.dumps(c, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

packet = Path("docs/evidence/p02/r8-export/runtime-package/r5-topology/owner-policy-decisions.md")
packet.write_text("""# P-02 R8 owner policy proposals (decision required)\n\nThese are concise proposals for explicit owner decisions. They do not authorize runtime. Retain-all was previously accepted and is carried forward without adding an expiry.\n\n1. **Legacy rows:** allow `UNKNOWN_LEGACY` only in this isolated cross-sectional research export; exclude from training and serving absent a separate decision.\n2. **Candidate groups:** build links across all six segments before price filters; accept existing object-link evidence or exact normalized address with compatible area, or Haversine distance at most 50 m plus compatible area/rooms/floor. Area tolerance is `max(5 m², 5%)`. Links are candidate evidence, not human-confirmed identity.\n3. **Geographic output:** use the existing 5 km projected cell; emit only an HMAC token when at least 10 eligible development groups support the cell; suppress exact coordinates and raw indices.\n4. **HMAC key/output:** use a 32-byte owner-managed key supplied only at a reviewed runtime; local protected output accessible to current user and SYSTEM only; no upload/cloud. No key is generated in this preparation.\n5. **Isolation:** proposal is PostgreSQL `--network=none` and worker `--network=container:<exact PostgreSQL ID>`, with PostgreSQL listening only on loopback. No bridge, host network, published ports, firewall changes, or global Docker/WSL changes. Fresh independent review and grant remain required.\n\nAll proposals remain OPEN until an explicit owner decision is recorded. Existing approved offline export thresholds and algorithm are unchanged.\n""", encoding="utf-8")
