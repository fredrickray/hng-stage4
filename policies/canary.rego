package swiftdeploy.canary

default allow := false

reasons contains msg if {
  input.metrics.error_rate > data.thresholds.canary.error_rate_max
  msg := sprintf(
    "error rate %.4f exceeds maximum %.4f",
    [input.metrics.error_rate, data.thresholds.canary.error_rate_max],
  )
}

reasons contains msg if {
  input.metrics.p99_latency_ms > data.thresholds.canary.p99_latency_ms_max
  msg := sprintf(
    "p99 latency %.2fms exceeds maximum %.2fms",
    [input.metrics.p99_latency_ms, data.thresholds.canary.p99_latency_ms_max],
  )
}

allow if count(reasons) == 0

decision := {
  "domain": "canary_safety",
  "allow": allow,
  "reasons": reasons,
}

