set -eu
cu=ocs-bonsai-ab-$(date +%s)
echo "$cu" > unit
systemd-run --unit="$cu" -p "WorkingDirectory=$PWD" -p EnvironmentFile=/etc/ocs-intelligence/worker-b.env -p RuntimeMaxSec=1050 -p "TimeoutStopSec=210" -p "ExecStopPost=/usr/bin/python3 $PWD/control.py guard" -p "StandardOutput=append:$PWD/run.log" -p "StandardError=append:$PWD/run.log" /usr/bin/python3 "$PWD/control.py"
