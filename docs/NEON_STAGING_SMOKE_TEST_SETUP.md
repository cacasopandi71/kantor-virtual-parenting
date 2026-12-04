# Neon staging synthetic smoke test

Workflow: `.github/workflows/neon-staging-synthetic-smoke.yml`

The workflow is deliberately staging-only. It pins the PostgreSQL hostname to
`ep-muddy-lab-biju22j8.c-5.ap-southeast-1.aws.neon.tech`, the S3 endpoint to
`https://br-green-bread-bizztdvg.storage.c-5.ap-southeast-1.aws.neon.tech`, the
region to `ap-southeast-1`, and the object bucket to `kvp-staging-artifacts`.
Do not reuse these credentials for production.

## Required GitHub Actions repository secrets

Configure the following under GitHub repository Settings → Secrets and variables
→ Actions → Repository secrets:

| Secret name | Value source / purpose |
| --- | --- |
| `NEON_STAGING_DATABASE_URL` | Connection string for the Neon **staging branch only**. Host must be the pinned staging hostname. |
| `NEON_STAGING_S3_ENDPOINT` | Must equal the pinned staging branch endpoint above. |
| `NEON_STAGING_AWS_REGION` | Must equal `ap-southeast-1`. |
| `NEON_STAGING_AWS_ACCESS_KEY_ID` | Access key scoped to the staging object-storage credentials. |
| `NEON_STAGING_AWS_SECRET_ACCESS_KEY` | Secret key paired with the staging access key. |

Never paste secret values into issues, pull requests, workflow files, or chat.
Do not use the production database URL, production `uploads` bucket, or
production object-storage credentials.

## Execution and expected result

Run the workflow manually from branch `feat/neon-queue-repository-v1`, or let
the path-filtered push trigger it. It creates one uniquely named synthetic batch
and job, generates a two-second test MP4 locally, processes at most one job,
uploads to the private staging bucket, downloads it, and verifies SHA-256.

Expected success output includes `SMOKE_TEST=PASS`, `JOB_STATUS=qc_passed`,
the staging bucket/key, and matching SHA-256. A successful smoke test does not
approve, publish, upload to Drive, merge, or deploy anything.

If a secret is missing, the validation step fails before database connection
or object upload. After configuring secrets, re-run the same workflow.
