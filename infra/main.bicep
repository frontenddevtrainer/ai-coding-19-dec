// TalentMatch platform for one environment (dev or test) in UK South.
// The environments differ only in parameter values: see dev.bicepparam and test.bicepparam.

targetScope = 'resourceGroup'

@allowed(['dev', 'test'])
param environmentName string

@description('All resources are in UK South. Geo-redundant copies go to the paired region, UK West.')
@allowed(['uksouth'])
param location string = 'uksouth'

param vnetAddressPrefix string
param logRetentionDays int = 30
param logLevel string = 'INFO'

@description('GUID of the Entra ID tenant that signs users in. It is a public value.')
@minLength(36)
@maxLength(36)
param entraTenantId string
@description('Client ID (GUID) of the API app registration. In v2.0 tokens the aud claim has this value. Do not use the api:// URI. It is a public value.')
@minLength(36)
@maxLength(36)
param entraApiAudience string

@description('Object ID (GUID) of the Entra ID security group of the recruiter role. It is a public value.')
@minLength(36)
@maxLength(36)
param entraGroupRecruiter string
@description('Object ID (GUID) of the Entra ID security group of the hiring manager role. It is a public value.')
@minLength(36)
@maxLength(36)
param entraGroupHiringManager string
@description('Object ID (GUID) of the Entra ID security group of the HR admin role. It is a public value.')
@minLength(36)
@maxLength(36)
param entraGroupHrAdmin string
@description('Object ID (GUID) of the Entra ID security group of the IG auditor role. It is a public value.')
@minLength(36)
@maxLength(36)
param entraGroupIgAuditor string

param postgresSkuName string = 'Standard_B1ms'
@allowed(['Burstable', 'GeneralPurpose', 'MemoryOptimized'])
param postgresTier string = 'Burstable'
param postgresStorageGb int = 32
@allowed(['Enabled', 'Disabled'])
param postgresGeoRedundantBackup string = 'Enabled'
param databaseAdminLogin string = 'talentmatch_admin'
@secure()
param databaseAdminPassword string

param storageSkuName string = 'Standard_GRS'
param keyVaultPurgeProtection bool = true
@description('Decision AD-2 (LLM provider) is open. Use false to skip the private LLM endpoint.')
param llmEndpointEnabled bool = true

@description('Use false for the first deploy. It makes the base resources and the container registry. Push the images, then deploy again with true.')
param deployApps bool = true
param backendImage string = ''
param webImage string = ''
param apiMaxReplicas int = 3

@allowed(['Detection', 'Prevention'])
param wafMode string = 'Prevention'
param gatewayMinCapacity int = 1
param gatewayMaxCapacity int = 2
@secure()
param tlsCertificatePfxBase64 string = ''
@secure()
param tlsCertificatePassword string = ''

var namePrefix = 'tm-${environmentName}'
var uniqueSuffix = take(uniqueString(resourceGroup().id), 6)
var acrPullRole = '7f951dda-4ed3-4680-a7ca-43fe172d538d'

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-${namePrefix}'
  location: location
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: logRetentionDays }
}

resource appIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${namePrefix}'
  location: location
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: take('acr${replace(namePrefix, '-', '')}${uniqueSuffix}', 50)
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource registryPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: registry
  name: guid(registry.id, appIdentity.id, acrPullRole)
  properties: {
    principalId: appIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRole)
  }
}

module network 'modules/network.bicep' = {
  name: 'network'
  params: { location: location, namePrefix: namePrefix, addressPrefix: vnetAddressPrefix }
}

module data 'modules/data.bicep' = {
  name: 'data'
  params: {
    location: location
    namePrefix: namePrefix
    uniqueSuffix: uniqueSuffix
    tenantId: tenant().tenantId
    privateEndpointSubnetId: network.outputs.privateEndpointSubnetId
    dnsZoneIds: network.outputs.dnsZoneIds
    appIdentityPrincipalId: appIdentity.properties.principalId
    postgresSkuName: postgresSkuName
    postgresTier: postgresTier
    postgresStorageGb: postgresStorageGb
    postgresGeoRedundantBackup: postgresGeoRedundantBackup
    postgresAdminLogin: databaseAdminLogin
    postgresAdminPassword: databaseAdminPassword
    storageSkuName: storageSkuName
    keyVaultPurgeProtection: keyVaultPurgeProtection
  }
}

module llm 'modules/llm.bicep' = if (llmEndpointEnabled) {
  name: 'llm'
  params: {
    location: location
    namePrefix: namePrefix
    uniqueSuffix: uniqueSuffix
    privateEndpointSubnetId: network.outputs.privateEndpointSubnetId
    dnsZoneId: network.outputs.dnsZoneIds.openai
    appIdentityPrincipalId: appIdentity.properties.principalId
  }
}

// Platform variables: API, worker aur migration job teeno ko milte hain.
var platformEnv = [
  { name: 'TALENTMATCH_KEY_VAULT_URL', value: data.outputs.keyVaultUrl }
  { name: 'TALENTMATCH_DATABASE_HOST', value: data.outputs.databaseHost }
  { name: 'TALENTMATCH_DATABASE_NAME', value: data.outputs.databaseName }
  // The admin login is a temporary choice. The schema story creates a least-privilege user.
  { name: 'TALENTMATCH_DATABASE_USER', value: databaseAdminLogin }
  { name: 'TALENTMATCH_SERVICE_BUS_NAMESPACE', value: data.outputs.serviceBusNamespace }
  { name: 'TALENTMATCH_STORAGE_ACCOUNT_NAME', value: data.outputs.storageAccountName }
  { name: 'TALENTMATCH_LOG_LEVEL', value: logLevel }
  // Picks the user-assigned identity for DefaultAzureCredential.
  { name: 'AZURE_CLIENT_ID', value: appIdentity.properties.clientId }
]

// Sign-in variables: sirf API ko chahiye (least privilege). Worker aur job ko nahi milte.
var authEnv = [
  { name: 'TALENTMATCH_ENTRA_TENANT_ID', value: entraTenantId }
  { name: 'TALENTMATCH_ENTRA_API_AUDIENCE', value: entraApiAudience }
  { name: 'TALENTMATCH_ENTRA_GROUP_RECRUITER', value: entraGroupRecruiter }
  { name: 'TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER', value: entraGroupHiringManager }
  { name: 'TALENTMATCH_ENTRA_GROUP_HR_ADMIN', value: entraGroupHrAdmin }
  { name: 'TALENTMATCH_ENTRA_GROUP_IG_AUDITOR', value: entraGroupIgAuditor }
]

module apps 'modules/apps.bicep' = if (deployApps) {
  name: 'apps'
  params: {
    location: location
    namePrefix: namePrefix
    vnetId: network.outputs.vnetId
    appsSubnetId: network.outputs.appsSubnetId
    logAnalyticsName: logAnalytics.name
    identityId: appIdentity.id
    registryServer: registry.properties.loginServer
    backendImage: backendImage
    webImage: webImage
    platformEnv: platformEnv
    apiEnv: concat(platformEnv, authEnv)
    apiMaxReplicas: apiMaxReplicas
  }
  dependsOn: [registryPull]
}

module gateway 'modules/gateway.bicep' = if (deployApps) {
  name: 'gateway'
  params: {
    location: location
    namePrefix: namePrefix
    uniqueSuffix: uniqueSuffix
    gatewaySubnetId: network.outputs.gatewaySubnetId
    webFqdn: apps!.outputs.webFqdn
    apiFqdn: apps!.outputs.apiFqdn
    wafMode: wafMode
    minCapacity: gatewayMinCapacity
    maxCapacity: gatewayMaxCapacity
    tlsCertificatePfxBase64: tlsCertificatePfxBase64
    tlsCertificatePassword: tlsCertificatePassword
  }
}

output registryName string = registry.name
output registryLoginServer string = registry.properties.loginServer
output apiAppName string = deployApps ? apps!.outputs.apiAppName : ''
output webAppName string = deployApps ? apps!.outputs.webAppName : ''
output workerAppName string = deployApps ? apps!.outputs.workerAppName : ''
output migrationJobName string = deployApps ? apps!.outputs.migrationJobName : ''
output gatewayHostname string = deployApps ? gateway!.outputs.hostname : ''
