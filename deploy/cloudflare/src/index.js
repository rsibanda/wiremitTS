// Cloudflare Worker that forwards every request to the API container.
import { Container, getContainer } from "@cloudflare/containers";

export class TransfersApi extends Container {
  // uvicorn listens on 8000 inside the image (see Dockerfile).
  defaultPort = 8000;
  // Stop the container after 15 minutes without requests to save cost.
  // The next request starts it again (takes a few seconds).
  sleepAfter = "15m";

  constructor(ctx, env) {
    super(ctx, env);
    // DATABASE_URL is a Cloudflare secret (the Neon connection string).
    this.envVars = { DATABASE_URL: env.DATABASE_URL };
  }
}

export default {
  async fetch(request, env) {
    // A single named instance is enough for this service's traffic.
    return getContainer(env.TRANSFERS_API, "main").fetch(request);
  },
};
