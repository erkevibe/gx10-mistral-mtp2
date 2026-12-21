#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
check_container
docker stop --time 15 "$CONTAINER"
