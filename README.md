# CollisionLab

**Cross-repository release risk intelligence for Bitbucket.**

The final release can be compatible while every deployment path to it fails.

CollisionLab is an Atlassian Forge application that analyzes
interactions between open pull requests across repositories,
identifies modeled compatibility conflicts, and simulates
deployment sequences and potential fixes before deployment.

Built for Atlassian Codegeist 2026.

## The problem

Pull requests are typically reviewed within individual repositories.
However, independently developed changes can interact across
service boundaries, infrastructure, and event-driven systems.

A successful individual code review does not necessarily establish
that a coordinated release is compatible.

## What CollisionLab detects

| Scenario | Detection |
|---|---|
| Combined conflict | Changes that pass individually but conflict together |
| Deployment-order constraint | Changes that require a specific deployment sequence |
| Stateful rollback trap | Retained events that make rollback incompatible |
| Release deadlock | A compatible final state with no compatible sequential deployment path |

## How it works

1. Discover open pull requests across a Bitbucket workspace.
2. Retrieve supported configuration and contract files at Git revisions.
3. Extract modeled dependencies and compatibility constraints.
4. Evaluate individual and combined release states.
5. Analyze intermediate deployment states and deployment sequences.
6. Present findings, revision evidence, and hypothetical fixes.

The application does not merge PRs, modify repositories,
or execute deployments.

## Key differentiator

CollisionLab analyzes not only the proposed final state,
but also the intermediate states required to reach it.

Its compatibility simulator allows engineers to evaluate
hypothetical fixes without modifying their pull requests.

## Runtime-validated experiment

Three services implemented using JavaScript and Python:

- Payment depends on Order.
- Order depends on Inventory.
- Inventory depends on Payment.

All three PRs introduce v2 interfaces while requiring v2
from their respective downstream dependencies.

Although the final combined state is compatible, every
sequential deployment order initially fails.

Introducing a backward-compatible fallback in Payment
creates one compatible deployment sequence:

Payment -> Inventory -> Order

| Metric | Original | Repaired |
|---|---:|---:|
| Release states evaluated | 8 | 8 |
| Dependency probes | 24 | 24 |
| Compatible release states | 2/8 | 4/8 |
| Compatible deployment sequences | 0/6 | 1/6 |

All 28 state and sequence predictions across these two
controlled scenarios matched runtime-derived results.

The runtime experiment uses actual local HTTP service
processes. Deployment-sequence compatibility is derived
from the observed intermediate states; it is not a
production deployment experiment.

## Reproduce the benchmark

Requirements:

- Python 3
- Node.js 22

Clone this repository and run:

    cd evidence
    python3 replay_release_http.py
    python3 replay_release_http.py --payment-revision 601a69d

No Bitbucket credentials or access to private repositories
are required.

The standalone runner uses exported, commit-pinned source
and contract snapshots with SHA-256 integrity checks.

Expected results:

- Original: 0/6 compatible deployment sequences.
- Repaired: 1/6 compatible deployment sequences.

Replay results are written to replayed-deadlock.json
and replayed-repaired.json.

## Try CollisionLab

1. Install the application using the installation link
   provided in the Codegeist submission.
2. Open CollisionLab from the Bitbucket workspace Apps section.
3. Select Explore demo scenarios to inspect four built-in examples.
4. Inspect the Release deadlock finding.
5. Try the Payment-to-Order v1 compatibility fallback.
6. Observe the change from zero to one compatible deployment sequence.

Select Scan workspace to analyze supported configurations
and contracts in actual open pull requests.

Demo mode uses synthetic examples and is explicitly labeled.

## Architecture

- Atlassian Forge
- Bitbucket REST APIs
- Forge UI Kit
- JavaScript deterministic analysis engines
- JSON configuration and contract parsers
- Independent Python and Node.js runtime verification

## Validation

- 73 passing automated tests at release v1.1-codegeist.
- Forge lint completed without issues.
- Production deployment and installation verified.
- Live workspace demonstration: 12 repositories,
  9 supported pull requests, and 4 analyzed groups.
- Standalone reproducible HTTP benchmark.

## Scope and limitations

CollisionLab supports selected queue/worker configurations,
CloudFormation JSON patterns, event contracts, and declared
service-interface compatibility contracts.

It is language-independent at the contract level, but does
not perform arbitrary semantic analysis of application code.

Results depend on the completeness and accuracy of supported
inputs. Compatibility findings are not guarantees of
production deployment safety.

Release-group analysis is bounded to six services.
Unsupported or insufficient inputs are not treated as proof
of compatibility.

## Privacy

CollisionLab is designed as a read-only application.

See the [Privacy Policy](privacy.md).

## Author

Mounika Ganjikunta | Mounika Labs
