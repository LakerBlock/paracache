#!/bin/bash

# Define target file
TARGET_FILE="$HOME/.kube/config"

# Fill in the content you want to copy here (ensure correct format)
CONTENT="
# copy to here
"

# Create target directory (if it doesn't exist)
mkdir -p "$HOME/.kube"

# Copy content to target file
echo "$CONTENT" > "$TARGET_FILE" || { echo "Failed to write to $TARGET_FILE"; exit 1; }

echo "Content successfully copied to $TARGET_FILE"

# Use kubectl to create a namespace named tool-env
NAMESPACE="tool-env"

# Check if namespace already exists
if kubectl get namespace "$NAMESPACE" >/dev/null 2>&1; then
  echo "Namespace '$NAMESPACE' already exists."
else
  kubectl create namespace "$NAMESPACE" || { echo "Failed to create namespace '$NAMESPACE'"; exit 1; }
  echo "Namespace '$NAMESPACE' created successfully."
fi