# Commonly Used Operation Instructions

Image Building and Pushing

1. Build and push images

```bash
# Paracache Server
docker build -t <your-docker-hub>/paracache-server:latest .
docker push <your-docker-hub>/paracache-server:latest

# Video Processor
docker build -t <your-docker-hub>/video-processor:latest .
docker push <your-docker-hub>/video-processor:latest

# Image Processor
docker build -t <your-docker-hub>/image-processor:latest .
docker push <your-docker-hub>/image-processor:latest

# Audio Processor
docker build -t <your-docker-hub>/audio-processor:latest .
docker push <your-docker-hub>/audio-processor:latest
```


Redeployment

2. Reapply deployment

```bash
kubectl delete daemonset paracache-server -n tool-env
kubectl apply -f k8s/common/server.yaml
```

SSH Key Management

3. Duplicate ssh key

Need to regenerate ssh for target server IP
```bash
ssh-keygen -R <target-server-ip>
```

Log Viewing

4. Pod log

```bash
kubectl logs paracache-server -n tool-env
```

Common Management Commands


View all resource status:
```bash
# View all deployments
kubectl get deployments -n tool-env

# View all services
kubectl get services -n tool-env

# View all Pods
kubectl get pods -n tool-env

# View all resources (overview)
kubectl get all -n tool-env
```

View detailed information:
```bash
# View Pod detailed information
kubectl describe pod <pod-name> -n tool-env

# View service detailed information
kubectl describe service <service-name> -n tool-env

# View deployment detailed information
kubectl describe deployment <deployment-name> -n tool-env
```

View logs:
```bash
# View Pod logs
kubectl logs <pod-name> -n tool-env

# View logs in real-time
kubectl logs -f <pod-name> -n tool-env

# View previous logs
kubectl logs <pod-name> -n tool-env --previous

# View logs from multiple containers (like with-router version)
kubectl logs <pod-name> -c <container-name> -n tool-env
```


Delete Resources

Delete single resource:
```bash
# Delete Pod (will be restarted automatically)
kubectl delete pod <pod-name> -n tool-env

# Delete service
kubectl delete service <service-name> -n tool-env

# Delete deployment
kubectl delete deployment <deployment-name> -n tool-env

# Delete DaemonSet
kubectl delete daemonset <daemonset-name> -n tool-env
```
