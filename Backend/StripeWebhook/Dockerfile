FROM node:20-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json ./
COPY src ./src
RUN npm run build

FROM node:20-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:20-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
RUN groupadd --system --gid 1001 nodejs \
  && useradd --system --uid 1001 --gid nodejs webhook
COPY --chown=webhook:nodejs package.json ./
COPY --from=deps --chown=webhook:nodejs /app/node_modules ./node_modules
COPY --from=build --chown=webhook:nodejs /app/dist ./dist
USER webhook
EXPOSE 8080
CMD ["node", "dist/server.js"]
