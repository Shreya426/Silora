# Supabase setup and release checks

Run PowerShell from the repository root. Start with [local development](development.md). Never paste command output containing keys into tickets or logs.

## Local development

Install Docker Desktop with Linux containers and start it. Use the locked CLI from the repository root.

```powershell
npm.cmd ci
npx.cmd supabase --version
docker version
npx.cmd supabase start
npx.cmd supabase status
npx.cmd supabase migration list
npx.cmd supabase db lint
npx.cmd supabase test db
```

On an existing local instance first inspect migration history and back up local work. Use `npx.cmd supabase migration up` for pending changes. Only on a disposable local stack, `npx.cmd supabase db reset` destroys and rebuilds the local database. Never use reset on a hosted project. Stop with `npx.cmd supabase stop`.

Local API defaults to http://127.0.0.1:54321. Use the URL and publishable key shown in status. For SQL use the local database connection printed by status on port 54322. Keep connection credentials out of application files. Check that /auth/v1/.well-known/jwks.json returns an ES256 or RS256 public key. Legacy symmetric signing is intentionally unsupported. If required, configure a local asymmetric signing key via the [CLI configuration](https://supabase.com/docs/guides/local-development/cli/config) and keep the private key outside Git. Do not print private keys in shared terminals.

```powershell
(Invoke-RestMethod http://127.0.0.1:54321/auth/v1/.well-known/jwks.json).keys | Select-Object kid,alg
node supabase/tests/replay.mjs
```

The second command runs a disposable PGlite database without Docker. It executes all migrations and the same assertions with simplified Auth identities, Storage tables, operation helper and assertion functions. It cannot certify the installed Storage version, pgTAP environment, Auth delivery, network or service grants. Use [Supabase database testing](https://supabase.com/docs/guides/database/testing) for the full suite. Tests create synthetic records in a rolled-back transaction. Run only on an isolated test database.

## Hosted project preparation

1. Use a separate development project. In Dashboard → project → Connect copy Project URL to NEXT_PUBLIC_SUPABASE_URL and SUPABASE_URL in the single repository-root .env. Use the API origin without /rest/v1. Under Settings → API Keys → Publishable keys, copy the sb_publishable_ value to NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY and SUPABASE_PUBLISHABLE_KEY respectively. Set SUPABASE_SECRET_KEY for the FastAPI Storage adapter. Never expose privileged credentials to Next.js.
2. Under Authentication → Sign In / Providers enable email and password with confirmation. In URL Configuration set the Site URL to http://localhost:3000/login for development and allow only exact trusted redirects. Use the standard confirmation link and sign in after verification. Use the local mail viewer from CLI status for local confirmation. Set a 12-character minimum and configure SMTP, abuse controls and rate limits before public signup.
3. Under Project Settings → JWT Keys verify the current asymmetric key and key ID. The API derives issuer and JWKS from SUPABASE_URL. If provided, SUPABASE_JWKS_URL must equal the project URL followed by /auth/v1/.well-known/jwks.json. For legacy projects review [rotation](https://supabase.com/docs/guides/auth/signing-keys) before changing signing mode. Never import a hosted private key into Silora.
4. NEXT_PUBLIC_API_URL is your own FastAPI origin, normally http://localhost:8000. FRONTEND_ORIGIN is the exact browser origin, normally http://localhost:3000. Restart both processes. Keep silora_private out of Data API exposed schemas.
5. For administrative SQL use Connect → direct connection or session pooler with TLS and the database password from your password manager. The worker and storage broker each need a dedicated restricted database login. Keep migration credentials separate. See [service identities](railway.md).

### Review without applying

Get the project reference from Settings → General. Login uses a personal CLI access token, separate from API keys.

```powershell
npx.cmd supabase login
$ref = Read-Host "Development project reference"
npx.cmd supabase link --project-ref $ref
npx.cmd supabase migration list --remote
npx.cmd supabase db push --remote --dry-run
```

Stop here for approval. Compare history and remote schema before any write. The unchanged 0001 alone has incomplete workspace RLS. Keep public access disabled during deployment of the chain. The next migration renames two relations, restricts grants, adds profile provisioning, role checks, tenant constraints and revision metadata. The third migration replaces object policies and adds two private buckets. Apply the artifact scope correction and investigation workspace migration in timestamp order. See [Google setup and verification](investigations.md). Rehearse on a disposable clone, check Storage helper availability and existing permissive policies, take a backup and review [upgrade requirements](architecture/data-model.md). Never repair migration history blindly. No hosted changes are authorized by this guide.

## Integration acceptance

Register two synthetic users, confirm email, log in and refresh the dashboard. Verify logout prevents re-entry. With each caller's own authenticated SDK session, invoke create_workspace with a synthetic workspace_name. Check GET /api/v1/me and the workspace membership endpoint with the same access token. Expect 200 for self and own workspace, 403 across tenants and 401 without a token. Revoke membership and repeat. Use disposable Storage fixtures to verify listing, denial of cross-tenant reads, denial of client signing and administrator-only artifact removal. Rehearse signer rotation and verify rejection of expired tokens. No customer data is needed.

[Official key guide](https://supabase.com/docs/guides/api/api-keys) · [Migrations](https://supabase.com/docs/guides/deployment/database-migrations) · [Storage helpers](https://supabase.com/docs/guides/storage/schema/helper-functions)
