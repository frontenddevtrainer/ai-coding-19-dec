using './main.bicep'

param environmentName = 'test'
param vnetAddressPrefix = '10.21.0.0/16'
param logLevel = 'INFO'
param databaseAdminPassword = readEnvironmentVariable('TALENTMATCH_DATABASE_ADMIN_PASSWORD')
param tlsCertificatePfxBase64 = readEnvironmentVariable('TALENTMATCH_TLS_PFX_BASE64', '')
param tlsCertificatePassword = readEnvironmentVariable('TALENTMATCH_TLS_PFX_PASSWORD', '')
