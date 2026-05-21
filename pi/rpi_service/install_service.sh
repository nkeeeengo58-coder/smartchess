#!/usr/bin/env bash
# install_service.sh - SmartChecker サービスをRPiにインストールするスクリプト
# 使い方: sudo ./install_service.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== SmartChecker Service Installer ==="

# Check root
if [ "$(id -u)" -ne 0 ]; then
    echo "Error: Run this script as root (sudo ./install_service.sh)"
    exit 1
fi

# Make scripts executable
chmod +x "$HERE/setup_and_build.sh"
chmod +x "$HERE/build_exe.sh" 2>/dev/null || true

# Copy service file
cp "$HERE/smartchecker.service" /etc/systemd/system/

# Reload systemd
systemctl daemon-reload

# Enable service (auto-start on boot)
systemctl enable smartchecker.service

echo ""
echo "=== Installation Complete ==="
echo ""
echo "Commands:"
echo "  sudo systemctl start smartchecker    # Start now"
echo "  sudo systemctl stop smartchecker     # Stop"
echo "  sudo systemctl restart smartchecker  # Restart"
echo "  sudo systemctl status smartchecker   # Check status"
echo "  journalctl -u smartchecker -f        # View logs"
echo ""
echo "The service will auto-start on next boot."
echo "To start immediately: sudo systemctl start smartchecker"
