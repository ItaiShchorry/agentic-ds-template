# claims/ — milestone leases and PR-number ranges (team mode)

Solo mode: ignore this directory; one decider allocates every PR number and wave.
Team mode: several deciders may run milestones in parallel. Without a lease they collide on
PR numbers, ROADMAP rows and waves. A claim is a small file merged on `main`: the merge is the
lease. **Status: design proposal, not yet tried** (docs/TEMPLATE_NOTES.md §Known gaps).

## The file
`plan/claims/M<n>.toml`, created by a `plan/claim-m<n>` PR and approved by the milestone DRI
(`OWNERS.toml` role `milestone_dri`):
```toml
milestone = "M3"
decider = "<person or session owner>"   # who runs this milestone's decider sessions
dri = "<person>"                         # milestone DRI (OWNERS.toml)
pr_range = [300, 349]                    # PR numbers this milestone may allocate
claimed = "2026-01-15"
expires = "2026-02-15"                   # renew by PR; an expired lease may be taken over
status = "active"                        # active | released
```

## Rules
1. A decider allocates PR numbers only inside its range, and edits only its milestone's
   ROADMAP rows.
2. Ranges never overlap. The claim PR's reviewer checks the existing files.
3. A cross-milestone dependency goes through a ruling (`rulings/`) or the inbox, never a direct
   edit of the other milestone's rows or task files.
4. Release the lease (`status = "released"`) in the milestone's close-out PR.
5. Spikes need no PR range: their ids are `S<milestone>-<k>`, registered by the spike-proposal
   issue (pre-registration) before the run.
