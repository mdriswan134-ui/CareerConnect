pipeline {
    agent any

    environment {
        DOCKERHUB_USER = 'mdriswan'

        BACKEND_IMAGE = 'mdriswan/careerconnect-backend'
        FRONTEND_IMAGE = 'mdriswan/careerconnect-frontend'

        K8S_NAMESPACE = 'careerconnect'
        KUBECONFIG = '/var/lib/jenkins/.kube/config'
    }

    stages {

        stage('Checkout') {
            steps {
                echo 'Checking out GitHub repository...'

                git branch: 'main',
                    credentialsId: 'github_project',
                    url: 'https://github.com/mdriswan134-ui/CareerConnect.git'
            }
        }

        stage('Backend Docker Build') {
            steps {
                sh '''
                    docker build \
                    -t ${BACKEND_IMAGE}:${BUILD_NUMBER} \
                    -t ${BACKEND_IMAGE}:latest \
                    -f Backend/Dockerfile Backend
                '''
            }
        }

        stage('Frontend Docker Build') {
            steps {
                sh '''
                    docker build \
                    -t ${FRONTEND_IMAGE}:${BUILD_NUMBER} \
                    -t ${FRONTEND_IMAGE}:latest \
                    -f Frontend/Dockerfile Frontend
                '''
            }
        }

        stage('Docker Hub Login') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'docker_cred',
                        usernameVariable: 'DOCKER_USER',
                        passwordVariable: 'DOCKER_PASS'
                    )
                ]) {
                    sh '''
                        echo "$DOCKER_PASS" | docker login \
                        -u "$DOCKER_USER" --password-stdin
                    '''
                }
            }
        }

        stage('Push Docker Images') {
            steps {
                sh '''
                    docker push ${BACKEND_IMAGE}:${BUILD_NUMBER}
                    docker push ${BACKEND_IMAGE}:latest

                    docker push ${FRONTEND_IMAGE}:${BUILD_NUMBER}
                    docker push ${FRONTEND_IMAGE}:latest
                '''
            }
        }

        stage('Kubernetes Access Check') {
            steps {
                sh '''
                    echo "Checking Kubernetes connection..."

                    kubectl get nodes
                    kubectl get deployments -n ${K8S_NAMESPACE}
                '''
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                sh '''
                    echo "Updating Backend..."

                    for container in $(kubectl get deployment careerconnect-backend \
                    -n ${K8S_NAMESPACE} \
                    -o jsonpath='{.spec.template.spec.containers[*].name}'); do

                        kubectl set image deployment/careerconnect-backend \
                        $container=${BACKEND_IMAGE}:${BUILD_NUMBER} \
                        -n ${K8S_NAMESPACE}
                    done

                    echo "Updating Frontend..."

                    for container in $(kubectl get deployment careerconnect-frontend \
                    -n ${K8S_NAMESPACE} \
                    -o jsonpath='{.spec.template.spec.containers[*].name}'); do

                        kubectl set image deployment/careerconnect-frontend \
                        $container=${FRONTEND_IMAGE}:${BUILD_NUMBER} \
                        -n ${K8S_NAMESPACE}
                    done
                '''
            }
        }

        stage('Kubernetes Rollout Check') {
            steps {
                sh '''
                    echo "Checking Backend Rollout..."

                    kubectl rollout status \
                    deployment/careerconnect-backend \
                    -n ${K8S_NAMESPACE} --timeout=180s

                    echo "Checking Frontend Rollout..."

                    kubectl rollout status \
                    deployment/careerconnect-frontend \
                    -n ${K8S_NAMESPACE} --timeout=180s

                    echo "Checking Pods..."

                    kubectl get pods -n ${K8S_NAMESPACE}

                    echo "Checking Services..."

                    kubectl get services -n ${K8S_NAMESPACE}
                '''
            }
        }
    }

    post {
        success {
            echo '===================================='
            echo 'CareerConnect CI/CD Pipeline SUCCESS!'
            echo 'Docker Images Pushed Successfully!'
            echo 'Kubernetes Deployment Successful!'
            echo 'Kubernetes Rollout Successful!'
            echo '===================================='
        }

        failure {
            echo 'CareerConnect CI/CD Pipeline FAILED!'
            echo 'Check Jenkins Console Output!'
        }

        always {
            sh 'docker logout || true'
        }
    }
}
