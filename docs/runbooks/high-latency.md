# PodinfoHighLatency

Alert: p99 latency above 1 second over a 2m window, for 2m. Severity: page.

## Symptoms
- Alert fires: the slowest 1% of requests take over 1 second.
- Users see slow responses or timeouts.

## Confirm
1. Check the p99 itself (it is an estimate, shaped by histogram bucket boundaries):
   `histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{namespace="demo"}[2m])))`
2. Find which endpoint is slow:
   `histogram_quantile(0.99, sum by (le, path) (rate(http_request_duration_seconds_bucket{namespace="demo"}[2m])))`
3. Compare with p95. If p95 is normal but p99 is high, only a small share of requests is slow. Heavy healthy traffic can hide a small slow group from the p95.
4. Check CPU. Throttling only applies if the container has a CPU limit. First see what is set:
   `kubectl get deploy -n demo podinfo -o jsonpath='{.spec.template.spec.containers[0].resources}'`
   - No limit set: nothing can throttle, so look at CPU use instead:
     `rate(container_cpu_usage_seconds_total{namespace="demo",container="podinfo"}[5m])`
   - Limit set: check the throttled share:
     `rate(container_cpu_cfs_throttled_periods_total{namespace="demo",container="podinfo"}[5m]) / rate(container_cpu_cfs_periods_total{namespace="demo",container="podinfo"}[5m])`
5. Check CPU and memory use against any limits in the Grafana "Kubernetes / Compute Resources / Pod" dashboard. (`kubectl top` needs metrics-server, which this cluster does not have.)
6. Check for a recent change: `helm history podinfo -n demo`.

## Likely causes
| Cause | How to tell |
| connection pool echaustion | By the alert type |
| CPU throttling (only if a CPU limit is set) | Step 4 throttled share is high; CPU use sits at the limit |
| A slow dependency | One path is slow; the app waits on a downstream call |
| Load increase | Request rate is up: `sum(rate(http_requests_total{namespace="demo"}[5m]))` |
| A slow release | Latency rose right after a deploy |
| [add a cause you have seen in real on-call work] | |

## Fix
- **Throttling or load:** raise the CPU limit or add replicas.
- **Slow dependency:** fix or isolate it, and add a timeout so slow calls cannot pile up.
- **Slow release:** `helm rollback podinfo <revision> -n demo`.
- [add the first thing you would check in your own on-call routine]

## Verify
- The step 1 query falls back below 1 second.
- The alert returns to Inactive.
- The p99 window is 2 minutes, so the metric can take a couple of minutes to clear after the fix.