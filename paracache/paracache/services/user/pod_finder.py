import asyncio

import aiohttp
from termcolor import colored

from paracache.core.config import get_config
from paracache.core.errors import RequestError, RuntimeError
from paracache.core.logging import get_logger

logger = get_logger(__name__)

# Node metrics query list
NODE_QUERIES = [
    {"description": "CPU Usage per Node (cores)", "query": "sum(rate(node_cpu_seconds_total{mode!='idle'}[5m])) by (instance)"},
    {"description": "Total CPU Cores per Node", "query": "count(node_cpu_seconds_total{mode='idle'}) by (instance)"},
    {"description": "Memory Usage per Node (GB)", "query": "(node_memory_MemTotal_bytes - node_memory_MemAvailable_bytes) / 1024 / 1024 / 1024"},
    {"description": "Total Memory per Node (GB)", "query": "sum(node_memory_MemTotal_bytes) by (instance) / 1024 / 1024 / 1024"},
    {"description": "Disk Usage per Node (GB)", "query": "(node_filesystem_size_bytes{mountpoint='/'} - node_filesystem_free_bytes{mountpoint='/'}) / 1024 / 1024 / 1024"},
    {"description": "Total Disk per Node (GB)", "query": "sum(node_filesystem_size_bytes{mountpoint='/'}) by (instance) / 1024 / 1024 / 1024"},
    {"description": "Network Receive Rate per Node (KB/s)", "query": "sum(rate(node_network_receive_bytes_total[5m])) by (instance) / 1024"},
    {"description": "Network Transmit Rate per Node (KB/s)", "query": "sum(rate(node_network_transmit_bytes_total[5m])) by (instance) / 1024"},
]

# Pod metrics query list
POD_QUERIES = [
    {"description": "Pod CPU Usage (cores)", "query": "sum(rate(container_cpu_usage_seconds_total[5m])) by (namespace, pod)"},
    {"description": "Pod Memory Usage (MB)", "query": "sum(container_memory_usage_bytes) by (namespace, pod) / 1024 / 1024"},
    {"description": "Pod Network Receive (KB/s)", "query": "sum(rate(container_network_receive_bytes_total[5m])) by (namespace, pod) / 1024"},
    {"description": "Pod Network Transmit (KB/s)", "query": "sum(rate(container_network_transmit_bytes_total[5m])) by (namespace, pod) / 1024"},
    {"description": "Pod Restarts", "query": "sum(kube_pod_container_status_restarts_total) by (namespace, pod)"}
]



class PodFinder:

    def __init__(self):
        self.prometheus_url = get_config("pod_finder.prometheus_base_url",None) + get_config("pod_finder.prometheus_endpoint")

        self.namespace = get_config("pod_finder.namespace",None)

        self.filtered_pod = {}
        self.pod_node_map = {}
        self.pod_query_results = {}
        self.node_detail_results = {}
        self.node_query_results = {}

        # Save cluster query information but exclude server information
        self.candidate_result_pods = {}

        self.result_pod_without_server = {}

        self.result_pod_with_server = {}


        # Check required configuration
        if self.prometheus_url is None or self.namespace is None:
            raise RuntimeError("Must set prometheus_url and namespace in the config.")




    async def fill_node_detail_results(self) :
        """Query kube_node_info metrics, build node detail mapping, and save results to self.node_detail_results.

        Purpose:
            Query node information from Prometheus and store results in node_detail_results for subsequent use.

        Returns:
            None

        Example:
            >>> await fill_node_detail_results()
            >>> print(self.node_detail_results)
            {
                'b410-3090-1': {
                    'internal_ip': '192.168.2.80',
                    'os_image': 'Debian GNU/Linux 12 (bookworm)',
                    'kubelet_version': 'v1.26.10'
                },
                # and other servers
            }
        """
        query = "kube_node_info"
        logger.info("Fetching node information from Prometheus.")

        # Execute query to get node information
        self.node_info = await self.async_execute_query(query)

        # Create dictionary to store node detailed information
        self.node_detail_results = {}

        for item in self.node_info:
            metric = item.get("metric", {})
            node = metric.get("node", "")

            # Skip if node name is empty
            if not node:
                logger.warning("Node name is empty, skipping this entry.")
                continue

            # Get node detailed information with default values
            internal_ip = metric.get("internal_ip", "N/A")
            os_image = metric.get("os_image", "N/A")
            kubelet_version = metric.get("kubelet_version", "N/A")

            # Store node detailed information in dictionary
            self.node_detail_results[node] = {
                "internal_ip": internal_ip,
                "os_image": os_image,
                "kubelet_version": kubelet_version
            }

        logger.info(f"All node details have been saved: {self.node_detail_results}")
    
    async def fill_node_query_results(self):
        """Query node-related metrics and store results in self.node_query_results.

        Purpose:
            Extract queries from NODE_QUERIES, execute asynchronously and update node query results.

        Returns:
            None

        Example:
            >>> await fill_node_query_results()
            >>> print(self.node_query_results)
            {
                'CPU Usage per Node (cores)': [
                    {'192.168.2.190': '0.1993703703703687'},
                    {'192.168.2.75': '3.2256666666669145'},
                    {'192.168.2.133': '0.14070370370370372'},
                    {'192.168.2.80': '0.21029629629628654'},
                    {'192.168.2.78': '0.3708888888888896'}
                ]
            }
        """
        # Extract queries from NODE_QUERIES
        queries = [item["query"] for item in NODE_QUERIES]  # Extract all queries
        descriptions = [item["description"] for item in NODE_QUERIES]  # Extract all descriptions

        # Use async method to execute multiple queries
        results = await self.execute_multiple_queries(queries)

        # Store query results in self.node_query_results
        for description, query in zip(descriptions, queries):
            self.node_query_results[description] = []  # Initialize list for each description

            # Fill execution results into node_query_results
            for r in results[query]:
                metric = r.get("metric", {})
                instance = metric.get("instance", "")
                value = r.get("value", [None, "N/A"])[1]

                # Extract IP address part
                node_ip = instance.split(':')[0]  # Extract IP address

                # Save query results
                self.node_query_results[description].append({node_ip: value})

        logger.info(f'Node query results updated.')

    async def fill_pod_query_results(self) -> None:
        """Use POD_QUERIES to query Pod-related performance metrics and save results to self.pod_query_results.

        Purpose:
            Directly query performance metrics for all Pods and store results in pod_query_results for subsequent use.

        Returns:
            None

        Example:
            >>> await fill_pod_query_results()
            >>> print(self.pod_query_results)
            {
                'nvidia-container-toolkit-daemonset-92mj4': {
                    'Pod CPU Usage (cores)': '0.0000028506913641570747',
                    'Pod Memory Usage (MB)': '10.15234375',
                    'Pod Network Receive (KB/s)': '0',
                    'Pod Network Transmit (KB/s)': '0',
                    'Pod Restarts': '0'
                },
                # and other information with pod_name as key
            }
        """
        # Initialize dictionary to store results
        self.pod_query_results = {}

        # Extract queries and descriptions from POD_QUERIES
        queries = [item["query"] for item in POD_QUERIES]  # Extract all queries
        descriptions = [item["description"] for item in POD_QUERIES]  # Extract all descriptions

        # Use async method to execute multiple queries
        query_results = await self.execute_multiple_queries(queries)

        # Store query results in self.pod_query_results
        for description, query in zip(descriptions, queries):
            for r in query_results[query]:
                metric = r.get("metric", {})
                pod = metric.get("pod", "")  # Get Pod name

                # Extract metric value
                value = r.get("value", [None, "N/A"])[1]

                # Store metric information in self.pod_query_results, using only pod name as key
                if pod not in self.pod_query_results:
                    self.pod_query_results[pod] = {}
                self.pod_query_results[pod][description] = value  # Use description as metric identifier

        logger.info(f"Pod query results updated.")
        

    async def fill_pod_node_map(self) -> None:
        """Query kube_pod_info metrics, build Pod node information mapping, and save results to self.pod_node_map.

        Purpose:
            Add node information to self.pod_node_map dictionary for associating Pod names, node information and Pod IPs.

        Returns:
            None

        Example:
            >>> await get_pod_to_node_mapping()
            >>> print(self.pod_node_map)
            {
                'qwen15-7b-chat-3-5cf5b677f5-k5ltf': {
                    'namespace': 'vllm-k8s-operator-system',
                    'node': 'b410-4090d-3',
                    'pod_ip': 'unknown'
                },
            }

        """
        query = "kube_pod_info"
        logger.info("Fetching pod information from Prometheus.")

        # Execute query to get Pod information
        self.pod_info = await self.async_execute_query(query)

        # Initialize pod_node_map dictionary
        self.pod_node_map = {}

        for item in self.pod_info:
            metric = item.get("metric", {})
            pod = metric.get("pod", "")

            # Get namespace, node and Pod IP with default values
            ns = metric.get("namespace", "")
            node = metric.get("node", "unknown")
            pod_ip = metric.get("pod_ip", "unknown")

            # Add node information to pod_node_map dictionary
            self.pod_node_map[pod] = {
                "namespace": ns,
                "node": node,
                "pod_ip": pod_ip
            }

        logger.info(f"Pod node mappings saved.")

    async def fill_filtered_pods(self, target_labels: list) -> None:
        """Query kube_pod_labels metrics, filter Pods by namespace and label conditions.

        Purpose:
            Query Pod labels from Prometheus and filter based on conditions.

        Args:
            target_labels (list): Label conditions to match.

        Returns:
            None

        Example:
            >>> await fill_filtered_pods(["label_app=stirling-pdf"])
            >>> print(self.filtered_pod)
            {
                'stirling-pdf-7f675d4fb4-jk62v': {
                    'namespace': 'tool-env',
                    'labels': {
                        'cluster_id': 'c-m-v4jxbfns',
                        'cluster_name': 'k8s',
                        'container': 'kube-state-metrics',
                        'endpoint': 'http',
                        'instance': '10.244.1.28:8080',
                        'job': 'kube-state-metrics',
                        'label_app': 'stirling-pdf',
                        'label_port': '8080',
                        'service': 'rancher-monitoring-kube-state-metrics',
                        'uid': '134b4fe0-5c18-4eb1-89ff-8162eb6ac867'
                    }
                },
                # and other information matching label filter conditions
            }
        """

        # Construct query string, add namespace and label conditions
        label_conditions = ', '.join([f'{label.split("=")[0]}="{label.split("=")[1]}"' for label in target_labels]) if target_labels else ''
        query = f'kube_pod_labels{{namespace="{self.namespace}"' + (f', {label_conditions}' if label_conditions else '') + '}'


        logger.info("Fetching pod labels from Prometheus with query: %s", query)

        # Execute query to get Pod labels
        self.pod_labels = await self.async_execute_query(query)

        # Initialize dictionary to save filtered Pod information
        self.filtered_pod = {}

        for item in self.pod_labels:
            metric = item.get("metric", {})
            ns = metric.get("namespace", "")
            pod = metric.get("pod", "")

            # Only process Pods in specified namespace
            if ns != self.namespace:
                continue

            # Exclude standard fields, construct label list
            standard_keys = {"namespace", "pod", "__name__"}
            labels = {k: v for k, v in metric.items() if k not in standard_keys}

            pod_mapping = self.pod_node_map.get(pod, {})
            pod_ip = pod_mapping.get("pod_ip")

            # Use Pod name as key, construct dictionary containing namespace and labels
            self.filtered_pod[pod] = {"namespace": ns, "labels": labels, "pod_ip": pod_ip}

        logger.info(f"Filtered pods: {self.filtered_pod}")

    async def fill_candidate_result_pods(self) -> None:  
        """Aggregate cluster information, build complete cluster query information based on filtered_pod.

        Purpose:
            Aggregate complete cluster information based on filtered_pod, pod_node_map and node_query_results.

        Returns:
            None

        Example:  
            >>> await fill_candidate_result_pods()  
            >>> print(self.candidate_result_pods)  
            {  
                'stirling-pdf-7f675d4fb4-jk62v': {  
                    'pod_info': {  
                        'namespace': 'tool-env',  
                        'labels': {  
                            'cluster_id': 'c-m-v4jxbfns',  
                            'cluster_name': 'k8s',  
                            'container': 'kube-state-metrics',  
                            'endpoint': 'http',  
                            'instance': '10.244.1.28:8080',  
                            'job': 'kube-state-metrics',  
                            'label_app': 'stirling-pdf',  
                            'label_port': '8080',  
                            'service': 'rancher-monitoring-kube-state-metrics',  
                            'uid': '08ab1dc8-f75a-4fff-ae5b-834808efa6cd'  
                        }  
                    },  
                    'node_info': {  
                        'internal_ip': '192.168.2.78',  
                        'os_image': 'Ubuntu 22.04.5 LTS',  
                        'kubelet_version': 'v1.26.10',  
                        'node_name': 'b410-4090d-3'  
                    },  
                    'node_metrics': {  
                        'CPU Usage per Node (cores)': '1.1976296296296307',  
                        'Total CPU Cores per Node': '32',  
                        'Memory Usage per Node (GB)': '14.472190856933594',  
                        'Total Memory per Node (GB)': '62.48847579956055',  
                        'Disk Usage per Node (GB)': '1464.543758392334',  
                        'Total Disk per Node (GB)': '1876.218734741211',  
                        'Network Receive Rate per Node (KB/s)': '158.92326750578704',  
                        'Network Transmit Rate per Node (KB/s)': '253.01576967592592'  
                    },  
                    'pod_metrics': {  
                        'Pod CPU Usage (cores)': '0.00938256360055484',  
                        'Pod Memory Usage (MB)': '1030.55859375',  
                        'Pod Network Receive (KB/s)': '0',  
                        'Pod Network Transmit (KB/s)': '0',  
                        'Pod Restarts': '1'  
                    }  
                },  
                # Other Pod information
            }  
        """

        # Iterate through filtered_pod dictionary
        for pod_name, pod_info in self.filtered_pod.items():
            # Get node information from pod_node_map
            node_info = self.pod_node_map.get(pod_name)
            if node_info is None:
                continue  # Skip if no corresponding node information found

            node_name = node_info.get('node')
            logger.info(f'node_name {node_name}')

            # Initialize node metrics information dictionary
            node_metrics = {}

            node_ip = self.node_detail_results[node_name]['internal_ip']

            node_info = self.node_detail_results[node_name]  # Get existing node information dictionary
            node_info.update({"node_name": node_name})  # Add new key-value pair

            # Get corresponding node metrics information from node_query_results
            for metric_name, metric_data in self.node_query_results.items():
                # Iterate through each metric name, find IP address and related values for that metric
                for metric in metric_data:
                    # Each metric is a dictionary containing IP address as key
                    ip_address = list(metric.keys())[0]  # Get IP address from dictionary
                    ip_value = metric[ip_address]  # Get corresponding value

                    # If IP address matches, record node metrics information
                    if ip_address == node_ip:
                        node_metrics[metric_name] = ip_value

            # Get Pod metrics information from pod_query_results
            pod_metrics = self.pod_query_results.get(pod_name, {})

            # Aggregate information
            self.candidate_result_pods[pod_name] = {
                'pod_info': pod_info,
                'node_info': node_info,
                'node_metrics': node_metrics,
                'pod_metrics': pod_metrics,
            }
            logger.info("Added candidate pod: %s", pod_name) 

    async def fill_result_pod_without_server(self, method='min_cpu', weights=None) -> None:
        """Select Pod with lowest CPU usage and save result in result_pod_without_server.

        Purpose:
            Select Pod with lowest CPU usage from candidates_result_pods and save to result_pod_without_server.

        Returns:
            None

        Example:
            >>> await fill_result_pod_without_server()
            >>> print(self.result_pod_without_server)
            {
                'pod_info': {...},
                'node_info': {...},
                'node_metrics': {...},
                'pod_metrics': {...}
            }
        """
        min_cpu_usage = float('inf')  # Initialize minimum CPU usage  
        min_memory_usage = float('inf')  # Initialize minimum memory usage  
        max_network_score = float('-inf')  # Initialize maximum network score  
        self.result_pod_without_server = {}  

        for pod_name, pod_data in self.candidate_result_pods.items():  
            
            # print(pod_data['pod_metrics'])
            # print(pod_data['node_metrics'])
            
            pod_metrics = pod_data['pod_metrics'] 
            node_metrics =  pod_data['node_metrics']
            # cpu_usage = float(pod_metrics.get('Pod CPU Usage (cores)', float('inf')))  
            # memory_usage = float(pod_metrics.get('Pod Memory Usage (MB)', float('inf')))  
            # TODO: decide which is more accurate
            cpu_usage = float(node_metrics.get('CPU Usage per Node (cores)', float('inf')))
            memory_usage = float(node_metrics.get('Memory Usage per Node (GB)', float('inf')))
            # Get network related information

            network_receive_rate = float(pod_data['node_metrics'].get('Network Receive Rate per Node (KB/s)', 0))
            network_transmit_rate = float(pod_data['node_metrics'].get('Network Transmit Rate per Node (KB/s)', 0))
            # Calculate network performance as average of receive and transmit rates
            average_network_rate = (network_receive_rate + network_transmit_rate) / 2

            # Determine based on method
            if method == 'min_cpu':
                if cpu_usage < min_cpu_usage:
                    min_cpu_usage = cpu_usage
                    self.result_pod_without_server = {pod_name: pod_data}
                # Print CPU usage for each pod
                print(f"Pod: {pod_name}, CPU Usage: {cpu_usage}")

            elif method == 'min_memory':
                if memory_usage < min_memory_usage:
                    min_memory_usage = memory_usage
                    self.result_pod_without_server = {pod_name: pod_data}
                # Print memory usage for each pod
                print(f"Pod: {pod_name}, Memory Usage: {memory_usage}")

            elif method == 'max_network':
                if average_network_rate > max_network_score:
                    max_network_score = average_network_rate
                    self.result_pod_without_server = {pod_name: pod_data}
                # Print network average for each pod
                print(f"Pod: {pod_name}, Average Network Rate: {average_network_rate}")

            elif method == 'weighted' and weights:
                # Calculate maximum and minimum values
                cpu_usages = [float(pod['pod_metrics'].get('Pod CPU Usage (cores)', float('inf'))) for pod in self.candidate_result_pods.values()]
                memory_usages = [float(pod['pod_metrics'].get('Pod Memory Usage (MB)', float('inf'))) for pod in self.candidate_result_pods.values()]

                # Calculate sum of network receive and transmit
                network_rates = [
                    (
                        float(pod['node_metrics'].get('Network Receive Rate per Node (KB/s)', 0)) +
                        float(pod['node_metrics'].get('Network Transmit Rate per Node (KB/s)', 0))
                    ) / 2
                    for pod in self.candidate_result_pods.values()
                    if (
                        float(pod['node_metrics'].get('Network Receive Rate per Node (KB/s)', 0)) +
                        float(pod['node_metrics'].get('Network Transmit Rate per Node (KB/s)', 0))
                    ) > 0
                ]

                # Calculate maximum and minimum CPU and memory
                max_cpu = max(cpu_usages)
                min_cpu = min(cpu_usages) if cpu_usages else 0

                max_memory = max(memory_usages)
                min_memory = min(memory_usages) if memory_usages else 0

                # Calculate maximum and minimum network values
                max_network = max(network_rates) if network_rates else 0
                min_network = min(network_rates) if network_rates else 0

                # Reverse normalize CPU and memory usage
                normalized_cpu = 1 - ((cpu_usage - min_cpu) / (max_cpu - min_cpu)) if max_cpu > min_cpu else 0
                normalized_memory = 1 - ((memory_usage - min_memory) / (max_memory - min_memory)) if max_memory > min_memory else 0

                # Normalize network rate
                normalized_network = ((average_network_rate - min_network) / (max_network - min_network)) if max_network > min_network else 0

                # Select Pod based on weighted score
                score = (normalized_cpu * weights.get('cpu', 0) +
                        normalized_memory * weights.get('memory', 0) +
                        normalized_network * weights.get('network', 0))

                print(f"Pod: {pod_name}, Normalized CPU: {normalized_cpu:.4f}, Normalized Memory: {normalized_memory:.4f}, Normalized Network: {normalized_network:.4f}, Score: {score:.4f}")

                if not self.result_pod_without_server or score > self.result_pod_without_server.get('score', float('-inf')):
                    self.result_pod_without_server = {pod_name: pod_data, 'score': score}
                
        logger.info(f"Selected result pod without server finished. Method: {method}")  


    async def fill_result_pod_with_server(self) -> None:
        """Find server-backend Pod for Pod in result_pod_without_server and add its IP address to Pod dictionary.

        Purpose:
            Find server-backend Pod related to Pod in result_pod_without_server and record its IP information.

        Returns:
            None

        Example:
            >>> await fill_result_pod_with_server()
            >>> print(self.result_pod_with_server)
            {
                'pod_info': { ... },
                'server_info': { 'server_ip': 'http://<server_ip>:<port>' }
            }
        """
        target_pod = self.result_pod_without_server
        if not target_pod:
            logger.warning("No Pod information found in result_pod_without_server.")
            return  # Return directly if no target Pod found

        # Get target Pod information
        first_key = next(iter(target_pod))  # Get Pod name
        first_value = target_pod[first_key]

        node_info = first_value.get("node_info")
        node_name = node_info['node_name']
        logger.info(f'node_name: {node_name}')

        # Define fixed label value
        server_label_value = get_config("pod_finder.server_label_value")

        # Construct query string, add namespace and fixed label conditions
        query = f'kube_pod_labels{{namespace="{self.namespace}", label_app="{server_label_value}"}}'

        # Execute query to get Pod labels
        server_pods_info = await self.async_execute_query(query)

        # Initialize dictionary to save server Pod information
        self.filtered_server_pods = {}

        # Process server_pods_info
        for item in server_pods_info:
            metric = item.get("metric", {})
            ns = metric.get("namespace", "")
            pod = metric.get("pod", "")

            # Only process Pods in specified namespace
            if ns != self.namespace:
                continue

            # Exclude standard fields, construct label list
            standard_keys = {"namespace", "pod", "__name__"}
            labels = {k: v for k, v in metric.items() if k not in standard_keys}

            # Use Pod name as key, construct dictionary containing namespace and labels
            self.filtered_server_pods[pod] = {
                "namespace": ns,
                "labels": labels
            }

        # Check pod_node_map and compare
        self.result_pod_with_server = {}  # Initialize result dictionary

        # Initialize empty sub-attribute dictionary
        server_info = None  # Used to save found server Pod information

        for pod_name, pod_data in self.filtered_server_pods.items():
            # Try to get corresponding node information from pod_node_map
            pod_mapping = self.pod_node_map.get(pod_name, {})
            node = pod_mapping.get("node")

            pod_ip = pod_mapping.get("pod_ip")

            # Compare node names
            if node and node == node_name:
                # If node name matches, build flattened server_info
                server_url = f"http://{pod_ip}:{pod_data['labels'].get('label_port', get_config('pod_finder.server_port_value_default'))}"
                #  TODO remove this in the deployment
                # server_url = f"http://{get_local_ip()}:8001"
                server_info = {
                    'pod_name': pod_name,  # Record Pod name
                    'namespace': pod_data['namespace'],  # Record namespace
                    **pod_data['labels'],  # Flatten all labels
                    'server_url': server_url,
                    "pod_ip": pod_ip
                }
                break  # Only need one matching Pod, exit loop after finding

        # If matching server Pod information found, add to target_pod
        if server_info:
            self.result_pod_with_server = {
                first_key: first_value  # Keep original target Pod information
            }
            self.result_pod_with_server[first_key]['server_info'] = server_info  # Add server information as flat attribute

        else:
            self.result_pod_with_server = {
                first_key: first_value  # Keep original target Pod information
            }

        logger.info(f"Result pod with server: {self.result_pod_with_server}")

    def pretty_print_appropriate_pod(self, appropriate_pod: dict, message: str = "Pod Info Details:") -> None:
        """Pretty print found appropriate Pod information.

        Purpose:
            Format and display found Pod and its related information.

        Args:
            appropriate_pod (dict): Contains found Pod information, format {pod_name: pod_info}

        Example:
            >>> pretty_print_appropriate_pod(appropriate_pod)
        """
        print(colored(message, "cyan", attrs=["bold"]))

        # Iterate through each Pod's information
        for pod_name, pod_info in appropriate_pod.items():
            print(colored(f"Pod: {pod_name} (Namespace: {pod_info['pod_info']['namespace']})", "green", attrs=["bold"]))

            # Print pod_info
            print("  ├── Pod Info:")
            for key, value in pod_info['pod_info'].items():
                if key == 'labels':
                    print("  │   ├── Labels:")
                    for label_key, label_value in value.items():
                        print(f"  │   │   ├── {label_key}: {label_value}")
                else:
                    print(f"  │   ├── {key}: {value}")

            # Print node_info
            print("  ├── Node Info:")
            for key, value in pod_info['node_info'].items():
                print(f"  │   ├── {key}: {value}")

            # Print node_metrics
            print("  ├── Node Metrics:")
            for metric_key, metric_value in pod_info.get('node_metrics', {}).items():
                print(f"  │   ├── {metric_key}: {metric_value}")

            # Print pod_metrics
            print("  ├── Pod Metrics:")
            for metric_key, metric_value in pod_info.get('pod_metrics', {}).items():
                print(f"  │   ├── {metric_key}: {metric_value}")

            # Print server_info
            print("  ├── Server Info:")
            server_info = pod_info.get('server_info', {})
            for key, value in server_info.items():
                print(f"  │   ├── {key}: {value}")

            print()  # Empty line between Pods


    async def run_pod_finder(self, tool_name: str, method = 'min_cpu', weights = None) -> dict:
        """Execute Pod finding process and return results.

        Purpose:
            Call methods to find appropriate Pod.

        Args:
            tool_name (str): Tool name to search for

        Returns:
            dict: Search results in format of self.result_pod_with_server
        """
        await self.fill_pod_query_results()  
        await self.fill_pod_node_map()  
        await self.fill_filtered_pods([f"label_app={tool_name}"])  
        await self.fill_node_detail_results()  
        await self.fill_node_query_results()  
        await self.fill_candidate_result_pods()  
        await self.fill_result_pod_without_server(method = method, weights = weights)  
        await self.fill_result_pod_with_server()

        # Return final results
        return self.result_pod_with_server



    async def find_all_servers(self):
        
        try:
            
            await self.fill_pod_node_map()
            
            server_label_value = get_config("pod_finder.server_label_value")  

            # Construct query string, add namespace and fixed label conditions
            query = f'kube_pod_labels{{namespace="{self.namespace}", label_app="{server_label_value}"}}'  

            # Execute query to get Pod labels

            server_pods_info = await self.async_execute_query(query)  
        except Exception as e:
            logger.warning(f"Can not search revelent server: {str(e)}")
            return None
        
        server_pods = {}

        for item in server_pods_info:  
            metric = item.get("metric", {})  
            ns = metric.get("namespace", "")  
            pod = metric.get("pod", "")  
            
            pod_mapping = self.pod_node_map.get(pod, {})  
            pod_ip = pod_mapping.get("pod_ip")      
            
            # Only process Pods in specified namespace
            if ns != self.namespace:  
                continue  

            # Exclude standard fields, construct label list
            standard_keys = {"namespace", "pod", "__name__"}  
            labels = {k: v for k, v in metric.items() if k not in standard_keys}  

            server_url = f"http://{pod_ip}:{labels.get('label_port', get_config('pod_finder.server_port_value_default'))}"  
            #  TODO remove this in the deployment
            # server_url = f"http://{get_local_ip()}:8001" 

            # Use Pod name as key, construct dictionary containing namespace and labels
            server_pods[pod] = {  
                "namespace": ns,  
                "labels": labels,
                "server_url": server_url,
            }  

        logger.info(f"all server pods are as follows: {server_pods}")
        
        return server_pods

    async def monitor_server_metric(self, tool_name:str, pod_name:str):
        await self.fill_pod_query_results()  
        await self.fill_pod_node_map()  
        await self.fill_filtered_pods([f"label_app={tool_name}"])  
        await self.fill_node_detail_results()  
        await self.fill_node_query_results()  
        await self.fill_candidate_result_pods() 
        return self.candidate_result_pods[f'{pod_name}']
        
        


    async def async_execute_query(self, query: str) -> list:
        """Asynchronously execute Prometheus query, return data.result list from JSON data.

        Purpose:
            Send query request to Prometheus and handle response.

        Args:
            query (str): Prometheus query to execute.

        Returns:
            list: data.result list from query results.

        Raises:
            RequestError: Thrown when request fails or returns non-200 status.

        Example:
            >>> results = await async_execute_query("up")
            >>> print(results)
        """
        async with aiohttp.ClientSession() as session:  
            async with session.get(self.prometheus_url, params={"query": query}) as response:  
                logger.info(f"Executing query: {query} to {self.prometheus_url}")  
                if response.status == 200:  
                    data = await response.json()  
                    logger.info("Query executed successfully.")  
                    return data.get("data", {}).get("result", [])  
                else:  
                    logger.error(f"Error: {response.status} - {await response.text()}")  
                    raise RequestError(f"Request failed with status {response.status}: {await response.text()}")  

    async def execute_multiple_queries(self, queries: list) -> dict:
        """Execute multiple Prometheus queries, return results for each query.

        Purpose:
            Send multiple query requests to Prometheus and handle responses.

        Args:
            queries (list): List of Prometheus queries to execute.

        Returns:
            dict: Dictionary of query results in format {query: result_list}.

        Raises:
            RequestError: Thrown when request fails or returns non-200 status.

        Example:
            >>> results = await execute_multiple_queries(["up", "node_cpu_seconds_total"])
            >>> print(results)
        """
        results = {}
        tasks = []

        for query in queries:
            tasks.append(self.async_execute_query(query))

        # Wait for all queries to complete and collect results
        query_results = await asyncio.gather(*tasks)

        # Store results in dictionary
        for query, result in zip(queries, query_results):
            results[query] = result

        return results

async def main() -> None:
    """Main function, execute Pod finding process and output results.

    Purpose:
        Instantiate PodFinder class and call methods to find appropriate Pod.

    Example:
        >>> asyncio.run(main())
    """
    pod_finder = PodFinder()
    tool_name = "stirling-pdf"  # Tool name to search for
    await pod_finder.run_pod_finder(tool_name)

    await pod_finder.find_all_servers()


# Run test program
if __name__ == "__main__":
    asyncio.run(main())
