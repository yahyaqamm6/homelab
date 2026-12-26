#!/bin/bash
# Reference commands used on the Proxmox host (not meant to be run top to bottom blindly).

# --- Second SSD as "bigstorage" for VM disks, ISOs and backups ---
sgdisk -Z /dev/sda && sgdisk -n 1:0:0 -t 1:8300 -c 1:bigstorage /dev/sda
mkfs.ext4 -L bigstorage /dev/sda1
mkdir -p /mnt/bigstorage
echo "UUID=$(blkid -s UUID -o value /dev/sda1) /mnt/bigstorage ext4 defaults,nofail 0 2" >> /etc/fstab
mount /mnt/bigstorage
pvesm add dir bigstorage --path /mnt/bigstorage --content images,iso,backup,snippets --is_mountpoint 1

# --- Weekly backups (Sunday 3 AM), keep the last 4 ---
pvesh create /cluster/backup --schedule 'sun 03:00' --storage bigstorage --vmid 100 \
  --mode snapshot --compress zstd --prune-backups keep-last=4 --enabled 1 --comment 'Weekly backup - TEST VM'

# --- Restore test: restore the newest backup as a throwaway VM, boot it, then delete it ---
B=$(ls -t /mnt/bigstorage/dump/vzdump-qemu-100-*.vma.zst | head -1)
qmrestore "$B" 900 --storage bigstorage --unique 1 && qm start 900
# ...confirm it boots to the login screen, then:
qm stop 900 && qm destroy 900 --purge

# --- Isolated lab network (no physical port): AD + security lab live here ---
pvesh create /nodes/pve/network --iface vmbr1 --type bridge --autostart 1 --cidr 10.10.10.1/24 \
  --comments 'Isolated lab network (AD + security)'
pvesh set /nodes/pve/network

# --- Domain controller VM ---
qm create 101 --name DC01 --memory 3072 --balloon 0 --cores 2 --cpu host --ostype win11 \
  --sata0 local-lvm:40 --ide2 bigstorage:iso/WinServer2022-Eval.iso,media=cdrom \
  --net0 e1000,bridge=vmbr1 --boot 'order=ide2;sata0' --tags lab
