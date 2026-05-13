0. all commands start from `paracache`(unziped folder).

1. Run startup.sh

```bash
cd ./setting_scripts/setup
chmod +x startup.sh
./startup.sh
```

2. Set kubectl

Fisrst copy and paste the kubectl connection information in the `set-kubectl.sh`, then run script below.

```bash
cd ./setting_scripts/setup
chmod +x set-kubectl.sh
./set-kubectl.sh
```

3. Set prometheus

HTTP API url (Grafana read url)

```bash
cd setting_scripts/config
python update_prometheus_url.py <your-prometheus-url>
```

4. Pod build and deploy

First build and push all images:

- Router (build first)
```bash
cd apps/Router
docker build -t <your-docker-hub>/router:latest . && docker push <your-docker-hub>/router:latest
```

- ImageProcessor
```bash
cd apps/ImageProcessor
docker build -t <your-docker-hub>/image-processor:latest . && docker push <your-docker-hub>/image-processor:latest
```

- AudioProcessor
```bash
cd apps/AudioProcessor
docker build -t <your-docker-hub>/audio-processor:latest . && docker push <your-docker-hub>/audio-processor:latest
```

- VideoProcessor
```bash
cd apps/VideoProcessor
docker build -t <your-docker-hub>/video-processor:latest . && docker push <your-docker-hub>/video-processor:latest
```

- paracache_server
```bash
cd apps/paracache_server
docker build -t <your-docker-hub>/paracache-server:latest . && docker push <your-docker-hub>/paracache-server:latest
```

- stirling-pdf
```bash
docker pull stirlingtools/stirling-pdf:latest
docker tag stirlingtools/stirling-pdf:latest <your-docker-hub>/stirling-pdf:latest
docker push <your-docker-hub>/stirling-pdf:latest
```

Before deployment, modify the following yaml files to match your <your-docker-hub>:
- k8s/pods/image-processor.yaml
- k8s/pods/audio-processor.yaml
- k8s/pods/video-processor.yaml
- k8s/pods/pdf-processor.yaml
- k8s/common/server.yaml

Then deploy services:
```bash
# Deploy paracache server and config map
kubectl apply -f k8s/common/configmap.yaml
kubectl apply -f k8s/common/server.yaml

# Deploy processors
kubectl apply -f k8s/pods/image-processor.yaml
kubectl apply -f k8s/pods/audio-processor.yaml
kubectl apply -f k8s/pods/video-processor.yaml
kubectl apply -f k8s/pods/pdf-processor.yaml

# Deploy direct services
kubectl apply -f k8s/services/audio-processor-direct.yaml
kubectl apply -f k8s/services/image-processor-direct.yaml
kubectl apply -f k8s/services/pdf-processor-direct.yaml
kubectl apply -f k8s/services/video-processor-direct.yaml

# Deploy router services
kubectl apply -f k8s/services/audio-processor-router.yaml
kubectl apply -f k8s/services/image-processor-router.yaml
kubectl apply -f k8s/services/pdf-processor-router.yaml
kubectl apply -f k8s/services/video-processor-router.yaml

```



5. Download test files

```bash
cd eval/database/input_files/create_files_scripts
python download_jpg_file.py
python download_mp3_file.py
python download_mp4_file.py
python download_pdf_file.py
python download_png_file.py
```

6. Start user backend

- Without Backend Mode
```bash
# first update services
cd setting_scripts/config
python update_direct_services.py

# then start user backend from root path
export PARACACHE_API_MODE='direct'
python -u "paracache/test/service/start_user_service.py"
```

- With Backend Mode
```bash
# should not been effected by `PARACACHE_API_MODE` setting
python -u "paracache/test/service/start_user_service.py"
```

7. Update `paracache.config.local.json` with 
- your llm base url and api key
- your embedding model base url and api key
- simulation user bandwidth

8. Test pipeline available

```bash
python -m eval.graph.paracache_pipeline
```

9. Eval

First update `eval.run_eval.test_runner` (test range) and `eval.run_eval.common.config` (max parallel, data path, etc.)
Then run the `test_runner`.

```bash
python eval/run_eval/test_runner.py
```


10. Result

```bash
cd eval/analyse_result
python run_simplified_analysis.py
```


11. Functional commands

```bash
# free cluster(with prometheus set and backend started)
python -m paracache.test.service.test_free_cluster
```