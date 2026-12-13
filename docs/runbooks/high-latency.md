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
3. Compare with p95. If p95 is normal but p99 is high, only a small share of requests is slow.
4. Check CPU throttling, a common hidden cause:
   `rate(container_cpu_cfs_throttled_periods_total{namespace="demo",container="podinfo"}[5m]) / rate(container_cpu_cfs_periods_total{namespace="demo",container="podinfo"}[5m])`
5. Check CPU and memory use against the limits: `kubectl top pod -n demo` if metrics-server is installed, or the Grafana "Compute Resources / Pod" dashboard.
6. Check for a recent change: `helm history podinfo -n demo`.

## Likely causes
| Cause | How to tell |
| --- | --- |
| CPU throttling | Step 4 ratio is high; CPU usage sits at the limit |
| A slow dependency | One path is slow; the app waits on a downstream call |
| Load increase | Request rate is up (`sum(rate(http_requests_total{namespace="demo"}[5m]))`) |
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
- Remember that the p99 window is 2 minutes, so the metric can take a couple of minutes to clear after the fix.