// Data services: Key Vault, PostgreSQL, storage and Service Bus.
// The database, storage and Key Vault accept traffic only through private endpoints.

param location string
param namePrefix string
@minLength(3)
param uniqueSuffix string
param tenantId string
param privateEndpointSubnetId string
param dnsZoneIds object
@description('Principal ID of the managed identity that the applications use.')
param appIdentityPrincipalId string

param postgresSkuName string
@allowed(['Burstable', 'GeneralPurpose', 'MemoryOptimized'])
param postgresTier string
param postgresStorageGb int
@description('Backups are copied to the paired region (UK West) when this is Enabled.')
@allowed(['Enabled', 'Disabled'])
param postgresGeoRedundantBackup string
param postgresAdminLogin string
@secure()
param postgresAdminPassword string

param storageSkuName string
param keyVaultPurgeProtection bool

var keyVaultName = take('kv-${namePrefix}-${uniqueSuffix}', 24)
var storageName = take('st${replace(namePrefix, '-', '')}${uniqueSuffix}', 24)

var keyVaultSecretsUserRole = '4633458b-17de-408a-b874-0445c86b69e6'
var storageBlobDataContributorRole = 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
var serviceBusDataOwnerRole = '090c5cfd-751d-490a-894a-3ce6f1109419'

// ---------- Key Vault ----------
resource keyVault 'Microsoft.KeyVault/vaults@2024-11-01' = {
  name: keyVaultName
  location: location
  properties: {
    tenantId: tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enablePurgeProtection: keyVaultPurgeProtection ? true : null
    publicNetworkAccess: 'Disabled'
    networkAcls: { defaultAction: 'Deny', bypass: 'None' }
  }
}

resource databasePasswordSecret 'Microsoft.KeyVault/vaults/secrets@2024-11-01' = {
  parent: keyVault
  name: 'database-password'
  properties: { value: postgresAdminPassword }
}

resource keyVaultReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: keyVault
  name: guid(keyVault.id, appIdentityPrincipalId, keyVaultSecretsUserRole)
  properties: {
    principalId: appIdentityPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultSecretsUserRole)
  }
}

module keyVaultEndpoint 'private-endpoint.bicep' = {
  name: 'pe-key-vault'
  params: {
    location: location
    name: 'kv-${namePrefix}'
    subnetId: privateEndpointSubnetId
    targetResourceId: keyVault.id
    groupId: 'vault'
    dnsZoneId: dnsZoneIds.keyVault
  }
}

// ---------- PostgreSQL (pgvector is allowed here; the schema story creates the extension) ----------
resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: 'psql-${namePrefix}-${uniqueSuffix}'
  location: location
  sku: { name: postgresSkuName, tier: postgresTier }
  properties: {
    version: '16'
    administratorLogin: postgresAdminLogin
    administratorLoginPassword: postgresAdminPassword
    storage: { storageSizeGB: postgresStorageGb }
    backup: { backupRetentionDays: 7, geoRedundantBackup: postgresGeoRedundantBackup }
    highAvailability: { mode: 'Disabled' }
    network: { publicNetworkAccess: 'Disabled' }
    authConfig: { activeDirectoryAuth: 'Disabled', passwordAuth: 'Enabled' }
  }
}

resource postgresDatabase 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: postgres
  name: 'talentmatch'
}

resource pgvectorAllowList 'Microsoft.DBforPostgreSQL/flexibleServers/configurations@2024-08-01' = {
  parent: postgres
  name: 'azure.extensions'
  properties: { value: 'VECTOR', source: 'user-override' }
  dependsOn: [postgresDatabase]
}

module postgresEndpoint 'private-endpoint.bicep' = {
  name: 'pe-postgres'
  params: {
    location: location
    name: 'psql-${namePrefix}'
    subnetId: privateEndpointSubnetId
    targetResourceId: postgres.id
    groupId: 'postgresqlServer'
    dnsZoneId: dnsZoneIds.postgres
  }
  dependsOn: [pgvectorAllowList]
}

// ---------- Storage (documents) ----------
resource storage 'Microsoft.Storage/storageAccounts@2024-01-01' = {
  name: storageName
  location: location
  kind: 'StorageV2'
  sku: { name: storageSkuName }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    defaultToOAuthAuthentication: true
    publicNetworkAccess: 'Disabled'
    networkAcls: { defaultAction: 'Deny', bypass: 'None' }
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2024-01-01' = {
  parent: storage
  name: 'default'
}

resource documentsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2024-01-01' = {
  parent: blobService
  name: 'documents'
  properties: { publicAccess: 'None' }
}

resource storageWriter 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: storage
  name: guid(storage.id, appIdentityPrincipalId, storageBlobDataContributorRole)
  properties: {
    principalId: appIdentityPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageBlobDataContributorRole)
  }
}

module storageEndpoint 'private-endpoint.bicep' = {
  name: 'pe-storage'
  params: {
    location: location
    name: 'st-${namePrefix}'
    subnetId: privateEndpointSubnetId
    targetResourceId: storage.id
    groupId: 'blob'
    dnsZoneId: dnsZoneIds.blob
  }
}

// ---------- Service Bus ----------
// The Standard tier has no private endpoint. Access uses Entra ID only (no keys).
resource serviceBus 'Microsoft.ServiceBus/namespaces@2024-01-01' = {
  name: 'sb-${namePrefix}-${uniqueSuffix}'
  location: location
  sku: { name: 'Standard', tier: 'Standard' }
  properties: {
    disableLocalAuth: true
    minimumTlsVersion: '1.2'
  }
}

resource serviceBusOwner 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: serviceBus
  name: guid(serviceBus.id, appIdentityPrincipalId, serviceBusDataOwnerRole)
  properties: {
    principalId: appIdentityPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataOwnerRole)
  }
}

output keyVaultUrl string = keyVault.properties.vaultUri
output databaseHost string = postgres.properties.fullyQualifiedDomainName
output databaseName string = postgresDatabase.name
output storageAccountName string = storage.name
output serviceBusNamespace string = serviceBus.name
