using './main.bicep'

param environmentName = 'dev'
param vnetAddressPrefix = '10.20.0.0/16'
param logLevel = 'DEBUG'
// A deleted dev vault must not block a new deploy for 90 days.
param keyVaultPurgeProtection = false
param databaseAdminPassword = readEnvironmentVariable('TALENTMATCH_DATABASE_ADMIN_PASSWORD')
param tlsCertificatePfxBase64 = readEnvironmentVariable('TALENTMATCH_TLS_PFX_BASE64', '')
param tlsCertificatePassword = readEnvironmentVariable('TALENTMATCH_TLS_PFX_PASSWORD', '')
