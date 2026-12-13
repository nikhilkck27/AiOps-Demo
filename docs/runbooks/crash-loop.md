# PodinfoCrashLooping

Alert: `increase(kube_pod_container_status_restarts_total{namespace="demo"}[10m]) > 2` for 1m. Severity: page.

## Symptoms
- Alert fires: more than 2 container restarts in 10 minutes.
- `PodinfoTargetDown` may also go Pending or Firing, because a restarting pod cannot be scraped.
- Requests to the service fail or time out while the container is down.

## Confirm
1. List the pods and read STATUS and RESTARTS:
   `kubectl get pods -n demo`
   `CrashLoopBackOff` means repeated crashes with growing waits between restarts.
2. Read why the last container died:
   `kubectl get pod -n demo -l app.kubernetes.io/name=podinfo -o jsonpath='{.items[0].status.containerStatuses[0].lastState}'`
3. Read the events (probe failures, image problems, scheduling):
   `kubectl describe pod -n demo -l app.kubernetes.io/name=podinfo | tail -30`
4. Read what the app logged before it died:
   `kubectl logs -n demo -l app.kubernetes.io/name=podinfo --previous --tail=50`

## Likely causes
| Last state | Cause | How to tell |
| --- | --- | --- |
| `reason: Error`, nonzero exit code (for example 255) | The application crashed (panic, bad config, failed dependency) | The `--previous` logs show a stack trace or startup error |
| `reason: OOMKilled`, exit code 137 | The container exceeded its memory limit | Memory usage near the limit in Grafana; limit visible in `describe` |
| Restarts with no error exit, probe failures in events | The liveness probe failed and Kubernetes killed the container | `describe` events show "Liveness probe failed" |
| [add a cause you have seen in real on-call work] | | |

## Fix
- **Application crash:** check what changed recently (`helm history`, recent deploys). If a release caused it, roll back: `helm rollback <release> -n demo`. Then fix the cause (config, dependency).
- **OOMKilled:** raise the memory limit if usage is legitimately higher, or fix a leak. Raising the limit hides a leak, so note which one you did.
- **Probe failures:** check the probe path, timing and the app's startup time before loosening thresholds.
- [add the first thing you would check in your own on-call routine]

## Verify
- `kubectl get pods -n demo` shows `Running` and RESTARTS stops increasing.
- The alert returns to Inactive after the 10-minute window drains.
- `PodinfoTargetDown` is Inactive, and requests succeed again.