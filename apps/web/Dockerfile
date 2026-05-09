FROM node:24-alpine

WORKDIR /app

RUN corepack enable

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/package.json
COPY sdks/ts/package.json sdks/ts/package.json
RUN pnpm install --frozen-lockfile

COPY . .

ARG VITE_API_BASE_URL=http://127.0.0.1:8000
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

RUN pnpm --filter @agentops/web build

EXPOSE 5173

CMD ["pnpm", "--filter", "@agentops/web", "exec", "vite", "preview", "--host", "0.0.0.0", "--port", "5173"]
