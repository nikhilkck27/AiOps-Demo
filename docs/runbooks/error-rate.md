# PodinfoHighErrorRate

Alert: 5xx share of requests above 5% over a 2m window, for 5m. Severity: page.


## Symptoms
- Alert fires: more than 5% of podinfo requests return 5xx.
- Callers see HTTP 5xx responses: 500 (internal error), 502 (bad gateway), 503 (service unavailable).
- Errors may be reported by clients, a load balancer, or an upstream proxy.
- Alert fires: more than 5% of podinfo requests return 5xx.
- Callers see HTTP 500 responses.

## Confirm
1. Check the real error ratio and whether it is sustained, not a blip:
   `sum(rate(http_requests_total{namespace="demo",status=~"5.."}[2m])) / sum(rate(http_requests_total{namespace="demo"}[2m]))`
2. See which endpoints are failing (this metric has `path` and `status` labels, unlike `http_requests_total`):
   `sum by (path, status) (rate(http_request_duration_seconds_count{namespace="demo"}[5m]))`
3. Check traffic volume. At very low traffic the ratio is noisy, because health probes (about 0.2 requests/second) are always successful and dilute the share:
   `sum(rate(http_requests_total{namespace="demo"}[5m]))`
4. Check whether the pods are healthy: `kubectl get pods -n demo`, and look at the restart count.
5. Check for a recent change: `helm history podinfo -n demo`.

## Likely causes
| Cause | How to tell |
| Most likley backend issue | 5XX errors points to backend |
| A bad release | Errors started right after a deploy (`helm history`) |
| A failing dependency or downstream service | Errors on specific paths only; app logs show upstream errors |
| Test or synthetic traffic hitting error endpoints | Errors concentrate on one path such as `/status/500`, from one source |
| Low-traffic artefact | Very few requests in total (step 3) |
| [add a cause you have seen in real on-call work] | |

## Fix
- **Bad release:** `helm rollback podinfo <revision> -n demo`.
- **Dependency failure:** restore or bypass the dependency, and confirm the app degrades gracefully.
- **Test traffic:** stop the source, then confirm the alert resolves.
- [add the first thing you would check in your own on-call routine]

## Verify
- The step 1 query drops below 5% and stays there.
- The alert returns to Inactive.
- Podinfo does not log individual requests at its default level, so request logs may be empty. Use metrics first.