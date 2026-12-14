# KubeForge 容器镜像、Helm Chart、CLI 与全仓清单总目录

> 本文档为全项目 **软件制品、外部下载源与仓库 YAML/Helm/脚本索引** 的唯一权威总表，覆盖第 `00–23` 册涉及的 **31 个容器镜像**、**9 个外部 Helm Chart + 1 个自研 Chart**、**11 个上游 CLI 与清单发布地址**，以及按卷索引的仓库目录映射。所有 `<PROJECT_ID>` 请替换为自己的 GCP 项目 ID（例如通过 `gcloud config get-value project` 获取）。

---

## 一、容器镜像清单（31 个，按分层与册号分组）

### 1.1 自研应用与构建基础镜像（L1 / L3 / L5 · 第 `04, 06, 07, 08, 16, 19` 册）

| 镜像与标签 | 注册表 / 官方页面 | 拉取或构建命令 | 本地源码 / 清单 |
| --- | --- | --- | --- |
| `nginx:1.27-alpine` | [Docker Hub · nginx](https://hub.docker.com/_/nginx) | `docker pull nginx:1.27-alpine` | `app-v1-nginx/Dockerfile` |
| `golang:1.23-alpine` | [Docker Hub · golang](https://hub.docker.com/_/golang) | `docker pull golang:1.23-alpine` | `app-go/Dockerfile`, `operator/Dockerfile` |
| `alpine:3.20` | [Docker Hub · alpine](https://hub.docker.com/_/alpine) | `docker pull alpine:3.20` | `app-go/Dockerfile`, `operator/Dockerfile`, `deploy/argocd-git/incluster-git-server.yaml`, `labs/05-tekton/tekton-pipeline.yaml` |
| `python:3.12-alpine` | [Docker Hub · python](https://hub.docker.com/_/python) | `docker pull python:3.12-alpine` | `deploy/base/v1-faults.yaml`（OOM 故障注入） |
| `busybox:1.36` | [Docker Hub · busybox](https://hub.docker.com/_/busybox) | `docker pull busybox:1.36` | `labs/02-rook-ceph/demo-rwx-pods.yaml`, `labs/07-efk-elfk/elasticsearch-kibana.yaml` |
| `curlimages/curl:8.10.1` | [Docker Hub · curlimages/curl](https://hub.docker.com/r/curlimages/curl) | `docker pull curlimages/curl:8.10.1` | `labs/06-traffic-istio-nginx/istio-kubeforge-mesh.yaml` |
| `us-central1-docker.pkg.dev/<PROJECT_ID>/kube-forge/kubeforge-nginx:v1.0.0` / `v1.0.1` | [GCP Artifact Registry](https://cloud.google.com/artifact-registry/docs) | `docker build --build-arg APP_VERSION=v1.0.0 app-v1-nginx/` | `app-v1-nginx/Dockerfile`, `deploy/base/v1-nginx.yaml` |
| `us-central1-docker.pkg.dev/<PROJECT_ID>/kube-forge/kubeforge-go:v2.0.0` / `v2.1.0` / `v2.2.0` | [GCP Artifact Registry](https://cloud.google.com/artifact-registry/docs) | `docker build --build-arg APP_VERSION=v2.2.0 app-go/` | `app-go/Dockerfile`, `deploy/helm/kube-forge/`, `deploy/gateway/02-httproute-canary.yaml` |
| `us-central1-docker.pkg.dev/<PROJECT_ID>/kube-forge/kubeforge-operator:v1.0.0` | [GCP Artifact Registry](https://cloud.google.com/artifact-registry/docs) | `docker build operator/` | `operator/Dockerfile`, `operator/deploy-operator.yaml` |

### 1.2 管理机平台与核心数据面（L1 / L3 / L5 · 第 `04, 06, 08, 12` 册）

| 镜像与标签 | 注册表 / 官方页面 | 拉取命令 | 本地清单 / 脚本 |
| --- | --- | --- | --- |
| `jenkins/jenkins:lts-jdk17` | [Docker Hub · jenkins/jenkins](https://hub.docker.com/r/jenkins/jenkins) | `docker pull jenkins/jenkins:lts-jdk17` | `scripts/bootstrap_mgr.sh`, `jenkins/Jenkinsfile.v1`, `jenkins/Jenkinsfile.v2` |
| `eipwork/kuboard:v3` | [Docker Hub · eipwork/kuboard](https://hub.docker.com/r/eipwork/kuboard) | `docker pull eipwork/kuboard:v3`（国内备用 `swr.cn-east-2.myhuaweicloud.com/kuboard/kuboard:v3`） | `scripts/start_kuboard.sh`, `deploy/kuboard/kuboard-sa.yaml` |
| `redis:7.2-alpine` | [Docker Hub · redis](https://hub.docker.com/_/redis) | `docker pull redis:7.2-alpine` | `deploy/helm/kube-forge/templates/redis.yaml` |

### 1.3 存储与中间件（L2 / L3 · 第 `14, 15` 册）

| 镜像与标签 | 注册表 / 官方页面 | 拉取命令 | 本地清单 |
| --- | --- | --- | --- |
| `quay.io/ceph/ceph:v18.2.4` | [Quay.io · ceph/ceph](https://quay.io/repository/ceph/ceph) | `docker pull quay.io/ceph/ceph:v18.2.4` | `labs/02-rook-ceph/cluster-gke-ubuntu.yaml` |
| `rabbitmq:3.13-management-alpine` | [Docker Hub · rabbitmq](https://hub.docker.com/_/rabbitmq) | `docker pull rabbitmq:3.13-management-alpine` | `labs/03-middleware/rabbitmq-statefulset.yaml` |
| `confluentinc/cp-zookeeper:7.7.1` | [Docker Hub · cp-zookeeper](https://hub.docker.com/r/confluentinc/cp-zookeeper) | `docker pull confluentinc/cp-zookeeper:7.7.1` | `labs/03-middleware/zookeeper-kafka-statefulset.yaml` |
| `confluentinc/cp-kafka:7.7.1` | [Docker Hub · cp-kafka](https://hub.docker.com/r/confluentinc/cp-kafka) | `docker pull confluentinc/cp-kafka:7.7.1` | `labs/03-middleware/zookeeper-kafka-statefulset.yaml` |
| `apache/kafka:3.8.1` | [Docker Hub · apache/kafka](https://hub.docker.com/r/apache/kafka) | `docker pull apache/kafka:3.8.1` | `labs/03-middleware/kafka-kraft-single.yaml` |
| `provectuslabs/kafka-ui:latest` | [Docker Hub · kafka-ui](https://hub.docker.com/r/provectuslabs/kafka-ui) | `docker pull provectuslabs/kafka-ui:latest` | 见 `evidence/31-fullstack-all-layers-pods.txt`（端口 `:18082`） |

### 1.4 云原生 CI/CD 构建（L5 · 第 `18` 册）

| 镜像与标签 | 注册表 / 官方页面 | 拉取命令 | 本地清单 / 证据 |
| --- | --- | --- | --- |
| `gcr.io/kaniko-project/executor:v1.23.2-debug` | [GitHub · Kaniko](https://github.com/GoogleContainerTools/kaniko/releases) | `docker pull gcr.io/kaniko-project/executor:v1.23.2-debug` | `labs/05-tekton/tekton-pipeline.yaml`, `evidence/26-tekton-pipelinerun.txt` |

### 1.5 ELFK 日志与分布式链路追踪（L6 · 第 `20, 21` 册）

| 镜像与标签 | 注册表 / 官方页面 | 拉取命令 | 本地清单 |
| --- | --- | --- | --- |
| `docker.elastic.co/elasticsearch/elasticsearch:8.15.3` | [Elastic Registry · Elasticsearch](https://www.docker.elastic.co/r/elasticsearch) | `docker pull docker.elastic.co/elasticsearch/elasticsearch:8.15.3` | `labs/07-efk-elfk/elasticsearch-kibana.yaml` |
| `docker.elastic.co/kibana/kibana:8.15.3` | [Elastic Registry · Kibana](https://www.docker.elastic.co/r/kibana) | `docker pull docker.elastic.co/kibana/kibana:8.15.3` | `labs/07-efk-elfk/elasticsearch-kibana.yaml` |
| `docker.elastic.co/beats/filebeat:8.15.3` | [Elastic Registry · Filebeat](https://www.docker.elastic.co/r/beats) | `docker pull docker.elastic.co/beats/filebeat:8.15.3` | `labs/07-efk-elfk/filebeat-daemonset.yaml` |
| `docker.elastic.co/logstash/logstash:8.15.3` | [Elastic Registry · Logstash](https://www.docker.elastic.co/r/logstash) | `docker pull docker.elastic.co/logstash/logstash:8.15.3` | `labs/07-efk-elfk/logstash-pipeline.yaml` |
| `apache/skywalking-oap-server:9.7.0` | [Docker Hub · skywalking-oap-server](https://hub.docker.com/r/apache/skywalking-oap-server) | `docker pull apache/skywalking-oap-server:9.7.0` | `labs/08-tracing-skywalking-pinpoint/skywalking.yaml` |
| `apache/skywalking-ui:9.7.0` | [Docker Hub · skywalking-ui](https://hub.docker.com/r/apache/skywalking-ui) | `docker pull apache/skywalking-ui:9.7.0` | `labs/08-tracing-skywalking-pinpoint/skywalking.yaml` |
| `pinpointdocker/pinpoint-hbase:2.5.4` | [Docker Hub · pinpoint-hbase](https://hub.docker.com/r/pinpointdocker/pinpoint-hbase) | `docker pull pinpointdocker/pinpoint-hbase:2.5.4` | `labs/08-tracing-skywalking-pinpoint/pinpoint.yaml` |
| `pinpointdocker/pinpoint-collector:2.5.4` | [Docker Hub · pinpoint-collector](https://hub.docker.com/r/pinpointdocker/pinpoint-collector) | `docker pull pinpointdocker/pinpoint-collector:2.5.4` | `labs/08-tracing-skywalking-pinpoint/pinpoint.yaml` |
| `pinpointdocker/pinpoint-web:2.5.4` | [Docker Hub · pinpoint-web](https://hub.docker.com/r/pinpointdocker/pinpoint-web) | `docker pull pinpointdocker/pinpoint-web:2.5.4` | `labs/08-tracing-skywalking-pinpoint/pinpoint.yaml` |

### 1.6 AI 大模型与 AIOps 推理栈（L7 · 第 `22` 册）

| 镜像与标签 | 注册表 / 官方页面 | 拉取命令 | 本地清单 |
| --- | --- | --- | --- |
| `ollama/ollama:0.5.7` | [Docker Hub · ollama/ollama](https://hub.docker.com/r/ollama/ollama) | `docker pull ollama/ollama:0.5.7` | `labs/09-llm-aiops/ollama-deployment.yaml` |
| `ghcr.io/open-webui/open-webui:v0.5.10` | [GHCR · open-webui](https://github.com/open-webui/open-webui/pkgs/container/open-webui) | `docker pull ghcr.io/open-webui/open-webui:v0.5.10` | `labs/09-llm-aiops/open-webui.yaml` |
| `vllm/vllm-openai:v0.6.6` | [Docker Hub · vllm-openai](https://hub.docker.com/r/vllm/vllm-openai) | `docker pull vllm/vllm-openai:v0.6.6` | `labs/09-llm-aiops/vllm-gpu-production-reference.yaml`（GPU 蓝图） |

> 说明：此外，Helm Chart 与上游清单（如 `kube-prometheus-stack`、`loki`、`alloy`、`argocd`、`harbor`、`cert-manager`、`rancher`、`istio`、`tekton`、`ingress-nginx`、`calico`）会在集群安装时自动拉取各自对应版本的控制面组件镜像，无需手工 `docker pull`。

---

## 二、Helm Charts 清单（9 个外部 Chart + 1 个本地自研 Chart）

| # | Helm Repo 添加命令 | Chart 名称 | 固定版本 / 兼容说明 | 本地 Values / 参考路径 |
| --- | --- | --- | --- | --- |
| 1 | `helm repo add prometheus-community https://prometheus-community.github.io/helm-charts` | `prometheus-community/kube-prometheus-stack` | 跟随兼容 K8s 1.36 稳定版（可按 `--version` 锁版本） | `monitoring/prom-stack-values.yaml`, `monitoring/prometheus-rules.yaml`, `monitoring/servicemonitor.yaml` |
| 2 | `helm repo add grafana https://grafana.github.io/helm-charts` | `grafana/loki` | SingleBinary + `tsdb` schema v13 + `5Gi` PVC | `logging/loki-values.yaml` |
| 3 | `helm repo add grafana https://grafana.github.io/helm-charts` | `grafana/alloy` | DaemonSet 采集 `kubeforge` JSON 日志 | `logging/alloy-values.yaml` |
| 4 | `helm repo add rook-release https://charts.rook.io/release` | `rook-release/rook-ceph` | 固定 **`v1.15.6`**（已实测配合 `UBUNTU_CONTAINERD` + 3 × 20GB 裸盘） | `labs/02-rook-ceph/cluster-gke-ubuntu.yaml`, `storageclass-rbd.yaml`, `storageclass-cephfs.yaml` |
| 5 | `helm repo add bitnami https://charts.bitnami.com/bitnami` | `bitnami/rabbitmq` | 可选替代方案（默认实验使用 StatefulSet） | `labs/03-middleware/rabbitmq-cluster-helm-values.yaml` |
| 6 | `helm repo add harbor https://helm.goharbor.io` | `harbor/harbor` | `scripts/lab_profile.sh` 固定 **`1.16.1`**（可通过 `HARBOR_CHART_VER` 覆盖） | `labs/04-harbor-rancher/harbor-values.yaml` |
| 7 | `helm repo add jetstack https://charts.jetstack.io` | `jetstack/cert-manager` | `scripts/lab_profile.sh` 固定 **`v1.16.2`**（`--set crds.enabled=true`） | `scripts/lab_profile.sh` |
| 8 | `helm repo add rancher-latest https://releases.rancher.com/server-charts/latest` | `rancher-latest/rancher` | `scripts/lab_profile.sh` 固定 **`2.9.3`**；官方认证矩阵为 K8s `1.27–1.31`，导入 GKE `1.36` 仅作教学演示，生产请选 v2.10+/v2.11+ | `labs/04-harbor-rancher/rancher-values.yaml` |
| 9 | `helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx` | `ingress-nginx/ingress-nginx` | `scripts/lab_profile.sh` 固定 **`4.11.3`**；社区已于 2026-03 宣布退役，新项目优先 Gateway API / Envoy Gateway / Istio | `labs/06-traffic-istio-nginx/nginx-ingress-primary.yaml`, `nginx-ingress-canary.yaml` |
| 本地 | （仓库内置，无需 `repo add`） | `deploy/helm/kube-forge` | `Chart.yaml` 本地 Helm Chart（V2 Go + Frontend + Redis） | `deploy/helm/kube-forge/values.yaml` |

---

## 三、CLI 二进制与上游 Release 清单

| 工具 / 组件 | 官方 Release / 下载入口 | `bootstrap_mgr.sh` 固定版本 | 用途与对应册号 |
| --- | --- | --- | --- |
| `kubectl` | [Kubernetes Release / dl.k8s.io](https://kubernetes.io/docs/tasks/tools/) | `stable.txt`（支持 `KUBECTL_VER` 覆盖） | K8s API 命令行主入口（全册） |
| `helm` | [Helm Releases](https://github.com/helm/helm/releases) | `v3.16.4`（`jenkins/Dockerfile` 容器内为 `v3.17.0`） | Chart 模板渲染与发布管理（第 `04, 06, 08, 09, 14, 17, 19` 册） |
| `trivy` | [Aqua Trivy Releases](https://github.com/aquasecurity/trivy/releases) | `0.58.1` | 镜像 CVE 漏洞扫描（第 `04, 08, 17` 册） |
| `yq` | [mikefarah/yq Releases](https://github.com/mikefarah/yq/releases) | `v4.44.6` | CI/GitOps YAML 精准补丁（第 `04, 08` 册） |
| `kind` | [kind Releases](https://github.com/kubernetes-sigs/kind/releases) | `v0.25.0` | 本地零费用 Flannel/Calico 实验（第 `13` 册） |
| `terraform` | [Terraform Releases](https://releases.hashicorp.com/terraform/) | `1.9.8` | 基础设施即代码声明式管理（第 `11` 册，`infra/terraform/main.tf`） |
| `argocd` | [Argo CD Releases](https://github.com/argoproj/argo-cd/releases) · [install.yaml](https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml) | `v2.13.3` | GitOps 声明式同步与漂移自愈（第 `08` 册） |
| `calico` | [Project Calico Releases](https://github.com/projectcalico/calico/releases) · [calico.yaml](https://raw.githubusercontent.com/projectcalico/calico/v3.29.1/manifests/calico.yaml) | `v3.29.1` | IPIP/BGP CNI 与 NetworkPolicy（第 `13` 册） |
| `flannel` | [Flannel Releases](https://github.com/flannel-io/flannel/releases) · [kube-flannel.yml](https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml) | `latest` | VXLAN/Host-GW CNI 对比实验（第 `13` 册） |
| `tekton` | [Tekton Pipeline](https://storage.googleapis.com/tekton-releases/pipeline/latest/release.yaml) · [Dashboard](https://storage.googleapis.com/tekton-releases/dashboard/latest/release.yaml) | `latest` | 无特权云原生流水线（第 `18` 册） |
| `istio` | [Istio Releases](https://github.com/istio/istio/releases) | 实测 `1.24.2`（注：1.24 已接近/进入 EOL，生产请升级受支持稳定分支） | Sidecar mTLS + VirtualService 流量网格（第 `19` 册） |

---

## 四、仓库 YAML / Helm / Docker / 脚本目录索引（按册号 `01–22`）

| 册号 | 主题 | 仓库文件路径 |
| --- | --- | --- |
| `01–03` | 账号、VPC、IAM、RBAC 与 Workload Identity | `deploy/rbac/01-serviceaccounts.yaml`, `deploy/rbac/02-roles-and-bindings.yaml`, `deploy/rbac/03-workload-identity.yaml`, `docs/g0-env-check.md` |
| `04` | 管理机初始化、镜像构建与 Trivy 扫描 | `scripts/bootstrap_mgr.sh`, `app-v1-nginx/Dockerfile`, `app-go/Dockerfile`, `app-go/cmd/server/main.go`, `app-go/internal/redisclient/client.go` |
| `05` | GKE Spot 集群启停、休眠与恢复 | `scripts/up_gke.sh`, `scripts/pause_lab.sh`, `scripts/resume_lab.sh`, `scripts/start_port_forwards.sh`, `scripts/tunnel_helper.ps1`, `scripts/lab_profile.sh` |
| `06` | V1 Nginx → V2 Go + Frontend + Redis Helm 部署 | `deploy/base/v1-nginx.yaml`, `deploy/helm/kube-forge/Chart.yaml`, `deploy/helm/kube-forge/values.yaml`, `deploy/helm/kube-forge/templates/*.yaml` |
| `07` | GCE Gateway API、HealthCheckPolicy 与 90/10 金丝雀 | `deploy/gateway/gateway-api.yaml`, `deploy/gateway/02-httproute-canary.yaml`, `deploy/gateway/03-healthcheck-policy.yaml` |
| `08` | Jenkins CI + Argo CD GitOps 闭环 | `jenkins/Jenkinsfile.v1`, `jenkins/Jenkinsfile.v2`, `argocd/application.yaml`, `deploy/argocd-git/incluster-git-server.yaml`, `scripts/setup_argocd_gitops_demo.sh` |
| `09` | Prometheus + Alertmanager + Grafana + Loki + Alloy | `monitoring/prom-stack-values.yaml`, `monitoring/prometheus-rules.yaml`, `monitoring/servicemonitor.yaml`, `logging/loki-values.yaml`, `logging/alloy-values.yaml` |
| `10` | 故障注入、一键体检与复盘 | `deploy/base/v1-faults.yaml`, `scripts/ops-doctor.sh`, `docs/postmortems/01-three-core-faults.md` |
| `11` | 销毁、API 清扫与 Terraform IaC | `scripts/down_gke.sh`, `scripts/cleanup_gcp_api.py`, `infra/terraform/main.tf`, `docs/cost-and-destroy.md` |
| `12` | Kuboard v3 安全接入与只读 RBAC | `scripts/start_kuboard.sh`, `deploy/kuboard/kuboard-sa.yaml`, `scripts/gen_kuboard_kubeconfig.sh` |
| `13` | CNI（Flannel vs Calico vs GKE VPC-Native） | `labs/01-cni/kind-no-cni.yaml`, `labs/01-cni/install-flannel-vs-calico.sh` |
| `14` | Rook-Ceph 分布式存储（RBD / CephFS / RGW） | `labs/02-rook-ceph/attach_gke_osd_disks.sh`, `detach_gke_osd_disks.sh`, `cluster-gke-ubuntu.yaml`, `rook-operator-values.yaml`, `toolbox.yaml`, `demo-rbd-pod.yaml`, `storageclass-rbd.yaml`, `storageclass-cephfs.yaml`, `object-store-rgw.yaml`, `demo-rwx-pods.yaml` |
| `15` | RabbitMQ 3 节点 HA 与 Kafka（ZK + KRaft） | `labs/03-middleware/rabbitmq-statefulset.yaml`, `rabbitmq-cluster-helm-values.yaml`, `zookeeper-kafka-statefulset.yaml`, `kafka-kraft-single.yaml`, `kafka-ui.yaml` |
| `16` | 自定义 CRD 与 Go Operator 控制器 | `operator/crd-servicehealthcheck.yaml`, `operator/main.go`, `operator/main_test.go`, `operator/Dockerfile`, `operator/deploy-operator.yaml`, `operator/sample-shc.yaml` |
| `17` | Harbor 私有仓库与 Rancher 多集群治理 | `labs/04-harbor-rancher/harbor-values.yaml`, `harbor-persistent-values.yaml`, `rancher-values.yaml`, `harbor-rancher-ingress-tls.yaml` |
| `18` | Tekton Pipelines 与无特权 Kaniko | `labs/05-tekton/tekton-pipeline.yaml`, `kaniko-rbac-secret.yaml`, `kaniko-task-prod.yaml`, `pipeline-prod.yaml`, `tekton-triggers.yaml` |
| `19` | NGINX Ingress Canary 与 Istio 服务网格 | `labs/06-traffic-istio-nginx/ingress-nginx-values.yaml`, `nginx-ingress-primary.yaml`, `nginx-ingress-canary.yaml`, `istio-profile-demo-clusterip.yaml`, `istio-kubeforge-mesh.yaml`, `istio-ingress-gateway.yaml`, `kiali-prometheus-bridge.yaml` |
| `20` | ELFK 全链路日志管道 | `labs/07-efk-elfk/elasticsearch-kibana.yaml`, `filebeat-daemonset.yaml`, `filebeat-efk-direct.yaml`, `logstash-pipeline.yaml`, `ilm-policy.json` |
| `21` | SkyWalking 与 Pinpoint 分布式追踪 | `labs/08-tracing-skywalking-pinpoint/skywalking.yaml`, `skywalking-trace-demo-job.yaml`, `pinpoint.yaml` |
| `22` | Ollama + Open WebUI 与生产 GPU vLLM 蓝图 | `labs/09-llm-aiops/ollama-deployment.yaml`, `open-webui.yaml`, `ollama-pull-model-job.yaml`, `keda-vllm-scaledobject.yaml`, `labs/09-llm-aiops/vllm-gpu-production-reference.yaml` |

> 验证脚本：`scripts/verify_tutorials.py`、`scripts/verify_images_quality.py`、`scripts/deploy_and_verify.sh`、`scripts/finish_v2_verify.sh`、`scripts/build_portal_data.py`、`scripts/build_pages_dist.py`。
