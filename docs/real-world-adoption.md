# Taking this to a real client project

This document lists what has to change to move the hackathon prototype onto a real client project, and how to
keep it customisable so that **different teams with different components can adopt it with minimal changes**.

Legend: **[exists]** is already in the prototype. **[build]** has to be built. **[client]** needs a decision or
access from the client.

---

## 1. Principle: configuration over code

A team should be able to onboard by adding files, not by editing Python. The design rule is three layers:

| Layer | Who owns it | Where it lives | Changes how often |
|---|---|---|---|
| **Component manifest**: what is deployed and how | the team that owns the component | `apps/<name>.json` **[exists]** | per component |
| **Team policy**: who approves, which environments, which checks are mandatory | each team (reviewed by governance) | `policies/<team>.json` **[build]** | rarely |
| **Platform settings**: LLM provider, database, SSO, notifications | the platform/tool owners | `.env` and a secret manager **[exists]** for LLM, **[build]** for the rest | rarely |

Code changes are needed only for things that are genuinely new: a new deployment tool (adapter) or a new kind of
component with its own checks.

---

## 2. What is real today, and what is simulated

| Area | Prototype | Needed for real use |
|---|---|---|
| Workflow, status rules, approval gates | Real **[exists]** | Keep as is |
| Readiness checks driven by manifest | Real **[exists]** | Extend per team (section 4) |
| Environments | Local folders under `environments/` | Real targets, reached through an adapter |
| Deployment | `github_actions_dry_run` builds the `workflow_dispatch` request but does **not send** it | Live adapter (section 3.1) |
| Post-deployment checks | Run against local files | Call real endpoints and tools (section 3.2) |
| Approver identity | Free-text name in the UI | SSO and role-based approvers (section 5) |
| AI text | Rule-based fallback; Amethyst client written but not connected | Approved LLM (section 3.3) |
| Storage | SQLite file on one machine | Managed database (section 6) |
| Notifications | None | Teams or email (section 6) |

---

## 3. Replacing the simulated parts

### 3.1 Live deployment adapter  **[build]**
- Add a class in `backend/adapters.py` with `plan`, `deploy`, `rollback`, and register it in `ADAPTERS`.
- For GitHub Actions: send `workflow_dispatch` with a token that belongs to a **service account**, then poll the
  workflow run until it finishes. Report success or failure back to the orchestrator.
- Rollback should call the same workflow with the previous version as input (the dry-run adapter already builds
  this call with `rollback: true`).
- Other tools (Jenkins, Azure DevOps, Cloud Build, Terraform) are each one adapter. Nothing else changes.
- **[client]** Which pipeline tool each team uses, and whether workflows accept a version input.

### 3.2 Real post-deployment checks  **[build]**
Checks are registered per component type in `backend/validation.py` (`CHECKERS`). Replace the file-based checks:

| Component type | Real checks to implement |
|---|---|
| Cloud Run service | Call the deployed service URL: health, version endpoint, error rate over a short window |
| Airflow DAG | Query Composer/Airflow: DAG imported without errors, schedule present, optionally trigger a test run |
| dbt models | Run `dbt build` or `dbt test` for the changed models against the target environment |

To make checks customisable without code, allow a manifest to declare **extra checks** from a small catalogue
(for example HTTP check with URL and expected status, SQL check with expected result). Teams then add checks in
their manifest. **[build]**

### 3.3 LLM provider  **[build]**
- All AI text goes through `backend/llm.py`. Add a provider setting (`LLM_PROVIDER`) and a request format for the
  approved model (for example Gemini, or Amethyst once approved). Nothing outside `llm.py` changes.
- Use a small, fast model: prompts are short and outputs are a risk level plus a short explanation.
- Authenticate with a service account or the platform's identity, not a key stored in a file.
- Keep the rule-based fallback, and keep the rule that the model can raise risk but never lower a blocking failure.
- **[client]** Which model route is approved, and whether component names, versions and config changes may be sent.

---

## 4. Customising for different teams and components

### 4.1 Onboarding a new component (no code)  **[exists]**
Follow `docs/onboarding-a-component.md`: add `apps/<name>.json` with component type, owner, deploy adapter,
repository, workflow and readiness rules. The dashboard, approvals, validation and report pick it up automatically.

### 4.2 Things that are hard-coded today and should become configuration  **[build]**

| Hard-coded today | Why teams differ | Proposed change |
|---|---|---|
| Environment list `dev, qa, uat, prod` (`backend/config.py`, `ENV_ORDER`) | Some teams have `sit`, `preprod`, or skip UAT | Define the environment order per team in the policy file |
| One approver for every environment | PROD needs more rigour than DEV | Policy: approvers and required approvals per environment |
| Same readiness rules for everyone | Teams have different gates | Policy: which readiness checks are mandatory, which are overridable, per environment |
| Risk factors written in code | A production data job and a UI service carry different risk | Policy: risk weights (for example PROD = higher, config change = higher) |
| Checks fixed per component type | Teams add their own smoke tests | Manifest: extra declared checks (section 3.2) |
| All components share one dashboard view | Teams want to see only their components | Filter by owner or team, based on SSO group |

### 4.3 Example team policy file  **[build, proposed shape]**

```json
{
  "team": "sales-data-engineering",
  "environments": ["dev", "qa", "uat", "prod"],
  "approvals": {
    "dev":  {"approvers": ["group:sales-de-devs"], "required": 1},
    "prod": {"approvers": ["group:sales-de-leads", "group:change-managers"], "required": 2,
             "requester_cannot_approve": true}
  },
  "readiness": {
    "mandatory_checks": ["Validated in source environment", "Upstream tests"],
    "overridable": ["Dependencies approved"]
  },
  "notify": {"channel": "teams:sales-de-releases"}
}
```

The orchestrator would load the policy for the component's owner and apply it. Teams without a policy get a
sensible default, so they can start immediately.

### 4.4 When code is unavoidable
| Situation | What to write | Effort |
|---|---|---|
| New deployment tool | One adapter class (3 methods) | Small |
| New component type (for example Dataflow, Dataplex, Terraform) | One checker function plus a manifest | Small |
| New approval source (ServiceNow, Jira) | Hook in the orchestrator's approve step | Medium |

---

## 5. Security and access  **[build] [client]**

- **Single sign-on** replaces the typed approver name. The approver identity must come from the login, never from a
  field the user can edit.
- **Role-based approval**: map approvers to groups (AD groups, or CODEOWNERS / GitHub teams).
- **Separation of duties**: the requester cannot approve their own request; PROD needs two approvers.
- **Secrets**: pipeline tokens, LLM credentials and database passwords in a secret manager. The `.env` file is for
  local development only.
- **Least privilege**: the tool's service account may trigger only the named workflows, nothing else.
- **Enforce at the pipeline too.** The dashboard approval can be bypassed if someone runs the workflow directly.
  Protect the target environments in the pipeline (for example GitHub environment protection with required
  reviewers) so the pipeline itself refuses unapproved deployments. The recommended pattern is: this tool prepares
  the evidence and risk summary, and the pipeline gate enforces the approval.
- **Data handling**: confirm what may be sent to the LLM and how long the audit data may be retained.
- **Hosting**: run on an approved internal platform behind SSO, not on a laptop.

---

## 6. Platform and operations  **[build]**

- **Database**: replace SQLite with a managed database (for example Postgres) with backups. The audit trail must
  survive restarts and be hard to edit.
- **Background jobs**: deployments run as background tasks inside the API process. Move them to a restartable job
  runner so a restart does not lose a running deployment. Guard against two simultaneous deployments of the same
  component.
- **Notifications**: send a Teams or email message when approval is needed, when a deployment fails and when a
  rollback is proposed.
- **Change records**: link each request to a change ticket (ServiceNow or Jira) and attach the Word report.
- **Observability**: structured logs and basic metrics (requests, failures, time to approve).
- **Configuration management**: manifests and policies live in a Git repository with pull-request review, so
  changes to approval rules are themselves approved and auditable.

---

## 7. Suggested rollout

1. **Pilot**: one team, one real component, **DEV and QA only**. Live adapter, real checks, SSO.
2. **Shadow mode**: run next to the existing process and compare outcomes.
3. **Widen**: add more component types (Airflow, dbt) and then UAT. Add notifications and change-ticket links.
4. **PROD**: last, with two approvers, pipeline-level protection and the policy file in place.
5. **Self-service onboarding**: other teams add manifests and policies through pull requests, using the onboarding guide.

---

## 8. Questions to settle with the client first  **[client]**

1. Which pipeline tools and repositories do the teams use, and do the workflows accept a version input?
2. Which LLM route is approved, and what data may it see?
3. How do we identify approvers: AD groups, CODEOWNERS, or another source?
4. Is a second approver mandatory for PROD, and are there change-freeze windows?
5. Which change-management system must each deployment be linked to?
6. Where may the tool and its database be hosted, and what are the audit retention requirements?
7. Which environments and promotion paths does each team actually have?

---

## 9. Quick checklist for onboarding a team

- [ ] Add one manifest per component (`apps/`).
- [ ] Add the team policy (environments, approvers, mandatory checks).
- [ ] Confirm the deploy adapter exists for their pipeline tool; if not, add one.
- [ ] Confirm checks exist for each component type; add any extra checks in the manifest.
- [ ] Map approvers to SSO groups.
- [ ] Protect the target environments in the pipeline.
- [ ] Run a dry-run request end to end before the first real one.
