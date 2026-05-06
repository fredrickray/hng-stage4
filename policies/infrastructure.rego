package swiftdeploy.infrastructure

default allow := false

reasons contains msg if {
  input.host.disk_free_gb < data.thresholds.infrastructure.disk_free_gb_min
  msg := sprintf(
    "disk free %.2fGB is below minimum %.2fGB",
    [input.host.disk_free_gb, data.thresholds.infrastructure.disk_free_gb_min],
  )
}

reasons contains msg if {
  input.host.cpu_load_1m > data.thresholds.infrastructure.cpu_load_1m_max
  msg := sprintf(
    "cpu load %.2f exceeds maximum %.2f",
    [input.host.cpu_load_1m, data.thresholds.infrastructure.cpu_load_1m_max],
  )
}

allow if count(reasons) == 0

decision := {
  "domain": "infrastructure",
  "allow": allow,
  "reasons": reasons,
}

package swiftdeploy.infrastructure

default allow := false

reasons contains msg if {
  input.host.disk_free_gb < data.thresholds.infrastructure.disk_free_gb_min
  msg := sprintf(
    "disk free %.2fGB is below minimum %.2fGB",
    [input.host.disk_free_gb, data.thresholds.infrastructure.disk_free_gb_min],
  )
}

reasons contains msg if {
  input.host.cpu_load_1m > data.thresholds.infrastructure.cpu_load_1m_max
  msg := sprintf(
    "cpu load %.2f exceeds maximum %.2f",
    [input.host.cpu_load_1m, data.thresholds.infrastructure.cpu_load_1m_max],
  )
}

allow if count(reasons) == 0

decision := {
  "domain": "infrastructure",
  "allow": allow,
  "reasons": reasons,
}
