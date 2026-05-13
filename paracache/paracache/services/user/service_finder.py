from typing import Any, Dict, List, Optional
import aiohttp  
import asyncio  
from paracache.core.config import get_config
from paracache.core.logging import get_logger

logger = get_logger(__name__)

async def get_service_ip(service_name: str) -> str:
    """Query the Cluster IP of a service based on the given service name.

    This method will query the kube_service_info metric from Prometheus and return the corresponding Cluster IP based on the specified service name.

    Args:
        service_name (str): Service name to query.

    Returns:
        str: Cluster IP of the corresponding service, returns empty string if not found.

    Raises:
        aiohttp.ClientError: Triggered when HTTP request fails.

    Example:
        >>> cluster_ip = await get_cluster_ip("stirling-pdf-service")
        >>> print(cluster_ip)
        "10.13.170.179"
    """
    # Prometheus query URL
    prometheus_query_url = get_config("pod_finder.prometheus_base_url",None) + get_config("pod_finder.prometheus_endpoint")
    # Store query results
    service_ip = ""

    try:
        async with aiohttp.ClientSession() as session:
            # Prometheus query parameters
            params = {
                "query": "kube_service_info"  # Metric name
            }

            # Send request to Prometheus
            async with session.get(prometheus_query_url, params=params) as response:
                # Check response status
                if response.status == 200:
                    data = await response.json()  # Parse response as JSON
                    print(data)
                    if data.get("status") == "success":
                        results = data.get("data", {}).get("result", [])
                        # Iterate through results to find records matching the specified service name
                        for result in results:
                            if result['metric'].get('service') == service_name:
                                service_ip = result['metric'].get('cluster_ip', "")
                                break  # Exit after finding the first matching result
                        if not service_ip:
                            print(f"No record found for service: '{service_name}'.")
                    else:
                        print(f"Query failed! Metric: kube_service_info, Error: {data.get('error')}")
                else:
                    print(f"Request failed, HTTP status code: {response.status}.")

    except aiohttp.ClientError as e:
        print("Request error:", e)

    return service_ip

async def get_service_addresses(
    service_name: str,
    # namespace: Optional[str] = None,
    *,
    timeout: int = 5,
) -> Dict[str, Any]:
    """Query ClusterIP and External IP/Hostname of specified Service.

    This method queries kube-state-metrics metrics through Prometheus to collect the following information:
    * ClusterIP (kube_service_info)
    * LoadBalancer Ingress IP/Hostname
      (kube_service_status_load_balancer_ingress)

    Args:
        service_name: Service name.
        namespace: Namespace where Service is located; ignores this label if ``None``.
        timeout: Timeout duration for each HTTP request (seconds).

    Returns:
        dict:
            {
                "cluster_ip": str,              # ClusterIP, empty string if none
                "external_ips": list[str],      # External IP list
                "external_hostnames": list[str] # External hostname list
            }

    Raises:
        RuntimeError: Prometheus returns non-200 status code or status != success.
        aiohttp.ClientError: Network request exception.

    Example:
        >>> addrs = await get_service_addresses("stirling-pdf-service", "tool-env")
        >>> print(addrs)
        {'cluster_ip': '10.13.170.179',
         'external_ips': ['47.97.XX.XX'],
         'external_hostnames': []}
    """
    # Construct Prometheus query URL
    prom_base: str = get_config("pod_finder.prometheus_base_url", None)
    prom_ep: str = get_config("pod_finder.prometheus_endpoint")  # e.g. "/api/v1/query"
    prom_url: str = f"{prom_base}{prom_ep}"
    namespace = get_config("pod_finder.namespace", None)
    
    result: Dict[str, Any] = {
        "cluster_ip": "",
        "external_ips": [],
        "external_hostnames": [],
    }

    # Construct label selector string
    def _labels() -> str:
        labels: List[str] = [f'service="{service_name}"']
        if namespace:
            labels.append(f'namespace="{namespace}"')
        return "{" + ",".join(labels) + "}"

    cluster_query: str = f"kube_service_info{_labels()}"
    lb_query: str = f"kube_service_status_load_balancer_ingress{_labels()}"

    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=timeout)
    ) as session:

        async def _prometheus_request(query: str) -> List[dict]:
            """Internal utility method: execute Prometheus query and return result list."""
            params: Dict[str, str] = {"query": query}
            async with session.get(prom_url, params=params) as resp:
                if resp.status != 200:
                    # Throw exception when non-200
                    text: str = await resp.text()
                    raise RuntimeError(f"Prometheus HTTP {resp.status}: {text}")

                body: Dict[str, Any] = await resp.json()
                if body.get("status") != "success":
                    raise RuntimeError(f"Prometheus error: {body.get('error')}")

                return body.get("data", {}).get("result", [])

        # Query ClusterIP
        for item in await _prometheus_request(cluster_query):
            result["cluster_ip"] = item["metric"].get("cluster_ip", "")
            break  # Only need first record

        # Query LoadBalancer Ingress
        for item in await _prometheus_request(lb_query):
            metric: Dict[str, str] = item["metric"]
            if "ip" in metric:
                result["external_ips"].append(metric["ip"])
            if "hostname" in metric:
                result["external_hostnames"].append(metric["hostname"])

    logger.info(
        "Service %s resolved: %s",
        service_name,
        {k: v for k, v in result.items() if v},
    )
    return result


async def get_preferred_service_ip(
    service_name: str,
    namespace: Optional[str] = None,
    *,
    timeout: int = 5,
) -> str:
    """Return preferred available Service IP.

    Rule explanation:
    1. If External IP exists, return first External IP.
    2. Otherwise return ClusterIP.
    3. If neither exists, return empty string.

    Args:
        service_name: Service name.
        namespace: Namespace where Service is located.
        timeout: HTTP request timeout.

    Returns:
        str: Available Service IP (External IP preferred).

    Raises:
        Same as ``get_service_addresses``.

    Example:
        >>> ip = await get_preferred_service_ip("stirling-pdf-service", "tool-env")
        >>> print(ip)
        47.97.XX.XX
    """
    addresses: Dict[str, Any] = await get_service_addresses(
        service_name, timeout=timeout
    )

    # Prefer External IP
    if addresses["external_ips"]:
        return addresses["external_ips"][0]

    return addresses["cluster_ip"]



# Main program section
async def main():
    # service_name_input = 'stirling-pdf-service'
    # service_ip = await get_service_ip(service_name_input)
    # print(service_ip)

    ip: str = await get_preferred_service_ip("stirling-pdf-service")
    print(f"Preferred IP: {ip}")


if __name__ == "__main__":  
    asyncio.run(main())  