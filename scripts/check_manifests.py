"""Offline structure checks for Kyverno policies, tests, NetworkPolicies and Falco rules."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]


def main():
    documents = []
    for directory in ("kyverno/policies", "network-policies", "falco/rules"):
        for path in sorted((ROOT / directory).glob("*.yaml")):
            values = list(yaml.safe_load_all(path.read_text()))
            if not values or any(value is None for value in values):
                raise ValueError(f"Empty YAML document: {path}")
            documents.extend((path, value) for value in values)
    names = set()
    for path, value in documents:
        if path.parent.name == "rules":
            assert isinstance(value, list) and all("rule" in rule for rule in value), path
            continue
        identity = (value["kind"], value["metadata"]["name"])
        assert identity not in names, f"Duplicate manifest: {identity}"
        names.add(identity)
        if value["kind"] == "NetworkPolicy":
            assert value["metadata"]["namespace"] == "production", path
    baseline = yaml.safe_load((ROOT / "network-policies/default-deny-all.yaml").read_text())
    assert baseline["spec"]["podSelector"] == {}
    assert set(baseline["spec"]["policyTypes"]) == {"Ingress", "Egress"}
    assert not baseline["spec"].get("ingress") and not baseline["spec"].get("egress")

    # Validate Kyverno CLI v1alpha1 test manifests so schema regressions fail locally before CI
    test_manifests = sorted((ROOT / "kyverno/tests").glob("*/kyverno-test.yaml"))
    assert test_manifests, "Expected at least one kyverno-test.yaml fixture"
    for test_path in test_manifests:
        spec = yaml.safe_load(test_path.read_text())
        assert spec.get("apiVersion") == "cli.kyverno.io/v1alpha1", test_path
        assert spec.get("kind") == "Test", test_path
        assert isinstance(spec.get("policies"), list) and spec["policies"], test_path
        assert isinstance(spec.get("resources"), list) and spec["resources"], test_path
        assert isinstance(spec.get("results"), list) and spec["results"], test_path
        for rel in spec["policies"] + spec["resources"]:
            resolved = (test_path.parent / rel).resolve()
            assert resolved.is_file(), f"Missing fixture reference {rel} in {test_path}"

    print(
        f"Parsed {len(documents)} configuration files and {len(test_manifests)} Kyverno test suites; "
        "baseline structure checks passed"
    )


if __name__ == "__main__":
    main()
