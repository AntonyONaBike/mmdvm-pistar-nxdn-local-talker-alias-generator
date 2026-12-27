# Installation (Pi-Star)

The first build takes about 20–30 minutes on a Raspberry Pi 3 and about 1 hour on a Pi Zero or Pi 1 B.
The Pi-Star needs internet access.
Replace `yourhost` with your hotspot name or IP address.

Choose **one** way to get the installer:

- **Option A – git clone:** download directly on the Pi-Star.
- **Option B – local copy:** copy the file from your computer.

Each option ends with the installer running in the background. Then continue with step 2.

## 1. Get the installer

### Option A – git clone

Run on your computer to log in:

```bash
ssh -o ServerAliveInterval=60 pi-star@yourhost.local
```

Then on the Pi-Star:

```bash
rpi-rw
cd ~
git clone https://github.com/AntonyONaBike/mmdvm-pistar-nxdn-local-talker-alias-generator.git
cp ~/mmdvm-pistar-nxdn-local-talker-alias-generator/nxdn_alias_patch.py /home/pi-star/
```

Run it in the background and watch the log:

```bash
sudo -v
sudo nohup python3 -u /home/pi-star/nxdn_alias_patch.py > /tmp/nxdn.log 2>&1 &
tail -f /tmp/nxdn.log
```

Already cloned earlier? Update instead of cloning again:

```bash
rpi-rw
cd ~/mmdvm-pistar-nxdn-local-talker-alias-generator
git pull
cp nxdn_alias_patch.py /home/pi-star/
```

Then run the installer as above.

### Option B – local copy

On your computer, in the folder containing `nxdn_alias_patch.py`:

```bash
scp nxdn_alias_patch.py pi-star@yourhost.local:/tmp/
ssh -o ServerAliveInterval=60 pi-star@yourhost.local
```

Then on the Pi-Star:

```bash
rpi-rw
cp /tmp/nxdn_alias_patch.py /home/pi-star/
```

Run it in the background and watch the log:

```bash
sudo -v
sudo nohup python3 -u /home/pi-star/nxdn_alias_patch.py > /tmp/nxdn.log 2>&1 &
tail -f /tmp/nxdn.log
```

## 2. While the installer runs

`Ctrl+C` closes only the log view. The build survives an SSH disconnect.

While it runs:

- Do not reboot.
- Do not use "Apply Changes" or "Update" in the dashboard.
- Do not start a second copy (check with `pgrep -af nxdn_alias_patch`).

Results:

- `Done.` means the patch is installed.
- If the new binary does not start, the original is restored.
- For other errors run `tail -n 30 /tmp/nxdn.log`.
- An interrupted build resumes when you run it again.

If your build needs a different Makefile (e.g. OLED), add `--makefile <name>` after the script name.

To stop the installer:

```bash
sudo pkill -f nxdn_alias_patch.py
```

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
You will not receive MMDVMHost fixes while it is locked, and an update may report an error.

Before a full upgrade, unlock:

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --unlock   # or: sudo chattr -i /usr/local/bin/MMDVMHost
```

Then upgrade:

```bash
sudo pistar-upgrade
```

After the upgrade, run the installer again (commands in step 1).

To lock again manually:

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --lock
rpi-ro
```

## 6. Uninstall

```bash
rpi-rw
sudo python3 /home/pi-star/nxdn_alias_patch.py --restore
rpi-ro
```

If you updated while unlocked, do not use `--restore`: the backup may be older than your current binary.
