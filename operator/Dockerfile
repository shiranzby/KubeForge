FROM golang:1.23-alpine AS builder
WORKDIR /src
COPY go.mod ./
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/operator .

FROM alpine:3.20
RUN adduser -D -u 10002 operator
COPY --from=builder /out/operator /usr/local/bin/operator
USER 10002
ENTRYPOINT ["/usr/local/bin/operator"]
