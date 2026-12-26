# Installation

Allow 20–30 minutes for the first build. The Pi-Star needs internet access.
Replace `yourhost` with your hotspot name or IP address.

## 1. Copy the installer (on your computer)

```bash
scp nxdn_alias_patch.py pi-star@yourhost.local:/tmp/
ssh -o ServerAliveInterval=60 pi-star@yourhost.local
```

## 2. Run it in the background (on the Pi-Star)

```bash
rpi-rw
cp /tmp/nxdn_alias_patch.py /home/pi-star/
sudo -v
sudo nohup python3 -u /home/pi-star/nxdn_alias_patch.py > /tmp/nxdn.log 2>&1 &
tail -f /tmp/nxdn.log
```

`Ctrl+C` closes only the log view. The build survives an SSH disconnect.
Do not reboot or use "Apply Changes"/"Update" in the dashboard while it runs.
Do not start a second copy (check with `pgrep -af nxdn_alias_patch`).

Results: `Done.` means installed. If the new binary does not start, the original is restored.
For other errors run `tail -n 30 /tmp/nxdn.log`. An interrupted build resumes when you run it again.
If your build needs a different Makefile (e.g. OLED), add `--makefile <name>`.

## 3. Test

Transmit from the NXDN network for at least 10 seconds, then:

```bash
grep "Talker Alias" /var/log/pi-star/MMDVM-$(date -u +%F).log
```

Your radio must have Over-the-Air Alias enabled and the source ID must be in `NXDN.csv`.

## 4. Is the patch still there?

```bash
grep -q "Talker Alias for ID" /usr/local/bin/MMDVMHost && echo "PATCHED" || echo "NOT PATCHED"
lsattr /usr/local/bin/MMDVMHost    # "i" = updates blocked
```

## 5. Update lock

The installer locks `MMDVMHost` so that Pi-Star updates cannot overwrite it.
You will not receive MMDVMHost fixes while locked, and an update may report an error.
Before a full `pistar-upgrade`, unlock, upgrade, then run the installer again.

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --unlock   # or: sudo chattr -i /usr/local/bin/MMDVMHost
sudo python3 /home/pi-star/nxdn_alias_patch.py --lock     # lock again
rpi-ro
```

## 6. Uninstall

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --restore
```

If you updated while unlocked, do not use `--restore`: the backup may be older than your current binary.
