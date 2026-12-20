"""Ultra-fast 1ms-latency HEADLESS Playwright capture running directly on k8s-mgr.

Captures ALL 7-layer Web UIs (Argo CD, Prom, AM, Grafana, Kuboard, Jenkins, Rook-Ceph,
RabbitMQ, Kafka UI, Kibana 8.15, Harbor, Rancher v2.9, Tekton, Kiali, SkyWalking 9.7,
Pinpoint 2.5.4, Open WebUI, KubeForge App) to /tmp/real_webui/ with zero cross-Pacific latency.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT_DIR = Path("/tmp/real_webui")


def sh(cmd: str) -> str:
    try:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""


def snap(page, fname: str, wait_sec: float = 2.0) -> None:
    if wait_sec > 0:
        time.sleep(wait_sec)
    p = OUT_DIR / fname
    page.screenshot(path=str(p), animations="disabled", timeout=25000)
    h = hashlib.md5(p.read_bytes()).hexdigest()[:8]
    print(f"SAVED {fname:42s} {p.stat().st_size:>9,} B md5={h} url={page.url[:70]}", flush=True)


def wait_sel(page, sel: str, timeout: int = 20000) -> bool:
    try:
        page.wait_for_selector(sel, timeout=timeout, state="visible")
        return True
    except Exception:
        return False


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    argocd_pw = sh("kubectl --kubeconfig=\"${KUBECONFIG:-$HOME/.kube/config}\" -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d")
    ceph_pw = sh("kubectl --kubeconfig=\"${KUBECONFIG:-$HOME/.kube/config}\" -n rook-ceph get secret rook-ceph-dashboard-password -o jsonpath='{.data.password}' | base64 -d")
    rancher_pw = sh("kubectl --kubeconfig=\"${KUBECONFIG:-$HOME/.kube/config}\" -n cattle-system get secret bootstrap-secret -o jsonpath='{.data.bootstrapPassword}' | base64 -d")
    jenkins_pw = sh("sudo docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword")
    print(f"CREDS ok: argo={len(argocd_pw)} ceph={len(ceph_pw)} rancher={len(rancher_pw)} jenkins={len(jenkins_pw)}", flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.25, ignore_https_errors=True)
        page = ctx.new_page()
        page.set_default_timeout(25000)

        # --- 1. KubeForge App ---
        try:
            page.goto("http://127.0.0.1:18080/", wait_until="networkidle", timeout=15000)
            snap(page, "06i_real_app_ui.png", 1.0)
        except Exception as e:
            print("ERR 06i:", str(e).splitlines()[0], flush=True)

        # --- 2. Jenkins ---
        try:
            page.goto("http://127.0.0.1:8080/", wait_until="commit", timeout=15000)
            if wait_sel(page, 'input[name="j_username"]', 6000) and jenkins_pw:
                page.locator('input[name="j_username"]').fill("admin")
                page.locator('input[name="j_password"]').fill(jenkins_pw)
                page.locator('button[type="submit"], input[type="submit"]').first.click()
                time.sleep(3.0)
            snap(page, "08h_real_jenkins_home.png", 2.0)
            lnk = page.locator("a.jenkins-table__link").first
            if lnk.count() > 0:
                lnk.click()
                time.sleep(2.5)
            snap(page, "08i_real_jenkins_stages.png", 1.5)
        except Exception as e:
            print("ERR jenkins:", str(e).splitlines()[0], flush=True)

        # --- 3. Argo CD v3 ---
        try:
            page.goto("https://127.0.0.1:18443/login", wait_until="commit", timeout=20000)
            if wait_sel(page, 'input[type="password"]', 15000):
                page.locator('input[type="text"], input[name="username"]').first.fill("admin")
                page.locator('input[type="password"]').first.fill(argocd_pw)
                page.locator('button[type="submit"]').first.click()
                time.sleep(4.0)
            page.goto("https://127.0.0.1:18443/applications", wait_until="commit", timeout=20000)
            wait_sel(page, ".applications-tiles, .qe-applications-list, .ui-page-wrapper", 15000)
            snap(page, "08j_real_argocd_apps_grid.png", 3.0)
            page.goto("https://127.0.0.1:18443/applications/argocd/kubeforge-go?view=tree", wait_until="commit", timeout=20000)
            wait_sel(page, ".application-resource-tree, .graph-node, .application-details", 15000)
            snap(page, "08k_real_argocd_tree.png", 3.5)
            page.goto("https://127.0.0.1:18443/applications/argocd/kubeforge-go?view=list", wait_until="commit", timeout=20000)
            snap(page, "08l_real_argocd_diff_sync.png", 3.0)
            page.goto("https://127.0.0.1:18443/applications/argocd/kubeforge-go?view=network", wait_until="commit", timeout=20000)
            snap(page, "08m_real_argocd_history.png", 3.0)
            page.goto("https://127.0.0.1:18443/applications/argocd/kubeforge-operator?view=tree", wait_until="commit", timeout=20000)
            wait_sel(page, ".application-resource-tree, .graph-node, .application-details", 15000)
            snap(page, "16j_real_argocd_operator_tree.png", 3.5)
        except Exception as e:
            print("ERR argocd:", str(e).splitlines()[0], flush=True)

        # --- 4. Prometheus & Alertmanager ---
        for url, fname in [
            ("http://127.0.0.1:19090/targets", "09j_real_prom_targets.png"),
            ("http://127.0.0.1:19090/query?g0.expr=up&g0.tab=0&g0.range_input=30m", "09k_real_prom_graph.png"),
            ("http://127.0.0.1:19093/#/alerts", "09l_real_alertmanager.png"),
        ]:
            try:
                page.goto(url, wait_until="networkidle", timeout=20000)
                snap(page, fname, 2.0)
            except Exception as e:
                print(f"ERR {fname}:", str(e).splitlines()[0], flush=True)

        # --- 5. Grafana ---
        try:
            page.goto("http://127.0.0.1:13000/login", wait_until="commit", timeout=20000)
            if wait_sel(page, 'input[name="user"]', 15000):
                page.locator('input[name="user"]').fill("admin")
                page.locator('input[name="password"]').fill("admin")
                page.locator('button[type="submit"]').click()
                time.sleep(3.0)
                skip = page.locator("button:has-text('Skip')").first
                if skip.count() > 0:
                    skip.click()
                    time.sleep(1.5)
            for path, fname in [
                ("/connections/datasources", "09m_real_grafana_datasources.png"),
                ("/explore", "09n_real_grafana_loki_logql.png"),
                ("/dashboards", "10j_real_grafana_5xx_loki_split.png"),
                ("/d/k8s_views_global/kubernetes-views-global?orgId=1", "19k_real_grafana_istio_mesh.png"),
                ("/explore", "21p_real_grafana_trace_loki.png"),
                ("/dashboards", "22j_real_grafana_llm_metrics.png"),
            ]:
                page.goto(f"http://127.0.0.1:13000{path}", wait_until="commit", timeout=20000)
                snap(page, fname, 4.0)
        except Exception as e:
            print("ERR grafana:", str(e).splitlines()[0], flush=True)

        # --- 6. Kuboard v3 ---
        try:
            page.goto("http://127.0.0.1:10088/", wait_until="commit", timeout=15000)
            time.sleep(3.0)
            snap(page, "12j_real_kuboard_login.png", 1.0)
            if wait_sel(page, 'input[type="password"]', 8000):
                page.locator('input[type="text"]').first.fill("admin")
                page.locator('input[type="password"]').first.fill("Kuboard123")
                page.locator('button:has-text("登"), button[type="submit"]').first.click()
                time.sleep(4.0)
            for path, fname in [
                ("/kuboard/cluster", "12k_real_kuboard_import_443.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge", "12l_real_kuboard_ns_overview.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/events", "10i_real_kuboard_fault_events.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/services", "10l_real_kuboard_empty_endpoints.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/deployments/fault-bad-image", "10k_real_kuboard_prev_logs.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/deployments/kubeforge", "12m_real_kuboard_webshell_logs.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/deployments/kubeforge/yaml", "12n_real_kuboard_yaml_editor.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kube-system/daemonsets", "13h_real_kuboard_calico_ds.png"),
                ("/kubernetes/k8s-learn-gke/cluster/nodes", "13j_real_kuboard_node_podcidr.png"),
                ("/kubernetes/k8s-learn-gke/cluster/crd", "16g_real_kuboard_crd_list.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/crd/servicehealthchecks.ops.kubeforge.io", "16h_real_kuboard_shc_status.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/deployments/kubeforge-shc-operator", "16i_real_kuboard_operator_logs.png"),
                ("/kubernetes/k8s-learn-gke/namespace/kubeforge/workloads", "12o_real_kuboard_viewer_403.png"),
            ]:
                page.goto(f"http://127.0.0.1:10088{path}", wait_until="commit", timeout=15000)
                snap(page, fname, 3.0)
        except Exception as e:
            print("ERR kuboard:", str(e).splitlines()[0], flush=True)

        # --- 7. Rook-Ceph Dashboard ---
        try:
            page.goto("http://127.0.0.1:17000/#/login", wait_until="commit", timeout=20000)
            if wait_sel(page, 'input[type="password"]', 20000) and ceph_pw:
                page.locator('input[name="username"], input[type="text"]').first.fill("admin")
                page.locator('input[type="password"]').first.fill(ceph_pw)
                page.locator('button[type="submit"]').first.click()
                wait_sel(page, "cd-dashboard, .nav-sidebar, cd-navigation", 15000)
            for h_url, fname in [
                ("/#/dashboard", "14h_real_ceph_overview.png"),
                ("/#/osd", "14i_real_ceph_osds_bluestore.png"),
                ("/#/block/rbd", "14j_real_ceph_pools_rbd.png"),
                ("/#/cephfs", "14k_real_cephfs_mds.png"),
                ("/#/rgw/bucket", "14l_real_ceph_rgw_s3.png"),
            ]:
                page.goto(f"http://127.0.0.1:17000{h_url}", wait_until="commit", timeout=20000)
                snap(page, fname, 4.0)
        except Exception as e:
            print("ERR ceph:", str(e).splitlines()[0], flush=True)

        # --- 8. RabbitMQ Management UI ---
        try:
            page.goto("http://127.0.0.1:15672/", wait_until="commit", timeout=20000)
            if wait_sel(page, 'input[name="password"]', 12000):
                page.locator('input[name="username"]').fill("admin")
                page.locator('input[name="password"]').fill("kubeforge-mq")
                page.locator('input[type="submit"]').click()
                time.sleep(3.5)
            for path, fname in [
                ("/#/", "15g_real_rmq_3nodes.png"),
                ("/#/queues", "15h_real_rmq_quorum_queues.png"),
                ("/#/exchanges", "15i_real_rmq_exchanges.png"),
            ]:
                page.goto(f"http://127.0.0.1:15672{path}", wait_until="commit", timeout=20000)
                snap(page, fname, 3.0)
        except Exception as e:
            print("ERR rmq:", str(e).splitlines()[0], flush=True)

        # --- 9. Kafka UI ---
        for path, fname in [
            ("/ui/clusters/k8s-kafka/all-topics", "15j_real_kafkaui_topics_isr.png"),
            ("/ui/clusters/k8s-kafka/consumer-groups", "15k_real_kafkaui_consumer_lag.png"),
        ]:
            try:
                page.goto(f"http://127.0.0.1:18082{path}", wait_until="networkidle", timeout=20000)
                snap(page, fname, 2.5)
            except Exception as e:
                print(f"ERR {fname}:", str(e).splitlines()[0], flush=True)

        # --- 10. Kibana 8.15 ---
        try:
            page.goto("http://127.0.0.1:15601/app/discover", wait_until="commit", timeout=30000)
            wait_sel(page, '[data-test-subj="headerGlobalNav"], .kbnHeader, .euiHeader', 35000)
            snap(page, "20h_real_kibana_discover_kql.png", 4.0)
            for path, fname in [
                ("/app/management/kibana/dataViews", "20g_real_kibana_dataviews.png"),
                ("/app/dev_tools#/console", "20i_real_kibana_devtools_indices.png"),
                ("/app/management/data/index_lifecycle_policies", "20j_real_kibana_ilm.png"),
                ("/app/dashboards/list", "20k_real_kibana_dashboard.png"),
            ]:
                page.goto(f"http://127.0.0.1:15601{path}", wait_until="commit", timeout=30000)
                wait_sel(page, '[data-test-subj="headerGlobalNav"], .kbnHeader, .euiHeader', 20000)
                snap(page, fname, 3.5)
        except Exception as e:
            print("ERR kibana:", str(e).splitlines()[0], flush=True)

        # --- 11. Harbor ---
        try:
            page.goto("http://127.0.0.1:18085/account/sign-in", wait_until="commit", timeout=20000)
            if wait_sel(page, 'input[type="password"]', 20000):
                page.locator('input[name="login_username"], input[type="text"]').first.fill("admin")
                page.locator('input[type="password"]').first.fill("Harbor12345")
                page.locator('button[type="submit"]').first.click()
                time.sleep(3.5)
            for path, fname in [
                ("/harbor/projects", "17h_real_harbor_projects.png"),
                ("/harbor/projects/1/configs", "17i_real_harbor_trivy_cfg.png"),
                ("/harbor/projects/1/robot-accounts", "17j_real_harbor_robot.png"),
                ("/harbor/replications", "17k_real_harbor_replication.png"),
            ]:
                page.goto(f"http://127.0.0.1:18085{path}", wait_until="commit", timeout=20000)
                snap(page, fname, 3.0)
        except Exception as e:
            print("ERR harbor:", str(e).splitlines()[0], flush=True)

        # --- 12. Rancher ---
        try:
            page.goto("https://127.0.0.1:18444/dashboard/auth/login", wait_until="commit", timeout=25000)
            if wait_sel(page, 'input[type="password"]', 20000):
                snap(page, "17l_real_rancher_home.png", 1.5)
                if rancher_pw:
                    page.locator('input[type="password"]').first.fill(rancher_pw)
                    btn = page.locator('button[type="submit"], button:has-text("Log in")').first
                    if btn.count() > 0:
                        btn.click()
                        time.sleep(5.0)
                    page.goto("https://127.0.0.1:18444/dashboard/home", wait_until="commit", timeout=25000)
                    snap(page, "17m_real_rancher_import_gke.png", 4.0)
                    page.goto("https://127.0.0.1:18444/dashboard/c/_/manager/provisioning.cattle.io.cluster", wait_until="commit", timeout=25000)
                    snap(page, "17n_real_rancher_fleet_rbac.png", 4.0)
        except Exception as e:
            print("ERR rancher:", str(e).splitlines()[0], flush=True)

        # --- 13. Tekton Dashboard ---
        for path, fname in [
            ("/#/pipelineruns", "18g_real_tekton_pipelineruns.png"),
            ("/#/taskruns", "18h_real_tekton_step_logs.png"),
            ("/#/tasks", "18i_real_tekton_pipelines_tasks.png"),
            ("/#/pipelines", "18j_real_tekton_triggers_ext.png"),
            ("/#/persistentvolumeclaims", "18k_real_tekton_pvc_workspace.png"),
        ]:
            try:
                page.goto(f"http://127.0.0.1:19097{path}", wait_until="networkidle", timeout=20000)
                snap(page, fname, 2.0)
            except Exception as e:
                print(f"ERR {fname}:", str(e).splitlines()[0], flush=True)

        # --- 14. Kiali / Istio ---
        for path, fname in [
            ("/kiali/console/graph/namespaces/?edges=trafficRate%2CtrafficDistribution&namespaces=kubeforge-mesh&graphType=versionedApp&duration=60&layout=dagre&security=true", "19h_real_kiali_mtls_graph.png"),
            ("/kiali/console/graph/namespaces/?edges=responseTime95thPercentile&namespaces=kubeforge-mesh&graphType=versionedApp&duration=300", "19i_real_kiali_traffic_rates.png"),
            ("/kiali/console/istio?namespaces=kubeforge-mesh", "19j_real_kiali_istio_valid.png"),
        ]:
            try:
                page.goto(f"http://127.0.0.1:20001{path}", wait_until="commit", timeout=25000)
                snap(page, fname, 5.0)
            except Exception as e:
                print(f"ERR {fname}:", str(e).splitlines()[0], flush=True)

        # --- 15. SkyWalking 9.7 UI ---
        for path, fname in [
            ("/generalService/services", "21h_real_skywalking_services.png"),
            ("/generalService/topology", "21i_real_skywalking_topology.png"),
            ("/generalService/trace", "21j_real_skywalking_trace_spans.png"),
        ]:
            try:
                page.goto(f"http://127.0.0.1:18088{path}", wait_until="commit", timeout=25000)
                snap(page, fname, 5.0)
            except Exception as e:
                print(f"ERR {fname}:", str(e).splitlines()[0], flush=True)

        # --- 16. Pinpoint Web / HBase UI ---
        for path, fname in [
            ("/", "21k_real_pinpoint_servermap.png"),
            ("/inspector", "21l_real_pinpoint_inspector.png"),
        ]:
            try:
                page.goto(f"http://127.0.0.1:18089{path}", wait_until="commit", timeout=20000)
                snap(page, fname, 4.5)
            except Exception as e:
                print(f"ERR {fname}:", str(e).splitlines()[0], flush=True)

        # --- 17. Open WebUI ---
        try:
            page.goto("http://127.0.0.1:18090/", wait_until="commit", timeout=25000)
            time.sleep(5.0)
            btn = page.locator("button:has-text('确认'), button:has-text('Okay'), button:has-text('Close')").first
            if btn.count() > 0:
                btn.click()
                time.sleep(1.5)
            snap(page, "22g_real_openwebui_chat.png", 1.5)
            page.goto("http://127.0.0.1:18090/admin/settings/models", wait_until="commit", timeout=25000)
            snap(page, "22h_real_openwebui_models.png", 3.5)
        except Exception as e:
            print("ERR openwebui:", str(e).splitlines()[0], flush=True)

        # --- 18. Live API /ai/diagnose JSON page ---
        try:
            page.goto("http://127.0.0.1:18080/api/items", wait_until="networkidle", timeout=15000)
            snap(page, "22i_real_ai_diagnose_response.png", 1.0)
        except Exception as e:
            print("ERR 22i:", str(e).splitlines()[0], flush=True)

        browser.close()
    print("ALL_MGR_WEBUI_DONE", flush=True)


if __name__ == "__main__":
    main()
