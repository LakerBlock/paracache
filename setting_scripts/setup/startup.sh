#!/usr/bin/env bash
###############################################################################
# Environment Setup Script
#
# Features:
#   - System update and development tools installation
#   - Miniconda + Python environment setup
#   - Docker and kubectl installation
#   - Project environment configuration
#
# Usage:
#   sudo chmod +x startup.sh && sudo ./startup.sh
###############################################################################

#==============================
# Global Constants
#==============================
readonly LOG_FILE="./init-script.log"
readonly MINICONDA_INSTALLER="Miniconda3-latest-Linux-x86_64.sh"
readonly MINICONDA_PREFIX="/opt/miniconda"
readonly CONDA_ENV_NAME="py312"
readonly PYTHON_VERSION="3.12.9"

# Conda paths
CONDA_PIP="${MINICONDA_PREFIX}/envs/${CONDA_ENV_NAME}/bin/pip"
SOURCECODE_DIR="paracache"

#==============================
# Logging & Error Handling
#==============================
exec > >(tee -a "$LOG_FILE") 2>&1
set -euo pipefail
trap 'echo "[ERROR] Line:${LINENO} Command:${BASH_COMMAND} Status:$?"' ERR

log_info() { echo -e "\n==============================\n$*\n=============================="; }
log_error() { echo -e "\n[ERROR] $*\n"; }

#==============================
# System Software Installation
#==============================
install_system_packages() {
  log_info "Updating system and installing packages..."
  
  # Update system
  yum update -y
  
  # Install development tools
  yum groupinstall -y "Development Tools"
  yum install -y git git-lfs curl nano yum-utils util-linux
  
  # Install terminal programs
  yum install -y gnome-terminal xterm
  
  # Initialize git-lfs
  git lfs install
  
  # Install Docker CE
  wget -O /etc/yum.repos.d/docker-ce.repo \
    http://mirrors.cloud.aliyuncs.com/docker-ce/linux/centos/docker-ce.repo
  sed -i 's|https://mirrors.aliyun.com|http://mirrors.cloud.aliyuncs.com|g' \
    /etc/yum.repos.d/docker-ce.repo
  dnf -y install dnf-plugin-releasever-adapter --repo alinux3-plus
  dnf -y install docker-ce docker-ce-cli containerd.io \
    docker-buildx-plugin docker-compose-plugin
  systemctl enable --now docker
  
  # Install kubectl
  cat <<EOF >/etc/yum.repos.d/kubernetes.repo
[kubernetes]
name=Kubernetes
baseurl=https://mirrors.aliyun.com/kubernetes/yum/repos/kubernetes-el7-x86_64
enabled=1
gpgcheck=0
EOF
  yum install -y kubectl
}

#==============================
# Project Environment Setup
#==============================
setup_project_environment() {
  log_info "Setting up project environment..."
  
  # Install/Update Miniconda
  curl -O "https://repo.anaconda.com/miniconda/${MINICONDA_INSTALLER}"
  if [[ -d "${MINICONDA_PREFIX}" ]]; then
    bash "${MINICONDA_INSTALLER}" -b -p "${MINICONDA_PREFIX}" -u
  else
    bash "${MINICONDA_INSTALLER}" -b -p "${MINICONDA_PREFIX}"
  fi
  
  # Configure conda
  "${MINICONDA_PREFIX}/bin/conda" tos accept --override-channels --channel https://repo.anaconda.com/pkgs/main
  "${MINICONDA_PREFIX}/bin/conda" tos accept --override-channels --channel https://repo.anaconda.com/pkgs/r
  
  # Initialize conda in the current shell
  source "${MINICONDA_PREFIX}/etc/profile.d/conda.sh"
  
  # Create conda environment
  conda create -y -n "${CONDA_ENV_NAME}" "python=${PYTHON_VERSION}"
  
  # Activate the environment directly without sourcing bashrc
  conda activate "${CONDA_ENV_NAME}"
  
  # Verify environment activation
  if [[ "$(which python)" != *"${CONDA_ENV_NAME}"* ]]; then
    log_error "Failed to activate conda environment"
    exit 1
  fi
  
  # Install Python requirements
  cd ../../paracache
  if [[ -f requirements.txt ]]; then
    "${CONDA_PIP}" install -r requirements.txt
  fi
  
  if [[ -f setup.py ]] || [[ -f pyproject.toml ]]; then
    "${CONDA_PIP}" install -e .
  fi
  
  # Add conda initialization to bashrc for future sessions if not already present
  if ! grep -q "conda initialize" ~/.bashrc; then
    "${MINICONDA_PREFIX}/bin/conda" init bash
  fi
  
  # Configure conda to auto-activate py312 environment
  echo "conda activate ${CONDA_ENV_NAME}" >> ~/.bashrc
  
  # Also add to ~/.profile for other shell sessions
  echo "conda activate ${CONDA_ENV_NAME}" >> ~/.profile
}

#==============================
# Main Workflow
#==============================
main() {
  # Install system software
  install_system_packages
  
  # Setup project environment
  setup_project_environment
  
  # Verify installations
  log_info "Setup completed successfully."
  python --version
  pip --version
  git --version
  docker --version
  kubectl version --client
  nano --version || true
}

main "$@"
