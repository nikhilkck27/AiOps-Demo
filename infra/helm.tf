provider "helm" {
  kubernetes = {
    config_path = kind_cluster.lab.kubeconfig_path
  }
}

resource "helm_release" "monitoring" {
  name             = "monitoring"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  namespace        = "monitoring"
  create_namespace = true
  timeout          = 600

  values = [yamlencode({
    prometheus = { prometheusSpec = {
      retention = "2d"
      serviceMonitorSelectorNilUsesHelmValues = false
      resources = { requests = { memory = "400Mi" }, limits = { memory = "800Mi" } }
    } }
    grafana      = { resources = { limits = { memory = "256Mi" } } }
    alertmanager = { alertmanagerSpec = { resources = { limits = { memory = "128Mi" } } } }
  })]
}

resource "helm_release" "podinfo" {
  name             = "podinfo"
  repository       = "https://stefanprodan.github.io/podinfo"
  chart            = "podinfo"
  namespace        = "demo"
  create_namespace = true
  depends_on       = [helm_release.monitoring]
  set = [
    {
      name  = "serviceMonitor.enabled"
      value = "true"

    }
  ]
}
