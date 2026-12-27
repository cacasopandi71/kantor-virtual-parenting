# YouTube PRIVATE CEO Preview

This feature branch adds a separate preview-upload path. It reuses the existing YouTube OAuth scopes:
- `youtube.upload` for resumable video insertion, with `privacyStatus=private`.
- `youtube.readonly` for channel identity, upload reconciliation, and status verification.

It does not request `youtube.force-ssl`, update privacy through the API, or delete videos through the API.

## Preconditions

- The canonical manifest is at `stage=ceo`, `status=waiting`.
- Video and JSON companion both exist in the configured `Menunggu-Review` folder.
- Drive metadata, companion manifest identity, SHA-256, production evidence, and Remotion review gate pass.
- Existing OAuth channel identity matches `YT_EXPECTED_CHANNEL_ID`.

## Run from a trusted runner

```bash
python -m pipeline.private_preview \
  --manifest state/manifests/<content-id>.json \
  --config config/drive.json \
  --after-save "python scripts/commit_preview_state.py"
```

The command saves an upload intent before calling YouTube. If a runner stops after YouTube accepted the upload, a retry searches for the exact ref and adopts one matching video; it never blindly uploads a second copy. Ambiguous or missing reconciliation results stop for manual inspection.

## CEO decision

The resulting video must remain PRIVATE while awaiting review. CEO watches it in YouTube Studio:
- Approved: CEO manually changes visibility to PUBLIC.
- Rejected: CEO manually deletes the video.
- No decision: leave PRIVATE.

The existing API scopes do not include `youtube.force-ssl`, so this implementation intentionally does not change privacy or delete videos through the API. CEO decision recording remains a separate dashboard/audit integration task.

The branch includes a manual `workflow_dispatch` workflow at `.github/workflows/youtube-private-preview.yml`. It is deliberately guarded to run only from `main` and only when dispatched by the repository owner. GitHub makes a workflow_dispatch workflow available for normal manual use only after the workflow file is present on the default branch; therefore this branch has not uploaded anything. A separate, explicit merge authorization is required before the manual upload workflow can be activated.\n\nThe current CEO decision mirror handles signed approval receipts only. Rejection and publication-state audit events still need a dashboard-side integration; until that exists, CEO must perform the visibility change/deletion manually and record the decision in the approved dashboard process.


## Auditable CEO decision

After the CEO manually changes visibility in YouTube Studio (approved → PUBLIC) or deletes the rejected video, run the manual workflow `.github/workflows/youtube-preview-ceo-decision.yml` on `main` with the content ID and decision. The workflow uses the existing `youtube.readonly` scope to verify the actual outcome:
- `approved` is recorded only if the video is PUBLIC and processing succeeded.
- `rejected` is recorded only if the video is no longer returned by YouTube (deleted).

The workflow records the GitHub-authenticated actor, decision, timestamp, video ID, and verified final state in the manifest. It cannot change visibility or delete anything. Conflicting decisions cannot overwrite the first recorded decision.
