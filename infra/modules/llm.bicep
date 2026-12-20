// Private LLM endpoint (Azure OpenAI in UK South).
// Decision AD-2 (LLM provider) is not made yet. Set llmEndpointEnabled to false to skip this module.

param location string
param namePrefix string
param uniqueSuffix string
param privateEndpointSubnetId string
param dnsZoneId string
param appIdentityPrincipalId string

var accountName = take('oai-${namePrefix}-${uniqueSuffix}', 64)
var openAiUserRole = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'

resource account 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: accountName
  location: location
  kind: 'OpenAI'
  sku: { name: 'S0' }
  properties: {
    customSubDomainName: accountName
    publicNetworkAccess: 'Disabled'
    networkAcls: { defaultAction: 'Deny' }
    disableLocalAuth: true
  }
}

resource caller 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: account
  name: guid(account.id, appIdentityPrincipalId, openAiUserRole)
  properties: {
    principalId: appIdentityPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', openAiUserRole)
  }
}

module endpoint 'private-endpoint.bicep' = {
  name: 'pe-llm'
  params: {
    location: location
    name: 'oai-${namePrefix}'
    subnetId: privateEndpointSubnetId
    targetResourceId: account.id
    groupId: 'account'
    dnsZoneId: dnsZoneId
  }
}

output accountName string = account.name
