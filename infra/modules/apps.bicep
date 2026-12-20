// Container Apps environment (VNet only) with the web, API and worker apps and the migration job.
// The environment has no public address. The App Gateway is the only public entry point.

param location string
param namePrefix string
param vnetId string
param appsSubnetId string
param logAnalyticsName string
param identityId string
param registryServer string
@description('Image of the backend. The API, the worker and the migration job use the same image.')
param backendImage string
param webImage string
@description('Variables for the worker and the migration job.')
param platformEnv array
@description('Variables for the API. It needs the platform variables and the sign-in variables.')
param apiEnv array
param apiMaxReplicas int

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' existing = {
  name: logAnalyticsName
}

resource appsEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'cae-${namePrefix}'
  location: location
  properties: {
    vnetConfiguration: { infrastructureSubnetId: appsSubnetId, internal: true }
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }]
    // Container stdout (JSON logs) goes to Log Analytics.
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

// The gateway resolves the app names through this private zone.
module environmentDns 'environment-dns.bicep' = {
  name: 'environment-dns'
  params: {
    zoneName: appsEnvironment.properties.defaultDomain
    staticIp: appsEnvironment.properties.staticIp
    vnetId: vnetId
    namePrefix: namePrefix
  }
}

var identity = { type: 'UserAssigned', userAssignedIdentities: { '${identityId}': {} } }
var registries = [{ server: registryServer, identity: identityId }]
var smallContainer = { cpu: json('0.5'), memory: '1Gi' }

// A new revision takes traffic only when it is healthy. In Single mode the old revision
// stays active until then, so a failed deploy does not change the running version.
resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-${namePrefix}-api'
  location: location
  identity: identity
  properties: {
    managedEnvironmentId: appsEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      registries: registries
      // HTTP only inside the VNet. The gateway ends TLS.
      ingress: { external: true, targetPort: 8000, transport: 'auto', allowInsecure: true }
    }
    template: {
      containers: [
        {
          name: 'api'
          image: backendImage
          resources: smallContainer
          env: apiEnv
          probes: [
            { type: 'Startup', httpGet: { path: '/api/health', port: 8000 }, periodSeconds: 5, failureThreshold: 24 }
            { type: 'Liveness', httpGet: { path: '/api/health', port: 8000 }, periodSeconds: 10, failureThreshold: 3 }
            { type: 'Readiness', httpGet: { path: '/api/health', port: 8000 }, periodSeconds: 10, failureThreshold: 3 }
          ]
        }
      ]
      scale: { minReplicas: 1, maxReplicas: apiMaxReplicas }
    }
  }
  dependsOn: [environmentDns]
}

resource web 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-${namePrefix}-web'
  location: location
  identity: identity
  properties: {
    managedEnvironmentId: appsEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      registries: registries
      ingress: { external: true, targetPort: 8080, transport: 'auto', allowInsecure: true }
    }
    template: {
      containers: [
        {
          name: 'web'
          image: webImage
          resources: { cpu: json('0.25'), memory: '0.5Gi' }
          probes: [
            { type: 'Startup', httpGet: { path: '/healthz', port: 8080 }, periodSeconds: 5, failureThreshold: 12 }
            { type: 'Liveness', httpGet: { path: '/healthz', port: 8080 }, periodSeconds: 10, failureThreshold: 3 }
            { type: 'Readiness', httpGet: { path: '/healthz', port: 8080 }, periodSeconds: 10, failureThreshold: 3 }
          ]
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

// No ingress. The queue consumers come with a later story.
resource worker 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-${namePrefix}-worker'
  location: location
  identity: identity
  properties: {
    managedEnvironmentId: appsEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: { activeRevisionsMode: 'Single', registries: registries }
    template: {
      containers: [
        {
          name: 'worker'
          image: backendImage
          command: ['python', '-m', 'talentmatch.workers']
          resources: smallContainer
          env: platformEnv
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
}

// The deploy pipeline starts this job before it deploys a new API version.
resource migrationJob 'Microsoft.App/jobs@2024-03-01' = {
  name: 'caj-${namePrefix}-migrate'
  location: location
  identity: identity
  properties: {
    environmentId: appsEnvironment.id
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Manual'
      replicaTimeout: 600
      replicaRetryLimit: 0
      manualTriggerConfig: { parallelism: 1, replicaCompletionCount: 1 }
      registries: registries
    }
    template: {
      containers: [
        {
          name: 'migrate'
          image: backendImage
          command: ['python', '-m', 'talentmatch.migrate']
          resources: smallContainer
          env: platformEnv
        }
      ]
    }
  }
}

output apiFqdn string = api.properties.configuration.ingress.fqdn
output webFqdn string = web.properties.configuration.ingress.fqdn
output apiAppName string = api.name
output webAppName string = web.name
output workerAppName string = worker.name
output migrationJobName string = migrationJob.name
