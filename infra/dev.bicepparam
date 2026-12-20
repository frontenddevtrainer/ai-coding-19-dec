using './main.bicep'

param environmentName = 'dev'
param vnetAddressPrefix = '10.20.0.0/16'
param logLevel = 'DEBUG'
// Ye public values hain, secret nahi. Dekho "Sign-in with Entra ID" infra/README.md mein.
param entraTenantId = readEnvironmentVariable('TALENTMATCH_ENTRA_TENANT_ID')
param entraApiAudience = readEnvironmentVariable('TALENTMATCH_ENTRA_API_AUDIENCE')
param entraGroupRecruiter = readEnvironmentVariable('TALENTMATCH_ENTRA_GROUP_RECRUITER')
param entraGroupHiringManager = readEnvironmentVariable('TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER')
param entraGroupHrAdmin = readEnvironmentVariable('TALENTMATCH_ENTRA_GROUP_HR_ADMIN')
param entraGroupIgAuditor = readEnvironmentVariable('TALENTMATCH_ENTRA_GROUP_IG_AUDITOR')
// A deleted dev vault must not block a new deploy for 90 days.
param keyVaultPurgeProtection = false
param databaseAdminPassword = readEnvironmentVariable('TALENTMATCH_DATABASE_ADMIN_PASSWORD')
param tlsCertificatePfxBase64 = readEnvironmentVariable('TALENTMATCH_TLS_PFX_BASE64', '')
param tlsCertificatePassword = readEnvironmentVariable('TALENTMATCH_TLS_PFX_PASSWORD', '')
