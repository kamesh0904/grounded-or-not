FROM node:24-alpine
WORKDIR /app
COPY server.mjs .
COPY web ./web
ENV PORT=8080
USER node
CMD ["node", "server.mjs"]
