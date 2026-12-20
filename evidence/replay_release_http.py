import argparse
import itertools
import json
import select
import subprocess
import sys
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--payment-revision")
args = parser.parse_args()

ROOT = Path(__file__).resolve().parent

SERVICES = {
    "payment": {
        "file": "service.mjs",
        "runtime": "node",
        "dependency": "order",
        "baseline": "1b768fb1749c",
        "proposed": args.payment_revision or "4d3c6e594d9b"
    },
    "order": {
        "file": "service.py",
        "runtime": sys.executable,
        "dependency": "inventory",
        "baseline": "0a2f3ffb449c",
        "proposed": "ff49f43d34e9"
    },
    "inventory": {
        "file": "service.mjs",
        "runtime": "node",
        "dependency": "payment",
        "baseline": "0fbf13cac716",
        "proposed": "36641bf57bd9"
    }
}

NAMES = list(SERVICES)
REPAIRED = bool(args.payment_revision)



SNAPSHOTS = json.loads(
    (ROOT / "snapshot-index.json").read_text()
)

def resolve_revision(service, prefix):
    matches = [
        revision for revision in SNAPSHOTS[service]
        if revision.startswith(prefix)
    ]

    if len(matches) != 1:
        raise RuntimeError(
            f"Snapshot revision not found or ambiguous: {prefix}"
        )

    return matches[0]


def git(service, *arguments):
    # Standalone adapter: read exported snapshots, not Git.
    import hashlib

    if arguments[0] == "rev-parse":
        return resolve_revision(service, arguments[-1])

    if arguments[0] == "show":
        prefix, filename = arguments[1].split(":", 1)
        revision = resolve_revision(service, prefix)

        path = ROOT / "snapshots" / service / revision / filename
        content = path.read_bytes()

        expected = SNAPSHOTS[service][revision][filename]
        observed = hashlib.sha256(content).hexdigest()

        if observed != expected:
            raise RuntimeError(f"Snapshot integrity failure: {path}")

        return content.decode("utf-8").strip()

    raise RuntimeError("Unsupported snapshot operation")


def test_state(applied):
    processes = []
    addresses = {}
    paths = {}
    calls = []

    with tempfile.TemporaryDirectory() as directory:
        try:
            for name, info in SERVICES.items():
                revision = (
                    info["proposed"]
                    if name in applied
                    else info["baseline"]
                )

                source = git(name, "show", f'{revision}:{info["file"]}')

                path = Path(directory) / f'{name}-{info["file"]}'
                path.write_text(source + "\n")
                paths[name] = path

                process = subprocess.Popen(
                    [info["runtime"], str(path), "serve"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                processes.append(process)

                ready, _, _ = select.select(
                    [process.stdout], [], [], 10
                )

                if not ready:
                    raise RuntimeError(
                        f"{name}: server startup timed out"
                    )

                port = process.stdout.readline().strip()

                if not port.isdigit():
                    raise RuntimeError(
                        f"{name}: server did not provide a port"
                    )

                addresses[name] = f"http://127.0.0.1:{port}"

            for name, info in SERVICES.items():
                dependency = info["dependency"]

                result = subprocess.run(
                    [
                        info["runtime"],
                        str(paths[name]),
                        "probe",
                        addresses[dependency]
                    ],
                    capture_output=True,
                    text=True,
                    timeout=10
                )

                if result.returncode not in (0, 1) or result.stderr:
                    raise RuntimeError(
                        f"{name}: probe error: {result.stderr}"
                    )

                responses = [
                    json.loads(line)
                    for line in result.stdout.splitlines()
                    if line.strip()
                ]

                if not responses:
                    raise RuntimeError(f"{name}: no HTTP evidence")

                statuses = [item["status"] for item in responses]

                passed = statuses[-1] == 200

                if passed != (result.returncode == 0):
                    raise RuntimeError(
                        f"{name}: inconsistent probe result"
                    )

                calls.append({
                    "caller": name,
                    "provider": dependency,
                    "responses": responses,
                    "pass": passed
                })

            return {
                "applied": sorted(applied),
                "pass": all(call["pass"] for call in calls),
                "calls": calls
            }

        finally:
            for process in processes:
                if process.poll() is None:
                    process.terminate()

            for process in processes:
                try:
                    process.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()


# Resolve full immutable commit hashes.
for name, info in SERVICES.items():
    for key in ("baseline", "proposed"):
        info[key] = git(
            name, "rev-parse", "--verify", info[key]
        )

states = {}

print("\n=== HTTP RELEASE STATE VALIDATION ===\n")

for size in range(len(NAMES) + 1):
    for combination in itertools.combinations(NAMES, size):
        applied = frozenset(combination)
        result = test_state(applied)
        states[applied] = result

        label = " + ".join(combination) or "Baseline"
        status = "PASS" if result["pass"] else "CONFLICT"

        print(f"{label}: {status}")

        for call in result["calls"]:
            responses = ", ".join(
                f'{r["path"]}={r["status"]}'
                for r in call["responses"]
            )

            print(
                f'  {call["caller"]} -> '
                f'{call["provider"]}: {responses}'
            )

print("\n=== DEPLOYMENT SEQUENCE VALIDATION ===\n")

orders = []

for order in itertools.permutations(NAMES):
    first_failure = None

    for size in range(len(order) + 1):
        if not states[frozenset(order[:size])]["pass"]:
            first_failure = list(order[:size])
            break

    passed = first_failure is None

    orders.append({
        "order": list(order),
        "pass": passed,
        "firstFailure": first_failure
    })

    status = "PASS" if passed else "CONFLICT"
    print(f'{" -> ".join(order)}: {status}')

valid_orders = [
    item["order"] for item in orders if item["pass"]
]

report = {
    "scenario": "repaired" if REPAIRED else "deadlock",
    "revisions": SERVICES,
    "states": list(states.values()),
    "orders": orders,
    "validOrders": valid_orders
}

filename = (
    "replayed-repaired.json"
    if REPAIRED
    else "replayed-deadlock.json"
)

(ROOT / filename).write_text(
    json.dumps(report, indent=2) + "\n"
)

expected_states = {
    frozenset(),
    frozenset(NAMES)
}

expected_orders = []

if REPAIRED:
    expected_states.update({
        frozenset(["payment"]),
        frozenset(["payment", "inventory"])
    })

    expected_orders = [
        ["payment", "inventory", "order"]
    ]

observed_states = {
    state for state, result in states.items()
    if result["pass"]
}

assert observed_states == expected_states, (
    "Runtime states differ from CollisionLab predictions"
)

assert valid_orders == expected_orders, (
    "Runtime orders differ from CollisionLab predictions"
)

print("\n=== SUMMARY ===")
print(f"Release states tested: {len(states)}")
print(f"Dependency probes: {sum(len(s['calls']) for s in states.values())}")
print(f"Deployment sequences evaluated: {len(orders)}")
print(f"Compatible sequences: {len(valid_orders)}/{len(orders)}")
print("All observed states and orders match expected predictions.")
print(f"Evidence saved: {filename}")
