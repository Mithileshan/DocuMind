# GitHub workflow

Phase 1 checkpoint process.

1. Check GitHub authentication, verified Git author identity, current repository, origin, hooks and contribution policies.
2. Follow the backlog dependency order. Stage the smallest verified epic and inspect staged paths and diffs.
3. Run relevant tests and full regression at each epic, then record review, acceptance evidence and documentation updates.
4. Commit with the authorized identity and inspect author, committer, message and changed paths before pushing.
5. Verify the repository and origin again immediately before push, then confirm the remote branch tip and commit metadata.

Keep secrets, virtual environments, model weights, local data, caches and private datasets out of commits. Do not rewrite remote history. Existing repository policies govern attribution and commits.
