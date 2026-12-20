# Infrastructure (Azure UK South)

Bicep templates for one environment. The `dev` and `test` environments use the same templates. Only the parameter values are different: [dev.bicepparam](dev.bicepparam) and [test.bicepparam](test.bicepparam).

## Resources

| Resource | Network access |
|---|---|
| Container Apps environment with the web app, the API, the worker and the migration job | VNet only. No public address. |
| Application Gateway (WAF v2) | The only public entry point. It ends TLS. `/api/*` goes to the API and all other paths go to the web app. |
| PostgreSQL Flexible Server 16 with pgvector allowed | Private endpoint. Public access is off. |
| Storage account with the `documents` container | Private endpoint. Public access is off. Keys are off. |
| Key Vault | Private endpoint. Public access is off. |
| Azure OpenAI account (optional, see `llmEndpointEnabled`) | Private endpoint. Public access is off. |
| Service Bus namespace (Standard) | Public endpoint. Keys are off. Entra ID only. |
| Container Registry, Log Analytics workspace, managed identity | — |

All resources are in UK South. The disaster recovery copies are in UK West, the paired region:

- PostgreSQL has geo-redundant backups.
- The storage account is GRS.

## First deploy of an environment

The container apps need images, and the images need the registry. Thus the first deploy has two parts.

1. Create the resource group in UK South.
2. Make a TLS certificate file (PFX). For dev, use a self-signed certificate. Browsers show a warning for it.
   ```bash
   openssl req -x509 -newkey rsa:2048 -nodes -keyout dev.key -out dev.crt -days 90 -subj "/CN=talentmatch-dev"
   openssl pkcs12 -export -out dev.pfx -inkey dev.key -in dev.crt -password pass:CHOOSE-A-PASSWORD
   ```
   Do not commit these files. `.gitignore` blocks `*.pfx`, `*.key` and `*.pem`.
3. Set the secret parameters as environment variables:
   ```bash
   export TALENTMATCH_DATABASE_ADMIN_PASSWORD='...'
   export TALENTMATCH_TLS_PFX_BASE64="$(base64 < dev.pfx | tr -d '\n')"
   export TALENTMATCH_TLS_PFX_PASSWORD='CHOOSE-A-PASSWORD'
   export TALENTMATCH_ENTRA_TENANT_ID='<tenant-guid>'
   export TALENTMATCH_ENTRA_API_AUDIENCE='<api-client-guid>'
   export TALENTMATCH_ENTRA_GROUP_RECRUITER='<group-object-guid>'
   export TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER='<group-object-guid>'
   export TALENTMATCH_ENTRA_GROUP_HR_ADMIN='<group-object-guid>'
   export TALENTMATCH_ENTRA_GROUP_IG_AUDITOR='<group-object-guid>'
   ```
4. Deploy the base resources, without the apps:
   ```bash
   az deployment group create --resource-group <rg> --name talentmatch-dev \
     --template-file infra/main.bicep --parameters infra/dev.bicepparam deployApps=false
   ```
5. Build and push the first images. Use the registry name from the deployment output `registryName`:
   ```bash
   az acr login --name <registry>
   docker build -t <registry>.azurecr.io/talentmatch-api:first backend
   docker build -t <registry>.azurecr.io/talentmatch-web:first frontend \
     --build-arg VITE_ENTRA_TENANT_ID=<tenant-guid> \
     --build-arg VITE_ENTRA_CLIENT_ID=<spa-client-guid> \
     --build-arg VITE_ENTRA_API_SCOPE=api://<api-client-guid>/access_as_user
   docker push <registry>.azurecr.io/talentmatch-api:first
   docker push <registry>.azurecr.io/talentmatch-web:first
   ```
6. Deploy again with the apps:
   ```bash
   az deployment group create --resource-group <rg> --name talentmatch-dev \
     --template-file infra/main.bicep --parameters infra/dev.bicepparam \
     backendImage=<registry>.azurecr.io/talentmatch-api:first \
     webImage=<registry>.azurecr.io/talentmatch-web:first
   ```
   The deployment name must be `talentmatch-dev`. The pipeline reads the outputs from this deployment.

Key Vault and the storage account have no public access. A person who must read them directly needs a computer in the VNet. A deployment can still write the database password secret.

## Sign-in with Entra ID

Users sign in with Microsoft Entra ID. Bicep cannot create app registrations. A tenant administrator makes them by hand, one set for each environment.

1. Register the API app. Name it `talentmatch-api-<env>`.
   - Copy the Application (client) ID of the API app. This GUID is `entraApiAudience`. A v2.0 token has this GUID in the `aud` claim.
   - Set the Application ID URI. Example: `api://<api-client-guid>`. Only the SPA scope uses this URI. Do not use it as `entraApiAudience`.
   - Under "Expose an API", add the scope `access_as_user`.
   - In the manifest, set `requestedAccessTokenVersion` to `2`. The API accepts v2.0 tokens only.
2. Register the SPA app. Name it `talentmatch-web-<env>`.
   - Add a "Single-page application" platform. Set the redirect URI to the public address of the gateway.
   - Do not enable implicit grant. The SPA uses the authorization code flow with PKCE.
   - Give the SPA the permission `access_as_user` of the API app. Grant admin consent.
3. Put the values in the deployment. All of them are public. None of them is a secret.

| Value | Where it goes |
|---|---|
| Tenant GUID | Bicep parameter `entraTenantId` (from `TALENTMATCH_ENTRA_TENANT_ID`). The web build uses `VITE_ENTRA_TENANT_ID`. |
| API audience | Client ID (GUID) of the API app. Bicep parameter `entraApiAudience` (from `TALENTMATCH_ENTRA_API_AUDIENCE`). Not the `api://` URI. |
| SPA client GUID | Web build argument `VITE_ENTRA_CLIENT_ID`. |
| API scope | Web build argument `VITE_ENTRA_API_SCOPE` (GitHub variable `ENTRA_API_SCOPE`). This is the only place for the `api://` URI. Example: `api://<api-client-guid>/access_as_user`. |

The templates put the sign-in values (tenant, audience and role groups) in the container environment of the API only. The worker and the migration job get the platform variables only.

Startup checks the format only. The API stops if a value is missing or is not a GUID. A wrong GUID that has the right format starts the API. Then each request gets 401, or the user has no roles.

## Roles with Entra ID groups

The API gets the roles of a user from the `groups` claim of the access token. A tenant administrator does these steps for each environment.

1. Create four security groups. Example names: `talentmatch-recruiter-<env>`, `talentmatch-hiring-manager-<env>`, `talentmatch-hr-admin-<env>` and `talentmatch-ig-auditor-<env>`.
2. Add the users to the groups. A user can be in more than one group.
3. Open the API app registration. Go to "Token configuration". Add a groups claim. Select "Security groups". Select the access token type.
4. Put the object ID of each group in the matching Bicep parameter.

| Role | Bicep parameter | Environment variable |
|---|---|---|
| `recruiter` | `entraGroupRecruiter` | `TALENTMATCH_ENTRA_GROUP_RECRUITER` |
| `hiring_manager` | `entraGroupHiringManager` | `TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER` |
| `hr_admin` | `entraGroupHrAdmin` | `TALENTMATCH_ENTRA_GROUP_HR_ADMIN` |
| `ig_auditor` | `entraGroupIgAuditor` | `TALENTMATCH_ENTRA_GROUP_IG_AUDITOR` |

Each group needs a different object ID. If two roles share an ID, the API does not start.

Known limit: group overage. A token has a limited number of groups. If a user is in too many groups, Entra ID removes the `groups` list from the token. The API does not call Microsoft Graph. This user has no roles. The log has the event `roles_unavailable` with the reason `group_overage`. To avoid this, keep users in few groups.

## Deploy pipeline

[deploy-dev.yml](../.github/workflows/deploy-dev.yml) runs when a change merges to `main`. The steps are:

1. Run all CI gates. The pipeline stops here if one gate fails.
2. Check that `ENTRA_TENANT_ID`, `ENTRA_SPA_CLIENT_ID` and `ENTRA_API_SCOPE` are not empty. The pipeline stops here if one is empty. Then build the backend and web images and push them to the registry. The tag is the commit hash.
3. Run the migration job with the new backend image. Wait for the result. The pipeline stops here if the migration fails.
4. Deploy the templates with the new image tags. A new revision takes traffic only when it is healthy. If it is not healthy, the deployment fails and the old revision keeps the traffic.
5. Run the smoke test through the gateway: `/api/health` and `/`.

Set up the GitHub environment `dev` one time:

| Type | Name | Value |
|---|---|---|
| Variable | `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | Of an Entra ID app registration with a federated credential. The subject is `repo:frontenddevtrainer/ai-coding-19-dec:environment:dev`. |
| Variable | `AZURE_RESOURCE_GROUP` | Name of the resource group. |
| Variable | `ENTRA_TENANT_ID`, `ENTRA_API_AUDIENCE` | Tenant GUID and client ID (GUID) of the API app. Same values as in the first deploy. |
| Variable | `ENTRA_GROUP_RECRUITER`, `ENTRA_GROUP_HIRING_MANAGER`, `ENTRA_GROUP_HR_ADMIN`, `ENTRA_GROUP_IG_AUDITOR` | Object IDs of the four role groups. Same values as in the first deploy. |
| Variable | `ENTRA_SPA_CLIENT_ID`, `ENTRA_API_SCOPE` | Client ID of the SPA app registration, and the API scope (`api://<api-client-guid>/access_as_user`). The web image build uses them. The deploy stops if one of them or `ENTRA_TENANT_ID` is empty. |
| Secret | `TALENTMATCH_DATABASE_ADMIN_PASSWORD` | Same value as in the first deploy. |
| Secret | `TALENTMATCH_TLS_PFX_BASE64`, `TALENTMATCH_TLS_PFX_PASSWORD` | Same values as in the first deploy. |

The app registration needs the roles Contributor and Role Based Access Control Administrator on the resource group. The templates create role assignments.

## Known limits

- The templates build and lint with no warnings. Nobody has deployed them to an Azure subscription yet. Expect small fixes on the first real deploy.
- The Service Bus Standard tier has no private endpoint. Use the Premium tier and a private endpoint for production.
- TLS ends at the gateway. The traffic from the gateway to the apps is HTTP inside the VNet.
- The applications use the database admin login for now. The schema story must create a user with fewer rights.
- The LLM account depends on decision AD-2 (LLM provider). Set `llmEndpointEnabled` to `false` to skip it.
- The disaster recovery design uses geo-redundant backups. It has no read replica in UK West. The RPO and RTO targets in the architecture plan are not tested.
- The worker does not process jobs and the migration job has no migrations. The container platform runs them so that the deploy path is complete.
- The network has no network security groups yet.
