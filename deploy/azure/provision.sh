#!/usr/bin/env bash
# Prepared for H3: only a person should execute this resource-creating script.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${AZURE_SUBSCRIPTION_ID:?Set the intended subscription ID}"
: "${SSH_PUBLIC_KEY_FILE:?Set the path to your PUBLIC SSH key}"
: "${DNS_LABEL:?Set a globally unique lowercase DNS label}"
RESOURCE_GROUP="${RESOURCE_GROUP:-rg-focusflow-staging}"
LOCATION="${LOCATION:-eastasia}"
VM_NAME="${VM_NAME:-focusflow-staging}"
VM_SIZE="${VM_SIZE:-Standard_B2als_v2}"
OS_DISK_GB="${OS_DISK_GB:-64}"
SSH_SOURCE="${SSH_SOURCE:-*}"
FOCUSFLOW_DOMAIN="${FOCUSFLOW_DOMAIN-staging-focusflow.coftech.dev}"
[[ "$VM_NAME" =~ ^[a-zA-Z][a-zA-Z0-9-]{1,62}$ ]] || { echo 'Invalid VM name' >&2; exit 2; }
[[ "$DNS_LABEL" =~ ^[a-z][a-z0-9-]{1,61}[a-z0-9]$ ]] || { echo 'Invalid DNS label' >&2; exit 2; }
[[ "$OS_DISK_GB" =~ ^[0-9]+$ ]] && (( OS_DISK_GB >= 32 && OS_DISK_GB <= 64 )) || { echo 'Disk must be 32–64 GB' >&2; exit 2; }
[[ -z "$FOCUSFLOW_DOMAIN" || "$FOCUSFLOW_DOMAIN" =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]+$ ]] || { echo 'Invalid FOCUSFLOW_DOMAIN' >&2; exit 2; }
[[ -r "$SSH_PUBLIC_KEY_FILE" ]] || { echo 'Public key file is unreadable' >&2; exit 2; }
read -r key_type key_body < "$SSH_PUBLIC_KEY_FILE"
case "$key_type" in
  ssh-ed25519|ssh-rsa|ecdsa-sha2-*) ;;
  *) echo 'Supply an OpenSSH PUBLIC key, never a private key.' >&2; exit 2 ;;
esac
ssh-keygen -l -f "$SSH_PUBLIC_KEY_FILE" >/dev/null
actual_subscription="$(az account show --query id -o tsv)"
[[ "$actual_subscription" == "$AZURE_SUBSCRIPTION_ID" ]] || { echo 'Wrong active Azure subscription; select it explicitly first.' >&2; exit 2; }

# Do not adopt or alter an unrelated VM that happens to have the same name.
if [[ "$(az group exists --name "$RESOURCE_GROUP")" == true ]]; then
  existing="$(az vm list -g "$RESOURCE_GROUP" --query "[?name=='${VM_NAME}'].name" -o tsv)"
  if [[ -n "$existing" ]]; then
    managed="$(az vm show -g "$RESOURCE_GROUP" -n "$VM_NAME" --query tags.focusflow -o tsv)"
    [[ "$managed" == staging ]] || { echo 'Existing VM is not tagged focusflow=staging; refusing to adopt it.' >&2; exit 2; }
    key_only="$(az vm show -g "$RESOURCE_GROUP" -n "$VM_NAME" --query osProfile.linuxConfiguration.disablePasswordAuthentication -o tsv)"
    [[ "$key_only" == true ]] || { echo 'Existing VM permits password authentication; refusing to open SSH.' >&2; exit 2; }
  fi
else
  az group create -n "$RESOURCE_GROUP" -l "$LOCATION" --tags focusflow=staging -o none
  existing=""
fi

az network nsg create -g "$RESOURCE_GROUP" -n "${VM_NAME}-nsg" -l "$LOCATION" -o none
for port in 80 443 22; do
  source='*'
  if [[ "$port" == 22 ]]; then source="$SSH_SOURCE"; fi
  az network nsg rule create -g "$RESOURCE_GROUP" --nsg-name "${VM_NAME}-nsg" \
    -n "allow-${port}" --priority "$((1000 + port))" --access Allow --direction Inbound \
    --protocol Tcp --source-address-prefixes "$source" --source-port-ranges '*' \
    --destination-address-prefixes '*' --destination-port-ranges "$port" -o none
done
if [[ -z "$existing" ]]; then
  az network vnet create -g "$RESOURCE_GROUP" -n "${VM_NAME}-vnet" -l "$LOCATION" \
    --address-prefix 10.42.0.0/16 --subnet-name app --subnet-prefix 10.42.0.0/24 -o none
  az network public-ip create -g "$RESOURCE_GROUP" -n "${VM_NAME}-ip" -l "$LOCATION" \
    --sku Standard --allocation-method Static --dns-name "$DNS_LABEL" -o none
  az network nic create -g "$RESOURCE_GROUP" -n "${VM_NAME}-nic" -l "$LOCATION" \
    --vnet-name "${VM_NAME}-vnet" --subnet app --network-security-group "${VM_NAME}-nsg" \
    --public-ip-address "${VM_NAME}-ip" -o none
  fqdn="$(az network public-ip show -g "$RESOURCE_GROUP" -n "${VM_NAME}-ip" --query dnsSettings.fqdn -o tsv)"
  domain="${FOCUSFLOW_DOMAIN:-$fqdn}"
  config_file="$(mktemp)"
  trap 'rm -f "$config_file"' EXIT
  sed "s/__FOCUSFLOW_DOMAIN__/${domain}/g" "$script_dir/cloud-init.yaml" > "$config_file"
  az vm create -g "$RESOURCE_GROUP" -n "$VM_NAME" -l "$LOCATION" --size "$VM_SIZE" \
    --image Ubuntu2404 --os-disk-size-gb "$OS_DISK_GB" --admin-username deploy \
    --authentication-type ssh --ssh-key-values "$SSH_PUBLIC_KEY_FILE" \
    --nics "${VM_NAME}-nic" --custom-data "$config_file" --tags focusflow=staging -o none
fi
az network public-ip show -g "$RESOURCE_GROUP" -n "${VM_NAME}-ip" \
  --query '{ip:ipAddress,domain:dnsSettings.fqdn}' -o table
printf 'Check initialization over SSH: sudo cloud-init status --wait\n'
printf 'Stop billing for VM compute when idle: az vm deallocate -g %q -n %q\n' "$RESOURCE_GROUP" "$VM_NAME"
