terraform {
  required_providers {
    kind = {
      source  = "tehcyx/kind"
      version = ">= 0.5.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 3.0"
    }
  }
}

provider "kind" {}

resource "kind_cluster" "lab" {
  name            = "copilot-lab"
  wait_for_ready  = true
  kubeconfig_path = pathexpand("~/.kube/copilot-lab.config")

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    node {
      role = "control-plane"
    }
  }
}

output "kubeconfig_path" {
  value = kind_cluster.lab.kubeconfig_path
}