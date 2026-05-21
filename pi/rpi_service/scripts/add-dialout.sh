#!/bin/bash
# Add a user to the dialout group so it can access serial devices without sudo
# Usage: sudo ./add-dialout.sh <username>

if [ "$#" -ne 1 ]; then
  echo "Usage: sudo $0 <username>"
  exit 1
fi

USER="$1"
echo "Adding user '$USER' to group 'dialout'..."
usermod -aG dialout "$USER"
echo "Done. User must log out and log in (or reboot) for group change to take effect."