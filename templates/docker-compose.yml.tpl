services:
  app:
    image: {service_image}
    environment:
      MODE: "{service_mode}"
      APP_VERSION: "{app_version}"
      APP_PORT: "{service_port}"
    networks:
      - {network_name}
    restart: {restart_policy}
    volumes:
      - app-logs:/var/log/swiftdeploy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:{service_port}/healthz', timeout=2)"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s
    user: "appuser"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

  nginx:
    image: {nginx_image}
    depends_on:
      app:
        condition: service_healthy
    ports:
      - "{nginx_port}:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - nginx-logs:/var/log/nginx
    networks:
      - {network_name}
    restart: {restart_policy}
    user: "101:101"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

networks:
  {network_name}:
    driver: {network_driver}

volumes:
  app-logs:
  nginx-logs:
