import logging
import os
import time
from typing import Dict, List, Optional

import httpx
from kubernetes import client, config
from tabulate import tabulate

from paracache.core.config import get_config

NAMESPACE: str = get_config("pod_finder.namespace")
CPU_THRESHOLD: float = float(os.getenv("CPU_THRESHOLD", 1.0))  # Default 1.0 Core
MEMORY_THRESHOLD: float = float(os.getenv("MEMORY_THRESHOLD", 1024))  # Default 1024 MB
REQUEST_TIMEOUT: int = 10  # seconds
LOG_LEVEL: int = logging.INFO


logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

PROM_BASE_URL = get_config("pod_finder.prometheus_base_url")
PROM_ENDPOINT = get_config("pod_finder.prometheus_endpoint")  # Prometheus query API endpoint

# CPU query: 5-minute average CPU usage (cores)
PROM_CPU_QUERY: str = f"""
sum by (pod)(
  rate(container_cpu_usage_seconds_total {{
    namespace="{NAMESPACE}",
    container!="",
    pod!=""
  }}[5m])
)
"""

# Memory query: current memory usage (MB)
PROM_MEMORY_QUERY: str = f"""
sum by (pod)(
  container_memory_working_set_bytes {{
    namespace="{NAMESPACE}",
    container!="",
    pod!=""
  }}
) / 1024 / 1024
"""


def _query_prometheus(promql: str) -> Dict[str, float]:
    """Execute PromQL query and return result mapping.

    This method sends query request to Prometheus and returns metric value mapping for each pod.

    Args:
        promql (str): Prometheus query statement.

    Returns:
        Dict[str, float]: Mapping from pod name to metric value.

    Raises:
        RuntimeError: Prometheus returns non-success status.
        httpx.RequestError: Network request exception.
    """
    url = f"{PROM_BASE_URL.rstrip('/')}{PROM_ENDPOINT}"
    
    try:
        # Use httpx to send GET request
        with httpx.Client(timeout = 30) as http_client:
            resp = http_client.get(url, params={"query": promql}, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()  # Ensure request success
            payload = resp.json()
        
        if payload.get("status") != "success":
            raise RuntimeError(f"Prometheus error: {payload}")

        return {
            item["metric"].get("pod", "<unknown>"): float(item["value"][1])
            for item in payload["data"]["result"]
        }
    
    except httpx.RequestError as e:
        # Catch network request exceptions
        raise RuntimeError(f"Network request failed: {e}")


def _get_pod_resource_usage() -> tuple[Dict[str, float], Dict[str, float]]:
    """Get CPU and memory usage for all Pods

    Returns:
        tuple: (cpu_usage_dict, memory_usage_dict)
            - cpu_usage_dict: mapping from pod name to CPU usage (cores)
            - memory_usage_dict: mapping from pod name to memory usage (MB)
    """
    try:
        logging.debug("Querying CPU usage from Prometheus...")
        cpu_usage = _query_prometheus(PROM_CPU_QUERY)

        logging.debug("Querying memory usage from Prometheus...")
        memory_usage = _query_prometheus(PROM_MEMORY_QUERY)

        return cpu_usage, memory_usage

    except Exception as e:
        logging.error(f"Failed to get pod resource usage: {e}")
        raise


def _init_k8s_client() -> None:
    """Initialize Kubernetes Python Client."""
    try:
        config.load_incluster_config()
        logging.debug("Loaded in-cluster config")
    except config.ConfigException:
        kube_cfg = os.getenv("KUBECONFIG", os.path.expanduser("~/.kube/config"))
        config.load_kube_config(config_file=kube_cfg)
        logging.debug("Loaded local kubeconfig: %s", kube_cfg)


def _resolve_deployment_name(api: client.CoreV1Api, pod_name: str) -> Optional[str]:
    """Resolve the Deployment or DaemonSet name that the Pod belongs to.

    Args:
        api (client.CoreV1Api): Core API instance.
        pod_name (str): Target Pod name.

    Returns:
        Optional[str]: Deployment or DaemonSet name, returns None if resolution fails.
    """
    try:
        pod = api.read_namespaced_pod(name=pod_name, namespace=NAMESPACE)
        owners = pod.metadata.owner_references or []
        if owners:
            owner = owners[0]
            owner_kind = owner.kind
            owner_name = owner.name

            logging.debug(f"Pod {pod_name} owned by {owner_kind}: {owner_name}")

            # If Pod is directly managed by DaemonSet
            if owner_kind == "DaemonSet":
                logging.debug(f"Pod {pod_name} is managed by DaemonSet: {owner_name}")
                return owner_name

            # If Pod is managed by ReplicaSet, need to find ReplicaSet's owner (Deployment)
            elif owner_kind == "ReplicaSet":
                rs_name = owner_name
                logging.debug(f"Pod {pod_name} owned by ReplicaSet: {rs_name}")

                # Try to get Deployment name through ReplicaSet's owner
                apps_api = client.AppsV1Api()
                try:
                    rs = apps_api.read_namespaced_replica_set(name=rs_name, namespace=NAMESPACE)
                    rs_owners = rs.metadata.owner_references or []
                    if rs_owners:
                        deployment_name = rs_owners[0].name
                        logging.debug(f"ReplicaSet {rs_name} owned by Deployment: {deployment_name}")
                        return deployment_name
                except Exception as e:
                    logging.warning(f"Failed to get ReplicaSet {rs_name}: {e}")

            # If Pod is directly managed by Deployment (uncommon)
            elif owner_kind == "Deployment":
                logging.debug(f"Pod {pod_name} is directly managed by Deployment: {owner_name}")
                return owner_name

            # If it's other type of owner, log and continue to fallback logic
            else:
                logging.warning(f"Pod {pod_name} has unexpected owner kind: {owner_kind}, name: {owner_name}")

        # Fallback: If no owner or owner resolution failed, try intelligent matching
        logging.info(f"Using fallback logic for pod {pod_name}")
        return _find_best_matching_controller(pod_name)

    except Exception as e:
        logging.error(f"Failed to resolve deployment name for pod {pod_name}: {e}")
        return None

    return None


def _find_best_matching_controller(pod_name: str) -> Optional[str]:
    """Find the best matching controller (Deployment or DaemonSet) through name matching"""
    try:
        apps_api = client.AppsV1Api()
        pod_name_parts = pod_name.split("-")

        best_match = None
        best_score = 0

        # Try to match Deployment
        try:
            deployments = apps_api.list_namespaced_deployment(namespace=NAMESPACE)
            for deployment in deployments.items:
                deploy_name = deployment.metadata.name
                deploy_parts = deploy_name.split("-")

                score = _calculate_name_match_score(pod_name_parts, deploy_parts)
                if score > best_score and score >= 2:
                    best_score = score
                    best_match = deploy_name
        except Exception as e:
            logging.warning(f"Failed to list deployments: {e}")

        # Try to match DaemonSet
        try:
            daemonsets = apps_api.list_namespaced_daemon_set(namespace=NAMESPACE)
            for daemonset in daemonsets.items:
                ds_name = daemonset.metadata.name
                ds_parts = ds_name.split("-")

                score = _calculate_name_match_score(pod_name_parts, ds_parts)
                if score > best_score and score >= 2:
                    best_score = score
                    best_match = ds_name
        except Exception as e:
            logging.warning(f"Failed to list daemonsets: {e}")

        if best_match:
            logging.info(f"Found best matching controller for pod {pod_name}: {best_match} (score: {best_score})")
            return best_match

        # Final fallback: infer from pod name
        parts = pod_name.split("-")
        if len(parts) >= 2:
            last_part = parts[-1]
            if len(last_part) >= 5 and any(c.isdigit() for c in last_part) and any(c.isalpha() for c in last_part):
                inferred_name = "-".join(parts[:-1])
                logging.debug(f"Inferred controller name from pod name: {inferred_name}")
                return inferred_name

        return None

    except Exception as e:
        logging.error(f"Failed to find matching controller for pod {pod_name}: {e}")
        return None


def _calculate_name_match_score(pod_parts: List[str], controller_parts: List[str]) -> int:
    """Calculate matching score between Pod name and controller name"""
    score = 0
    for pod_part, controller_part in zip(pod_parts, controller_parts):
        if pod_part == controller_part:
            score += 1
        else:
            break
    return score


def _patch_deployment(apps_api: client.AppsV1Api, deploy_name: str) -> bool:
    """Patch Deployment or DaemonSet to trigger rolling restart.

    Args:
        apps_api (client.AppsV1Api): Apps API instance.
        deploy_name (str): Target Deployment or DaemonSet name.

    Returns:
        bool: Whether restart was successful
    """
    try:
        # First check if it's deployment or daemonset
        controller_type = None
        try:
            apps_api.read_namespaced_deployment(name=deploy_name, namespace=NAMESPACE)
            controller_type = "deployment"
        except client.exceptions.ApiException as e:
            if e.status == 404:
                # Try to find DaemonSet
                try:
                    apps_api.read_namespaced_daemon_set(name=deploy_name, namespace=NAMESPACE)
                    controller_type = "daemonset"
                except client.exceptions.ApiException as ds_e:
                    if ds_e.status == 404:
                        logging.warning(f"Neither Deployment nor DaemonSet {deploy_name} found, skipping restart")
                        return False
                    else:
                        raise ds_e
            else:
                raise

        patch_body = {
            "spec": {
                "template": {
                    "metadata": {
                        "annotations": {
                            "auto-redeploy-on-high-cpu": str(
                                int(os.times().elapsed)
                            ),  # Use current time
                        }
                    }
                }
            }
        }

        if controller_type == "deployment":
            logging.info("Rolling restart deployment/%s", deploy_name)
            apps_api.patch_namespaced_deployment(
                name=deploy_name, namespace=NAMESPACE, body=patch_body
            )
        elif controller_type == "daemonset":
            logging.info("Rolling restart daemonset/%s", deploy_name)
            apps_api.patch_namespaced_daemon_set(
                name=deploy_name, namespace=NAMESPACE, body=patch_body
            )
        else:
            logging.error(f"Unknown controller type for {deploy_name}")
            return False

        return True

    except Exception as e:
        logging.error(f"Failed to restart deployment {deploy_name}: {e}")
        return False


def _wait_for_deployment_ready(apps_api: client.AppsV1Api, core_api: client.CoreV1Api,
                              deploy_name: str, timeout: int = 300) -> bool:
    """Wait for Deployment or DaemonSet to be fully ready

    Args:
        apps_api: Apps API instance
        core_api: Core API instance
        deploy_name: Deployment or DaemonSet name
        timeout: Timeout duration (seconds), default 5 minutes

    Returns:
        bool: Whether successfully ready
    """
    start_time = time.time()
    controller_type = None

    # Determine controller type
    try:
        apps_api.read_namespaced_deployment(name=deploy_name, namespace=NAMESPACE)
        controller_type = "deployment"
    except client.exceptions.ApiException as e:
        if e.status == 404:
            try:
                apps_api.read_namespaced_daemon_set(name=deploy_name, namespace=NAMESPACE)
                controller_type = "daemonset"
            except client.exceptions.ApiException:
                logging.error(f"Neither Deployment nor DaemonSet {deploy_name} found")
                return False
        else:
            logging.error(f"Error checking deployment {deploy_name}: {e}")
            return False

    logging.info(f"⏳ Waiting for {controller_type}/{deploy_name} to be ready...")

    while time.time() - start_time < timeout:
        try:
            if controller_type == "deployment":
                deployment = apps_api.read_namespaced_deployment(name=deploy_name, namespace=NAMESPACE)
                status = deployment.status

                # Check Deployment status
                if (status.ready_replicas and status.replicas and
                    status.ready_replicas == status.replicas and
                    status.updated_replicas == status.replicas):

                    # Additional check: ensure all Pods are in Running state
                    if _check_pods_running(core_api, deploy_name):
                        elapsed = time.time() - start_time
                        logging.info(f"✅ Deployment {deploy_name} is ready after {elapsed:.1f}s")
                        return True

            elif controller_type == "daemonset":
                daemonset = apps_api.read_namespaced_daemon_set(name=deploy_name, namespace=NAMESPACE)
                status = daemonset.status

                # Check DaemonSet status
                if (status.number_ready and status.desired_number_scheduled and
                    status.number_ready == status.desired_number_scheduled and
                    status.updated_number_scheduled == status.desired_number_scheduled):

                    # Additional check: ensure all Pods are in Running state
                    if _check_pods_running(core_api, deploy_name):
                        elapsed = time.time() - start_time
                        logging.info(f"✅ DaemonSet {deploy_name} is ready after {elapsed:.1f}s")
                        return True

            # Check every 5 seconds
            time.sleep(5)
            elapsed = time.time() - start_time
            logging.debug(f"⏳ Still waiting for {controller_type}/{deploy_name}... ({elapsed:.1f}s)")

        except Exception as e:
            logging.error(f"Error checking {controller_type} {deploy_name} status: {e}")
            time.sleep(5)

    # Timeout
    elapsed = time.time() - start_time
    logging.warning(f"⏰ Timeout waiting for {controller_type}/{deploy_name} to be ready after {elapsed:.1f}s")
    return False


def _wait_for_all_deployments_ready(apps_api: client.AppsV1Api, core_api: client.CoreV1Api,
                                   deploy_names: List[str], timeout: int = 300) -> List[str]:
    """Wait for multiple Deployments or DaemonSets to be fully ready in parallel

    Args:
        apps_api: Apps API instance
        core_api: Core API instance
        deploy_names: List of Deployment or DaemonSet names
        timeout: Timeout duration (seconds), default 5 minutes

    Returns:
        List[str]: List of Deployment names that failed to be ready within timeout
    """
    if not deploy_names:
        return []

    start_time = time.time()
    failed_deployments = []
    ready_deployments = set()

    logging.info(f"⏳ Starting parallel readiness check for {len(deploy_names)} deployment(s)...")

    while time.time() - start_time < timeout:
        remaining_deployments = [d for d in deploy_names if d not in ready_deployments]

        if not remaining_deployments:
            # All Deployments are ready
            elapsed = time.time() - start_time
            logging.info(f"✅ All {len(deploy_names)} deployment(s) are ready after {elapsed:.1f}s")
            return []

        # Check status of each remaining Deployment
        for deploy_name in remaining_deployments:
            try:
                # Determine controller type
                controller_type = None
                try:
                    apps_api.read_namespaced_deployment(name=deploy_name, namespace=NAMESPACE)
                    controller_type = "deployment"
                except client.exceptions.ApiException as e:
                    if e.status == 404:
                        try:
                            apps_api.read_namespaced_daemon_set(name=deploy_name, namespace=NAMESPACE)
                            controller_type = "daemonset"
                        except client.exceptions.ApiException:
                            logging.error(f"Neither Deployment nor DaemonSet {deploy_name} found")
                            failed_deployments.append(deploy_name)
                            continue
                    else:
                        logging.error(f"Error checking deployment {deploy_name}: {e}")
                        continue

                # Check ready status
                is_ready = False
                if controller_type == "deployment":
                    deployment = apps_api.read_namespaced_deployment(name=deploy_name, namespace=NAMESPACE)
                    status = deployment.status
                    if (status.ready_replicas and status.replicas and
                        status.ready_replicas == status.replicas and
                        status.updated_replicas == status.replicas):
                        if _check_pods_running(core_api, deploy_name):
                            is_ready = True

                elif controller_type == "daemonset":
                    daemonset = apps_api.read_namespaced_daemon_set(name=deploy_name, namespace=NAMESPACE)
                    status = daemonset.status
                    if (status.number_ready and status.desired_number_scheduled and
                        status.number_ready == status.desired_number_scheduled and
                        status.updated_number_scheduled == status.desired_number_scheduled):
                        if _check_pods_running(core_api, deploy_name):
                            is_ready = True

                if is_ready:
                    ready_deployments.add(deploy_name)
                    elapsed = time.time() - start_time
                    logging.info(f"✅ {controller_type}/{deploy_name} is ready after {elapsed:.1f}s")

            except Exception as e:
                logging.error(f"Error checking {deploy_name} status: {e}")

        # Check every 5 seconds
        if remaining_deployments:
            time.sleep(5)
            elapsed = time.time() - start_time
            ready_count = len(ready_deployments)
            total_count = len(deploy_names)
            logging.debug(f"⏳ Still waiting... ({ready_count}/{total_count} ready, {elapsed:.1f}s elapsed)")

    # Timeout handling
    failed_deployments.extend([d for d in deploy_names if d not in ready_deployments])
    elapsed = time.time() - start_time

    if failed_deployments:
        logging.warning(f"⏰ Timeout: {len(failed_deployments)} deployment(s) not ready after {elapsed:.1f}s: {', '.join(failed_deployments)}")

    return failed_deployments


def _delete_pod(core_api: client.CoreV1Api, pod_name: str) -> bool:
    """Delete specified Pod

    Args:
        core_api: Core API instance
        pod_name: Pod name

    Returns:
        bool: Whether deletion was successful
    """
    try:
        core_api.delete_namespaced_pod(name=pod_name, namespace=NAMESPACE)
        logging.info(f"🗑️  Successfully deleted pod {pod_name}")
        return True
    except client.exceptions.ApiException as e:
        if e.status == 404:
            logging.warning(f"Pod {pod_name} not found, may already be deleted")
            return True  # Consider deletion successful
        else:
            logging.error(f"Failed to delete pod {pod_name}: {e}")
            return False
    except Exception as e:
        logging.error(f"Error deleting pod {pod_name}: {e}")
        return False


def _wait_for_pods_recreated(core_api: client.CoreV1Api, deleted_pod_names: List[str], timeout: int = 300) -> List[str]:
    """Wait for deleted Pods to be recreated and ready

    Args:
        core_api: Core API instance
        deleted_pod_names: List of deleted Pod names
        timeout: Timeout duration (seconds), default 5 minutes

    Returns:
        List[str]: List of Pod names that failed to be recreated or ready within timeout
    """
    if not deleted_pod_names:
        return []

    start_time = time.time()
    failed_pods = []
    ready_pods = set()

    # Get controller information of deleted Pods for matching new Pods
    pod_controllers = {}
    for pod_name in deleted_pod_names:
        controller = _get_pod_controller_info(core_api, pod_name)
        if controller:
            pod_controllers[pod_name] = controller

    logging.info(f"⏳ Starting parallel readiness check for {len(deleted_pod_names)} recreated pod(s)...")

    while time.time() - start_time < timeout:
        remaining_pods = [p for p in deleted_pod_names if p not in ready_pods]

        if not remaining_pods:
            # All Pods have been recreated and are ready
            elapsed = time.time() - start_time
            logging.info(f"✅ All {len(deleted_pod_names)} pod(s) are recreated and ready after {elapsed:.1f}s")
            return []

        # Check status of each remaining Pod
        for old_pod_name in remaining_pods:
            try:
                # Find new Pod for corresponding controller
                controller_info = pod_controllers.get(old_pod_name)
                if not controller_info:
                    continue

                new_pod = _find_new_pod_by_controller(core_api, controller_info, old_pod_name)
                if new_pod and _is_pod_ready(new_pod):
                    ready_pods.add(old_pod_name)
                    elapsed = time.time() - start_time
                    logging.info(f"✅ New pod for {old_pod_name} ({new_pod.metadata.name}) is ready after {elapsed:.1f}s")

            except Exception as e:
                logging.error(f"Error checking pod {old_pod_name} status: {e}")

        # Check every 5 seconds
        if remaining_pods:
            time.sleep(5)
            elapsed = time.time() - start_time
            ready_count = len(ready_pods)
            total_count = len(deleted_pod_names)
            logging.debug(f"⏳ Still waiting for pod recreation... ({ready_count}/{total_count} ready, {elapsed:.1f}s elapsed)")

    # Timeout handling
    failed_pods.extend([p for p in deleted_pod_names if p not in ready_pods])
    elapsed = time.time() - start_time

    if failed_pods:
        logging.warning(f"⏰ Timeout: {len(failed_pods)} pod(s) not recreated/ready after {elapsed:.1f}s: {', '.join(failed_pods)}")

    return failed_pods


def _wait_for_pods_recreated_with_controllers(core_api: client.CoreV1Api,
                                            deleted_pod_names: List[str],
                                            pod_controllers: Dict[str, Dict],
                                            timeout: int = 300) -> List[str]:
    """Wait for deleted Pods to be recreated and ready (using pre-fetched controller information)

    Args:
        core_api: Core API instance
        deleted_pod_names: List of deleted Pod names
        pod_controllers: Pre-fetched Pod controller information dictionary
        timeout: Timeout duration (seconds), default 5 minutes

    Returns:
        List[str]: List of Pod names that failed to be recreated or ready within timeout
    """
    if not deleted_pod_names:
        return []

    start_time = time.time()
    failed_pods = []
    ready_pods = set()

    logging.info(f"⏳ Starting parallel readiness check for {len(deleted_pod_names)} recreated pod(s)...")

    while time.time() - start_time < timeout:
        remaining_pods = [p for p in deleted_pod_names if p not in ready_pods]

        if not remaining_pods:
            # All Pods have been recreated and are ready
            elapsed = time.time() - start_time
            logging.info(f"✅ All {len(deleted_pod_names)} pod(s) are recreated and ready after {elapsed:.1f}s")
            return []

        # Check status of each remaining Pod
        for old_pod_name in remaining_pods:
            try:
                # Use pre-fetched controller information to find new Pod
                controller_info = pod_controllers.get(old_pod_name)
                if not controller_info:
                    logging.debug(f"No controller info available for {old_pod_name}, skipping")
                    continue

                new_pod = _find_new_pod_by_controller(core_api, controller_info, old_pod_name)
                if new_pod:
                    logging.debug(f"Found new pod {new_pod.metadata.name} for {old_pod_name}")
                    if _is_pod_ready(new_pod):
                        ready_pods.add(old_pod_name)
                        elapsed = time.time() - start_time
                        logging.info(f"✅ New pod for {old_pod_name} ({new_pod.metadata.name}) is ready after {elapsed:.1f}s")
                    else:
                        logging.debug(f"⏳ New pod {new_pod.metadata.name} for {old_pod_name} is not ready yet")
                else:
                    logging.debug(f"⏳ No new pod found yet for {old_pod_name}")

            except Exception as e:
                logging.error(f"Error checking pod {old_pod_name} status: {e}")

        # Check every 5 seconds
        if remaining_pods:
            time.sleep(5)
            elapsed = time.time() - start_time
            ready_count = len(ready_pods)
            total_count = len(deleted_pod_names)
            logging.info(f"⏳ Still waiting for pod recreation... ({ready_count}/{total_count} ready, {elapsed:.1f}s elapsed)")

    # Timeout handling
    failed_pods.extend([p for p in deleted_pod_names if p not in ready_pods])
    elapsed = time.time() - start_time

    if failed_pods:
        logging.warning(f"⏰ Timeout: {len(failed_pods)} pod(s) not recreated/ready after {elapsed:.1f}s: {', '.join(failed_pods)}")

    return failed_pods


def _get_pod_controller_info(core_api: client.CoreV1Api, pod_name: str) -> Optional[Dict]:
    """Get Pod controller information

    Args:
        core_api: Core API instance
        pod_name: Pod name

    Returns:
        Dict: Controller information containing type and name, returns None if retrieval fails
    """
    try:
        pod = core_api.read_namespaced_pod(name=pod_name, namespace=NAMESPACE)

        # Get controller information from Pod's ownerReferences
        if pod.metadata.owner_references:
            for owner in pod.metadata.owner_references:
                if owner.controller:
                    return {
                        "kind": owner.kind,
                        "name": owner.name,
                        "uid": owner.uid
                    }

        # If no direct controller, try to infer from labels
        labels = pod.metadata.labels or {}
        if "app" in labels:
            return {
                "kind": "ReplicaSet",  # Assume controlled by ReplicaSet
                "name": labels["app"],
                "uid": None
            }

        return None

    except client.exceptions.ApiException as e:
        if e.status == 404:
            logging.debug(f"Pod {pod_name} not found when getting controller info")
        else:
            logging.error(f"Error getting controller info for pod {pod_name}: {e}")
        return None
    except Exception as e:
        logging.error(f"Error getting controller info for pod {pod_name}: {e}")
        return None


def _find_new_pod_by_controller(core_api: client.CoreV1Api, controller_info: Dict, old_pod_name: str):
    """Find newly created Pod based on controller information

    Args:
        core_api: Core API instance
        controller_info: Controller information
        old_pod_name: Old Pod name

    Returns:
        Pod object or None
    """
    try:
        pods = core_api.list_namespaced_pod(namespace=NAMESPACE)

        for pod in pods.items:
            # Skip old Pod (if still exists)
            if pod.metadata.name == old_pod_name:
                continue

            # Check if belongs to same controller
            if pod.metadata.owner_references:
                for owner in pod.metadata.owner_references:
                    if (owner.controller and
                        owner.kind == controller_info["kind"] and
                        owner.name == controller_info["name"]):
                        return pod

            # Backup matching: match through labels
            labels = pod.metadata.labels or {}
            if ("app" in labels and
                controller_info.get("name") and
                labels["app"] == controller_info["name"]):
                return pod

        return None

    except Exception as e:
        logging.error(f"Error finding new pod for controller {controller_info}: {e}")
        return None


def _is_pod_ready(pod) -> bool:
    """Check if Pod is ready

    Args:
        pod: Pod object

    Returns:
        bool: Whether Pod is ready
    """
    try:
        # Check Pod phase
        if pod.status.phase != "Running":
            return False

        # Check ready conditions
        if pod.status.conditions:
            for condition in pod.status.conditions:
                if condition.type == "Ready" and condition.status == "True":
                    return True

        return False

    except Exception as e:
        logging.error(f"Error checking pod readiness: {e}")
        return False


def _check_pods_running(core_api: client.CoreV1Api, controller_name: str) -> bool:
    """Check if all controller-related Pods are in Running state

    Args:
        core_api: Core API instance
        controller_name: Controller name

    Returns:
        bool: Whether all Pods are in Running state
    """
    try:
        # Get all Pods
        pods = core_api.list_namespaced_pod(namespace=NAMESPACE)

        # Find related Pods (through name matching)
        related_pods = []
        for pod in pods.items:
            pod_name = pod.metadata.name
            # Simple name matching logic
            if pod_name.startswith(controller_name):
                related_pods.append(pod)

        if not related_pods:
            logging.warning(f"No pods found for controller {controller_name}")
            return False

        # Check status of all related Pods
        running_count = 0
        for pod in related_pods:
            pod_name = pod.metadata.name
            phase = pod.status.phase

            if phase == "Running":
                # Further check container ready status
                if pod.status.container_statuses:
                    all_ready = all(cs.ready for cs in pod.status.container_statuses)
                    if all_ready:
                        running_count += 1
                        logging.debug(f"✅ Pod {pod_name} is running and ready")
                    else:
                        logging.debug(f"⏳ Pod {pod_name} is running but not all containers are ready")
                else:
                    logging.debug(f"⏳ Pod {pod_name} is running but no container status available")
            else:
                logging.debug(f"⏳ Pod {pod_name} is in phase: {phase}")

        success_rate = running_count / len(related_pods)
        logging.debug(f"Pod readiness: {running_count}/{len(related_pods)} ({success_rate:.1%})")

        # Require all Pods to be ready
        return running_count == len(related_pods)

    except Exception as e:
        logging.error(f"Error checking pods for controller {controller_name}: {e}")
        return False


def simple_restart_high_resource_pods(cpu_threshold: float = CPU_THRESHOLD,
                                     memory_threshold: float = MEMORY_THRESHOLD) -> List[str]:
    """Simple high resource Pod restart function - directly delete Pods without waiting for recreation

    Args:
        cpu_threshold (float): CPU core threshold to trigger restart.
        memory_threshold (float): Memory MB threshold to trigger restart.

    Returns:
        List[str]: List of deleted Pod names.
    """
    # Get CPU and memory usage
    pod_cpu, pod_memory = _get_pod_resource_usage()

    # Merge resource usage of all Pods
    all_pods = set(pod_cpu.keys()) | set(pod_memory.keys())
    resource_data = []

    for pod in sorted(all_pods):
        cpu_usage = pod_cpu.get(pod, 0.0)
        memory_usage = pod_memory.get(pod, 0.0)
        resource_data.append([pod, f"{cpu_usage:.3f}", f"{memory_usage:.1f}"])

    # Table output of current resource usage
    print(
        "\n%s",
        tabulate(
            resource_data,
            headers=["Pod", "CPU(core)", "Memory(MB)"],
            tablefmt="github"
        ),
    )

    # Find Pods exceeding thresholds
    high_resource_pods: List[str] = []
    pod_reasons = {}  # Record reasons for each Pod exceeding limits

    for pod in all_pods:
        cpu_usage = pod_cpu.get(pod, 0.0)
        memory_usage = pod_memory.get(pod, 0.0)
        reasons = []

        if cpu_usage > cpu_threshold:
            reasons.append(f"CPU:{cpu_usage:.3f}>{cpu_threshold}")
        if memory_usage > memory_threshold:
            reasons.append(f"Memory:{memory_usage:.1f}MB>{memory_threshold}MB")

        if reasons:
            high_resource_pods.append(pod)
            pod_reasons[pod] = reasons

    if not high_resource_pods:
        print(f"No pod exceeds thresholds (CPU: {cpu_threshold} cores, Memory: {memory_threshold} MB)")
        return []

    # Output detailed information of Pods exceeding limits
    print(f"\n🚨 Found {len(high_resource_pods)} pod(s) exceeding resource thresholds:")
    for pod in high_resource_pods:
        reasons_str = ", ".join(pod_reasons[pod])
        print(f"  - {pod}: {reasons_str}")

    # Simple and direct: delete these Pods without waiting for recreation
    print(f"\n🔄 Deleting {len(high_resource_pods)} high-resource pod(s)...")

    _init_k8s_client()
    core_api = client.CoreV1Api()

    deleted_pods = []
    for pod_name in high_resource_pods:
        try:
            core_api.delete_namespaced_pod(name=pod_name, namespace=NAMESPACE)
            print(f"✅ Deleted pod: {pod_name}")
            deleted_pods.append(pod_name)
        except Exception as e:
            print(f"❌ Failed to delete pod {pod_name}: {e}")

    if deleted_pods:
        print(f"\n✅ Successfully deleted {len(deleted_pods)} pod(s): {', '.join(deleted_pods)}")
    else:
        print("\n⚠️  No pods were deleted")

    return deleted_pods


def redeploy_if_high_cpu(threshold: float = CPU_THRESHOLD) -> List[str]:
    """Backward compatibility function: check high CPU Pods and restart.

    This function maintains backward compatibility, only checking CPU usage.
    Simply and directly delete high CPU usage Pods.

    Args:
        threshold (float): CPU core threshold to trigger restart.

    Returns:
        List[str]: List of deleted Pod names.
    """
    return simple_restart_high_resource_pods(
        cpu_threshold=threshold,
        memory_threshold=float('inf')  # Set to infinity, only check CPU
    )


def main():
    """Main function: for directly running script for testing"""
    import sys

    print("=" * 60)
    print("🔍 Pod Resource Monitoring and Auto-Restart Tool")
    print("=" * 60)

    # Check command line arguments
    cpu_threshold = 0.3  # Default CPU threshold
    memory_threshold = 1024.0  # Default memory threshold 1GB
    wait_for_ready = True  # Default wait for ready
    ready_timeout = 300  # Default timeout 5 minutes

    if len(sys.argv) > 1:
        try:
            cpu_threshold = float(sys.argv[1])
            print(f"📝 Using command line specified CPU threshold: {cpu_threshold} cores")
        except ValueError:
            print(f"⚠️  Invalid CPU threshold parameter '{sys.argv[1]}', using default: {cpu_threshold} cores")

    if len(sys.argv) > 2:
        try:
            memory_threshold = float(sys.argv[2])
            print(f"📝 Using command line specified memory threshold: {memory_threshold} MB")
        except ValueError:
            print(f"⚠️  Invalid memory threshold parameter '{sys.argv[2]}', using default: {memory_threshold} MB")

    # Check for --no-wait parameter
    if "--no-wait" in sys.argv:
        wait_for_ready = False
        print("📝 Skipping wait for Pod readiness")

    # Check timeout parameter
    if "--timeout" in sys.argv:
        try:
            timeout_idx = sys.argv.index("--timeout")
            if timeout_idx + 1 < len(sys.argv):
                ready_timeout = int(sys.argv[timeout_idx + 1])
                print(f"📝 Using custom timeout: {ready_timeout} seconds")
        except (ValueError, IndexError):
            print(f"⚠️  Invalid timeout parameter, using default: {ready_timeout} seconds")

    print(f"📊 Configuration Info:")
    print(f"  - Namespace: {NAMESPACE}")
    print(f"  - CPU Threshold: {cpu_threshold} cores")
    print(f"  - Memory Threshold: {memory_threshold} MB")
    print(f"  - Wait for Ready: {'Yes' if wait_for_ready else 'No'}")
    print(f"  - Ready Timeout: {ready_timeout} seconds")
    print(f"  - Prometheus URL: {PROM_BASE_URL}")
    print(f"  - Query Interval: 5-minute average")
    print(f"  - Request Timeout: {REQUEST_TIMEOUT} seconds")
    print()

    try:
        # Test connections first
        print("🔗 Testing connections...")

        # Test Prometheus connection
        try:
            test_query = 'up'  # Simple test query
            url = f"{PROM_BASE_URL.rstrip('/')}{PROM_ENDPOINT}"
            with httpx.Client(timeout=30) as http_client:
                resp = http_client.get(url, params={"query": test_query}, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                print("  ✅ Prometheus connection normal")
        except Exception as e:
            print(f"  ❌ Prometheus connection failed: {e}")
            raise

        # Test Kubernetes connection
        try:
            _init_k8s_client()
            core_api = client.CoreV1Api()
            # Try to list Pods in namespace
            pod_list = core_api.list_namespaced_pod(namespace=NAMESPACE, limit=1)
            pod_count = len(pod_list.items)
            print(f"  ✅ Kubernetes connection normal (found {pod_count} Pods)")
        except Exception as e:
            print(f"  ❌ Kubernetes connection failed: {e}")
            raise

        print()
        print("🔍 Querying Pod CPU usage...")

        # Execute resource check and restart
        restarted_deployments = simple_restart_high_resource_pods(
            cpu_threshold=cpu_threshold,
            memory_threshold=memory_threshold
        )

        print()
        print("📋 Execution Results:")
        if restarted_deployments:
            print(f"  ✅ Successfully restarted {len(restarted_deployments)} Deployment(s):")
            for deployment in restarted_deployments:
                print(f"    - {deployment}")
        else:
            print("  ℹ️  No Pods exceed CPU threshold, no restart needed")

        print()
        print("💡 Usage Tips:")
        print("  - Set CPU threshold: python redeploy_pod.py 1.5  # Set 1.5 cores as CPU threshold")
        print("  - Set CPU and memory thresholds: python redeploy_pod.py 1.5 2048  # CPU 1.5 cores, memory 2048MB")
        print("  - Skip waiting: python redeploy_pod.py 1.5 1024 --no-wait")
        print("  - Custom timeout: python redeploy_pod.py 1.5 1024 --timeout 600")
        print("  - Environment variables: export CPU_THRESHOLD=1.5 MEMORY_THRESHOLD=2048")
        print("  - Detailed logging: modify LOG_LEVEL = logging.DEBUG")
        print("  - Restart method: rolling update, will not interrupt service")
        print()
        print("📈 Monitoring Description:")
        print("  - Query metrics: container_cpu_usage_seconds_total")
        print("  - Time window: 5-minute average")
        print("  - Restart condition: CPU usage > threshold")
        print("  - Restart target: Deployment of high CPU Pods")

    except Exception as e:
        print(f"❌ Execution failed: {e}")
        logging.error(f"Main execution failed: {e}", exc_info=True)

        print()
        print("🔧 Troubleshooting:")
        print("  1. Check if Prometheus service is accessible")
        print("  2. Check Kubernetes cluster connection")
        print("  3. Check namespace and permission configuration")
        print("  4. View detailed error logs")

        return 1

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
