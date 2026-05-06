FROM golang:1.23-alpine AS builder
WORKDIR /src

COPY go.mod ./
RUN go mod download || true
COPY . .
RUN go mod tidy && CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM alpine:3.20
ARG APP_VERSION=v2.2.0
ARG GIT_SHA=dev

LABEL org.opencontainers.image.title="kubeforge-go" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.source="https://github.com/shiranzby/KubeForge"

RUN adduser -D -u 10001 appuser
COPY --from=builder /out/server /usr/local/bin/server
ENV APP_VERSION=${APP_VERSION} \
    GIT_SHA=${GIT_SHA} \
    PORT=8080 \
    ENABLE_DEBUG_FAULT=false

USER 10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
