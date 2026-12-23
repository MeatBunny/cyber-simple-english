#!/usr/bin/env bash
# Runs the agent tests in throwaway VMs on a shared libvirt host: vm.sh [agent...]
# The host comes from tests/agents/local.sh (see local.sh.example). Each agent gets
# a qcow2 overlay on a golden Ubuntu 24.04 image, runs run.sh, and is destroyed.
# Results go to scratch/agent-tests/<run id>/<agent>/.
# Exit status: 0 every test passed, 1 a test failed, 2 the host is busy or the run broke.
# "vm.sh --host <command>" is the part that runs on the host, through SSH.
# shellcheck disable=SC2317 # the host functions run by name, through "--host"
set -euo pipefail

DIR=/var/lib/libvirt/images/cse
GOLDEN=$DIR/golden-ubuntu2404.qcow2
TEMPLATE=/var/lib/libvirt/images/templates/ubuntu-noble-cloud/ubuntu-noble-cloud-latest.img
NET=cse-test
MEM=4096

# ---- On the host ----

v() {
  local i
  for i in 1 2 3 4 5; do
    virsh -c qemu:///system "$@" && return 0
    sleep 5
  done
  return 1
}

net() {
  # dnsmasq probes an address for 3 seconds before it offers the address, for one new VM at a time. no-ping stops the probe.
  # A network without the option is made again, unless a VM of the tests exists.
  if v net-list --all --name | grep -x "$NET" >/dev/null && ! v net-dumpxml "$NET" | grep no-ping >/dev/null; then
    if v list --all --name | grep '^cse-' >/dev/null; then
      echo "the $NET network has no no-ping option, but a VM of the tests exists: kept" >&2
    else
      ! v net-list --name | grep -x "$NET" >/dev/null || v net-destroy "$NET" >/dev/null
      v net-undefine "$NET" >/dev/null
    fi
  fi
  v net-list --all --name | grep -x "$NET" >/dev/null || v net-define /dev/stdin <<EOF
<network xmlns:dnsmasq='http://libvirt.org/schemas/network/dnsmasq/1.0'>
  <name>$NET</name>
  <forward mode='nat'/>
  <bridge name='virbr-cse' stp='on' delay='0'/>
  <ip address='192.168.182.1' netmask='255.255.255.0'>
    <dhcp>
      <range start='192.168.182.100' end='192.168.182.250'>
        <lease expiry='5' unit='minutes'/>
      </range>
    </dhcp>
  </ip>
  <dnsmasq:options>
    <dnsmasq:option value='no-ping'/>
  </dnsmasq:options>
</network>
EOF
  v net-autostart "$NET" >/dev/null
  v net-list --name | grep -x "$NET" >/dev/null || v net-start "$NET"
  # virt-install makes a pool for each folder that holds a disk and is in no pool, so every disk is directly in $DIR.
  v pool-list --all --name | grep -x cse >/dev/null || v pool-define-as cse dir --target "$DIR"
  v pool-autostart cse >/dev/null
  v pool-list --name | grep -x cse >/dev/null || v pool-start cse
}

# Exit 2 when the run's VMs and every running VM would need more than the host's RAM.
busy() {
  local want=$(( $1 * MEM * 1024 )) used total
  used=$(v domstats --list-running --balloon | awk -F= '/balloon.maximum=/ {s += $2} END {print s + 0}')
  total=$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)
  if (( used + want > total )); then
    echo "$(hostname) busy: running VMs hold $((used / 1048576)) GiB, this run needs $((want / 1048576)) GiB of $((total / 1048576)) GiB" >&2
    exit 2
  fi
}

vm_install() { # name console --disk arguments...
  local name=$1 console=$2
  shift 2
  virt-install --connect qemu:///system --import --name "$name" --memory "$MEM" --vcpus 2 --cpu host-passthrough \
    --osinfo ubuntu24.04 "$@" --network "network=$NET,model=virtio" --graphics none \
    --serial "file,path=$console" --pm suspend_to_mem.enabled=off,suspend_to_disk.enabled=off --noautoconsole >/dev/null
}

# Rebuild the golden image when it is missing, older than 30 days or built by another version of
# this recipe ($GOLDEN.sum), unless an overlay backs on it.
golden() {
  [ -d "$DIR" ] || { echo "$DIR is missing" >&2; exit 2; }
  local sum
  sum=$(declare -f golden vm_install | sha256sum | cut -d' ' -f1)
  if [ -f "$GOLDEN" ] && [ -z "$(find "$GOLDEN" -mtime +30)" ] && [ "$(cat "$GOLDEN.sum" 2>/dev/null)" = "$sum" ]; then return 0; fi
  if [ -f "$GOLDEN" ] && compgen -G "$DIR/cse-*.qcow2" >/dev/null; then
    echo "golden image is old or from another recipe, but an overlay backs on it: kept" >&2
    return 0
  fi
  local build=$DIR/golden-build disk=$DIR/golden-build.qcow2 seed=$DIR/golden-seed.iso src
  drop cse-golden
  rm -rf "$build" "$disk" "$seed"
  mkdir -p "$build"
  src=$(readlink -f "$TEMPLATE")
  cp "$src" "$disk"
  chmod 0644 "$disk"
  [ "$(sha256sum <"$disk" | cut -d' ' -f1)" = "$(cut -d' ' -f1 "$src.sha256")" ] \
    || { echo "the copy of $src does not match its .sha256" >&2; exit 2; }
  qemu-img resize -f qcow2 "$disk" 20G >/dev/null
  [ -f "$DIR/id_ed25519" ] || ssh-keygen -q -t ed25519 -N '' -C cse-agent-tests -f "$DIR/id_ed25519"
  echo "instance-id: cse-golden" >"$build/meta-data"
  printf 'version: 2\nethernets:\n  all:\n    match: {name: "en*"}\n    dhcp4: true\n' >"$build/network-config"
  cat >"$build/user-data" <<EOF
#cloud-config
users:
  - name: tester
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    ssh_authorized_keys: ["$(cat "$DIR/id_ed25519.pub")"]
EOF
  genisoimage -quiet -output "$seed" -volid cidata -joliet -rock "$build/user-data" "$build/meta-data" "$build/network-config"
  vm_install cse-golden "$DIR/golden.console.log" --disk "path=$disk" --disk "path=$seed,device=cdrom"
  wait_ssh cse-golden
  guest cse-golden sudo bash -s >"$DIR/golden.log" 2>&1 <<'EOF' || { echo "golden build failed: $DIR/golden.log" >&2; exit 2; }
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive
ag() { apt-get -o DPkg::Lock::Timeout=600 "$@"; }
systemctl stop apt-daily.timer apt-daily-upgrade.timer unattended-upgrades
cloud-init status --wait || [ $? = 2 ]
ag update
ag -y dist-upgrade
ag -y install ca-certificates curl gnupg python3 git bubblewrap nftables bzip2
install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg
echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" >/etc/apt/sources.list.d/nodesource.list
ag update
ag -y install nodejs
node -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || (a === 22 && b >= 20) ? 0 : 1)'
# In a new VM, no apt job starts, and the first SSH login does not wait for the scripts of the login message.
systemctl disable apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service
chmod -x /etc/update-motd.d/*
apt-get clean
truncate -s 0 /etc/machine-id
rm -rf /var/lib/dhcp/* /var/lib/systemd/network/*
touch /etc/cloud/cloud-init.disabled
# Later, so that SSH returns this script's status before the guest goes down.
systemd-run --on-active=5 systemctl poweroff
EOF
  local i
  for i in $(seq 60); do
    [ "$(v domstate cse-golden)" = "shut off" ] && break
    sleep 5
  done
  [ "$(v domstate cse-golden)" = "shut off" ] || { drop cse-golden; echo "the golden VM did not power off" >&2; exit 2; }
  drop cse-golden
  chmod 0444 "$disk"
  mv -f "$disk" "$GOLDEN"
  echo "$sum" >"$GOLDEN.sum"
  rm -rf "$build" "$seed"
}

start() { # run-id agent
  mkdir -p "$DIR/runs/$1"
  qemu-img create -q -f qcow2 -F qcow2 -b "$GOLDEN" "$DIR/cse-$1-$2.qcow2"
  v pool-refresh cse >/dev/null
  vm_install "cse-$1-$2" "$DIR/runs/$1/$2.console.log" --disk "path=$DIR/cse-$1-$2.qcow2,cache=unsafe"
}

drop() { # name: destroys and undefines the VM if it exists, then closes the SSH connection to it
  # grep -q would stop reading early, and virsh's broken pipe would fail the pipeline (pipefail).
  if v list --all --name | grep -x "$1" >/dev/null; then
    [ "$(v domstate "$1")" = "shut off" ] || v destroy "$1" >/dev/null
    v undefine "$1" >/dev/null
  fi
  # After the VM, so that no later call can open the connection again.
  ! ssh -q -o ControlPath="$DIR/$1.ssh" -O check "$1" 2>/dev/null || ssh -q -o ControlPath="$DIR/$1.ssh" -O exit "$1"
}

ip_of() {
  v domifaddr "$1" | awk '/ipv4/ {sub("/.*", "", $4); print $4; exit}'
}

# Each call for one VM goes through one SSH connection, which drop() closes.
guest() { # name command...: runs the command in the guest; stdin and stdout pass through
  local name=$1 ip
  shift
  ip=$(ip_of "$name")
  ssh -q -i "$DIR/id_ed25519" -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ConnectTimeout=10 -o ControlMaster=auto -o ControlPath="$DIR/$name.ssh" -o ControlPersist=60 "tester@$ip" "$@"
}

wait_ssh() { # name
  local end=$((SECONDS + 600))
  while (( SECONDS < end )); do
    [ -n "$(ip_of "$1")" ] && guest "$1" true </dev/null && return 0
    sleep 1
  done
  echo "$1: no SSH after 10 minutes" >&2
  return 1
}

clean() { # run-id: destroys this run's VMs and deletes their overlays, keeps the console logs
  local name pid pids=() failed=0
  for name in $(v list --all --name | grep "^cse-$1-"); do
    drop "$name" &
    pids+=($!)
  done
  for pid in "${pids[@]}"; do
    wait "$pid" || failed=1
  done
  [ "$failed" = 0 ] || return 1
  rm -f "$DIR/cse-$1-"*.qcow2 "$DIR/cse-$1-"*.ssh
  v pool-refresh cse >/dev/null
  if v list --all --name | grep "^cse-$1-"; then
    echo "these VMs are left after the cleanup" >&2
    return 1
  fi
}

if [ "${1:-}" = --host ]; then
  shift
  "$@"
  exit
fi

# ---- On the machine that starts the run ----

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
# shellcheck source=/dev/null
. "$here/local.sh"
: "${HOST:?set HOST in tests/agents/local.sh}"
self=$(cat "$0")
# Each call to the host goes through one SSH connection. sshd allows 10 sessions on it, and ssh opens a new connection for one more.
ctl=$(mktemp -d /tmp/cse-ssh.XXXXXX)
remote() {
  ssh -o BatchMode=yes -o ConnectTimeout=15 -o ControlMaster=auto -o ControlPath="$ctl/s" -o ControlPersist=60 \
    "$HOST" "bash -c $(printf %q "$self") vm.sh --host $(printf '%q ' "$@")"
}

[ $# -gt 0 ] || set -- claude opencode codex gemini copilot goose agy
agents=("$@")
run_id=$(date +%Y%m%d-%H%M%S)
out=$root/scratch/agent-tests/$run_id
mkdir -p "$out"
echo "run $run_id: $*, results in $out"

# Appends the time of one step to times.txt in the results of the agent.
mark() { echo "$(date +%T.%3N) $2" >>"$out/$1/times.txt"; } # agent step

building=0 finished=0
trap 'exit 2' INT TERM HUP
finish() { # at exit: cleans up on the host, then closes the SSH connection
  local status=$? agent
  [ "$finished" = 1 ] || status=2
  if { [ "$building" = 0 ] || remote drop cse-golden; } && remote clean "$run_id"; then
    for agent in "${agents[@]}"; do
      [ ! -d "$out/$agent" ] || mark "$agent" "VM destroyed"
    done
  else
    status=2
  fi
  ! ssh -q -o ControlPath="$ctl/s" -O check "$HOST" 2>/dev/null || ssh -q -o ControlPath="$ctl/s" -O exit "$HOST" || status=2
  rm -rf "$ctl"
  exit "$status"
}
trap finish EXIT

remote busy $#
remote net
building=1
remote golden
building=0
remote busy $#

one() { # agent: 0 pass, 10 test failure, anything else a broken run
  local agent=$1 name=cse-$run_id-$1 rc=0
  mkdir -p "$out/$agent"
  mark "$agent" "VM start"
  remote start "$run_id" "$agent"
  mark "$agent" "VM running"
  remote wait_ssh "$name"
  mark "$agent" "SSH up"
  git -C "$root" ls-files -z | tar -C "$root" --null -T - -cf - | remote guest "$name" 'sudo mkdir -p /opt/cse && sudo tar -x -C /opt/cse'
  mark "$agent" "test start"
  remote guest "$name" sudo timeout 20m /opt/cse/tests/agents/run.sh "$agent" </dev/null >"$out/$agent/run.log" 2>&1 || rc=$?
  mark "$agent" "test end"
  remote guest "$name" sudo tar -C /var/tmp/cse-results -cf - . </dev/null | tar -x -C "$out/$agent"
  mark "$agent" "results collected"
  [ $rc = 1 ] && return 10
  return $rc
}

pids=()
for agent in "${agents[@]}"; do
  one "$agent" &
  pids+=($!)
done
status=0
for i in "${!pids[@]}"; do
  rc=0
  wait "${pids[$i]}" || rc=$?
  case $rc in 0) echo "${agents[$i]}: PASS" ;; 10) rc=1; echo "${agents[$i]}: FAIL" ;; *) rc=2; echo "${agents[$i]}: BROKEN" ;; esac
  (( rc > status )) && status=$rc
done
finished=1
exit $status
