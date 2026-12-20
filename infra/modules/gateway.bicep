// Application Gateway with WAF. It ends TLS and sends /api/* to the API and all else to the web app.

param location string
param namePrefix string
param uniqueSuffix string
param gatewaySubnetId string
param webFqdn string
param apiFqdn string
@allowed(['Detection', 'Prevention'])
param wafMode string
param minCapacity int
param maxCapacity int
@secure()
param tlsCertificatePfxBase64 string
@secure()
param tlsCertificatePassword string

var gatewayName = 'agw-${namePrefix}'
var gatewayId = resourceId('Microsoft.Network/applicationGateways', gatewayName)

resource publicIp 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: 'pip-${namePrefix}-gateway'
  location: location
  sku: { name: 'Standard' }
  properties: {
    publicIPAllocationMethod: 'Static'
    dnsSettings: { domainNameLabel: toLower('${namePrefix}-${uniqueSuffix}') }
  }
}

resource wafPolicy 'Microsoft.Network/ApplicationGatewayWebApplicationFirewallPolicies@2024-05-01' = {
  name: 'waf-${namePrefix}'
  location: location
  properties: {
    policySettings: { state: 'Enabled', mode: wafMode, requestBodyCheck: true }
    managedRules: { managedRuleSets: [{ ruleSetType: 'OWASP', ruleSetVersion: '3.2' }] }
  }
}

resource gateway 'Microsoft.Network/applicationGateways@2024-05-01' = {
  name: gatewayName
  location: location
  properties: {
    sku: { name: 'WAF_v2', tier: 'WAF_v2' }
    autoscaleConfiguration: { minCapacity: minCapacity, maxCapacity: maxCapacity }
    firewallPolicy: { id: wafPolicy.id }
    sslPolicy: { policyType: 'Predefined', policyName: 'AppGwSslPolicy20220101S' }
    gatewayIPConfigurations: [{ name: 'gateway-ip', properties: { subnet: { id: gatewaySubnetId } } }]
    frontendIPConfigurations: [{ name: 'public', properties: { publicIPAddress: { id: publicIp.id } } }]
    frontendPorts: [
      { name: 'port-443', properties: { port: 443 } }
      { name: 'port-80', properties: { port: 80 } }
    ]
    sslCertificates: [
      { name: 'tls', properties: { data: tlsCertificatePfxBase64, password: tlsCertificatePassword } }
    ]
    backendAddressPools: [
      { name: 'web', properties: { backendAddresses: [{ fqdn: webFqdn }] } }
      { name: 'api', properties: { backendAddresses: [{ fqdn: apiFqdn }] } }
    ]
    probes: [
      {
        name: 'web'
        properties: {
          protocol: 'Http'
          path: '/healthz'
          interval: 30
          timeout: 30
          unhealthyThreshold: 3
          pickHostNameFromBackendHttpSettings: true
          match: { statusCodes: ['200-399'] }
        }
      }
      {
        name: 'api'
        properties: {
          protocol: 'Http'
          path: '/api/health'
          interval: 30
          timeout: 30
          unhealthyThreshold: 3
          pickHostNameFromBackendHttpSettings: true
          match: { statusCodes: ['200-399'] }
        }
      }
    ]
    backendHttpSettingsCollection: [
      {
        name: 'web'
        properties: {
          port: 80
          protocol: 'Http'
          pickHostNameFromBackendAddress: true
          requestTimeout: 60
          probe: { id: '${gatewayId}/probes/web' }
        }
      }
      {
        name: 'api'
        properties: {
          port: 80
          protocol: 'Http'
          pickHostNameFromBackendAddress: true
          requestTimeout: 120
          probe: { id: '${gatewayId}/probes/api' }
        }
      }
    ]
    httpListeners: [
      {
        name: 'https'
        properties: {
          frontendIPConfiguration: { id: '${gatewayId}/frontendIPConfigurations/public' }
          frontendPort: { id: '${gatewayId}/frontendPorts/port-443' }
          protocol: 'Https'
          sslCertificate: { id: '${gatewayId}/sslCertificates/tls' }
        }
      }
      {
        name: 'http'
        properties: {
          frontendIPConfiguration: { id: '${gatewayId}/frontendIPConfigurations/public' }
          frontendPort: { id: '${gatewayId}/frontendPorts/port-80' }
          protocol: 'Http'
        }
      }
    ]
    urlPathMaps: [
      {
        name: 'routes'
        properties: {
          defaultBackendAddressPool: { id: '${gatewayId}/backendAddressPools/web' }
          defaultBackendHttpSettings: { id: '${gatewayId}/backendHttpSettingsCollection/web' }
          pathRules: [
            {
              name: 'api'
              properties: {
                paths: ['/api/*']
                backendAddressPool: { id: '${gatewayId}/backendAddressPools/api' }
                backendHttpSettings: { id: '${gatewayId}/backendHttpSettingsCollection/api' }
              }
            }
          ]
        }
      }
    ]
    redirectConfigurations: [
      {
        name: 'to-https'
        properties: {
          redirectType: 'Permanent'
          targetListener: { id: '${gatewayId}/httpListeners/https' }
          includePath: true
          includeQueryString: true
        }
      }
    ]
    requestRoutingRules: [
      {
        name: 'https-routes'
        properties: {
          ruleType: 'PathBasedRouting'
          priority: 100
          httpListener: { id: '${gatewayId}/httpListeners/https' }
          urlPathMap: { id: '${gatewayId}/urlPathMaps/routes' }
        }
      }
      {
        name: 'http-to-https'
        properties: {
          ruleType: 'Basic'
          priority: 200
          httpListener: { id: '${gatewayId}/httpListeners/http' }
          redirectConfiguration: { id: '${gatewayId}/redirectConfigurations/to-https' }
        }
      }
    ]
  }
}

output hostname string = publicIp.properties.dnsSettings.fqdn
