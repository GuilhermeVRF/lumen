import { defineRailway, github, postgres, project, service } from "railway/iac";

// Variables (secrets included) live in Railway, not here: see the README.
const REPO = "GuilhermeVRF/lumen";
const REGION = "us-east4-eqdc4a";

export default defineRailway(() => {
  const Postgres = postgres("Postgres", {
    region: REGION,
    volume: {
      alerts: { usage: { "100": {}, "80": {}, "95": {} } },
      allowOnlineResize: true,
      region: REGION,
      sizeMB: 5000,
    },
  });
  Postgres.deploy = { multiRegionConfig: { [REGION]: { numReplicas: 1 } } };
  Postgres.networking = { privateNetworkEndpoint: "postgres" };

  // The web service's Caddy reaches this one at api.railway.internal:8000.
  const api = service("api", {
    source: github(REPO, { branch: "main", rootDirectory: "/api" }),
    build: { builder: "DOCKERFILE", watchPatterns: ["/api/**"] },
    deploy: {
      preDeployCommand: ["alembic upgrade head"],
      startCommand:
        "uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=*",
      healthcheckPath: "/api/health",
      restartPolicyType: "ON_FAILURE",
      restartPolicyMaxRetries: 5,
    },
    replicas: { [REGION]: 1 },
  });

  const worker = service("worker", {
    source: github(REPO, { branch: "main", rootDirectory: "/api" }),
    build: { builder: "DOCKERFILE", watchPatterns: ["/api/**"] },
    deploy: {
      startCommand: "python -m app.worker",
      // The worker exits 0 on purpose while Pluggy isn't configured; don't loop on it.
      restartPolicyType: "ON_FAILURE",
      restartPolicyMaxRetries: 5,
    },
    replicas: { [REGION]: 1 },
  });

  const web = service("web", {
    source: github(REPO, { branch: "main", rootDirectory: "/web" }),
    build: { builder: "DOCKERFILE", watchPatterns: ["/web/**"] },
    deploy: {
      healthcheckPath: "/",
      restartPolicyType: "ON_FAILURE",
      restartPolicyMaxRetries: 5,
    },
    replicas: { [REGION]: 1 },
  });

  return project("lumen", {
    variables: { managed: false },
    resources: [web, api, Postgres, worker],
  });
});
