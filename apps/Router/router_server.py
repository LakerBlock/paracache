from fastapi import FastAPI, HTTPException  
from typing import List, Dict, Any  
import aiohttp   
import os  
import logging
from logging import getLogger  
import socket  

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)
app = FastAPI()

class Router:  
    def __init__(self):
        """
        Initialize Router class instance.
        Uses Prometheus mode to get server info through Prometheus query.
        """
        # Prometheus mode configuration
        self.prometheus_url = os.getenv('PROMETHEUS_URL')
        if not self.prometheus_url:
            raise ValueError("PROMETHEUS_URL environment variable is required")
            
        self.namespace = os.getenv('K8S_NAME_SPACE', 'tool-env')
        self.server_label_key = os.getenv('SERVER_LABEL_KEY', 'label_app')
        self.server_label_value = os.getenv('SERVER_LABEL_VALUE', 'server-backend')
        logger.info(f"Router initialized in Prometheus mode: {self.prometheus_url}")

        self.ip = self.get_local_ip()
        self.service_port = os.getenv('SERVICE_PORT', '8080')

    def get_local_ip(self) -> str:  
        """Get local IP address.  
        Purpose: Get the IP address of the local machine for request forwarding.  
        Returns:  
            str: Local IP address.  
        """  
        try:  
            # Create a socket connection to external address (like Google DNS server)  
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  
            s.connect(("8.8.8.8", 80))  
            ip = s.getsockname()[0]  # Get local IP address  
            s.close()  
            return ip  
        except Exception as e:  
            logger.warning(f"Failed to get local IP address: {e}")  
            return "0.0.0.0"  # Fallback to default if failed  

    async def async_execute_query(self, query: str) -> list:  
        """Execute Prometheus query asynchronously, return data.result list from JSON data.  
        
        Purpose: Send query request to Prometheus and handle response.  
        
        Args:  
            query (str): Prometheus query to execute.  
        
        Returns:  
            list: data.result list from query results.  
        
        Raises:  
            HTTPException: Raised when request fails or returns non-200 status.  
        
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
                    raise HTTPException(status_code=response.status, detail=f"Request failed with status {response.status}: {await response.text()}")  

    async def get_node_info(self):
        """Query kube_node_info metric, build node details mapping, and save results to self.node_detail_results.  

        Purpose:  
            Query node information from Prometheus and store results in node_detail_results for later use.  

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

        # Create dictionary to store node details  
        self.node_detail_results = {}  

        for item in self.node_info:  
            metric = item.get("metric", {})  
            node = metric.get("node", "")  

            # Skip if node name is empty  
            if not node:  
                logger.warning("Node name is empty, skipping this entry.")  
                continue  
            
            # Get node details with default values  
            internal_ip = metric.get("internal_ip", "N/A")  
            os_image = metric.get("os_image", "N/A")  
            kubelet_version = metric.get("kubelet_version", "N/A")  

            # Store node details in dictionary  
            self.node_detail_results[node] = {  
                "internal_ip": internal_ip,  
                "os_image": os_image,  
                "kubelet_version": kubelet_version  
            }  

        logger.info(f"All node details have been saved: {self.node_detail_results}")  
  
    async def fill_pod_node_map(self) -> None:  
        """Query kube_pod_info metric, build Pod node information mapping, and save results to self.pod_node_map.  

        Purpose:  
            Add node information to self.pod_node_map dictionary for associating Pod names, node info and Pod IP.  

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
            host_ip = metric.get("host_ip", "unknown")  
            # Add node information to pod_node_map dictionary  
            self.pod_node_map[pod] = {  
                "namespace": ns,  
                "node": node,  
                "host_ip":host_ip,
                "pod_ip": pod_ip,  
            }  

        logger.info(f"Pod node mappings saved.")  

    async def fill_server_pods(self, target_labels: List) -> None:  
        """Query kube_pod_labels metric, filter Pods by namespace and label conditions.  

        Purpose:  
            Query Pod labels from Prometheus and filter by conditions.  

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
                    },
                    'pod_ip':'sss',  
                },  
                # and other pods matching label filter conditions   
            }  
        """  
        
        # Build query string with namespace and label conditions  
        label_conditions = ', '.join([f'{label.split("=")[0]}="{label.split("=")[1]}"' for label in target_labels]) if target_labels else ''  
        query = f'kube_pod_labels{{namespace="{self.namespace}"' + (f', {label_conditions}' if label_conditions else '') + '}'  
             

        logger.info("Fetching pod labels from Prometheus with query: %s", query)  

        # Execute query to get Pod labels  
        self.pod_labels = await self.async_execute_query(query)  
            
        # Initialize dictionary to save filtered Pod information  
        self.server_pods = {}  

        for item in self.pod_labels:  
            metric = item.get("metric", {})  
            ns = metric.get("namespace", "")  
            pod = metric.get("pod", "")  
                
            # Only process Pods in specified namespace  
            if ns != self.namespace:  
                continue  

            # Exclude standard fields, build label list  
            standard_keys = {"namespace", "pod", "__name__"}  
            labels = {k: v for k, v in metric.items() if k not in standard_keys}  

            pod_mapping = self.pod_node_map.get(pod, {})  
            pod_ip = pod_mapping.get("pod_ip")

            # Use Pod name as key, build dictionary with namespace and labels  
            self.server_pods[pod] = {"namespace": ns, "labels": labels, "pod_ip": pod_ip}  

        logger.info(f"Server pods: {self.server_pods}") 

    async def get_target_server(self):
        """
        Get target server URL address using Prometheus mode.
        Get server pod on same Node through query.
        """
        # Prometheus mode logic
        await self.get_node_info()
        await self.fill_pod_node_map()
        await self.fill_server_pods(target_labels=[f"{self.server_label_key}={self.server_label_value}"])

        # Use dictionary comprehension to filter matching items
        my_info = {key: value for key, value in self.pod_node_map.items() if value['pod_ip'] == self.ip}

        for key,value in my_info.items():
            host_ip = value['host_ip']
            break

        candidate_server_names = list(self.server_pods.keys())

        for server_name in candidate_server_names:
            if self.pod_node_map[server_name]['host_ip'] == host_ip:
                target_server_name = server_name
                break

        target_server_ip = self.server_pods[target_server_name]['pod_ip']
        target_server_port = self.server_pods[target_server_name]['labels']['label_port']
        target_server_url = f'http://{target_server_ip}:{target_server_port}/tool_api'
        logger.info(f"Using Prometheus mode, target server: {target_server_url}")
        return target_server_url
    
    
    async def forward_request(self, user_url: str, uid: str, tool_endpoint: str, method: str, params: Dict[str, Any]) -> Dict[str, Any]:  
        """Forward request to target server backend.  
        
        Purpose: Build request based on provided user URL, UID, tool endpoint and request parameters, then send to target server backend.  
        
        Args:  
            user_url (str): User URL.  
            uid (str): User ID.  
            tool_endpoint (str): Tool endpoint.  
            method (str): Request method (e.g.: "GET" or "POST").  
            params (Dict[str, Any]): Request parameters to send.  
        
        Returns:  
            dict: Response data from forwarded request.  
        
        Raises:  
            HTTPException: Raised when query or request forwarding fails.  
        """  
        target_server_url = await self.get_target_server()  
        
        service_url = f"http://{self.ip}:{self.service_port}"
        tool_endpoint = f'{service_url}{tool_endpoint}'  # Update tool_endpoint  
        logger.info(f'this is tool endpoint: {tool_endpoint}')
        # Prepare request parameters log  
        request_params = {  
            "user_url": user_url,  
            "uid": uid,  
            "tool_endpoint": tool_endpoint,  
            "method": method,  
        }  
        logger.debug(f"Request parameters: {request_params}")  

        logger.info(f"Target_server: {target_server_url}, request_params : {request_params}, params: {params}")
        
        http_timeout = aiohttp.ClientTimeout(
            total=600,          # Total time limit (seconds)
            connect=60,         # Optional: connection establishment timeout
            sock_read=600,      # Optional: single read timeout
        )
        
        async with aiohttp.ClientSession(timeout=http_timeout) as client:  
            try:   
                response = await client.post(url=target_server_url, params = request_params,json = params)
                response_data = await response.json()
                print(response_data)  
                return response_data  
            except Exception as e:  
                logger.error(f"Error while forwarding request: {e}")  
                raise HTTPException(status_code=500, detail="Error while forwarding request.")  

router_instance = Router()  

@app.post("/tool_api")  
async def tool_api(user_url: str, uid: str, tool_endpoint: str, method: str, params: Dict[str, Any] = None):  
    """API endpoint: Tool API.  
    
    Purpose: Execute corresponding logic based on incoming tool name and method, return tool execution results.  
    
    Args:  
        user_url (str): User URL.  
        uid (str): User ID.  
        tool_endpoint (str): Tool endpoint.  
        method (str): Request method (e.g.: "GET" or "POST").  
        params (Dict[str, Any], optional): Request parameters (default None).  
    
    Returns:  
        dict: Tool execution results.  
    
    Raises:  
        HTTPException: Raised when request parameters are invalid or request fails.  
    """  
    logger.debug(f"user_url={user_url}, uid={uid}, tool_endpoint={tool_endpoint}, method={method}, params={params}")  
    
    result = await router_instance.forward_request(user_url, uid, tool_endpoint, method, params)  
    
    
    return result  

# Run FastAPI application  
if __name__ == "__main__":  
    import uvicorn  
    uvicorn.run(app, host='0.0.0.0', port=8558, log_level="debug")  
