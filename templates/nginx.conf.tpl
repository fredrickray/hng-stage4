user  nginx;
worker_processes auto;

events {{
  worker_connections 1024;
}}

http {{
  include       /etc/nginx/mime.types;
  default_type  application/octet-stream;

  log_format swiftdeploy '$time_iso8601 | $status | ${{request_time}}s | $upstream_addr | $request';
  access_log /var/log/nginx/access.log swiftdeploy;

  upstream backend {{
    server app:{service_port};
    keepalive 16;
  }}

  server {{
    listen 80;
    server_name _;

    add_header X-Deployed-By "swiftdeploy" always;
    add_header X-Mode $upstream_http_x_mode always;

    proxy_connect_timeout {proxy_timeout};
    proxy_send_timeout {proxy_timeout};
    proxy_read_timeout {proxy_timeout};

    error_page 502 503 504 /error-json;
    location = /error-json {{
      default_type application/json;
      return 200 '{{"error":"upstream unavailable","code":"$status","service":"swiftdeploy-api","contact":"{error_contact}"}}';
    }}

    location / {{
      proxy_pass http://backend;
      proxy_set_header Host $host;
      proxy_set_header X-Real-IP $remote_addr;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      proxy_set_header X-Forwarded-Proto $scheme;
    }}
  }}
}}
