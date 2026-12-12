# Troubleshooting

## `terraform apply` fails: `failed to init node with kubeadm`

### Symptom

Running `terraform apply` in `infra/` fails while creating the kind cluster:

```
│ Error: failed to init node with kubeadm: command "docker exec --privileged copilot-lab-control-plane kubeadm init --config=/kind/kubeadm.conf --skip-token-print --v=6" failed with error: exit status 1
│
│   with kind_cluster.lab,
│   on main.tf line 12, in resource "kind_cluster" "lab":
│   12: resource "kind_cluster" "lab" {
```

Running `kind create cluster` directly fails in the same way, so the problem is not in the Terraform config.

### Cause

The Docker VM limits how many inotify instances a user can have (`fs.inotify.max_user_instances`), and the limit is too low. Colima's default is 128. The kubelet inside the kind node can't start its file watchers, so it crashes on every restart, and `kubeadm init` gives up waiting for it.

The kubelet log shows the real error:

```
kubelet.go:1833] "Failed to start cAdvisor" err="inotify_init: too many open files"
```

### How to confirm it

Terraform deletes the failed node, so create a cluster with kind and keep the node:

```sh
kind create cluster --name debug --retain --wait 0
docker exec debug-control-plane journalctl -u kubelet --no-pager | grep -i "too many open files"
docker exec debug-control-plane cat /proc/sys/fs/inotify/max_user_instances   # 128 means you have this problem
kind delete cluster --name debug
```

### Fix

Raise the limits inside the Colima VM. This lasts until Colima restarts:

```sh
colima ssh -- sudo sysctl -w fs.inotify.max_user_instances=8192 fs.inotify.max_user_watches=1048576
```

To keep the fix after a restart, add this to `~/.colima/default/colima.yaml` and then run `colima restart`:

```yaml
provision:
  - mode: system
    script: |
      sysctl -w fs.inotify.max_user_instances=8192
      sysctl -w fs.inotify.max_user_watches=1048576
```

Then run `terraform apply` again.

### Notes

- This affects any Linux VM that runs Docker, not just Colima. On a Linux host, set the same values with `sysctl` (add them to `/etc/sysctl.d/` to keep them after a reboot).
- Check `docker context ls` to see which Docker runtime is active. Only the active one needs the fix.
- Reference: kind known issues, "Pod errors due to too many open files" — https://kind.sigs.k8s.io/docs/user/known-issues/#pod-errors-due-to-too-many-open-files
