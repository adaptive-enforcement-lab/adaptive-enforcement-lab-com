---
title: Manual Rollback and Security Checklist
description: >-
  Emergency rollback workflows with approval gates, multi-environment deployment security checklist, and common deployment pattern mistakes to avoid
provenance: human
---

!!! warning "Test Rollback Before Production"

    Test manual rollback workflows in non-production environments first. Verify health checks detect failures and traffic migration completes successfully before enabling automatic rollback in production.

Last steps of the [production deployment workflow](index.md):

```yaml
jobs:
  deploy-production:
    # ... job settings and earlier steps
    steps:
      # SECURITY: Post-deployment verification
      - name: Post-deployment verification
        run: |
          SERVICE_URL=$(gcloud run services describe ${{ vars.SERVICE_NAME }} \
            --region ${{ vars.GCP_REGION }} \
            --format 'value(status.url)')

          # Verify production health
          curl -f -s "${SERVICE_URL}/health" || {
            echo "::error::Post-deployment health check failed"
            exit 1
          }

          # Verify version endpoint
          DEPLOYED_COMMIT=$(curl -s "${SERVICE_URL}/version" | jq -r '.commit')
          if [[ "${DEPLOYED_COMMIT}" != "${{ github.sha }}" ]]; then
            echo "::error::Deployed commit mismatch"
            exit 1
          fi

          echo "Post-deployment verification passed"

  # Job 4: Rollback on failure
  rollback:
    needs: [deploy-production]
    runs-on: ubuntu-latest
    if: failure()
    environment:
      name: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Authenticate to Google Cloud
        uses: google-github-actions/auth@55bd3a7c6e2ae7cf1877fd1ccb9d54c0503c457c  # v2.1.2
        with:
          workload_identity_provider: ${{ secrets.GCP_WORKLOAD_IDENTITY_PROVIDER }}
          service_account: ${{ secrets.GCP_SERVICE_ACCOUNT_PRODUCTION }}

      - name: Set up Cloud SDK
        uses: google-github-actions/setup-gcloud@98ddc00a17442e89a24bbf282954a3b65ce6d200  # v2.1.0

      # SECURITY: Automatic rollback to previous stable revision
      - name: Rollback to previous revision
        run: |
          # Get previous stable revision (second in list)
          PREVIOUS_REVISION=$(gcloud run revisions list \
            --service ${{ vars.SERVICE_NAME }} \
            --region ${{ vars.GCP_REGION }} \
            --format 'value(name)' \
            --limit 2 | tail -n 1)

          if [[ -z "${PREVIOUS_REVISION}" ]]; then
            echo "::error::No previous revision found for rollback"
            exit 1
          fi

          echo "Rolling back to revision: ${PREVIOUS_REVISION}"

          gcloud run services update-traffic ${{ vars.SERVICE_NAME }} \
            --region ${{ vars.GCP_REGION }} \
            --to-revisions "${PREVIOUS_REVISION}=100"

          echo "Rollback complete: 100% traffic to ${PREVIOUS_REVISION}"

      - name: Verify rollback health
        run: |
          SERVICE_URL=$(gcloud run services describe ${{ vars.SERVICE_NAME }} \
            --region ${{ vars.GCP_REGION }} \
            --format 'value(status.url)')

          # Verify service is healthy after rollback
          for i in {1..5}; do
            if curl -f -s -o /dev/null "${SERVICE_URL}/health"; then
              echo "Rollback health check passed"
              exit 0
            fi
            echo "Rollback health check attempt $i failed, retrying..."
            sleep 10
          done

          echo "::error::Rollback health check failed"
          exit 1
```

**Permissions**: `id-token: write` for OIDC, `contents: read` for code access.

**Environment Protection** (configure in Settings → Environments):

- **Staging**: No protection rules (auto-deploy)
- **Production**:
  - Required reviewers: `security-team`, `platform-leads`
  - Wait timer: 5 minutes
  - Deployment branches: `main` only

## Manual Rollback Workflow

Separate workflow for emergency rollback with approval gate.

```yaml
name: Emergency Rollback
on:
  workflow_dispatch:
    inputs:
      environment:
        description: 'Environment to rollback'
        required: true
        type: choice
        options:
          - staging
          - production
      revision:
        description: 'Revision name to rollback to (leave empty for previous)'
        required: false
        type: string

permissions:
  contents: read

jobs:
  rollback:
    runs-on: ubuntu-latest
    # SECURITY: Require approval for production rollbacks
    environment: ${{ github.event.inputs.environment }}
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Authenticate to Google Cloud
        uses: google-github-actions/auth@55bd3a7c6e2ae7cf1877fd1ccb9d54c0503c457c  # v2.1.2
        with:
          workload_identity_provider: ${{ secrets.GCP_WORKLOAD_IDENTITY_PROVIDER }}
          service_account: ${{ secrets.GCP_SERVICE_ACCOUNT }}

      - name: Set up Cloud SDK
        uses: google-github-actions/setup-gcloud@98ddc00a17442e89a24bbf282954a3b65ce6d200  # v2.1.0

      # SECURITY: List available revisions for visibility
      - name: List available revisions
        env:
          SERVICE_NAME: ${{ vars.SERVICE_NAME }}-${{ github.event.inputs.environment }}
        run: |
          echo "Available revisions for ${SERVICE_NAME}:"
          gcloud run revisions list \
            --service "${SERVICE_NAME}" \
            --region ${{ vars.GCP_REGION }} \
            --limit 10

      - name: Determine rollback target
        id: target
        env:
          SERVICE_NAME: ${{ vars.SERVICE_NAME }}-${{ github.event.inputs.environment }}
          REVISION: ${{ github.event.inputs.revision }}
        run: |
          if [[ -n "${REVISION}" ]]; then
            TARGET_REVISION="${REVISION}"
          else
            # Get previous revision (second in list)
            TARGET_REVISION=$(gcloud run revisions list \
              --service "${SERVICE_NAME}" \
              --region ${{ vars.GCP_REGION }} \
              --format 'value(name)' \
              --limit 2 | tail -n 1)
          fi

          echo "target-revision=${TARGET_REVISION}" >> $GITHUB_OUTPUT
          echo "Rolling back to: ${TARGET_REVISION}"

      # SECURITY: Perform rollback
      - name: Execute rollback
        env:
          SERVICE_NAME: ${{ vars.SERVICE_NAME }}-${{ github.event.inputs.environment }}
          TARGET_REVISION: ${{ steps.target.outputs.target-revision }}
        run: |
          gcloud run services update-traffic "${SERVICE_NAME}" \
            --region ${{ vars.GCP_REGION }} \
            --to-revisions "${TARGET_REVISION}=100"

          echo "Rollback complete: 100% traffic to ${TARGET_REVISION}"

      - name: Verify rollback
        env:
          SERVICE_NAME: ${{ vars.SERVICE_NAME }}-${{ github.event.inputs.environment }}
        run: |
          SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" \
            --region ${{ vars.GCP_REGION }} \
            --format 'value(status.url)')

          # Health check
          for i in {1..5}; do
            if curl -f -s -o /dev/null "${SERVICE_URL}/health"; then
              echo "Rollback health check passed"
              exit 0
            fi
            echo "Health check attempt $i failed, retrying..."
            sleep 10
          done

          echo "::error::Rollback health check failed"
          exit 1
```

## Security Checklist

Use this checklist to verify your deployment workflow follows security best practices.

### OIDC Security

- [ ] OIDC authentication configured (no stored service account keys)
- [ ] Workload Identity Federation trust policy restricts by environment
- [ ] Subject claim uses environment-level trust (`environment:production`)
- [ ] Token lifetime set to minimum required (default: 1 hour)
- [ ] Trust policy blocks pull requests from assuming role
- [ ] Service accounts follow least privilege (separate per environment)

### Environment Security

- [ ] Production environment configured with required reviewers
- [ ] Wait timer enabled (recommended: 5+ minutes for production)
- [ ] Deployment branches restricted (main/release branches only)
- [ ] Environment secrets used for production credentials
- [ ] Environment URLs configured for deployment tracking
- [ ] Approval gate tested and verified

### Deployment Security

- [ ] Container images scanned for vulnerabilities before deployment
- [ ] Images signed with keyless signing (Cosign)
