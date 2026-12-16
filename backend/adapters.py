"""Deploy adapters: the one place that knows HOW a component is deployed.

The orchestrator only calls `get_adapter(manifest)` and then `.deploy(...)` / `.rollback(...)`.
To support a new tool (Azure DevOps, Jenkins, real GitHub Actions...), add a class here and
register it in ADAPTERS. The workflow, approvals, AI and dashboard do not change.
"""
import json

import deploy as sim
import rollback as sim_rollback


class DeployAdapter:
    """Interface every adapter implements."""
    name = "base"

    def plan(self, manifest, env, version):
        """One plain-language line describing how this deployment will be done."""
        raise NotImplementedError

    def deploy(self, manifest, env, version, log):
        raise NotImplementedError

    def rollback(self, manifest, env, log):
        raise NotImplementedError


class LocalSimulationAdapter(DeployAdapter):
    """Copies versions between the simulated environment folders."""
    name = "local_simulation"

    def plan(self, manifest, env, version):
        return f"Simulated deployment: copy {version} into the {env.upper()} environment folder."

    def deploy(self, manifest, env, version, log):
        return sim.deploy(env, manifest["name"], version, log)

    def rollback(self, manifest, env, log):
        return sim_rollback.rollback(env, manifest["name"], log)


class GitHubActionsDryRunAdapter(LocalSimulationAdapter):
    """Builds the GitHub Actions `workflow_dispatch` call that WOULD trigger the real pipeline,
    records it in the deployment log, and does NOT send it. The deployment itself is then
    simulated locally so the rest of the demo (checks, rollback) still works.

    Live mode is intentionally not implemented here: it needs a token, repo access and approval.
    """
    name = "github_actions_dry_run"

    @staticmethod
    def build_request(manifest, env, version, rollback=False):
        d = manifest["deploy"]
        inputs = {"environment": env, "version": version, **d.get("inputs", {})}
        if rollback:
            inputs["rollback"] = "true"
        return {
            "method": "POST",
            "url": f"https://api.github.com/repos/{d['repo']}/actions/workflows/{d['workflow']}/dispatches",
            "body": {"ref": d.get("ref", "main"), "inputs": inputs},
        }

    def plan(self, manifest, env, version):
        d = manifest["deploy"]
        return (f"Would trigger GitHub Actions workflow {d['workflow']} in {d['repo']} "
                f"(dry run, nothing is sent), then simulate the result locally.")

    def _log_call(self, req, log):
        log.append(f"DRY RUN: would call {req['method']} {req['url']}")
        log.append(f"DRY RUN: body {json.dumps(req['body'])}")
        log.append("DRY RUN: request NOT sent; deployment simulated locally")

    def deploy(self, manifest, env, version, log):
        self._log_call(self.build_request(manifest, env, version), log)
        return super().deploy(manifest, env, version, log)

    def rollback(self, manifest, env, log):
        previous = sim.get_state(env, manifest["name"]).get("previous_version")
        self._log_call(self.build_request(manifest, env, previous, rollback=True), log)
        return super().rollback(manifest, env, log)


ADAPTERS = {a.name: a for a in (LocalSimulationAdapter(), GitHubActionsDryRunAdapter())}


def get_adapter(manifest):
    name = manifest.get("deploy", {}).get("adapter", "local_simulation")
    if name not in ADAPTERS:
        raise ValueError(f"Unknown deploy adapter '{name}'")
    return ADAPTERS[name]
