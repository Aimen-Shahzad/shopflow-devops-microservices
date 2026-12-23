pipeline {
    agent any

    parameters {
        booleanParam(
            name: 'RUN_CLEANUP',
            defaultValue: false,
            description: 'Execute Stage 8 automated cleanup of containers, images, K8s resources, and monitoring'
        )
        string(
            name: 'CLEANUP_DELAY_SECONDS',
            defaultValue: '30',
            description: 'Delay in seconds before Stage 8 cleanup begins (when RUN_CLEANUP is enabled)'
        )
        string(
            name: 'APP_VERSION',
            defaultValue: '1.0.0',
            description: 'Application semantic version injected into Kubernetes deployments'
        )
    }

    environment {
        DOCKERHUB_USER = 'aimenshahzad'
        IMAGE_TAG      = "${BUILD_NUMBER}"
        KUBECONFIG     = '/var/lib/jenkins/.kube/config'
        TEST_NET       = "shopflow-ci-net-${BUILD_NUMBER}"
    }

    options {
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    stages {
        stage('1. Code Fetch') {
            steps {
                script {
                    echo "=== Stage 1: Code Fetch & Git Metadata ==="
                    sh '''
                        set -e
                        echo "Repository URL : $(git config --get remote.origin.url)"
                        echo "Current Branch : $(git rev-parse --abbrev-ref HEAD)"
                        echo "Commit SHA     : $(git rev-parse --short HEAD)"
                        echo "Commit Message : $(git log -1 --pretty=%B)"
                        echo "Checkout Status: $(git status -s || true)"
                    '''
                }
            }
        }

        stage('2. Code Build (Docker Build Agent)') {
            steps {
                echo "=== Stage 2: Building Individual Microservices & Resolving Dependencies in Docker ==="
                sh '''
                    set -e
                    for svc in user-service product-service order-service frontend-service; do
                        echo "--- Validating & installing dependencies for ${svc} inside Docker build agent ---"
                        docker run --rm \
                            -v "${WORKSPACE}/services/${svc}:/src:ro" \
                            -e PYTHONPYCACHEPREFIX=/tmp/pycache \
                            python:3.12-slim \
                            sh -c "pip install --no-cache-dir -r /src/requirements.txt && python -c \"import py_compile; py_compile.compile('/src/app.py', cfile='/tmp/app.pyc', doraise=True)\""
                        echo "[OK] ${svc} dependencies resolved and syntax verified."
                    done
                '''
            }
        }

        stage('3. Code Unit Testing') {
            steps {
                echo "=== Stage 3: Running Automated Pytest Unit Tests ==="
                sh '''
                    set -e
                    mkdir -p "${WORKSPACE}/test-results"
                    docker run --rm \
                        -v "${WORKSPACE}:/workspace" \
                        -w /workspace \
                        python:3.12-slim \
                        sh -c "pip install --no-cache-dir -r tests/unit/requirements.txt && pytest tests/unit -v --junitxml=test-results/unit-tests.xml"
                '''
            }
            post {
                always {
                    junit allowEmptyResults: false, testResults: 'test-results/unit-tests.xml'
                }
            }
        }

        stage('4. Docker Image Creation & Push') {
            steps {
                echo "=== Stage 4: Building, Tagging, and Pushing Docker Images to DockerHub ==="
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
                    sh '''
                        set -e
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                        for svc in user-service product-service order-service frontend-service; do
                            IMAGE="${DOCKERHUB_USER}/shopflow-${svc}"
                            echo "--- Building ${IMAGE}:${IMAGE_TAG} ---"
                            docker build -t "${IMAGE}:${IMAGE_TAG}" -t "${IMAGE}:latest" "services/${svc}"
                            echo "--- Pushing ${IMAGE}:${IMAGE_TAG} and :latest ---"
                            docker push "${IMAGE}:${IMAGE_TAG}"
                            docker push "${IMAGE}:latest"
                        done
                        docker logout
                    '''
                }
            }
        }

        stage('5. Functional Testing (Selenium WebDriver)') {
            steps {
                echo "=== Stage 5: Automated Selenium E2E Functional Tests (Deployment Gate) ==="
                sh '''
                    set -e
                    mkdir -p "${WORKSPACE}/test-results" "${WORKSPACE}/screenshots"
                    docker network create "${TEST_NET}"

                    docker run -d --name "ci-pg-${BUILD_NUMBER}" --network "${TEST_NET}" \
                        -e POSTGRES_DB=shopflow -e POSTGRES_USER=shopflow -e POSTGRES_PASSWORD=shopflow-lab-db-pass \
                        postgres:16-alpine
                    sleep 5

                    DB_URL="postgresql://shopflow:shopflow-lab-db-pass@ci-pg-${BUILD_NUMBER}:5432/shopflow"

                    docker run -d --name "ci-user-${BUILD_NUMBER}" --network "${TEST_NET}" \
                        -e DATABASE_URL="${DB_URL}" "${DOCKERHUB_USER}/shopflow-user-service:${IMAGE_TAG}"
                    docker run -d --name "ci-product-${BUILD_NUMBER}" --network "${TEST_NET}" \
                        -e DATABASE_URL="${DB_URL}" "${DOCKERHUB_USER}/shopflow-product-service:${IMAGE_TAG}"
                    docker run -d --name "ci-order-${BUILD_NUMBER}" --network "${TEST_NET}" \
                        -e DATABASE_URL="${DB_URL}" \
                        -e USER_SERVICE_URL="http://ci-user-${BUILD_NUMBER}:8001" \
                        -e PRODUCT_SERVICE_URL="http://ci-product-${BUILD_NUMBER}:8002" \
                        "${DOCKERHUB_USER}/shopflow-order-service:${IMAGE_TAG}"
                    docker run -d --name "ci-frontend-${BUILD_NUMBER}" --network "${TEST_NET}" \
                        -e USER_SERVICE_URL="http://ci-user-${BUILD_NUMBER}:8001" \
                        -e PRODUCT_SERVICE_URL="http://ci-product-${BUILD_NUMBER}:8002" \
                        -e ORDER_SERVICE_URL="http://ci-order-${BUILD_NUMBER}:8003" \
                        -e APP_VERSION="${APP_VERSION}" \
                        "${DOCKERHUB_USER}/shopflow-frontend-service:${IMAGE_TAG}"

                    docker run -d --name "ci-selenium-${BUILD_NUMBER}" --network "${TEST_NET}" \
                        --shm-size=1g selenium/standalone-chrome:4.27.0

                    echo "Waiting for Selenium and microservices to become ready..."
                    sleep 10

                    docker run --rm --network "${TEST_NET}" \
                        -v "${WORKSPACE}:/workspace" \
                        -w /workspace \
                        -e APP_URL="http://ci-frontend-${BUILD_NUMBER}:8000" \
                        -e SELENIUM_REMOTE_URL="http://ci-selenium-${BUILD_NUMBER}:4444/wd/hub" \
                        -e SCREENSHOT_DIR="/workspace/screenshots" \
                        python:3.12-slim \
                        sh -c "pip install --no-cache-dir -r tests/functional/requirements.txt && pytest tests/functional/test_e2e_selenium.py -v --junitxml=test-results/functional-tests.xml"
                '''
            }
            post {
                always {
                    sh '''
                        docker rm -f "ci-selenium-${BUILD_NUMBER}" "ci-frontend-${BUILD_NUMBER}" "ci-order-${BUILD_NUMBER}" "ci-product-${BUILD_NUMBER}" "ci-user-${BUILD_NUMBER}" "ci-pg-${BUILD_NUMBER}" >/dev/null 2>&1 || true
                        docker network rm "${TEST_NET}" >/dev/null 2>&1 || true
                    '''
                    junit allowEmptyResults: true, testResults: 'test-results/functional-tests.xml'
                    archiveArtifacts artifacts: 'screenshots/*.png,test-results/*.xml', allowEmptyArchive: true
                }
            }
        }

        stage('6. Kubernetes Deployment (Minikube)') {
            steps {
                echo "=== Stage 6: Deploying Microservices to Minikube ==="
                sh '''
                    set -e
                    kubectl apply -f k8s/00-namespace.yaml
                    kubectl apply -f k8s/01-postgres-pv-pvc.yaml
                    kubectl apply -f k8s/02-postgres.yaml
                    kubectl rollout status deployment/postgres -n shopflow --timeout=120s

                    kubectl apply -f k8s/03-user-service.yaml
                    kubectl apply -f k8s/04-product-service.yaml
                    kubectl apply -f k8s/05-order-service.yaml
                    kubectl apply -f k8s/06-frontend-service.yaml
                    kubectl apply -f k8s/07-hpa.yaml

                    for svc in user-service product-service order-service frontend-service; do
                        kubectl set image deployment/${svc} ${svc}=${DOCKERHUB_USER}/shopflow-${svc}:${IMAGE_TAG} -n shopflow
                        kubectl set env deployment/${svc} APP_VERSION=${APP_VERSION} -n shopflow
                        kubectl rollout status deployment/${svc} -n shopflow --timeout=120s
                    done

                    kubectl get pods,svc,pv,pvc,hpa -n shopflow
                '''
            }
        }

        stage('7. Prometheus & Grafana Monitoring Check') {
            steps {
                echo "=== Stage 7: Verifying Prometheus & Grafana Monitoring Stack ==="
                sh '''
                    set -e
                    if helm status prometheus -n monitoring >/dev/null 2>&1; then
                        kubectl apply -f monitoring/shopflow-servicemonitor.yaml
                        kubectl get pods,svc -n monitoring
                    else
                        echo "Monitoring Helm release not yet installed; run scripts/deploy-monitoring.sh to deploy."
                    fi
                '''
            }
        }

        stage('8. Cleanup Stage') {
            when {
                expression { return params.RUN_CLEANUP == true }
            }
            steps {
                echo "=== Stage 8: Waiting ${params.CLEANUP_DELAY_SECONDS}s before automated cleanup ==="
                sh '''
                    set -e
                    sleep "${CLEANUP_DELAY_SECONDS}"
                    bash scripts/cleanup.sh --yes
                '''
            }
        }
    }

    post {
        success {
            echo "Pipeline succeeded! Build #${BUILD_NUMBER} deployed to Kubernetes."
        }
        failure {
            echo "Pipeline failed! Fail-fast gate prevented invalid deployment."
        }
    }
}
