# FDE Global Skill Version Governance · v1.0 (1.22.0)

## Four locations, one authoritative snapshot

Central GitHub main is the single approved distribution source (full commit + Git Skill tree + individual Git trees). Central local is a clean main checkout updated only by fast-forward. Business GitHub default branches retain managed Skills and independent assets; the central post-validation workflow opens sync PRs for registered opt-ins, not direct pushes to default branches. Business local is updated by the independent global client and checked against actual bytes/Git mode (only existing verified Windows checkout conversions and narrow ignored caches are permitted).

Version labels alone, a clean PR, a local lock, and a preview exit code do not prove freshness. A project can be current even with independent non-central Skills; known retired central Skill names must be reviewed, not automatically deleted or loaded under strict preflight. Conflicts block affected admission, preserve user assets and are explicitly reported.

## Independent pre-load commands

Bootstrap the globally installed client using the existing README installation or `fde-skills pull --apply` from a business project (old client auto-updates at the supported installation path). Before starting a new Agent process, from the actual project Git root use:

    fde-skills ensure
    fde-skills verify
    fde-skills run -- codex

- ensure: resolves current central main once, safely updates applicable local checkout(s), writes the project lock, then verifies actual managed trees, project remote and latest main. Nonzero on mismatch, conflict, unreachable source or missing permissions.
- verify / doctor: no Skills changes, strict checks (unlike legacy status/pull preview). doctor gives the same actionable checks/errors.
- run: ensure and strict admission, then launch the explicitly named new Agent command without a shell. In 2.0 the selected --path is the actual launch/development directory, and its effective AGENTS.md or AGENTS.override.md must include the exact guided entry from the verified central snapshot (central maintenance checkout excepted). Old or absent entries block launch; use authorized guided migration, not automatic AGENTS edits. See [guided development](guided-development.md). The project Git metadata lock is held until it exits; supported new client pull/ensure/run also respect the lock. Environment FDE_SKILLS_PINNED_COMMIT records the verified snapshot; it is not a signature or a host-enforced policy. A crash can leave a lock; inspect the owner and actual process before clearing it.
- audit: read-only current snapshot, current local path, registered remote projects and additional explicit `--local-path <root>` values; optional `--central-path <root>` or FDE_SKILLS_SOURCE. A local central checkout at the conventional ~/usr_local_project/fde-skills is discovered when present. Unconfigured or offline local machines are UNKNOWN, not CURRENT. Independent remote audit from central checkout: `python3 scripts/manage.py audit --main`.
- Explicit `--local-only` is for authorized isolated local work, still queries central main and verifies actual local trees; it cannot certify remote freshness. It is not the normal four-location route.

The client never resets/force-pushes, overwrites a conflict, starts an Agent on a nonzero preflight, auto-commits local business changes, or silently falls back to an old snapshot. If central main moves before launch, retry. Strict update recognizes central history rather than trusting a locally edited lock to authorize replacement. A preflight with no central checkout configured reports ACTIVE-PROJECT; CENTRAL-LOCAL-UNKNOWN, not four-location certification. If the project remote sync PR has not merged, strict launch is blocked even if local Skills have been updated. During a running task, use the pinned snapshot; on new session/recovery or safe stage transition recheck and reload. No check can guarantee a future main never changes, and cooperating locks do not prevent unrelated/manual editors or older clients from writing.

## GitHub distribution

`sync-main.yml` is triggered only by successful main push validation (hourly reconciliation of current main, or authorized manual dispatch, always with successful push CI). It reads the registered `auto_sync` flags, requires the existing cross-repo FDE_SYNC_TOKEN and scopes writes to independent sync branches/PRs. Main snapshots need no release. New main sync validates each managed Skill tree against central history, preserves independent assets, blocks unknown/retired same-name assets and competing sync PRs. A failed project does not stop independent registered projects. Existing tagged manual sync remains compatible.

    python3 scripts/manage.py sync --main --project Llkwvv/PrismPro
    python3 scripts/manage.py sync --main --project Llkwvv/PrismPro --apply

All registered projects in 1.22.0 are opted into PR creation, not default-branch auto-merge. Native GitHub auto-merge is only available when independently authorized per project (`auto_merge: true`), and strict required checks and repository auto-merge are verified. No bypass. Existing PRs/unknown branches require review. Actual merged default branch must be audited; PR creation does not count as current.

## Agent boundary and rollout

New project AGENTS references this protocol; existing AGENTS can be incrementally amended after project authorization. The preferred enforcement is an external launcher or a host pre-discovery hook calling the strict client. Do not depend on an old Skill to update itself. If an existing session already discovered Skills, run preflight and restart/reload before professional work; do not claim an already-loaded cache changed. ChatGPT/Codex IDE/cloud or other hosts without a pre-load hook need a verified host adapter or a fresh workspace handoff. GitHub-only review/agent environments use a trusted independent remote check plus their actual checkout verification; cannot assert local machines updated. No host hook is installed merely by pulling this Skill.

Central CI tests mechanisms with disposable Git repositories and synthetic remote cases. Actual client installation, authenticated workflow, project PR merge and local/host launch traces must be verified separately. Remote/token failures, project conflicts and offline machines are reported honestly. Existing Guard, independent stage approval, project branch protection, business files and release authorization remain unchanged.
